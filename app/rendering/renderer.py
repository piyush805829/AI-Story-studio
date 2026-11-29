"""Final FFmpeg Render Engine: trims, transitions, color grades, mixes ducked audio, burns captions, exports MP4."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from app.config import EXPORT_PRESETS, WINDOWS_FONTS_DIR
from app.database.db import StudioDatabase
from app.media_manager.project_fs import ProjectWorkspace
from app.models import (
    ExportRequest,
    RenderReport,
    Storyboard,
    StoryConcept,
    Timeline,
    TimelineElement,
)
from app.rendering.color_grader import ColorGrader
from app.rendering.qc import QualityController


class FinalRenderer:
    """Renders the editable Timeline JSON into a finished H.264/AAC MP4 + thumbnail + report."""

    def __init__(self, db: StudioDatabase, qc: QualityController | None = None) -> None:
        self.db = db
        self.qc = qc or QualityController(db)

    def render(
        self,
        *,
        story_id: str,
        concept: StoryConcept,
        storyboard: Storyboard,
        timeline: Timeline,
        workspace: ProjectWorkspace,
        export_req: ExportRequest | None = None,
        ass_path: Path | str | None = None,
        srt_path: Path | str | None = None,
        output_dir: Path | str | None = None,
        output_filename: str | None = None,
        opening_title_text: str | None = None,
        closing_title_text: str | None = None,
        work_tag: str = "main",
    ) -> RenderReport:
        req = export_req or ExportRequest(preset_id=self._default_preset(concept.video_format))
        preset = dict(EXPORT_PRESETS.get(req.preset_id, EXPORT_PRESETS["youtube_shorts"]))
        if req.custom_width:
            preset["width"] = req.custom_width
        if req.custom_height:
            preset["height"] = req.custom_height
        if req.custom_fps:
            preset["fps"] = req.custom_fps

        width = int(preset["width"])
        height = int(preset["height"])
        fps = int(preset["fps"])

        render_id = self.db.create_render_job(story_id, f"{req.preset_id}:{work_tag}")
        previews_dir = workspace.subdir("11_PREVIEWS") / work_tag
        previews_dir.mkdir(parents=True, exist_ok=True)
        export_dir = Path(output_dir) if output_dir else workspace.subdir("12_FINAL_EXPORT")
        export_dir.mkdir(parents=True, exist_ok=True)
        mp4_name = output_filename or f"{concept.slug}_{req.preset_id}.mp4"
        final_mp4 = export_dir / mp4_name
        thumb_jpg = export_dir / f"{Path(mp4_name).stem}_thumbnail.jpg" if output_filename else (export_dir / "thumbnail.jpg")

        try:
            video_els = sorted(
                [e for e in timeline.elements if e.track == "video"],
                key=lambda e: e.start_time,
            )
            if not video_els:
                raise RuntimeError("Timeline has no video elements.")

            # Step 1: Normalize each shot clip to exact target resolution, fps, trim, slowmo/pad
            norm_clips: list[tuple[TimelineElement, Path]] = []
            for idx, el in enumerate(video_els):
                norm_path = previews_dir / f"norm_{idx:03d}_{el.shot_id}.mp4"
                self._normalize_video_element(el, norm_path, width=width, height=height, fps=fps)
                norm_clips.append((el, norm_path))

            # Step 2: Assemble video track with xfade transitions where specified (else cut)
            assembled_video = previews_dir / "assembled_video.mp4"
            self._assemble_video_track(norm_clips, assembled_video, fps=fps)

            # Step 3: Mix multi-track audio (narration + dialogue + SFX + ducked BGM)
            master_audio = previews_dir / "master_audio.wav"
            total_video_dur = self._probe_duration(assembled_video)
            self._mix_audio_tracks(timeline.elements, master_audio, total_duration=total_video_dur)

            # Step 4: Color grade + opening/ending titles + burned-in ASS captions + final H.264/AAC encode
            vf_steps: list[str] = []
            if req.apply_color_grade:
                vf_steps.append(ColorGrader.build_filter(concept.genre))

            if req.include_titles:
                title_vf = self._build_title_overlays(
                    title=opening_title_text or concept.story_title,
                    closing_text=closing_title_text or (opening_title_text or concept.story_title),
                    total_dur=total_video_dur,
                    width=width,
                    height=height,
                )
                vf_steps.extend(title_vf)

            if req.burn_captions and ass_path and Path(ass_path).exists():
                escaped_ass = self._escape_ffmpeg_path(Path(ass_path))
                vf_steps.append(f"ass='{escaped_ass}'")

            vf_steps.append("format=yuv420p")
            vf_chain = ",".join(vf_steps)

            cmd = [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(assembled_video),
                "-i",
                str(master_audio),
                "-vf",
                vf_chain,
                "-c:v",
                preset["video_codec"],
                "-crf",
                str(preset["crf"]),
                "-preset",
                preset["preset"],
                "-r",
                str(fps),
                "-c:a",
                preset["audio_codec"],
                "-b:a",
                preset["audio_bitrate"],
                "-movflags",
                "+faststart",
                "-shortest",
                str(final_mp4),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if res.returncode != 0:
                raise RuntimeError(f"Final FFmpeg encode failed: {res.stderr}")

            # Step 5: Generate Thumbnail at ~25% of video duration
            self._generate_thumbnail(final_mp4, thumb_jpg, timestamp=max(0.5, total_video_dur * 0.25))

            # Step 6: Run Post-Render QC
            from app.models import AudioPlan, CharacterBible

            chars = CharacterBible(
                story_id=story_id,
                characters=self.db.get_characters(story_id),
            )
            audio_plan_raw = workspace.read_json("08_AUDIO", "audio_plan.json") or {
                "story_id": story_id,
                "language": concept.language,
                "tts_engine": "kokoro",
                "narration_voice": "am_michael",
                "music_mood": concept.genre,
                "segments": [],
            }
            audio_plan = AudioPlan.model_validate(audio_plan_raw)
            sub_info = (
                {"srt_path": str(srt_path), "ass_path": str(ass_path)}
                if srt_path and ass_path
                else None
            )
            qc_report = self.qc.run_qc(
                story_id=story_id,
                storyboard=storyboard,
                characters=chars,
                audio_plan=audio_plan,
                timeline=timeline,
                workspace=workspace,
                final_video_path=final_mp4,
                subtitle_info=sub_info,
            )

            gens = self.db.get_generations(story_id)
            total_attempts = sum(int(g["attempt"]) for g in gens)
            scene_nums = {s.scene_number for s in storyboard.shots}
            audio_paths = sorted(
                {e.asset_path for e in timeline.elements if e.track in ("narration", "dialogue", "music", "sfx")}
            )
            sub_paths = [str(p) for p in (srt_path, ass_path) if p and Path(p).exists()]

            report = RenderReport(
                story_id=story_id,
                story_title=concept.story_title,
                duration_seconds=self._probe_duration(final_mp4),
                scene_count=len(scene_nums),
                shot_count=len(storyboard.shots),
                generation_attempts=total_attempts,
                generated_clip_paths=[e.asset_path for e in video_els],
                audio_paths=audio_paths,
                subtitle_paths=sub_paths,
                final_export_path=str(final_mp4),
                thumbnail_path=str(thumb_jpg) if thumb_jpg.exists() else None,
                export_settings=preset,
                qc_report=qc_report,
                errors=qc_report.errors,
                warnings=qc_report.warnings,
            )
            workspace.write_json("12_FINAL_EXPORT", "render_report.json", report.model_dump())
            self.db.update_render_job(
                render_id,
                status="completed",
                output_path=str(final_mp4),
                thumbnail_path=str(thumb_jpg),
                report_data=report.model_dump(),
            )
            self.db.update_story_stage(story_id, "rendered")
            return report

        except Exception as exc:
            self.db.update_render_job(render_id, status="failed", error_message=str(exc))
            raise

    @staticmethod
    def _default_preset(video_format: str) -> str:
        if "Instagram" in video_format:
            return "instagram_reels"
        if "16:9" in video_format:
            return "youtube_landscape"
        if "1:1" in video_format:
            return "custom_square"
        return "youtube_shorts"

    @staticmethod
    def _escape_ffmpeg_path(p: Path) -> str:
        # FFmpeg filtergraph escaping on Windows: forward slashes and escaped colon
        return str(p.resolve()).replace("\\", "/").replace(":", "\\:")

    @staticmethod
    def _normalize_video_element(
        el: TimelineElement, out_path: Path, *, width: int, height: int, fps: int
    ) -> None:
        src_in = max(0.0, el.source_in)
        src_out = el.source_out if el.source_out else (src_in + el.duration)
        trim_dur = max(0.4, src_out - src_in)

        filters = [
            f"trim=start={src_in:.3f}:duration={trim_dur:.3f}",
            "setpts=PTS-STARTPTS",
        ]
        for eff in el.effects:
            if eff.startswith("slowmo:"):
                factor = float(eff.split(":", 1)[1])
                filters.append(f"setpts={factor:.3f}*PTS")
            elif eff.startswith("pad_tail:"):
                pad_s = float(eff.split(":", 1)[1])
                filters.append(f"tpad=stop_mode=clone:stop_duration={pad_s:.3f}")
            elif eff.startswith("stabilize"):
                filters.append("deshake=rx=16:ry=16")

        # Scale & smart-crop (or blurred dual-composition fit when wide two-shot shouldn't lose subjects)
        framing_strategy = el.metadata.get("framing_strategy", "center_safe_16_9")
        if framing_strategy == "dual_composition" and width < height:
            vf = (
                f"{','.join(filters)},split[bg][fg];"
                f"[bg]scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},boxblur=24:4,eq=brightness=-0.12[b];"
                f"[fg]scale={width}:-2[f];"
                f"[b][f]overlay=(W-w)/2:(H-h)/2,fps={fps},setsar=1,format=yuv420p"
            )
        else:
            focus = el.metadata.get("vertical_crop_focus", "center")
            crop_x = "(iw-{w})/2".format(w=width)
            if focus == "left":
                crop_x = f"(iw-{width})*0.2"
            elif focus == "right":
                crop_x = f"(iw-{width})*0.8"
            filters.append(
                f"scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height}:{crop_x}:(ih-{height})/2,fps={fps},setsar=1,format=yuv420p"
            )
            vf = ",".join(filters)

        cmd = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            el.asset_path,
            "-vf",
            vf,
            "-t",
            f"{el.duration:.3f}",
            "-an",
            "-c:v",
            "libx264",
            "-crf",
            "16",
            "-preset",
            "fast",
            str(out_path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"Clip normalization failed for {el.shot_id}: {res.stderr}")

    def _assemble_video_track(
        self, clips: list[tuple[TimelineElement, Path]], out_path: Path, *, fps: int
    ) -> None:
        if len(clips) == 1:
            _, p = clips[0]
            out_path.write_bytes(p.read_bytes())
            return

        inputs: list[str] = []
        for _, p in clips:
            inputs.extend(["-i", str(p)])

        # Normalize every input to identical AVTB timebase & fps before concat/xfade
        filter_parts: list[str] = []
        for idx in range(len(clips)):
            filter_parts.append(f"[{idx}:v]fps={fps},settb=AVTB[in{idx}]")

        durs = [self._probe_duration(p) for _, p in clips]
        cur_label = "[in0]"
        acc_dur = durs[0]

        for idx in range(1, len(clips)):
            el, _ = clips[idx]
            nxt_label = f"[in{idx}]"
            out_label = f"[v{idx}]"
            if el.transition == "crossfade":
                xf_dur = min(0.4, float(el.metadata.get("crossfade_duration", 0.35)), durs[idx] * 0.4, acc_dur * 0.4)
                offset = max(0.0, acc_dur - xf_dur)
                filter_parts.append(
                    f"{cur_label}{nxt_label}xfade=transition=fade:duration={xf_dur:.3f}:offset={offset:.3f},settb=AVTB{out_label}"
                )
                acc_dur = acc_dur + durs[idx] - xf_dur
            else:
                filter_parts.append(f"{cur_label}{nxt_label}concat=n=2:v=1:a=0,settb=AVTB{out_label}")
                acc_dur = acc_dur + durs[idx]
            cur_label = out_label

        filter_complex = ";".join(filter_parts)
        cmd = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            *inputs,
            "-filter_complex",
            filter_complex,
            "-map",
            cur_label,
            "-r",
            str(fps),
            "-c:v",
            "libx264",
            "-crf",
            "16",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            str(out_path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"Video track assembly failed: {res.stderr}")

    def _mix_audio_tracks(
        self, elements: list[TimelineElement], out_wav: Path, *, total_duration: float
    ) -> None:
        speech_els = [e for e in elements if e.track in ("narration", "dialogue") and Path(e.asset_path).exists()]
        sfx_els = [e for e in elements if e.track == "sfx" and Path(e.asset_path).exists()]
        bgm_els = [e for e in elements if e.track == "music" and Path(e.asset_path).exists()]

        tmp_dir = out_wav.parent
        speech_bus = tmp_dir / "bus_speech.wav"
        sfx_bus = tmp_dir / "bus_sfx.wav"
        bgm_bus = tmp_dir / "bus_bgm.wav"

        self._render_bus(speech_els, speech_bus, total_duration=total_duration)
        self._render_bus(sfx_els, sfx_bus, total_duration=total_duration)

        if bgm_els:
            bgm = bgm_els[0]
            fade_out_start = max(0.5, total_duration - 1.2)
            cmd_bgm = [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-stream_loop",
                "-1",
                "-i",
                bgm.asset_path,
                "-t",
                f"{total_duration:.3f}",
                "-af",
                f"aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume={bgm.volume:.3f},afade=t=in:st=0:d=0.8,afade=t=out:st={fade_out_start:.3f}:d=1.2",
                str(bgm_bus),
            ]
            subprocess.run(cmd_bgm, capture_output=True, text=True, check=True)
        else:
            self._write_silent_wav(bgm_bus, total_duration)

        # Sidechain ducking: speech_bus ducks bgm_bus smoothly, then mixes speech + ducked bgm + sfx + loudnorm
        filter_complex = (
            "[1:a]asplit=2[sc_key][speech_mix];"
            "[0:a][sc_key]sidechaincompress=threshold=0.015:ratio=6:attack=40:release=350:makeup=1[bgm_ducked];"
            "[bgm_ducked][speech_mix][2:a]amix=inputs=3:duration=first:normalize=0,"
            "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[outa]"
        )
        cmd_mix = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(bgm_bus),
            "-i",
            str(speech_bus),
            "-i",
            str(sfx_bus),
            "-filter_complex",
            filter_complex,
            "-map",
            "[outa]",
            "-t",
            f"{total_duration:.3f}",
            str(out_wav),
        ]
        res = subprocess.run(cmd_mix, capture_output=True, text=True, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"Audio mixing failed: {res.stderr}")

    def _render_bus(
        self, els: list[TimelineElement], out_wav: Path, *, total_duration: float
    ) -> None:
        if not els:
            self._write_silent_wav(out_wav, total_duration)
            return

        inputs = ["-f", "lavfi", "-t", f"{total_duration:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
        filters: list[str] = ["[0:a]aformat=sample_fmts=fltp:channel_layouts=stereo[base]"]
        mix_labels = ["[base]"]

        for idx, el in enumerate(els, start=1):
            inputs.extend(["-i", el.asset_path])
            delay_ms = max(0, int(round(el.start_time * 1000)))
            lbl = f"[a{idx}]"
            hp = "highpass=f=80,loudnorm=I=-16:TP=-2:LRA=9," if el.track in ("narration", "dialogue") else ""
            filters.append(
                f"[{idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"{hp}volume={el.volume:.3f},adelay={delay_ms}|{delay_ms}{lbl}"
            )
            mix_labels.append(lbl)

        filters.append(
            f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0[out]"
        )
        cmd = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            *inputs,
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[out]",
            "-t",
            f"{total_duration:.3f}",
            str(out_wav),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"Audio bus mix failed: {res.stderr}")

    @staticmethod
    def _write_silent_wav(out_wav: Path, duration: float) -> None:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "anullsrc=r=48000:cl=stereo",
                "-t",
                f"{max(0.5, duration):.3f}",
                str(out_wav),
            ],
            check=True,
            capture_output=True,
        )

    def _build_title_overlays(
        self,
        *,
        title: str,
        closing_text: str | None = None,
        total_dur: float,
        width: int,
        height: int,
    ) -> list[str]:
        font_file = self._escape_ffmpeg_path(WINDOWS_FONTS_DIR / "segoeuib.ttf")
        safe_title = title.replace(":", " ").replace("'", "").replace('"', "")[:48]
        safe_close = (closing_text or title).replace(":", " ").replace("'", "").replace('"', "")[:48]
        title_size = max(26, int(width * 0.042))
        end_start = max(0.5, total_dur - 2.0)
        return [
            (
                f"drawtext=fontfile='{font_file}':text='{safe_title}':fontcolor=white@0.95:"
                f"fontsize={title_size}:box=1:boxcolor=black@0.48:boxborderw=18:"
                f"x=(w-text_w)/2:y=h*0.14:enable='between(t,0.15,2.4)'"
            ),
            (
                f"drawtext=fontfile='{font_file}':text='{safe_close}':fontcolor=white@0.90:"
                f"fontsize={int(title_size*0.72)}:box=1:boxcolor=black@0.45:boxborderw=14:"
                f"x=(w-text_w)/2:y=(h-text_h)/2:enable='between(t,{end_start:.2f},{total_dur:.2f})'"
            ),
        ]

    @staticmethod
    def _generate_thumbnail(video_path: Path, thumb_path: Path, *, timestamp: float) -> None:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-ss",
                f"{timestamp:.2f}",
                "-i",
                str(video_path),
                "-frames:v",
                "1",
                "-q:v",
                "2",
                str(thumb_path),
            ],
            check=False,
            capture_output=True,
        )

    @staticmethod
    def _probe_duration(path: Path) -> float:
        cmd = [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        try:
            return round(float(res.stdout.strip()), 3)
        except Exception:
            return 0.0

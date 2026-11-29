"""Multi-Platform Distribution Engine: builds Reels episodes, YouTube Shorts, and YouTube Full Film from one Master Story."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.config import EXPORT_PRESETS, PLATFORM_REQUIREMENTS
from app.database.db import StudioDatabase
from app.distribution.metadata import PublishingMetadataGenerator
from app.distribution.platform_rules import PlatformComplianceValidator
from app.episode_planner.continuity import ContinuityManager
from app.episode_planner.planner import EpisodePlanner
from app.flow_automation.validator import ClipValidator
from app.media_manager.project_fs import ProjectWorkspace
from app.models import (
    AudioPlan,
    AudioSegment,
    CharacterBible,
    EnvironmentBible,
    EpisodeSpec,
    ExportRequest,
    MasterStory,
    PlatformExportRecord,
    Screenplay,
    ShotPlan,
    Storyboard,
    StoryConcept,
    VisualDirection,
)
from app.rendering.qc import QualityController
from app.rendering.renderer import FinalRenderer
from app.subtitle_engine.subtitles import SubtitleEngine
from app.timeline_editor.editor import TimelineEditor


class DistributionEngine:
    """Produces connected Instagram Reels, YouTube Shorts, and Full-Length YouTube Film from one Master Story."""

    def __init__(self, db: StudioDatabase) -> None:
        self.db = db
        self.planner = EpisodePlanner()
        self.continuity = ContinuityManager()
        self.compliance = PlatformComplianceValidator()
        self.metadata_gen = PublishingMetadataGenerator()
        self.timeline_editor = TimelineEditor(db)
        self.subtitle_engine = SubtitleEngine()
        self.validator = ClipValidator()
        self.qc = QualityController(db, self.validator)
        self.renderer = FinalRenderer(db, self.qc)

    def load_master_story(self, story_id: str) -> tuple[MasterStory, ProjectWorkspace]:
        story = self.db.get_story(story_id)
        if not story:
            raise ValueError(f"Story not found: {story_id}")
        ws = ProjectWorkspace(story["project_dir"])
        concept = StoryConcept.model_validate(json.loads(story["concept_json"]))
        screenplay = Screenplay.model_validate(json.loads(story["screenplay_json"]))
        characters = CharacterBible(story_id=story_id, characters=self.db.get_characters(story_id))
        environments = EnvironmentBible(story_id=story_id, locations=self.db.get_locations(story_id))
        shots = [ShotPlan.model_validate(s) for s in self.db.get_shots(story_id)]
        episodes = [EpisodeSpec.model_validate(e) for e in self.db.get_episodes(story_id)]

        vis_dir = VisualDirection(
            visual_style=concept.visual_style,
            color_palette_direction=environments.locations[0].color_palette if environments.locations else "Cinematic",
            camera_language=f"{concept.genre} cinematic framing with shared 16:9 center-safe composition",
        )
        master = MasterStory(
            story_id=story_id,
            story_bible=concept,
            complete_screenplay=screenplay,
            character_bible=characters,
            environment_bible=environments,
            visual_direction=vis_dir,
            scene_list=screenplay.scenes,
            shot_list=shots,
            story_timeline=ws.read_json("10_TIMELINE", "timeline.json") or {},
            episodes=episodes,
        )
        return master, ws

    def plan_distribution(
        self,
        story_id: str,
        *,
        requested_episodes: int | None = None,
        custom_episodes: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        master, ws = self.load_master_story(story_id)
        storyboard = Storyboard(
            story_id=story_id,
            total_duration=sum(s.estimated_duration for s in master.shot_list),
            shots=master.shot_list,
        )
        episodes = self.planner.plan_episodes(
            concept=master.story_bible,
            screenplay=master.complete_screenplay,
            storyboard=storyboard,
            requested_episodes=requested_episodes,
            custom_episodes=custom_episodes,
        )
        master.episodes = episodes
        self.db.save_episodes(story_id, [e.model_dump() for e in episodes])
        self.db.upsert_shots(story_id, [s.model_dump() for s in master.shot_list])
        ws.write_json("01_STORY", "master_story.json", master.model_dump())
        ws.write_json("05_STORYBOARD", "episodes.json", [e.model_dump() for e in episodes])

        # Verify continuity across Master Story & Episodes
        cont_report = self.continuity.verify(master)
        self.db.save_continuity_report(story_id, cont_report.passed, cont_report.model_dump())
        ws.write_json("01_STORY", "continuity_report.json", cont_report.model_dump())

        # Register/update export records & shot dependency graph
        self._register_export_slots(master, ws)
        return {
            "master_story": master.model_dump(),
            "continuity": cont_report.model_dump(),
            "exports": self.db.get_platform_exports(story_id),
        }

    def _register_export_slots(self, master: MasterStory, ws: ProjectWorkspace) -> None:
        existing = {e["export_id"]: e for e in self.db.get_platform_exports(master.story_id)}
        total_eps = len(master.episodes)

        for ep in master.episodes:
            # Instagram Reels slot
            r_id = f"{master.story_id}__reels__{ep.episode_id}"
            r_meta = self.metadata_gen.generate_for_reel(master, ep, total_eps, ws)
            prev_r = existing.get(r_id, {})
            self.db.upsert_platform_export(
                PlatformExportRecord(
                    export_id=r_id,
                    story_id=master.story_id,
                    platform="instagram_reels",
                    episode_id=ep.episode_id,
                    episode_number=ep.episode_number,
                    status=prev_r.get("status", "pending"),
                    runtime=prev_r.get("runtime", ep.estimated_duration),
                    aspect_ratio="9:16",
                    resolution="1080x1920",
                    fps=30,
                    file_path=prev_r.get("file_path"),
                    thumbnail_path=prev_r.get("thumbnail_path"),
                    subtitle_path=prev_r.get("subtitle_path"),
                    publishing_metadata=r_meta,
                    depends_on_shots=ep.required_shots,
                    needs_rebuild=bool(prev_r.get("needs_rebuild", False)),
                ).model_dump()
            )

            # YouTube Shorts slot
            s_id = f"{master.story_id}__shorts__{ep.episode_id}"
            s_meta = self.metadata_gen.generate_for_short(master, ep, total_eps, ws)
            prev_s = existing.get(s_id, {})
            self.db.upsert_platform_export(
                PlatformExportRecord(
                    export_id=s_id,
                    story_id=master.story_id,
                    platform="youtube_shorts",
                    episode_id=ep.episode_id,
                    episode_number=ep.episode_number,
                    status=prev_s.get("status", "pending"),
                    runtime=prev_s.get("runtime", ep.estimated_duration),
                    aspect_ratio="9:16",
                    resolution="1080x1920",
                    fps=30,
                    file_path=prev_s.get("file_path"),
                    thumbnail_path=prev_s.get("thumbnail_path"),
                    subtitle_path=prev_s.get("subtitle_path"),
                    publishing_metadata=s_meta,
                    depends_on_shots=ep.required_shots,
                    needs_rebuild=bool(prev_s.get("needs_rebuild", False)),
                ).model_dump()
            )

        # Full Film slot
        ff_id = f"{master.story_id}__full_film"
        ep_durs = {ep.episode_id: ep.estimated_duration for ep in master.episodes}
        ff_meta = self.metadata_gen.generate_for_full_film(master, ep_durs, ws)
        all_shots = [sh.shot_id for sh in master.shot_list]
        prev_ff = existing.get(ff_id, {})
        self.db.upsert_platform_export(
            PlatformExportRecord(
                export_id=ff_id,
                story_id=master.story_id,
                platform="youtube_full_film",
                episode_id="full_film",
                episode_number=None,
                status=prev_ff.get("status", "pending"),
                runtime=prev_ff.get("runtime", sum(s.estimated_duration for s in master.shot_list)),
                aspect_ratio="16:9",
                resolution="1920x1080",
                fps=24,
                file_path=prev_ff.get("file_path"),
                thumbnail_path=prev_ff.get("thumbnail_path"),
                subtitle_path=prev_ff.get("subtitle_path"),
                publishing_metadata=ff_meta,
                depends_on_shots=all_shots,
                needs_rebuild=bool(prev_ff.get("needs_rebuild", False)),
            ).model_dump()
        )

    def _slice_audio_plan_for_shots(
        self,
        *,
        master_audio: AudioPlan,
        shots: list[ShotPlan],
        pacing_factor: float = 1.0,
    ) -> AudioPlan:
        """Remap master speech & SFX segments for a chronological shot subset without re-synthesizing TTS."""
        crossfade_overlap = 0.35
        shot_offsets: dict[str, tuple[float, float]] = {}
        cursor = 0.0
        for idx, sh in enumerate(shots):
            dur = round(sh.estimated_duration / pacing_factor, 3)
            tr = sh.transition if idx > 0 else "cut"
            sh_start = round(max(0.0, cursor - (crossfade_overlap if tr == "crossfade" else 0.0)), 3)
            sh_end = round(sh_start + dur, 3)
            shot_offsets[sh.shot_id] = (sh_start, sh_end)
            cursor = sh_end

        # Find original master start time of each shot (matching crossfade overlap)
        all_master_shots = self.db.get_shots(master_audio.story_id)
        master_starts: dict[str, float] = {}
        m_cur = 0.0
        for idx, ms in enumerate(all_master_shots):
            tr = ms.get("transition", "cut") if idx > 0 else "cut"
            m_start = max(0.0, m_cur - (crossfade_overlap if tr == "crossfade" else 0.0))
            master_starts[ms["shot_id"]] = m_start
            m_cur = m_start + float(ms["estimated_duration"])

        new_segments: list[AudioSegment] = []
        speech_items: list[AudioSegment] = []
        non_speech_items: list[AudioSegment] = []

        for seg in master_audio.segments:
            if seg.track == "music":
                non_speech_items.append(
                    seg.model_copy(
                        update={"start_time": 0.0, "end_time": round(cursor, 3), "duration": round(cursor, 3)}
                    )
                )
                continue
            if seg.shot_id not in shot_offsets:
                continue
            if seg.track in ("narration", "dialogue"):
                speech_items.append(seg)
            else:
                ep_sh_start, ep_sh_end = shot_offsets[seg.shot_id]
                rel_offset = max(0.0, seg.start_time - master_starts.get(seg.shot_id, seg.start_time))
                new_start = round(ep_sh_start + (rel_offset / pacing_factor), 3)
                new_dur = round(min(seg.duration, max(0.3, ep_sh_end - new_start)), 3)
                non_speech_items.append(
                    seg.model_copy(
                        update={
                            "start_time": new_start,
                            "end_time": round(new_start + new_dur, 3),
                            "duration": new_dur,
                        }
                    )
                )

        # Schedule episode speech strictly sequentially with zero overlap
        shot_order = {sh.shot_id: idx for idx, sh in enumerate(shots)}
        speech_items.sort(
            key=lambda s: (
                shot_order.get(s.shot_id or "", 99999),
                0 if s.track == "narration" else 1,
                s.start_time,
                s.segment_id,
            )
        )
        last_speech_end = 0.0
        for seg in speech_items:
            ep_sh_start, ep_sh_end = shot_offsets[seg.shot_id]
            rel_offset = max(0.0, seg.start_time - master_starts.get(seg.shot_id, seg.start_time))
            raw_start = ep_sh_start + (rel_offset / pacing_factor)
            new_start = round(max(raw_start, last_speech_end + 0.16), 3)
            new_dur = round(seg.duration, 3)
            # Only cap if shot genuinely ends early, preserving natural playback wherever possible
            if new_start + new_dur > ep_sh_end + 0.10:
                new_dur = round(max(0.4, ep_sh_end - new_start), 3)
            new_end = round(new_start + new_dur, 3)
            last_speech_end = new_end
            new_segments.append(
                seg.model_copy(
                    update={
                        "start_time": new_start,
                        "end_time": new_end,
                        "duration": new_dur,
                    }
                )
            )

        new_segments.extend(non_speech_items)
        return master_audio.model_copy(update={"segments": new_segments})

    def export_instagram_reel(
        self,
        story_id: str,
        episode_id: str,
        *,
        use_whisper: bool = True,
        caption_style: str = "Storytelling captions",
    ) -> dict[str, Any]:
        master, ws = self.load_master_story(story_id)
        ep = next((e for e in master.episodes if e.episode_id == episode_id), None)
        if not ep:
            raise ValueError(f"Episode not found: {episode_id}")

        audio_raw = ws.read_json("08_AUDIO", "audio_plan.json")
        if not audio_raw:
            raise RuntimeError("Audio plan missing. Generate audio first.")
        master_audio = AudioPlan.model_validate(audio_raw)

        ep_shots = [s for s in master.shot_list if s.shot_id in set(ep.required_shots) and not s.is_connecting_shot]
        ep_sb = Storyboard(
            story_id=story_id,
            total_duration=round(sum(s.estimated_duration for s in ep_shots), 2),
            shots=ep_shots,
        )
        ep_audio = self._slice_audio_plan_for_shots(master_audio=master_audio, shots=ep_shots)

        pre_check = self.compliance.check_pre_export(
            platform="instagram_reels",
            estimated_duration=ep_sb.total_duration,
            aspect_ratio="9:16",
        )
        export_id = f"{story_id}__reels__{ep.episode_id}"
        if not pre_check.eligible:
            rec = PlatformExportRecord(
                export_id=export_id,
                story_id=story_id,
                platform="instagram_reels",
                episode_id=ep.episode_id,
                episode_number=ep.episode_number,
                status="ineligible",
                runtime=ep_sb.total_duration,
                aspect_ratio="9:16",
                resolution="1080x1920",
                depends_on_shots=ep.required_shots,
                errors=pre_check.errors,
                warnings=pre_check.warnings,
            ).model_dump()
            self.db.upsert_platform_export(rec)
            return rec

        tl = self.timeline_editor.build_timeline(
            story_id=story_id,
            concept=master.story_bible,
            storyboard=ep_sb,
            audio_plan=ep_audio,
            workspace=ws,
            caption_style=caption_style,
            target_format="Instagram Reels 9:16",
            target_fps=30,
            persist=False,
        )
        ws.write_json("10_TIMELINE", f"{ep.episode_id}_reels_timeline.json", tl.model_dump())

        subs = self.subtitle_engine.generate_subtitles(
            audio_plan=ep_audio,
            timeline=tl,
            workspace=ws,
            caption_style=caption_style,
            use_whisper=use_whisper,
            output_prefix=f"{ep.episode_id}_reels",
        )

        out_dir = ws.subdir("12_FINAL_EXPORT") / "instagram_reels"
        closing = (
            f"Next: Part {ep.episode_number + 1}"
            if ep.episode_number < len(master.episodes)
            else f"{master.story_bible.story_title} — Finale"
        )
        report = self.renderer.render(
            story_id=story_id,
            concept=master.story_bible,
            storyboard=ep_sb,
            timeline=tl,
            workspace=ws,
            export_req=ExportRequest(preset_id="instagram_reels", caption_style=caption_style),
            ass_path=subs["ass_path"],
            srt_path=subs["srt_path"],
            output_dir=out_dir,
            output_filename=f"{ep.episode_id}_{master.story_bible.slug}_reels.mp4",
            opening_title_text=f"EP {ep.episode_number} • {ep.episode_title.split(':', 1)[-1].strip()}",
            closing_title_text=closing,
            work_tag=f"{ep.episode_id}_reels",
        )

        vcheck = self.validator.validate_video(report.final_export_path, expected_aspect="9:16", check_black=False)
        post_check = self.compliance.check_post_export(platform="instagram_reels", clip_res=vcheck)
        pub_meta = self.metadata_gen.generate_for_reel(master, ep, len(master.episodes), ws)

        rec = PlatformExportRecord(
            export_id=export_id,
            story_id=story_id,
            platform="instagram_reels",
            episode_id=ep.episode_id,
            episode_number=ep.episode_number,
            status="completed" if post_check.eligible else "failed",
            runtime=report.duration_seconds,
            aspect_ratio="9:16",
            resolution="1080x1920",
            fps=30,
            file_path=report.final_export_path,
            thumbnail_path=report.thumbnail_path,
            subtitle_path=subs["srt_path"],
            publishing_metadata=pub_meta,
            depends_on_shots=ep.required_shots,
            needs_rebuild=False,
            errors=post_check.errors + report.errors,
            warnings=pre_check.warnings + post_check.warnings + report.warnings,
        ).model_dump()
        self.db.upsert_platform_export(rec)
        self._update_episode_status(story_id, ep.episode_id, "instagram_reels", rec["status"])
        return rec

    def export_youtube_short(
        self,
        story_id: str,
        episode_id: str,
        *,
        use_whisper: bool = True,
        caption_style: str = "Bold social-media captions",
    ) -> dict[str, Any]:
        master, ws = self.load_master_story(story_id)
        ep = next((e for e in master.episodes if e.episode_id == episode_id), None)
        if not ep:
            raise ValueError(f"Episode not found: {episode_id}")

        audio_raw = ws.read_json("08_AUDIO", "audio_plan.json")
        if not audio_raw:
            raise RuntimeError("Audio plan missing. Generate audio first.")
        master_audio = AudioPlan.model_validate(audio_raw)

        # Distinct Shorts adaptation: slightly tighter pacing (up to 1.06x) & strict 180s eligibility check
        raw_shots = [s for s in master.shot_list if s.shot_id in set(ep.required_shots) and not s.is_connecting_shot]
        raw_dur = sum(s.estimated_duration for s in raw_shots)
        max_shorts = PLATFORM_REQUIREMENTS["youtube_shorts"]["max_duration_sec"]
        pacing = 1.06 if raw_dur > 25.0 else 1.0
        if raw_dur > max_shorts and raw_dur <= max_shorts * 1.12:
            pacing = round(raw_dur / (max_shorts - 2.0), 3)

        adapted_shots = [
            s.model_copy(update={"estimated_duration": round(max(2.0, s.estimated_duration / pacing), 2)})
            for s in raw_shots
        ]
        ep_sb = Storyboard(
            story_id=story_id,
            total_duration=round(sum(s.estimated_duration for s in adapted_shots), 2),
            shots=adapted_shots,
        )

        pre_check = self.compliance.check_pre_export(
            platform="youtube_shorts",
            estimated_duration=ep_sb.total_duration,
            aspect_ratio="9:16",
        )
        export_id = f"{story_id}__shorts__{ep.episode_id}"
        if not pre_check.eligible:
            rec = PlatformExportRecord(
                export_id=export_id,
                story_id=story_id,
                platform="youtube_shorts",
                episode_id=ep.episode_id,
                episode_number=ep.episode_number,
                status="ineligible",
                runtime=ep_sb.total_duration,
                aspect_ratio="9:16",
                resolution="1080x1920",
                depends_on_shots=ep.required_shots,
                errors=pre_check.errors,
                warnings=pre_check.warnings,
            ).model_dump()
            self.db.upsert_platform_export(rec)
            self._update_episode_status(story_id, ep.episode_id, "youtube_shorts", "ineligible")
            return rec

        ep_audio = self._slice_audio_plan_for_shots(
            master_audio=master_audio, shots=raw_shots, pacing_factor=pacing
        )
        tl = self.timeline_editor.build_timeline(
            story_id=story_id,
            concept=master.story_bible,
            storyboard=ep_sb,
            audio_plan=ep_audio,
            workspace=ws,
            caption_style=caption_style,
            target_format="YouTube Shorts 9:16",
            target_fps=30,
            persist=False,
        )
        ws.write_json("10_TIMELINE", f"{ep.episode_id}_shorts_timeline.json", tl.model_dump())

        subs = self.subtitle_engine.generate_subtitles(
            audio_plan=ep_audio,
            timeline=tl,
            workspace=ws,
            caption_style=caption_style,
            use_whisper=use_whisper,
            output_prefix=f"{ep.episode_id}_shorts",
        )

        out_dir = ws.subdir("12_FINAL_EXPORT") / "youtube_shorts"
        report = self.renderer.render(
            story_id=story_id,
            concept=master.story_bible,
            storyboard=ep_sb,
            timeline=tl,
            workspace=ws,
            export_req=ExportRequest(preset_id="youtube_shorts", caption_style=caption_style),
            ass_path=subs["ass_path"],
            srt_path=subs["srt_path"],
            output_dir=out_dir,
            output_filename=f"{ep.episode_id}_{master.story_bible.slug}_shorts.mp4",
            opening_title_text=f"PART {ep.episode_number} | {ep.episode_title.split(':', 1)[-1].strip()}",
            closing_title_text=f"Full Film Out Now ({ep.episode_number}/{len(master.episodes)})",
            work_tag=f"{ep.episode_id}_shorts",
        )

        vcheck = self.validator.validate_video(report.final_export_path, expected_aspect="9:16", check_black=False)
        post_check = self.compliance.check_post_export(platform="youtube_shorts", clip_res=vcheck)
        pub_meta = self.metadata_gen.generate_for_short(master, ep, len(master.episodes), ws)

        rec = PlatformExportRecord(
            export_id=export_id,
            story_id=story_id,
            platform="youtube_shorts",
            episode_id=ep.episode_id,
            episode_number=ep.episode_number,
            status="completed" if post_check.eligible else "failed",
            runtime=report.duration_seconds,
            aspect_ratio="9:16",
            resolution="1080x1920",
            fps=30,
            file_path=report.final_export_path,
            thumbnail_path=report.thumbnail_path,
            subtitle_path=subs["srt_path"],
            publishing_metadata=pub_meta,
            depends_on_shots=ep.required_shots,
            needs_rebuild=False,
            errors=post_check.errors + report.errors,
            warnings=pre_check.warnings + post_check.warnings + report.warnings,
        ).model_dump()
        self.db.upsert_platform_export(rec)
        self._update_episode_status(story_id, ep.episode_id, "youtube_shorts", rec["status"])
        return rec

    def export_youtube_full_film(
        self,
        story_id: str,
        *,
        fps: int = 24,
        use_whisper: bool = True,
        caption_style: str = "Cinematic minimal",
    ) -> dict[str, Any]:
        master, ws = self.load_master_story(story_id)
        audio_raw = ws.read_json("08_AUDIO", "audio_plan.json")
        if not audio_raw:
            raise RuntimeError("Audio plan missing. Generate audio first.")
        master_audio = AudioPlan.model_validate(audio_raw)

        # Chronological master shots (including any connecting shots, ZERO episode recaps/duplicates)
        ordered_shots = sorted(master.shot_list, key=lambda s: (s.scene_number, s.shot_number))
        full_sb = Storyboard(
            story_id=story_id,
            total_duration=round(sum(s.estimated_duration for s in ordered_shots), 2),
            shots=ordered_shots,
        )

        preset_id = "youtube_full_film_24" if fps == 24 else "youtube_landscape"
        tl = self.timeline_editor.build_timeline(
            story_id=story_id,
            concept=master.story_bible,
            storyboard=full_sb,
            audio_plan=master_audio,
            workspace=ws,
            caption_style=caption_style,
            target_format="YouTube 16:9",
            target_fps=fps,
            persist=True,
        )
        ws.write_json("10_TIMELINE", "full_film_timeline.json", tl.model_dump())

        subs = self.subtitle_engine.generate_subtitles(
            audio_plan=master_audio,
            timeline=tl,
            workspace=ws,
            caption_style=caption_style,
            use_whisper=use_whisper,
            output_prefix="full_film",
        )

        out_dir = ws.subdir("12_FINAL_EXPORT") / "youtube_full_film"
        report = self.renderer.render(
            story_id=story_id,
            concept=master.story_bible,
            storyboard=full_sb,
            timeline=tl,
            workspace=ws,
            export_req=ExportRequest(preset_id=preset_id, caption_style=caption_style),
            ass_path=subs["ass_path"],
            srt_path=subs["srt_path"],
            output_dir=out_dir,
            output_filename=f"{master.story_bible.slug}_full_film.mp4",
            opening_title_text=master.story_bible.story_title,
            closing_title_text="AI Story Studio Production",
            work_tag="full_film",
        )

        vcheck = self.validator.validate_video(report.final_export_path, expected_aspect="16:9", check_black=False)
        post_check = self.compliance.check_post_export(platform="youtube_full_film", clip_res=vcheck)
        ep_durs = {ep.episode_id: ep.estimated_duration for ep in master.episodes}
        pub_meta = self.metadata_gen.generate_for_full_film(master, ep_durs, ws)

        rec = PlatformExportRecord(
            export_id=f"{story_id}__full_film",
            story_id=story_id,
            platform="youtube_full_film",
            episode_id="full_film",
            episode_number=None,
            status="completed" if post_check.eligible else "failed",
            runtime=report.duration_seconds,
            aspect_ratio="16:9",
            resolution="1920x1080",
            fps=fps,
            file_path=report.final_export_path,
            thumbnail_path=report.thumbnail_path,
            subtitle_path=subs["srt_path"],
            publishing_metadata=pub_meta,
            depends_on_shots=[s.shot_id for s in ordered_shots],
            needs_rebuild=False,
            errors=post_check.errors + report.errors,
            warnings=post_check.warnings + report.warnings,
        ).model_dump()
        self.db.upsert_platform_export(rec)
        return rec

    def export_batch_reels(self, story_id: str, *, use_whisper: bool = True) -> list[dict[str, Any]]:
        master, _ = self.load_master_story(story_id)
        return [
            self.export_instagram_reel(story_id, ep.episode_id, use_whisper=use_whisper)
            for ep in master.episodes
        ]

    def export_batch_shorts(self, story_id: str, *, use_whisper: bool = True) -> list[dict[str, Any]]:
        master, _ = self.load_master_story(story_id)
        return [
            self.export_youtube_short(story_id, ep.episode_id, use_whisper=use_whisper)
            for ep in master.episodes
        ]

    def export_all_platforms(
        self, story_id: str, *, full_film_fps: int = 24, use_whisper: bool = True
    ) -> dict[str, Any]:
        reels = self.export_batch_reels(story_id, use_whisper=use_whisper)
        shorts = self.export_batch_shorts(story_id, use_whisper=use_whisper)
        full_film = self.export_youtube_full_film(story_id, fps=full_film_fps, use_whisper=use_whisper)
        return {"instagram_reels": reels, "youtube_shorts": shorts, "youtube_full_film": full_film}

    def rebuild_stale_exports(self, story_id: str, *, use_whisper: bool = True) -> list[dict[str, Any]]:
        """Rebuild ONLY exports marked needs_rebuild=True after a shared source shot changed."""
        exports = self.db.get_platform_exports(story_id)
        rebuilt: list[dict[str, Any]] = []
        for ex in exports:
            if not ex.get("needs_rebuild"):
                continue
            if ex["platform"] == "instagram_reels":
                rebuilt.append(self.export_instagram_reel(story_id, ex["episode_id"], use_whisper=use_whisper))
            elif ex["platform"] == "youtube_shorts":
                rebuilt.append(self.export_youtube_short(story_id, ex["episode_id"], use_whisper=use_whisper))
            elif ex["platform"] == "youtube_full_film":
                rebuilt.append(self.export_youtube_full_film(story_id, fps=ex.get("fps", 24), use_whisper=use_whisper))
        return rebuilt

    def _update_episode_status(self, story_id: str, episode_id: str, platform: str, status: str) -> None:
        eps = self.db.get_episodes(story_id)
        for ep in eps:
            if ep["episode_id"] == episode_id:
                ep.setdefault("export_status", {})[platform] = status
        self.db.save_episodes(story_id, eps)

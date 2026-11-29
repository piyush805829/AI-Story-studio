"""Subtitle Engine: generates SRT and animated ASS captions synced to narration & dialogue."""

from __future__ import annotations

import json
import re
import subprocess
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import numpy as np

from app.config import CAPTION_PRESETS
from app.media_manager.project_fs import ProjectWorkspace
from app.models import AudioPlan, Timeline


class SubtitleEngine:
    """Builds SRT and animated ASS subtitles with Whisper word alignment + safe fallback."""

    def generate_subtitles(
        self,
        *,
        audio_plan: AudioPlan,
        timeline: Timeline,
        workspace: ProjectWorkspace,
        caption_style: str | None = None,
        use_whisper: bool = True,
        output_prefix: str = "",
    ) -> dict[str, Any]:
        style_name = caption_style or timeline.caption_style or "Storytelling captions"
        preset = CAPTION_PRESETS.get(style_name, CAPTION_PRESETS["Storytelling captions"])
        sub_dir = workspace.subdir("09_SUBTITLES")

        speech_segs = [
            s for s in audio_plan.segments if s.track in ("narration", "dialogue") and s.text.strip()
        ]
        speech_segs.sort(key=lambda s: s.start_time)

        whisper_model = self._load_whisper_model(audio_plan.language) if use_whisper else None

        word_events: list[dict[str, Any]] = []
        cue_blocks: list[dict[str, Any]] = []

        for seg in speech_segs:
            words = [w for w in seg.text.strip().split() if w]
            if not words:
                continue
            timed_words = self._align_segment_words(
                words=words,
                audio_path=seg.asset_path,
                seg_start=seg.start_time,
                seg_end=seg.end_time,
                whisper_model=whisper_model,
                language=audio_plan.language,
            )
            word_events.extend(timed_words)

            max_per_line = int(preset.get("max_words_per_line", 4))
            for i in range(0, len(timed_words), max_per_line):
                chunk = timed_words[i : i + max_per_line]
                cue_blocks.append(
                    {
                        "start": chunk[0]["start"],
                        "end": chunk[-1]["end"],
                        "text": " ".join(w["word"] for w in chunk),
                        "words": chunk,
                        "speaker_id": seg.speaker_id,
                        "track": seg.track,
                    }
                )

        prefix = f"{output_prefix}_" if output_prefix else ""
        srt_path = sub_dir / f"{prefix}captions.srt"
        ass_path = sub_dir / f"{prefix}captions.ass"
        words_path = sub_dir / f"{prefix}words.json"

        self._write_srt(cue_blocks, srt_path)
        self._write_ass(
            cue_blocks,
            ass_path,
            preset=preset,
            width=timeline.width,
            height=timeline.height,
        )
        words_path.write_text(json.dumps(word_events, indent=2, ensure_ascii=False), encoding="utf-8")

        return {
            "srt_path": str(srt_path),
            "ass_path": str(ass_path),
            "words_path": str(words_path),
            "cue_count": len(cue_blocks),
            "word_count": len(word_events),
            "caption_style": style_name,
            "whisper_used": whisper_model is not None,
        }

    @staticmethod
    def _load_whisper_model(language: str) -> Any | None:
        try:
            from faster_whisper import WhisperModel

            model_name = "small.en" if language.strip().lower() == "english" else "small"
            return WhisperModel(model_name, device="cpu", compute_type="int8")
        except Exception:
            return None

    def _align_segment_words(
        self,
        *,
        words: list[str],
        audio_path: str | None,
        seg_start: float,
        seg_end: float,
        whisper_model: Any | None,
        language: str,
    ) -> list[dict[str, Any]]:
        if whisper_model is not None and audio_path and Path(audio_path).exists():
            try:
                lang_code = "hi" if "hi" in language.strip().lower() else "en"
                cmd = [
                    "ffmpeg",
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-i",
                    str(audio_path),
                    "-ar",
                    "16000",
                    "-ac",
                    "1",
                    "-f",
                    "f32le",
                    "pipe:1",
                ]
                proc = subprocess.run(cmd, capture_output=True, check=True)
                audio_np = np.frombuffer(proc.stdout, dtype=np.float32)
                segs, _ = whisper_model.transcribe(
                    audio_np,
                    language=lang_code,
                    word_timestamps=True,
                    vad_filter=False,
                )
                heard: list[tuple[str, float, float]] = []
                for s in segs:
                    for w in s.words or []:
                        heard.append((w.word.strip(), float(w.start), float(w.end)))
                if heard:
                    return self._sequence_align(words, heard, seg_start, seg_end)
            except Exception:
                pass

        return self._proportional_align(words, seg_start, seg_end)

    @staticmethod
    def _norm(w: str) -> str:
        return re.sub(r"[^a-zA-Z0-9\u0900-\u097F]+", "", w.lower())

    def _sequence_align(
        self,
        words: list[str],
        heard: list[tuple[str, float, float]],
        seg_start: float,
        seg_end: float,
    ) -> list[dict[str, Any]]:
        a = [self._norm(w) for w in words]
        b = [self._norm(h[0]) for h in heard]
        times: list[tuple[float, float] | None] = [None] * len(a)
        for blk in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
            for k in range(blk.size):
                times[blk.a + k] = (seg_start + heard[blk.b + k][1], seg_start + heard[blk.b + k][2])

        dur = max(0.4, seg_end - seg_start)
        i = 0
        while i < len(a):
            if times[i] is not None:
                i += 1
                continue
            j = i
            while j < len(a) and times[j] is None:
                j += 1
            lo = times[i - 1][1] if i > 0 else seg_start
            hi = times[j][0] if j < len(a) else seg_start + dur
            if hi <= lo:
                hi = lo + 0.12 * (j - i)
            lengths = [max(1, len(a[k])) for k in range(i, j)]
            tot = sum(lengths)
            c = lo
            for k, l in zip(range(i, j), lengths):
                d = (hi - lo) * l / tot
                times[k] = (c, c + d * 0.94)
                c += d
            i = j

        return [
            {
                "word": w,
                "start": round(times[idx][0], 3),
                "end": round(max(times[idx][0] + 0.08, times[idx][1]), 3),
            }
            for idx, w in enumerate(words)
        ]

    @staticmethod
    def _proportional_align(
        words: list[str], seg_start: float, seg_end: float
    ) -> list[dict[str, Any]]:
        dur = max(0.3, seg_end - seg_start)
        weights = [max(2, len(w)) for w in words]
        total_w = sum(weights)
        c = seg_start
        out: list[dict[str, Any]] = []
        for w, wt in zip(words, weights):
            d = dur * wt / total_w
            out.append({"word": w, "start": round(c, 3), "end": round(c + max(0.08, d * 0.94), 3)})
            c += d
        return out

    @staticmethod
    def _fmt_srt_time(sec: float) -> str:
        ms = max(0, int(round(sec * 1000)))
        h, rem = divmod(ms, 3600000)
        m, rem = divmod(rem, 60000)
        s, ms = divmod(rem, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    @staticmethod
    def _fmt_ass_time(sec: float) -> str:
        cs = max(0, int(round(sec * 100)))
        h, rem = divmod(cs, 360000)
        m, rem = divmod(rem, 6000)
        s, cs = divmod(rem, 100)
        return f"{h:d}:{m:02d}:{s:02d}.{cs:02d}"

    def _write_srt(self, cues: list[dict[str, Any]], path: Path) -> None:
        lines: list[str] = []
        for idx, cue in enumerate(cues, start=1):
            lines.append(str(idx))
            lines.append(f"{self._fmt_srt_time(cue['start'])} --> {self._fmt_srt_time(cue['end'])}")
            lines.append(cue["text"])
            lines.append("")
        path.write_text("\n".join(lines), encoding="utf-8")

    def _write_ass(
        self,
        cues: list[dict[str, Any]],
        path: Path,
        *,
        preset: dict[str, Any],
        width: int,
        height: int,
    ) -> None:
        is_vertical = height > width
        margin_v = int(preset["margin_v_9_16"] if is_vertical else preset["margin_v_16_9"])
        scale = 1.0 if width >= 1080 else max(0.65, width / 1080.0)
        font_size = int(round(preset["font_size"] * scale))
        header = (
            "[Script Info]\n"
            "ScriptType: v4.00+\n"
            f"PlayResX: {width}\n"
            f"PlayResY: {height}\n"
            "WrapStyle: 2\n"
            "ScaledBorderAndShadow: yes\n\n"
            "[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
            "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: Default,{preset['font_name']},{font_size},{preset['primary_color']},"
            f"{preset['highlight_color']},{preset['outline_color']},{preset['back_color']},"
            f"{preset['bold']},0,0,0,100,100,0,0,1,{preset['outline']},{preset['shadow']},"
            f"{preset['alignment']},60,60,{margin_v},1\n\n"
            "[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        )
        events: list[str] = []
        for cue in cues:
            # Animated karaoke word highlight using \kf tags + gentle pop-in \fad
            k_parts = []
            for w in cue["words"]:
                dur_cs = max(8, int(round((w["end"] - w["start"]) * 100)))
                k_parts.append(f"{{\\kf{dur_cs}}}{w['word']}")
            body = "{\\fad(80,60)}" + " ".join(k_parts)
            events.append(
                f"Dialogue: 0,{self._fmt_ass_time(cue['start'])},{self._fmt_ass_time(cue['end'])},Default,,0,0,0,,{body}"
            )
        path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")

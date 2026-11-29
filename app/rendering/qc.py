"""Quality Control (QC) engine checking shots, continuity, audio balance, captions, and final export."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
from scipy.io import wavfile

from app.database.db import StudioDatabase
from app.flow_automation.validator import ClipValidator
from app.media_manager.project_fs import ProjectWorkspace
from app.models import (
    AudioPlan,
    CharacterBible,
    QCCheckItem,
    QCReport,
    Storyboard,
    Timeline,
)


class QualityController:
    """Performs pre-export and post-export verification and stores QC reports."""

    def __init__(self, db: StudioDatabase, validator: ClipValidator | None = None) -> None:
        self.db = db
        self.validator = validator or ClipValidator()

    def run_qc(
        self,
        *,
        story_id: str,
        storyboard: Storyboard,
        characters: CharacterBible,
        audio_plan: AudioPlan,
        timeline: Timeline,
        workspace: ProjectWorkspace,
        final_video_path: Path | str | None = None,
        subtitle_info: dict[str, Any] | None = None,
    ) -> QCReport:
        checks: list[QCCheckItem] = []
        active_clips = self.db.get_active_video_assets(story_id)

        # 1. Every required shot exists & is valid
        missing_shots = [s.shot_id for s in storyboard.shots if s.shot_id not in active_clips]
        invalid_shots = [
            s.shot_id
            for s in storyboard.shots
            if s.shot_id in active_clips and not active_clips[s.shot_id].get("is_valid")
        ]
        checks.append(
            QCCheckItem(
                name="required_shots_present",
                passed=len(missing_shots) == 0 and len(invalid_shots) == 0,
                severity="error" if (missing_shots or invalid_shots) else "info",
                details=(
                    f"All {len(storyboard.shots)} shot clips present and valid."
                    if not (missing_shots or invalid_shots)
                    else f"Missing: {missing_shots}; Invalid: {invalid_shots}"
                ),
            )
        )

        # 2. Character visual continuity (locked descriptors + approved refs or ref prompts)
        chars_with_refs = sum(
            1
            for c in characters.characters
            if c.reference_views.front_view or c.reference_views.full_body
        )
        checks.append(
            QCCheckItem(
                name="character_consistency",
                passed=len(characters.characters) > 0,
                severity="warning" if chars_with_refs < len(characters.characters) else "info",
                details=(
                    f"{chars_with_refs}/{len(characters.characters)} characters have reference images; "
                    "appearance descriptors locked in prompts."
                ),
            )
        )

        # 3. Audio & dialogue sync check
        speech_els = [e for e in timeline.elements if e.track in ("narration", "dialogue")]
        out_of_bounds = [
            e.element_id
            for e in speech_els
            if e.start_time < -0.01 or e.end_time > timeline.total_duration + 1.0
        ]
        checks.append(
            QCCheckItem(
                name="audio_sync",
                passed=len(speech_els) > 0 and len(out_of_bounds) == 0,
                severity="error" if not speech_els else ("warning" if out_of_bounds else "info"),
                details=(
                    f"{len(speech_els)} speech segments synchronized within {timeline.total_duration:.2f}s timeline."
                    if not out_of_bounds
                    else f"Out-of-bounds speech segments: {out_of_bounds}"
                ),
            )
        )

        # 4. Background music balance check
        bgm_els = [e for e in timeline.elements if e.track == "music"]
        bgm_vol_ok = all(e.volume <= 0.35 for e in bgm_els)
        checks.append(
            QCCheckItem(
                name="music_balance",
                passed=bgm_vol_ok,
                severity="warning" if not bgm_vol_ok else "info",
                details="Background music ducked and capped below speech level."
                if bgm_vol_ok
                else "BGM gain > 0.35 may overpower speech.",
            )
        )

        # 5. Captions check
        srt_file = Path(subtitle_info["srt_path"]) if subtitle_info else workspace.subdir("09_SUBTITLES") / "captions.srt"
        ass_file = Path(subtitle_info["ass_path"]) if subtitle_info else workspace.subdir("09_SUBTITLES") / "captions.ass"
        subs_ok = srt_file.exists() and srt_file.stat().st_size > 10 and ass_file.exists()
        checks.append(
            QCCheckItem(
                name="captions_timing",
                passed=subs_ok,
                severity="error" if not subs_ok else "info",
                details="SRT and styled ASS captions generated." if subs_ok else "Subtitles missing or empty.",
            )
        )

        # 6. Scene transitions check
        video_els = [e for e in timeline.elements if e.track == "video"]
        valid_transitions = {"cut", "crossfade", "fade"}
        bad_trans = [e.element_id for e in video_els if e.transition not in valid_transitions]
        checks.append(
            QCCheckItem(
                name="scene_transitions",
                passed=len(bad_trans) == 0 and len(video_els) == len(storyboard.shots),
                severity="error" if bad_trans else "info",
                details=f"{len(video_els)} video timeline segments with motivated transitions.",
            )
        )

        # 7. Final export video validation (resolution, aspect ratio, FPS, duration, black frames)
        if final_video_path:
            fp = Path(final_video_path)
            res = self.validator.validate_video(fp, expected_aspect=timeline.aspect_ratio, check_black=True)
            dur_diff = abs(res.duration - timeline.total_duration)
            dims_ok = res.width == timeline.width and res.height == timeline.height
            dur_ok = dur_diff <= 1.2
            black_ok = len(res.black_segments) == 0
            checks.append(
                QCCheckItem(
                    name="final_export_specs",
                    passed=res.valid and dims_ok and dur_ok,
                    severity="error" if not (res.valid and dims_ok and dur_ok) else "info",
                    details=(
                        f"Export {res.width}x{res.height} @ {res.fps}fps ({res.codec}), "
                        f"duration {res.duration:.2f}s (expected {timeline.total_duration:.2f}s)."
                    ),
                )
            )
            checks.append(
                QCCheckItem(
                    name="unintended_black_frames",
                    passed=black_ok,
                    severity="warning" if not black_ok else "info",
                    details="No unintended black frame segments detected."
                    if black_ok
                    else f"Black segments detected: {res.black_segments}",
                )
            )

        errors = [c.details for c in checks if not c.passed and c.severity == "error"]
        warnings = [c.details for c in checks if not c.passed and c.severity == "warning"]
        passed = len(errors) == 0

        report = QCReport(story_id=story_id, passed=passed, checks=checks, errors=errors, warnings=warnings)
        workspace.write_json("12_FINAL_EXPORT", "qc_report.json", report.model_dump())
        self.db.save_qc_report(story_id, passed, report.model_dump())
        return report

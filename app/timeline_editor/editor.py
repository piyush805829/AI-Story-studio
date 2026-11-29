"""Automated Video Timeline Editor: arranges clips, trims dead frames, syncs audio, and persists editable JSON."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.config import SUPPORTED_FORMATS
from app.database.db import StudioDatabase
from app.flow_automation.validator import ClipValidator
from app.media_manager.project_fs import ProjectWorkspace
from app.models import AudioPlan, Storyboard, StoryConcept, Timeline, TimelineElement


class TimelineEditor:
    """Builds and persists a complete multi-track Timeline from storyboard, clips, and audio."""

    def __init__(self, db: StudioDatabase, validator: ClipValidator | None = None) -> None:
        self.db = db
        self.validator = validator or ClipValidator()

    def build_timeline(
        self,
        *,
        story_id: str,
        concept: StoryConcept,
        storyboard: Storyboard,
        audio_plan: AudioPlan,
        workspace: ProjectWorkspace,
        caption_style: str = "Storytelling captions",
        crossfade_duration: float = 0.35,
        target_format: str | None = None,
        target_fps: int | None = None,
        persist: bool = True,
    ) -> Timeline:
        fmt = SUPPORTED_FORMATS.get(
            target_format or concept.video_format, SUPPORTED_FORMATS["YouTube Shorts 9:16"]
        )
        width, height = int(fmt["width"]), int(fmt["height"])
        fps = int(target_fps or fmt["fps"])
        aspect = str(fmt["aspect"])

        active_clips = self.db.get_active_video_assets(story_id)
        elements: list[TimelineElement] = []

        cursor = 0.0
        for idx, shot in enumerate(storyboard.shots):
            clip_info = active_clips.get(shot.shot_id)
            if not clip_info or not clip_info.get("is_valid"):
                raise RuntimeError(
                    f"Missing or invalid video clip for shot {shot.shot_id}. Generate or replace clip first."
                )

            clip_path = clip_info["file_path"]
            raw_dur = float(clip_info["duration"])
            source_in, source_out = self._trim_dead_frames(clip_path, raw_dur)
            usable_dur = max(0.5, source_out - source_in)
            target_dur = float(shot.estimated_duration)

            effects: list[str] = []
            if usable_dur + 0.05 < target_dur:
                # Use mild slow motion up to 1.25x or hold tail frame via tpad in renderer
                ratio = target_dur / usable_dur
                if ratio <= 1.28:
                    effects.append(f"slowmo:{ratio:.3f}")
                else:
                    effects.append(f"pad_tail:{target_dur - usable_dur:.3f}")
            else:
                source_out = round(source_in + target_dur, 3)

            if "handheld" in shot.camera_movement.lower() and idx % 2 == 1:
                effects.append("stabilize:light")

            transition = shot.transition if idx > 0 else "cut"
            # Overlap slightly on crossfade so total timeline stays tight
            start_t = round(max(0.0, cursor - (crossfade_duration if transition == "crossfade" else 0.0)), 3)
            end_t = round(start_t + target_dur, 3)

            elements.append(
                TimelineElement(
                    element_id=f"vid_{shot.shot_id}",
                    asset_path=clip_path,
                    track="video",
                    shot_id=shot.shot_id,
                    start_time=start_t,
                    end_time=end_t,
                    duration=round(end_t - start_t, 3),
                    source_in=round(source_in, 3),
                    source_out=round(source_out, 3),
                    volume=0.0,  # mute raw AI video bed; audio tracks carry dialogue/narration/sfx/music
                    transition=transition,
                    effects=effects,
                    metadata={
                        "scene_number": shot.scene_number,
                        "shot_number": shot.shot_number,
                        "vertical_crop_focus": shot.vertical_crop_focus,
                        "framing_strategy": shot.framing_strategy,
                        "crossfade_duration": crossfade_duration if transition == "crossfade" else 0.0,
                    },
                )
            )
            cursor = end_t

        total_duration = round(cursor, 3)

        # Add audio tracks aligned to the video timeline
        for seg in audio_plan.segments:
            if not seg.asset_path or not Path(seg.asset_path).exists():
                continue
            seg_end = min(total_duration, seg.end_time) if seg.track == "music" else seg.end_time
            seg_dur = round(max(0.1, seg_end - seg.start_time), 3)
            effects = []
            if seg.track == "music":
                effects = ["duck_under_speech", "fade_in:0.8", "fade_out:1.2"]
            elif seg.track in ("narration", "dialogue"):
                effects = ["highpass:80", "normalize_voice"]
            elements.append(
                TimelineElement(
                    element_id=seg.segment_id,
                    asset_path=seg.asset_path,
                    track=seg.track,
                    shot_id=seg.shot_id,
                    start_time=round(seg.start_time, 3),
                    end_time=round(seg.start_time + seg_dur, 3),
                    duration=seg_dur,
                    source_in=0.0,
                    source_out=seg_dur,
                    volume=seg.volume,
                    transition="fade" if seg.track == "music" else "cut",
                    effects=effects,
                    metadata={"text": seg.text, "voice_id": seg.voice_id, "speaker_id": seg.speaker_id},
                )
            )

        timeline = Timeline(
            story_id=story_id,
            fps=fps,
            width=width,
            height=height,
            aspect_ratio=aspect,
            total_duration=total_duration,
            color_grade_preset=concept.genre,
            caption_style=caption_style,
            elements=elements,
        )

        if persist:
            self.save_timeline(timeline, workspace)
        return timeline

    def save_timeline(self, timeline: Timeline, workspace: ProjectWorkspace) -> Path:
        path = workspace.write_json("10_TIMELINE", "timeline.json", timeline.model_dump())
        workspace.write_json(
            "10_TIMELINE",
            "edit_config.json",
            {
                "fps": timeline.fps,
                "width": timeline.width,
                "height": timeline.height,
                "aspect_ratio": timeline.aspect_ratio,
                "color_grade_preset": timeline.color_grade_preset,
                "caption_style": timeline.caption_style,
                "total_duration": timeline.total_duration,
            },
        )
        self.db.replace_timeline_elements(
            timeline.story_id,
            [
                {
                    "element_id": el.element_id,
                    "track": el.track,
                    "shot_id": el.shot_id,
                    "asset_path": el.asset_path,
                    "start_time": el.start_time,
                    "end_time": el.end_time,
                    "duration": el.duration,
                    "source_in": el.source_in,
                    "source_out": el.source_out,
                    "volume": el.volume,
                    "transition": el.transition,
                    "effects": el.effects,
                    "metadata": el.metadata,
                }
                for el in timeline.elements
            ],
        )
        return path

    def _trim_dead_frames(self, clip_path: str, raw_dur: float) -> tuple[float, float]:
        """Trim unintended leading/trailing black frames while preserving at least 1s of clip."""
        segs = self.validator.detect_black_frames(clip_path, min_black_dur=0.25)
        source_in = 0.0
        source_out = raw_dur
        for b_start, b_end in segs:
            if b_start <= 0.15 and b_end < raw_dur - 1.0:
                source_in = max(source_in, min(b_end, raw_dur * 0.25))
            elif b_end >= raw_dur - 0.15 and b_start > source_in + 1.0:
                source_out = min(source_out, b_start)
        if source_out - source_in < 0.8:
            return 0.0, raw_dur
        return source_in, source_out

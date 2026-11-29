"""Storyboard & Shot Planner: splits screenplay scenes into timed shots & renders a visual storyboard card."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from app.config import FLOW_MODEL_CAPABILITIES, WINDOWS_FONTS_DIR
from app.models import (
    CharacterBible,
    EnvironmentBible,
    Screenplay,
    ShotPlan,
    Storyboard,
    StoryConcept,
)
from app.prompt_engine.compiler import PromptEngine


SHOT_GRAMMAR = [
    ("Wide establishing shot", "Slow push-in", "24mm f/2.8 deep atmospheric focus"),
    ("Medium close-up", "Subtle handheld micro-drift", "50mm f/1.8 shallow depth of field"),
    ("Over-the-shoulder tracking shot", "Smooth lateral dolly", "35mm f/2.0 crisp subject isolation"),
    ("Dramatic low-angle close-up", "Slow creep forward", "85mm f/1.4 tight emotional framing"),
]


class StoryboardPlanner:
    """Divides scenes into shots respecting Flow model clip duration limits and total timeline target."""

    def __init__(self, prompt_engine: PromptEngine | None = None) -> None:
        self.prompt_engine = prompt_engine or PromptEngine()

    def build_storyboard(
        self,
        concept: StoryConcept,
        screenplay: Screenplay,
        characters: CharacterBible,
        environments: EnvironmentBible,
        *,
        flow_model: str = "Omni 1.2 Flash",
        multi_platform: bool = False,
        custom_shots: list[dict[str, Any]] | None = None,
    ) -> Storyboard:
        if custom_shots:
            shots = [ShotPlan.model_validate(s) for s in custom_shots]
            for sh in shots:
                if not sh.flow_prompt:
                    sh.flow_prompt = self.prompt_engine.compile_shot_prompt(
                        sh, concept, characters, environments
                    )
            return Storyboard(
                story_id=concept.story_id,
                total_duration=round(sum(s.estimated_duration for s in shots), 2),
                shots=shots,
            )

        caps = FLOW_MODEL_CAPABILITIES.get(flow_model, FLOW_MODEL_CAPABILITIES["Omni 1.2 Flash"])
        supported_durs = [d for d in caps.get("clip_durations_sec", [8]) if d > 0]
        max_clip_dur = float(min(8, max(supported_durs))) if supported_durs else 8.0
        min_clip_dur = float(min(supported_durs)) if supported_durs else 4.0
        supported_aspects = caps.get("supported_aspects", ["16:9", "9:16"])
        # Multi-platform master stories default to center-safe 16:9 so one shared clip powers
        # horizontal 16:9 Full Film AND vertical 9:16 Reels/Shorts cleanly.
        if multi_platform and "16:9" in supported_aspects:
            generation_aspect = "16:9"
            default_framing = "center_safe_16_9"
        else:
            generation_aspect = concept.aspect_ratio if concept.aspect_ratio in supported_aspects else "9:16"
            default_framing = "vertical_native" if generation_aspect == "9:16" else "horizontal_native"

        loc_map = {l.location_id: l for l in environments.locations}
        protagonist_id = characters.characters[0].character_id if characters.characters else "char_01"
        foil_id = characters.characters[1].character_id if len(characters.characters) > 1 else None

        shots: list[ShotPlan] = []
        for scene in screenplay.scenes:
            # Determine how many shots keep each shot comfortably within model clip duration
            n_shots = max(2, int(math.ceil(scene.estimated_duration / max_clip_dur)))
            shot_durs = self._split_duration(scene.estimated_duration, n_shots, min_floor=2.5)
            loc = loc_map.get(scene.location_id)
            lighting = loc.lighting if loc else "Motivated cinematic lighting"
            env_name = loc.name if loc else scene.location_id

            # Collect character reference images & location reference images
            base_refs: list[str] = []
            if loc and loc.reference_images:
                base_refs.extend(loc.reference_images[:1])

            for k in range(n_shots):
                shot_num = k + 1
                shot_id = f"S{scene.scene_number:02d}_SH{shot_num:02d}"
                grammar = SHOT_GRAMMAR[(scene.scene_number + k) % len(SHOT_GRAMMAR)]

                # Determine characters in this shot
                chars_in_shot: list[str] = []
                if k == 0 and scene.scene_number == 1:
                    chars_in_shot = [protagonist_id]
                elif scene.scene_number >= len(screenplay.scenes) - 1 and foil_id and k == n_shots - 1:
                    chars_in_shot = [protagonist_id, foil_id]
                else:
                    chars_in_shot = [protagonist_id]

                shot_refs = list(base_refs)
                for ch in characters.characters:
                    if ch.character_id in chars_in_shot:
                        if ch.reference_views.front_view:
                            shot_refs.append(ch.reference_views.front_view)
                        elif ch.reference_views.full_body:
                            shot_refs.append(ch.reference_views.full_body)

                # Assign narration split & dialogue to appropriate shot inside scene
                narration_slice = self._slice_narration(scene.narration, k, n_shots)
                shot_dialogue = scene.dialogues if (k == n_shots - 1 and scene.dialogues) else []
                sfx_list = [c.description for c in scene.sound_cues] if k == 0 else []

                # Purposeful transition: crossfade only between emotional/time-jump scenes, cut within scene
                if k == n_shots - 1 and scene.scene_number < len(screenplay.scenes):
                    transition = "crossfade" if scene.scene_number in {2, len(screenplay.scenes) - 1} else "cut"
                else:
                    transition = "cut"

                emotion_tag = (
                    scene.emotional_expressions[k % len(scene.emotional_expressions)]
                    if scene.emotional_expressions
                    else "focused"
                )
                action_desc = self._shot_action(
                    scene.scene_description, k, n_shots, emotion_tag, bool(shot_dialogue)
                )

                shot = ShotPlan(
                    scene_number=scene.scene_number,
                    shot_number=shot_num,
                    shot_id=shot_id,
                    estimated_duration=shot_durs[k],
                    visual_description=f"{scene.scene_title} (beat {shot_num}/{n_shots}): {scene.scene_description}",
                    characters_present=chars_in_shot,
                    character_actions=action_desc,
                    camera_angle=grammar[0],
                    camera_movement=grammar[1],
                    lens_characteristics=grammar[2],
                    lighting=lighting,
                    environment=scene.location_id,
                    dialogue=shot_dialogue,
                    narration=narration_slice,
                    sound_effects=sfx_list,
                    transition=transition,
                    reference_images=shot_refs,
                    flow_model=flow_model,
                    aspect_ratio=generation_aspect,
                    framing_strategy=default_framing,
                    vertical_crop_focus="center",
                )
                shot.flow_prompt = self.prompt_engine.compile_shot_prompt(
                    shot, concept, characters, environments
                )
                shots.append(shot)

        # Normalize exact total duration to match concept target_duration_seconds
        total = sum(s.estimated_duration for s in shots)
        target = float(concept.target_duration_seconds)
        if shots and abs(total - target) > 0.05:
            shots[-1].estimated_duration = round(
                max(min_clip_dur * 0.5, shots[-1].estimated_duration + (target - total)), 2
            )

        return Storyboard(
            story_id=concept.story_id,
            total_duration=round(sum(s.estimated_duration for s in shots), 2),
            shots=shots,
        )

    @staticmethod
    def _split_duration(total: float, n: int, min_floor: float = 2.5) -> list[float]:
        base = round(total / n, 2)
        vals = [max(min_floor, base) for _ in range(n)]
        diff = round(total - sum(vals), 2)
        vals[-1] = round(max(2.0, vals[-1] + diff), 2)
        return vals

    @staticmethod
    def _slice_narration(text: str, idx: int, total_shots: int) -> str:
        words = text.split()
        if not words:
            return ""
        if total_shots == 1:
            return text
        chunk = max(1, math.ceil(len(words) / total_shots))
        start = idx * chunk
        end = len(words) if idx == total_shots - 1 else (idx + 1) * chunk
        return " ".join(words[start:end])

    @staticmethod
    def _shot_action(
        scene_desc: str, idx: int, total_shots: int, emotion: str, has_dialogue: bool
    ) -> str:
        if idx == 0:
            return f"Enters frame and surveys the environment with a {emotion} expression"
        if has_dialogue:
            return f"Turns toward focal point, speaks with {emotion} intensity, subtle head and eye movement"
        if idx == total_shots - 1:
            return f"Reacts to the turning point with heightened {emotion} tension before the cut"
        return f"Moves cautiously forward, {emotion} posture holding narrative momentum"

    @staticmethod
    def render_visual_storyboard(storyboard: Storyboard, output_path: Path | str) -> Path:
        """Render a clean contact-sheet visual storyboard PNG showing every shot card."""
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        cols = 3
        card_w, card_h = 460, 280
        pad = 24
        rows = max(1, math.ceil(len(storyboard.shots) / cols))
        img_w = cols * card_w + (cols + 1) * pad
        img_h = 90 + rows * card_h + (rows + 1) * pad

        canvas = Image.new("RGB", (img_w, img_h), (14, 17, 24))
        draw = ImageDraw.Draw(canvas)

        font_path = WINDOWS_FONTS_DIR / "segoeui.ttf"
        font_bold_path = WINDOWS_FONTS_DIR / "segoeuib.ttf"
        try:
            title_font = ImageFont.truetype(str(font_bold_path), 28)
            head_font = ImageFont.truetype(str(font_bold_path), 18)
            body_font = ImageFont.truetype(str(font_path), 14)
        except Exception:
            title_font = head_font = body_font = ImageFont.load_default()

        draw.text(
            (pad, 24),
            f"AI STORY STUDIO — VISUAL STORYBOARD ({len(storyboard.shots)} Shots | {storyboard.total_duration:.1f}s)",
            fill=(240, 244, 255),
            font=title_font,
        )

        for idx, shot in enumerate(storyboard.shots):
            r = idx // cols
            c = idx % cols
            x0 = pad + c * (card_w + pad)
            y0 = 90 + pad + r * (card_h + pad)
            x1 = x0 + card_w
            y1 = y0 + card_h
            draw.rounded_rectangle([x0, y0, x1, y1], radius=12, fill=(24, 29, 40), outline=(66, 82, 110), width=2)
            draw.rectangle([x0 + 12, y0 + 12, x1 - 12, y0 + 52], fill=(37, 50, 74))
            draw.text(
                (x0 + 20, y0 + 20),
                f"{shot.shot_id}  •  {shot.estimated_duration:.1f}s  •  {shot.transition.upper()}",
                fill=(130, 210, 255),
                font=head_font,
            )
            lines = [
                f"Cam: {shot.camera_angle} | {shot.camera_movement}",
                f"Lens: {shot.lens_characteristics}",
                f"Action: {shot.character_actions[:52]}",
                f"Nar: {(shot.narration or '(visual beat)')[:54]}",
                f"Model: {shot.flow_model} ({shot.aspect_ratio})",
            ]
            if shot.dialogue:
                lines.append(f'Dlg: "{shot.dialogue[0].text[:48]}"')
            ty = y0 + 68
            for ln in lines:
                draw.text((x0 + 18, ty), ln, fill=(215, 222, 236), font=body_font)
                ty += 30

        canvas.save(out)
        return out

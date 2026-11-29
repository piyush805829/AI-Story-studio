"""Prompt Compiler: locks character/environment continuity and adapts prompts to Flow model limits."""

from __future__ import annotations

from app.character_bible.bible import CharacterBibleBuilder
from app.config import FLOW_MODEL_CAPABILITIES
from app.environment_design.bible import EnvironmentBibleBuilder
from app.models import CharacterBible, EnvironmentBible, ShotPlan, StoryConcept


class PromptEngine:
    """Compiles model-compliant Google Flow prompts for every shot."""

    def compile_shot_prompt(
        self,
        shot: ShotPlan,
        concept: StoryConcept,
        characters: CharacterBible,
        environments: EnvironmentBible,
    ) -> str:
        caps = FLOW_MODEL_CAPABILITIES.get(
            shot.flow_model, FLOW_MODEL_CAPABILITIES["Veo 3.1 - Fast"]
        )
        max_chars = int(caps.get("max_prompt_chars", 1400))

        char_map = {c.character_id: c for c in characters.characters}
        loc_map = {l.location_id: l for l in environments.locations}

        char_parts: list[str] = []
        for cid in shot.characters_present:
            if cid in char_map:
                char_parts.append(CharacterBibleBuilder.continuity_descriptor(char_map[cid]))
        char_block = "; ".join(char_parts) if char_parts else "No characters visible, focus on environment."

        loc_block = shot.environment
        for loc in loc_map.values():
            if loc.location_id == shot.environment or loc.name == shot.environment:
                loc_block = EnvironmentBibleBuilder.continuity_descriptor(loc)
                break

        if shot.framing_strategy == "center_safe_16_9" and shot.aspect_ratio == "16:9":
            framing = (
                "widescreen 16:9 cinematic composition with primary subjects and action "
                "framed within the central 9:16 vertical safe zone for dual horizontal and vertical reuse"
            )
        elif shot.aspect_ratio == "9:16":
            framing = "vertical 9:16 composition, centered subject headroom"
        elif shot.aspect_ratio == "1:1":
            framing = "square 1:1 balanced framing"
        else:
            framing = "widescreen 16:9 cinematic framing"

        dialogue_cue = ""
        if shot.dialogue:
            spoken = "; ".join(f'{d.speaker_name} ({d.emotion}): "{d.text}"' for d in shot.dialogue)
            dialogue_cue = f" Spoken action: {spoken}."

        prompt = (
            f"{concept.visual_style} cinematography, {framing}. "
            f"Scene action: {shot.visual_description} {shot.character_actions}.{dialogue_cue} "
            f"Characters (maintain exact appearance): {char_block}. "
            f"Setting: {loc_block}. "
            f"Camera: {shot.camera_angle}, {shot.camera_movement}, {shot.lens_characteristics}. "
            f"Lighting: {shot.lighting}. "
            f"Realistic motion, natural skin texture, filmic color depth, no on-screen text, no watermark."
        )

        if len(prompt) > max_chars:
            prompt = prompt[: max_chars - 3].rstrip() + "..."
        return prompt

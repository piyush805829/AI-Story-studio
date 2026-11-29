"""Character Bible Builder: locks visual & vocal identity across all scenes."""

from __future__ import annotations

from typing import Any

from app.models import (
    CharacterBible,
    CharacterProfile,
    CharacterReferenceViews,
    Screenplay,
    StoryConcept,
    StoryRequest,
)


class CharacterBibleBuilder:
    """Constructs the Character Bible with locked appearance descriptors and Flow reference prompts."""

    def build_bible(
        self,
        concept: StoryConcept,
        screenplay: Screenplay,
        request: StoryRequest,
        *,
        custom_characters: list[dict[str, Any]] | None = None,
    ) -> CharacterBible:
        if custom_characters:
            profiles = [CharacterProfile.model_validate(c) for c in custom_characters]
            for p in profiles:
                if not p.reference_prompts:
                    p.reference_prompts = self._build_reference_prompts(p, concept.visual_style)
            return CharacterBible(story_id=concept.story_id, characters=profiles)

        speakers: list[tuple[str, str]] = []
        seen_ids: set[str] = set()
        for sc in screenplay.scenes:
            for d in sc.dialogues:
                if d.speaker_id not in seen_ids:
                    seen_ids.add(d.speaker_id)
                    speakers.append((d.speaker_id, d.speaker_name))

        if not speakers:
            speakers.append(("char_01", self._fallback_name(request.character_descriptions)))

        # Parse optional user-supplied descriptions line by line
        desc_lines = [
            ln.strip()
            for ln in (request.character_descriptions or "").splitlines()
            if ln.strip()
        ]

        characters: list[CharacterProfile] = []
        for idx, (cid, cname) in enumerate(speakers):
            extra_desc = desc_lines[idx] if idx < len(desc_lines) else ""
            voice_id = self._pick_tts_voice(concept.language, idx, request.voice_preference)
            clothing = self._clothing_for_genre(concept.genre, idx, extra_desc)
            profile = CharacterProfile(
                character_id=cid,
                name=cname,
                age_range="24-30" if idx == 0 else "32-40",
                face_shape="Oval with defined jawline" if idx == 0 else "Angular sharp cheekbones",
                skin_tone="Warm medium-wheatish South Asian complexion",
                hairstyle="Short textured dark brown hair, slightly tousled" if idx == 0 else "Swept-back dark hair with subtle grey streaks",
                clothing=clothing,
                body_type="Lean athletic build, average height" if idx == 0 else "Tall, broad-shouldered build",
                personality=(
                    extra_desc
                    if extra_desc
                    else ("Observant, resilient, quietly determined" if idx == 0 else "Guarded, intense, calculating")
                ),
                voice_characteristics=(
                    "Warm, grounded, controlled mid-baritone"
                    if idx == 0
                    else "Crisp, measured, slightly gravelly tone"
                ),
                distinguishing_features=(
                    "Small scar near left eyebrow, silver wristwatch on left wrist"
                    if idx == 0
                    else "Intense dark eyes, vintage brass signet ring"
                ),
                tts_voice_id=voice_id,
                reference_views=CharacterReferenceViews(),
            )
            profile.reference_prompts = self._build_reference_prompts(profile, concept.visual_style)
            characters.append(profile)

        # Ensure a second story foil/presence exists for dramatic genres if only 1 speaker appeared
        if len(characters) == 1 and concept.genre in {"Horror", "Thriller", "Mystery", "Romance"}:
            foil_name = "Mira" if concept.genre == "Romance" else "The Shadow Figure"
            foil = CharacterProfile(
                character_id="char_02",
                name=foil_name,
                age_range="25-35",
                face_shape="Heart-shaped" if concept.genre == "Romance" else "Gaunt, shadowed contours",
                skin_tone="Warm olive complexion" if concept.genre == "Romance" else "Pale cool-lit complexion",
                hairstyle="Shoulder-length wavy dark hair" if concept.genre == "Romance" else "Hooded silhouette with dark collar",
                clothing=(
                    "Soft beige trench coat over dark knit sweater"
                    if concept.genre == "Romance"
                    else "Long charcoal wool overcoat with high upturned collar"
                ),
                body_type="Slender, poised posture",
                personality="Mysterious, pivotal catalyst in the climax",
                voice_characteristics="Soft, deliberate, low-register cadence",
                distinguishing_features=(
                    "Small silver crescent pendant"
                    if concept.genre == "Romance"
                    else "Distinctive silhouette under backlighting, worn leather satchel"
                ),
                tts_voice_id=self._pick_tts_voice(concept.language, 1, None),
                reference_views=CharacterReferenceViews(),
            )
            foil.reference_prompts = self._build_reference_prompts(foil, concept.visual_style)
            characters.append(foil)

        return CharacterBible(story_id=concept.story_id, characters=characters)

    @staticmethod
    def _fallback_name(desc: str | None) -> str:
        if desc:
            token = desc.strip().splitlines()[0].split(":")[0].split("-")[0].strip()
            words = [w for w in token.split() if w.isalpha()]
            if words and len(words[0]) <= 18:
                return words[0].title()
        return "Aarav"

    @staticmethod
    def _pick_tts_voice(language: str, idx: int, pref: str | None) -> str:
        if idx == 0 and pref:
            return pref
        lang = language.lower()
        if lang == "hindi":
            return ["hm_omega", "hf_alpha", "hm_psi"][idx % 3]
        if lang == "hinglish":
            return ["en-IN-PrabhatNeural", "en-IN-NeerjaNeural", "hi-IN-MadhurNeural"][idx % 3]
        return ["am_michael", "af_heart", "bm_george", "am_fenrir"][idx % 4]

    @staticmethod
    def _clothing_for_genre(genre: str, idx: int, extra: str) -> str:
        if extra and any(k in extra.lower() for k in ("wear", "jacket", "coat", "saree", "kurta", "hoodie", "shirt")):
            return extra
        g = genre.lower()
        if g in {"horror", "thriller", "mystery"}:
            return "Dark olive utility jacket over charcoal crew-neck t-shirt, dark jeans, scuffed leather boots"
        if g in {"historical", "mythological fiction"}:
            return "Textured handwoven cotton tunic with muted earthy shawl and leather belt"
        if g == "sci-fi":
            return "Minimalist matte slate technical jacket with subtle seam piping and dark trousers"
        if g in {"emotional", "romance"}:
            return "Soft muted indigo button-down overshirt over cream tee, dark chinos"
        return "Fitted navy overshirt, grey t-shirt, dark trousers, clean leather sneakers"

    @staticmethod
    def continuity_descriptor(profile: CharacterProfile) -> str:
        """Compact appearance lock string injected into every shot prompt."""
        return (
            f"{profile.name} ({profile.age_range}, {profile.skin_tone}, {profile.face_shape}, "
            f"{profile.hairstyle}, wearing {profile.clothing}, {profile.distinguishing_features})"
        )

    @classmethod
    def _build_reference_prompts(cls, profile: CharacterProfile, visual_style: str) -> dict[str, str]:
        core = (
            f"{visual_style} character portrait of {profile.name}, age {profile.age_range}, "
            f"{profile.skin_tone}, {profile.face_shape}, {profile.hairstyle}, {profile.body_type}, "
            f"wearing {profile.clothing}, {profile.distinguishing_features}. "
            f"Consistent neutral studio lighting, clean neutral grey backdrop, sharp facial detail, no text or watermarks."
        )
        return {
            "front_view": f"Front-facing head-and-shoulders reference sheet, looking straight at camera. {core}",
            "side_view": f"Clean 90-degree side profile view showing nose, jawline, and hairstyle silhouette. {core}",
            "full_body": f"Full-body standing reference pose head to toe showing exact outfit proportions and footwear. {core}",
            "expression_determined": f"Close-up facial expression study: intensely determined, focused gaze, brow slightly furrowed. {core}",
            "expression_shocked": f"Close-up facial expression study: sudden shock and disbelief, wide eyes, tense jaw. {core}",
        }

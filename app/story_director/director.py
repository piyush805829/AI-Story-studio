"""AI Story Director: converts user story idea into a complete, genre-calibrated StoryConcept."""

from __future__ import annotations

import uuid
from typing import Any

from app.config import SUPPORTED_FORMATS
from app.media_manager.project_fs import slugify
from app.models import StoryConcept, StoryRequest, StoryStructure

GENRE_PROFILES: dict[str, dict[str, str]] = {
    "Horror": {
        "theme": "Fear of the unseen and the price of curiosity",
        "emotional_objective": "Build creeping dread that peaks in a chilling revelation",
        "tone": "tense, eerie, atmospheric",
    },
    "Thriller": {
        "theme": "Trust under pressure when every second counts",
        "emotional_objective": "Maintain relentless suspense and urgency until the final twist",
        "tone": "sharp, urgent, claustrophobic",
    },
    "Mystery": {
        "theme": "Truth hidden beneath ordinary appearances",
        "emotional_objective": "Spark curiosity early and reward attention with a sharp reveal",
        "tone": "investigative, moody, intriguing",
    },
    "Adventure": {
        "theme": "Courage to step beyond the known world",
        "emotional_objective": "Inspire wonder, momentum, and triumph against the odds",
        "tone": "kinetic, bold, expansive",
    },
    "Fantasy": {
        "theme": "Inner resolve awakening in a world of ancient rules",
        "emotional_objective": "Evoke awe, mythic stakes, and emotional wonder",
        "tone": "mythic, luminous, atmospheric",
    },
    "Sci-fi": {
        "theme": "Humanity reflected through the mirror of technology",
        "emotional_objective": "Blend intellectual intrigue with visceral human stakes",
        "tone": "sleek, speculative, high-stakes",
    },
    "Emotional": {
        "theme": "Unspoken love and second chances before time runs out",
        "emotional_objective": "Move the viewer from quiet empathy to heartfelt catharsis",
        "tone": "intimate, warm, deeply human",
    },
    "Romance": {
        "theme": "Two guarded hearts colliding at an unexpected crossroads",
        "emotional_objective": "Build tender anticipation and lingering warmth",
        "tone": "soft, magnetic, heartfelt",
    },
    "Comedy": {
        "theme": "Escalating chaos triggered by one confident bad decision",
        "emotional_objective": "Deliver crisp comedic timing and a punchy payoff",
        "tone": "snappy, expressive, playful",
    },
    "Documentary": {
        "theme": "Real-world human truths uncovered through evidence and perspective",
        "emotional_objective": "Inform clearly while keeping emotional and narrative momentum",
        "tone": "grounded, authoritative, gripping",
    },
    "Historical": {
        "theme": "Decisions in pivotal moments that echo across generations",
        "emotional_objective": "Immerse the viewer in period detail and human resilience",
        "tone": "grounded, dramatic, reverent",
    },
    "Moral stories": {
        "theme": "Small choices reveal true character when no one is watching",
        "emotional_objective": "Leave the audience reflecting on a clear, earned truth",
        "tone": "clear, warm, meaningful",
    },
    "Mythological fiction": {
        "theme": "Dharma, destiny, and hubris tested on a cosmic scale",
        "emotional_objective": "Deliver epic reverence and timeless moral weight",
        "tone": "grand, resonant, timeless",
    },
}


class StoryDirector:
    """Develops the high-level StoryConcept and validates narrative structure."""

    def develop_concept(
        self,
        request: StoryRequest,
        *,
        story_id: str | None = None,
        custom_concept: dict[str, Any] | None = None,
    ) -> StoryConcept:
        fmt_info = SUPPORTED_FORMATS.get(
            request.video_format, SUPPORTED_FORMATS["YouTube Shorts 9:16"]
        )
        aspect_ratio = fmt_info["aspect"]
        sid = story_id or f"story_{uuid.uuid4().hex[:10]}"

        if custom_concept:
            data = dict(custom_concept)
            data.setdefault("story_id", sid)
            data.setdefault("slug", slugify(data.get("story_title") or request.story_idea[:40]))
            data.setdefault("genre", request.genre)
            data.setdefault("language", request.language)
            data.setdefault("visual_style", request.visual_style)
            data.setdefault("video_format", request.video_format)
            data.setdefault("aspect_ratio", aspect_ratio)
            data.setdefault("target_duration_seconds", request.duration_seconds)
            return StoryConcept.model_validate(data)

        title = (request.story_title or "").strip() or self._derive_title(
            request.story_idea, request.genre
        )
        slug = slugify(title)
        profile = GENRE_PROFILES.get(request.genre, GENRE_PROFILES["Thriller"])
        idea_clean = request.story_idea.strip().rstrip(".")
        ending_note = (
            request.ending_preference.strip()
            if request.ending_preference
            else "A resonant final reveal that reframes the opening moment."
        )

        structure = StoryStructure(
            opening_hook=f"Immediate visual & emotional jolt tied directly to: {idea_clean}.",
            introduction="Establish the protagonist, their immediate setting, and the quiet norm about to shatter.",
            character_motivation="A deeply personal stake forces the protagonist to act instead of walking away.",
            conflict=f"An escalating obstacle directly challenges the protagonist within {idea_clean}.",
            rising_tension="Stakes tighten beat by beat; each clue or action narrows the margin for error.",
            climax="Point of no return where the protagonist confronts the central truth or danger head-on.",
            twist=(
                "An unexpected turn recontextualizes what triggered the conflict."
                if request.genre in {"Horror", "Thriller", "Mystery", "Sci-fi", "Moral stories"}
                else None
            ),
            resolution="Immediate aftermath showing how the choice changed the character's world.",
            ending=ending_note,
        )

        logline = (
            f"In this {request.genre.lower()} story, {idea_clean} — forcing one protagonist "
            f"to confront an irreversible choice before time runs out."
        )

        return StoryConcept(
            story_id=sid,
            slug=slug,
            story_title=title,
            genre=request.genre,
            logline=logline,
            main_theme=profile["theme"],
            target_audience=request.target_audience,
            emotional_objective=profile["emotional_objective"],
            language=request.language,
            visual_style=request.visual_style,
            video_format=request.video_format,
            aspect_ratio=aspect_ratio,
            target_duration_seconds=request.duration_seconds,
            structure=structure,
        )

    @staticmethod
    def _derive_title(story_idea: str, genre: str) -> str:
        words = [w.strip(",.!?;:\"'") for w in story_idea.split() if w.strip()]
        core = " ".join(words[:5]).title() if words else f"Untitled {genre} Story"
        return core[:60]

"""Pydantic data models for every production stage of AI Story Studio."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class StoryRequest(BaseModel):
    """User input specification for creating a new story project."""

    story_idea: str = Field(..., min_length=3)
    language: str = "Hinglish"
    duration_seconds: int = Field(default=75, ge=15, le=1800)
    video_format: str = "YouTube Shorts 9:16"
    genre: str = "Thriller"

    # Optional creative preferences
    story_title: str | None = None
    target_audience: str = "General digital audience (16-40)"
    visual_style: str = "Cinematic realistic"
    character_descriptions: str | None = None
    narration_style: str = "Engaging cinematic storyteller"
    voice_preference: str | None = None
    reference_images: list[str] = Field(default_factory=list)
    reference_videos: list[str] = Field(default_factory=list)
    background_music_preference: str | None = None
    ending_preference: str | None = None
    custom_instructions: str | None = None
    caption_style: str = "Storytelling captions"
    credit_budget: float = 100.0
    flow_model: str = "Omni 1.2 Flash"
    multi_platform: bool = False
    requested_episodes: int | None = None


class StoryStructure(BaseModel):
    opening_hook: str
    introduction: str
    character_motivation: str
    conflict: str
    rising_tension: str
    climax: str
    twist: str | None = None
    resolution: str
    ending: str


class StoryConcept(BaseModel):
    story_id: str
    slug: str
    story_title: str
    genre: str
    logline: str
    main_theme: str
    target_audience: str
    emotional_objective: str
    language: str
    visual_style: str
    video_format: str
    aspect_ratio: str
    target_duration_seconds: int
    structure: StoryStructure


class DialogueLine(BaseModel):
    speaker_id: str
    speaker_name: str
    text: str
    emotion: str = "neutral"
    estimated_duration: float = 2.5


class SoundCue(BaseModel):
    cue_type: Literal["sfx", "ambience", "music_shift"] = "sfx"
    description: str
    timing_hint: str = "start"


class SceneScript(BaseModel):
    scene_number: int
    scene_title: str
    location_id: str
    time_of_day: str
    scene_description: str
    narration: str
    dialogues: list[DialogueLine] = Field(default_factory=list)
    emotional_expressions: list[str] = Field(default_factory=list)
    sound_cues: list[SoundCue] = Field(default_factory=list)
    estimated_duration: float


class Screenplay(BaseModel):
    story_id: str
    title: str
    language: str
    total_estimated_duration: float
    scenes: list[SceneScript]


class CharacterReferenceViews(BaseModel):
    front_view: str | None = None
    side_view: str | None = None
    full_body: str | None = None
    expressions: dict[str, str] = Field(default_factory=dict)
    approved: bool = False


class CharacterProfile(BaseModel):
    character_id: str
    name: str
    age_range: str
    face_shape: str
    skin_tone: str
    hairstyle: str
    clothing: str
    body_type: str
    personality: str
    voice_characteristics: str
    distinguishing_features: str
    tts_voice_id: str = "am_michael"
    reference_views: CharacterReferenceViews = Field(default_factory=CharacterReferenceViews)
    reference_prompts: dict[str, str] = Field(default_factory=dict)


class CharacterBible(BaseModel):
    story_id: str
    characters: list[CharacterProfile]


class LocationProfile(BaseModel):
    location_id: str
    name: str
    architecture: str
    time_of_day: str
    lighting: str
    weather: str
    color_palette: str
    props: list[str] = Field(default_factory=list)
    background_elements: list[str] = Field(default_factory=list)
    atmosphere: str
    reference_images: list[str] = Field(default_factory=list)
    reference_prompt: str = ""
    approved: bool = False


class EnvironmentBible(BaseModel):
    story_id: str
    locations: list[LocationProfile]


class ShotPlan(BaseModel):
    scene_number: int
    shot_number: int
    shot_id: str
    estimated_duration: float
    visual_description: str
    characters_present: list[str] = Field(default_factory=list)
    character_actions: str
    camera_angle: str
    camera_movement: str
    lens_characteristics: str
    lighting: str
    environment: str
    dialogue: list[DialogueLine] = Field(default_factory=list)
    narration: str = ""
    sound_effects: list[str] = Field(default_factory=list)
    transition: str = "cut"
    reference_images: list[str] = Field(default_factory=list)
    flow_prompt: str = ""
    flow_model: str = "Omni 1.2 Flash"
    aspect_ratio: str = "9:16"
    start_frame_ref: str | None = None
    end_frame_ref: str | None = None
    framing_strategy: Literal[
        "center_safe_16_9", "vertical_native", "horizontal_native", "dual_composition"
    ] = "center_safe_16_9"
    vertical_crop_focus: Literal["center", "left", "right"] = "center"
    is_connecting_shot: bool = False
    used_in_outputs: list[str] = Field(default_factory=list)


class Storyboard(BaseModel):
    story_id: str
    total_duration: float
    shots: list[ShotPlan]


class FlowJob(BaseModel):
    job_id: str
    story_id: str
    shot_id: str
    job_type: Literal["character_ref", "environment_ref", "video_clip"] = "video_clip"
    prompt: str
    reference_images: list[str] = Field(default_factory=list)
    model_name: str = "Veo 3.1 - Fast"
    aspect_ratio: str = "9:16"
    target_duration: float = 5.0
    attempt: int = 0
    max_attempts: int = 2
    estimated_credits: float | None = None
    status: Literal[
        "queued", "in_progress", "completed", "failed", "paused_budget", "paused_login", "skipped"
    ] = "queued"
    output_path: str | None = None
    error_message: str | None = None


class AudioSegment(BaseModel):
    segment_id: str
    track: Literal["narration", "dialogue", "music", "sfx"]
    speaker_id: str | None = None
    shot_id: str | None = None
    scene_number: int | None = None
    text: str = ""
    voice_id: str | None = None
    tts_engine: str = "kokoro"
    speed: float = 1.0
    emotion: str = "neutral"
    start_time: float
    end_time: float
    duration: float
    volume: float = 1.0
    asset_path: str | None = None


class AudioPlan(BaseModel):
    story_id: str
    language: str
    tts_engine: str
    narration_voice: str
    music_mood: str
    music_path: str | None = None
    segments: list[AudioSegment] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class TimelineElement(BaseModel):
    element_id: str
    asset_path: str
    track: Literal["video", "narration", "dialogue", "music", "sfx", "titles"]
    start_time: float
    end_time: float
    duration: float
    source_in: float = 0.0
    source_out: float | None = None
    volume: float = 1.0
    transition: str = "cut"
    effects: list[str] = Field(default_factory=list)
    shot_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class Timeline(BaseModel):
    story_id: str
    fps: int = 30
    width: int = 1080
    height: int = 1920
    aspect_ratio: str = "9:16"
    total_duration: float
    color_grade_preset: str = "Thriller"
    caption_style: str = "Storytelling captions"
    elements: list[TimelineElement] = Field(default_factory=list)


class ExportRequest(BaseModel):
    preset_id: str = "youtube_shorts"
    caption_style: str | None = None
    burn_captions: bool = True
    apply_color_grade: bool = True
    include_titles: bool = True
    custom_width: int | None = None
    custom_height: int | None = None
    custom_fps: int | None = None


class QCCheckItem(BaseModel):
    name: str
    passed: bool
    severity: Literal["info", "warning", "error"] = "info"
    details: str


class QCReport(BaseModel):
    story_id: str
    checked_at: str = Field(default_factory=utc_now_iso)
    passed: bool
    checks: list[QCCheckItem] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class RenderReport(BaseModel):
    story_id: str
    story_title: str
    duration_seconds: float
    scene_count: int
    shot_count: int
    generation_attempts: int
    generated_clip_paths: list[str] = Field(default_factory=list)
    audio_paths: list[str] = Field(default_factory=list)
    subtitle_paths: list[str] = Field(default_factory=list)
    final_export_path: str
    thumbnail_path: str | None = None
    export_settings: dict[str, Any] = Field(default_factory=dict)
    qc_report: QCReport | None = None
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


# ----------------------------------------------------------------------
# Multi-Platform Storytelling & Episodic Distribution Models
# ----------------------------------------------------------------------
class VisualDirection(BaseModel):
    visual_style: str
    color_palette_direction: str
    camera_language: str
    center_safe_framing_rule: str = (
        "Compose 16:9 master shots with key characters and action inside the central 9:16 safe zone "
        "so one clip serves both horizontal YouTube Full Film and vertical Reels/Shorts cleanly."
    )
    alternate_framing_rule: str = (
        "Mark shots with wide multi-subject blocking as dual_composition so vertical cuts never clip faces."
    )


class EpisodeSpec(BaseModel):
    episode_id: str
    episode_number: int
    episode_title: str
    episode_synopsis: str
    start_scene: int
    end_scene: int
    opening_hook: str
    main_narrative_development: str
    emotional_payoff: str
    cliffhanger: str | None = None
    next_episode_connection: str | None = None
    estimated_duration: float
    required_shots: list[str] = Field(default_factory=list)
    subtitle_text: str = ""
    export_status: dict[str, str] = Field(
        default_factory=lambda: {"instagram_reels": "pending", "youtube_shorts": "pending"}
    )


class MasterStory(BaseModel):
    story_id: str
    story_bible: StoryConcept
    complete_screenplay: Screenplay
    character_bible: CharacterBible
    environment_bible: EnvironmentBible
    visual_direction: VisualDirection
    scene_list: list[SceneScript]
    shot_list: list[ShotPlan]
    story_timeline: dict[str, Any] = Field(default_factory=dict)
    episodes: list[EpisodeSpec] = Field(default_factory=list)


class ContinuityCheckItem(BaseModel):
    dimension: str
    passed: bool
    severity: Literal["info", "warning", "error"] = "info"
    details: str


class ContinuityReport(BaseModel):
    story_id: str
    checked_at: str = Field(default_factory=utc_now_iso)
    passed: bool
    checks: list[ContinuityCheckItem] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class PublishingMetadata(BaseModel):
    platform: Literal["instagram_reels", "youtube_shorts", "youtube_full_film"]
    episode_id: str
    episode_number: int | None = None
    title: str
    caption_or_description: str
    hashtags: list[str] = Field(default_factory=list)
    part_number: str | None = None
    next_episode_teaser: str | None = None
    related_full_film_title: str | None = None
    chapters: list[dict[str, str]] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    thumbnail_prompt: str | None = None
    credits: str | None = None
    auto_publish: bool = False


class PlatformExportRecord(BaseModel):
    export_id: str
    story_id: str
    platform: Literal["instagram_reels", "youtube_shorts", "youtube_full_film"]
    episode_id: str
    episode_number: int | None = None
    status: Literal["pending", "running", "completed", "failed", "ineligible"] = "pending"
    runtime: float = 0.0
    aspect_ratio: str = "9:16"
    resolution: str = "1080x1920"
    fps: int = 30
    file_path: str | None = None
    thumbnail_path: str | None = None
    subtitle_path: str | None = None
    publishing_metadata: PublishingMetadata | None = None
    depends_on_shots: list[str] = Field(default_factory=list)
    needs_rebuild: bool = False
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

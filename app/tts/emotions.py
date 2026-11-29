"""Official Cartesia Sonic 3 emotion mapping and post-processing rules."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EmotionSpec:
    direction: str
    cartesia_emotion: str
    speed_multiplier: float
    volume_multiplier: float
    post_filter: str | None = None
    notes: str = ""


# Verified against cartesia.types.emotion.Emotion in cartesia==5.2.0
EMOTION_DIRECTION_MAP: dict[str, EmotionSpec] = {
    "Neutral": EmotionSpec(
        direction="Neutral",
        cartesia_emotion="neutral",
        speed_multiplier=1.0,
        volume_multiplier=1.0,
        notes="Native Sonic-3 neutral delivery",
    ),
    "Conversational": EmotionSpec(
        direction="Conversational",
        cartesia_emotion="calm",
        speed_multiplier=1.0,
        volume_multiplier=1.0,
        notes="Native Sonic-3 calm/conversational delivery",
    ),
    "Suspense": EmotionSpec(
        direction="Suspense",
        cartesia_emotion="mysterious",
        speed_multiplier=0.95,
        volume_multiplier=0.96,
        notes="Native Sonic-3 mysterious emotion with measured pacing",
    ),
    "Fear": EmotionSpec(
        direction="Fear",
        cartesia_emotion="scared",
        speed_multiplier=1.02,
        volume_multiplier=0.98,
        notes="Native Sonic-3 scared emotion",
    ),
    "Shock": EmotionSpec(
        direction="Shock",
        cartesia_emotion="surprised",
        speed_multiplier=1.04,
        volume_multiplier=1.05,
        notes="Native Sonic-3 surprised emotion",
    ),
    "Anger": EmotionSpec(
        direction="Anger",
        cartesia_emotion="angry",
        speed_multiplier=1.04,
        volume_multiplier=1.08,
        notes="Native Sonic-3 angry emotion",
    ),
    "Sadness": EmotionSpec(
        direction="Sadness",
        cartesia_emotion="sad",
        speed_multiplier=0.92,
        volume_multiplier=0.94,
        notes="Native Sonic-3 sad emotion with gentler pacing",
    ),
    "Whispering": EmotionSpec(
        direction="Whispering",
        cartesia_emotion="calm",
        speed_multiplier=0.90,
        volume_multiplier=0.75,
        post_filter="whisper_eq",
        notes="Whispering is not a native Sonic-3 emotion; uses calm + lower volume + subtle proximity EQ",
    ),
    "Urgency": EmotionSpec(
        direction="Urgency",
        cartesia_emotion="agitated",
        speed_multiplier=1.07,
        volume_multiplier=1.04,
        notes="Native Sonic-3 agitated emotion with tighter pacing",
    ),
    "Emotional pause": EmotionSpec(
        direction="Emotional pause",
        cartesia_emotion="contemplative",
        speed_multiplier=0.93,
        volume_multiplier=0.96,
        post_filter="pause_padding",
        notes="Native contemplative emotion + trailing/comma pause segmentation",
    ),
}

ALIASES = {
    "skeptical": "Suspense",
    "urgent": "Urgency",
    "panicked": "Fear",
    "confused": "Suspense",
    "intense": "Anger",
    "determined": "Urgency",
    "cheerful": "Conversational",
    "storyteller": "Suspense",
    "focused": "Conversational",
}


def resolve_emotion_direction(direction: str | None) -> EmotionSpec:
    if not direction:
        return EMOTION_DIRECTION_MAP["Neutral"]
    clean = direction.strip()
    if clean in EMOTION_DIRECTION_MAP:
        return EMOTION_DIRECTION_MAP[clean]
    for k, v in EMOTION_DIRECTION_MAP.items():
        if k.lower() == clean.lower():
            return v
    mapped = ALIASES.get(clean.lower())
    if mapped:
        return EMOTION_DIRECTION_MAP[mapped]
    return EMOTION_DIRECTION_MAP["Neutral"]

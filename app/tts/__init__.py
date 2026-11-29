"""Modular TTS engine: Cartesia Sonic 3.6, Kokoro-82M local offline, and Edge-TTS."""

from app.tts.emotions import EMOTION_DIRECTION_MAP, resolve_emotion_direction
from app.tts.engine import TTSEngine, TTSResult
from app.tts.providers import CartesiaTTSProvider, ProviderVoice, SynthesisOutput, TTSProviderAdapter

__all__ = [
    "CartesiaTTSProvider",
    "EMOTION_DIRECTION_MAP",
    "ProviderVoice",
    "SynthesisOutput",
    "TTSEngine",
    "TTSProviderAdapter",
    "TTSResult",
    "resolve_emotion_direction",
]

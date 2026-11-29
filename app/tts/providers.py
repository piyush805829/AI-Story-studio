"""Modular TTS Provider Adapters (Cartesia Sonic 3.6 official SDK + Kokoro + Edge-TTS)."""

from __future__ import annotations

import os
import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from dotenv import load_dotenv
from scipy.io import wavfile

from app.config import BASE_DIR
from app.tts.emotions import resolve_emotion_direction

# Load backend .env without ever exposing secrets to frontend/logs
load_dotenv(BASE_DIR / ".env")


@dataclass
class ProviderVoice:
    voice_id: str
    name: str
    language: str
    gender: str | None = None
    description: str = ""
    provider: str = "cartesia"


@dataclass
class SynthesisOutput:
    audio_path: str
    duration: float
    provider: str
    model_id: str
    voice_id: str
    char_count: int = 0
    estimated_credits: float = 0.0
    emotion_used: str = "neutral"
    emotion_notes: str = ""
    warning: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class TTSProviderAdapter(ABC):
    """Abstract adapter allowing clean swapping or addition of TTS providers."""

    provider_id: str = "base"

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    def list_voices(self, *, language: str | None = None) -> list[ProviderVoice]:
        ...

    @abstractmethod
    def synthesize(
        self,
        *,
        text: str,
        output_wav: Path,
        voice_id: str,
        model_id: str | None = None,
        language: str = "hi",
        speed: float = 1.0,
        volume: float = 1.0,
        emotion: str | None = None,
        pronunciation_dict_id: str | None = None,
    ) -> SynthesisOutput:
        ...


class CartesiaTTSProvider(TTSProviderAdapter):
    """Official Cartesia Python SDK adapter supporting Sonic 3.6, Hindi/Hinglish, emotions, and pronunciation dicts."""

    provider_id = "cartesia"
    SUPPORTED_MODELS = ["sonic-3.6", "sonic-3.5", "sonic-3"]
    DEFAULT_MODEL = os.environ.get("CARTESIA_DEFAULT_MODEL", "sonic-3.6")

    def __init__(self, api_key: str | None = None, credential_label: str = "default") -> None:
        load_dotenv(BASE_DIR / ".env")
        self.credential_label = credential_label
        self._api_key = api_key or self._resolve_credential(credential_label)
        self._client: Any | None = None
        self._voice_cache: list[ProviderVoice] | None = None

    @staticmethod
    def _resolve_credential(label: str) -> str:
        if label == "default":
            return os.environ.get("CARTESIA_API_KEY", "").strip()
        env_name = f"CARTESIA_API_KEY_{label.upper()}"
        return os.environ.get(env_name, os.environ.get("CARTESIA_API_KEY", "")).strip()

    @staticmethod
    def list_configured_credentials() -> list[str]:
        load_dotenv(BASE_DIR / ".env")
        labels = []
        if os.environ.get("CARTESIA_API_KEY", "").strip():
            labels.append("default")
        for k, v in os.environ.items():
            if k.startswith("CARTESIA_API_KEY_") and v.strip():
                labels.append(k.replace("CARTESIA_API_KEY_", "").lower())
        return labels

    def is_configured(self) -> bool:
        return bool(self._api_key)

    def _get_client(self) -> Any:
        if not self._api_key:
            raise RuntimeError("CARTESIA_API_KEY is not configured in backend environment/.env")
        if self._client is None:
            from cartesia import Cartesia

            self._client = Cartesia(api_key=self._api_key)
        return self._client

    def check_connectivity(self) -> dict[str, Any]:
        client = self._get_client()
        st = client.get_status()
        models = [m.id for m in client.models.list() if getattr(m, "capability", "") == "tts"]
        return {
            "ok": bool(getattr(st, "ok", False)),
            "api_version": getattr(st, "version", ""),
            "tts_models": models,
            "credential_label": self.credential_label,
        }

    def get_usage_info(self) -> dict[str, Any]:
        """Query remaining credits if an Admin API key is used; gracefully report if standard key."""
        client = self._get_client()
        try:
            res = client.usage.credits.retrieve()
            return {"available": True, "details": res.model_dump() if hasattr(res, "model_dump") else str(res)}
        except Exception as exc:
            return {
                "available": False,
                "reason": "Standard Cartesia API keys do not expose balance endpoints (requires Admin API key in play.cartesia.ai/keys).",
                "status_note": str(exc)[:140],
            }

    def list_voices(self, *, language: str | None = None, refresh: bool = False) -> list[ProviderVoice]:
        if self._voice_cache is None or refresh:
            client = self._get_client()
            out: list[ProviderVoice] = []
            for v in client.voices.list():
                vd = v.model_dump() if hasattr(v, "model_dump") else dict(v)
                out.append(
                    ProviderVoice(
                        voice_id=str(vd["id"]),
                        name=str(vd.get("name", "")),
                        language=str(vd.get("language", "en")),
                        gender=vd.get("gender"),
                        description=str(vd.get("description", "")),
                        provider="cartesia",
                    )
                )
            self._voice_cache = out

        if not language:
            return list(self._voice_cache)
        lang_l = language.strip().lower()
        return [
            v
            for v in self._voice_cache
            if v.language.lower() == lang_l
            or (lang_l == "hi" and "indian" in v.description.lower())
        ]

    def create_or_update_pronunciation_dict(
        self,
        *,
        name: str,
        items: list[dict[str, Any]],
        dict_id: str | None = None,
    ) -> dict[str, Any]:
        """Create or update a real Cartesia Pronunciation Dictionary for Sonic 3.x."""
        client = self._get_client()
        formatted = [
            {
                "text": it["original_word"],
                "alias": it["spoken_pronunciation"],
                "case_sensitive": bool(it.get("case_sensitive", False)),
            }
            for it in items
            if it.get("original_word") and it.get("spoken_pronunciation")
        ]
        if not formatted:
            return {"id": dict_id, "items": []}

        if dict_id:
            res = client.pronunciation_dicts.update(dict_id, name=name, items=formatted)
        else:
            res = client.pronunciation_dicts.create(name=name, items=formatted)
        return res.model_dump() if hasattr(res, "model_dump") else {"id": getattr(res, "id", dict_id)}

    def synthesize(
        self,
        *,
        text: str,
        output_wav: Path,
        voice_id: str,
        model_id: str | None = None,
        language: str = "hi",
        speed: float = 1.0,
        volume: float = 1.0,
        emotion: str | None = None,
        pronunciation_dict_id: str | None = None,
    ) -> SynthesisOutput:
        out = Path(output_wav)
        out.parent.mkdir(parents=True, exist_ok=True)
        chosen_model = model_id or self.DEFAULT_MODEL
        if chosen_model not in self.SUPPORTED_MODELS:
            chosen_model = "sonic-3.6"

        spec = resolve_emotion_direction(emotion)
        final_speed = max(0.6, min(1.5, round(speed * spec.speed_multiplier, 2)))
        final_volume = max(0.5, min(2.0, round(volume * spec.volume_multiplier, 2)))

        spoken_text = text.strip()
        if spec.post_filter == "pause_padding" and not spoken_text.endswith(("...", "।", ".")):
            spoken_text = spoken_text + " ..."

        lang_code = self._normalize_lang(language)
        client = self._get_client()

        kwargs: dict[str, Any] = {
            "model_id": chosen_model,
            "transcript": spoken_text,
            "voice": {"id": voice_id},
            "language": lang_code,
            "output_format": {
                "container": "wav",
                "encoding": "pcm_s16le",
                "sample_rate": 44100,
            },
            "generation_config": {
                "speed": final_speed,
                "volume": final_volume,
                "emotion": spec.cartesia_emotion,
            },
        }
        if pronunciation_dict_id:
            kwargs["pronunciation_dict_id"] = pronunciation_dict_id

        response = client.tts.generate(**kwargs)
        tmp_stream = out.with_suffix(".stream.wav")
        response.write_to_file(str(tmp_stream))
        # Normalize Cartesia streaming RIFF header (0xFFFFFFFF) into standard PCM WAV header
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(tmp_stream), "-c:a", "pcm_s16le", "-ar", "44100", str(out)],
            capture_output=True,
            check=False,
        )
        tmp_stream.unlink(missing_ok=True)

        if spec.post_filter == "whisper_eq":
            self._apply_whisper_eq(out)
        elif spec.post_filter == "pause_padding":
            self._append_silence(out, 0.35)

        sr, data = wavfile.read(out)
        dur = round(len(data) / sr, 3) if sr else 0.0
        char_count = len(spoken_text)

        return SynthesisOutput(
            audio_path=str(out),
            duration=dur,
            provider="cartesia",
            model_id=chosen_model,
            voice_id=voice_id,
            char_count=char_count,
            estimated_credits=float(char_count),
            emotion_used=spec.cartesia_emotion,
            emotion_notes=spec.notes,
            metadata={
                "language": lang_code,
                "speed": final_speed,
                "volume": final_volume,
                "direction": spec.direction,
                "pronunciation_dict_id": pronunciation_dict_id,
                "credential_label": self.credential_label,
            },
        )

    @staticmethod
    def _normalize_lang(lang: str) -> str:
        l = lang.strip().lower()
        if l in ("hi", "hindi", "hinglish", "hi-in"):
            return "hi"
        if l in ("en", "english", "en-in", "en-us"):
            return "en"
        return l[:2] if len(l) >= 2 else "hi"

    @staticmethod
    def _apply_whisper_eq(wav_path: Path) -> None:
        tmp = wav_path.with_suffix(".whisper.wav")
        cmd = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(wav_path),
            "-af",
            "highpass=f=220,lowpass=f=4800,volume=0.88",
            str(tmp),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode == 0 and tmp.exists():
            tmp.replace(wav_path)
        elif tmp.exists():
            tmp.unlink(missing_ok=True)

    @staticmethod
    def _append_silence(wav_path: Path, seconds: float) -> None:
        sr, data = wavfile.read(wav_path)
        pad = np.zeros(int(sr * seconds), dtype=data.dtype)
        wavfile.write(wav_path, sr, np.concatenate([data, pad]))

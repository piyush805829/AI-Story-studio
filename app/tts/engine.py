"""TTS Engine: Kokoro-82M local offline synthesis + Edge-TTS configurable Hinglish/Hindi alternative."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from app.config import KOKORO_DIR, KOKORO_VENV_PYTHON


@dataclass
class TTSResult:
    audio_path: str
    duration: float
    engine_used: str
    voice_id: str
    warning: str | None = None


KOKORO_VOICES = {
    "am_michael": ("en-us", "US male, steady explainer"),
    "am_fenrir": ("en-us", "US male, deeper dramatic"),
    "am_onyx": ("en-us", "US male, low intense"),
    "am_puck": ("en-us", "US male, lively playful"),
    "af_heart": ("en-us", "US female, warm expressive"),
    "af_bella": ("en-us", "US female, bright"),
    "af_nicole": ("en-us", "US female, soft close"),
    "bm_george": ("en-gb", "UK male, documentary"),
    "bm_fable": ("en-gb", "UK male, storyteller"),
    "bf_emma": ("en-gb", "UK female, calm"),
    "hm_omega": ("hi", "Hindi male, grounded"),
    "hm_psi": ("hi", "Hindi male, crisp"),
    "hf_alpha": ("hi", "Hindi female, clear"),
    "hf_beta": ("hi", "Hindi female, warm"),
}

EDGE_VOICES = {
    "en-IN-PrabhatNeural": "Indian English / Hinglish male, natural",
    "en-IN-NeerjaNeural": "Indian English / Hinglish female, expressive",
    "hi-IN-MadhurNeural": "Hindi / Hinglish male, clear",
    "hi-IN-SwaraNeural": "Hindi / Hinglish female, warm",
    "en-US-AndrewNeural": "US English male, cinematic",
    "en-US-AriaNeural": "US English female, expressive",
}


class TTSEngine:
    """Multi-backend TTS router prioritizing local Kokoro-82M and reporting language limitations honestly."""

    def __init__(self, preferred_engine: str = "auto") -> None:
        self.preferred_engine = preferred_engine
        self.model_path = KOKORO_DIR / "kokoro-v1.0.onnx"
        self.voices_path = KOKORO_DIR / "voices-v1.0.bin"
        self._cartesia: Any | None = None

    def get_cartesia_provider(self, credential_label: str = "default") -> Any:
        from app.tts.providers import CartesiaTTSProvider

        if self._cartesia is None or self._cartesia.credential_label != credential_label:
            self._cartesia = CartesiaTTSProvider(credential_label=credential_label)
        return self._cartesia

    def kokoro_available(self) -> bool:
        if not (self.model_path.exists() and self.voices_path.exists()):
            return False
        try:
            import kokoro_onnx  # noqa: F401
            return True
        except ImportError:
            return KOKORO_VENV_PYTHON.exists()

    def resolve_engine_and_voice(
        self, language: str, requested_voice: str | None = None
    ) -> tuple[str, str, str | None]:
        lang = language.strip().lower()
        warning: str | None = None

        if self.preferred_engine == "edge_tts":
            voice = requested_voice if requested_voice in EDGE_VOICES else self._default_edge_voice(lang)
            return "edge_tts", voice, None

        if lang == "hinglish":
            if self.preferred_engine == "kokoro":
                warning = (
                    "Kokoro-82M does not natively support Romanized Hinglish code-switching; "
                    "forced Kokoro mode may sound accented. Configurable alternative: edge_tts."
                )
                voice = requested_voice if requested_voice in KOKORO_VOICES else "am_michael"
                return "kokoro", voice, warning
            warning = (
                "Kokoro-82M local TTS does not naturally pronounce Romanized Hinglish code-switching; "
                "using configured Edge-TTS Indian neural voice (en-IN-PrabhatNeural / en-IN-NeerjaNeural) "
                "with automatic local fallback if offline."
            )
            voice = requested_voice if requested_voice in EDGE_VOICES else "en-IN-PrabhatNeural"
            return "edge_tts", voice, warning

        if self.kokoro_available():
            if lang == "hindi":
                voice = requested_voice if requested_voice in KOKORO_VOICES else "hm_omega"
                return "kokoro", voice, None
            voice = requested_voice if requested_voice in KOKORO_VOICES else "am_michael"
            return "kokoro", voice, None

        # Fallback if Kokoro model files aren't installed
        warning = "Local Kokoro model not found; falling back to Edge-TTS / Windows SAPI."
        voice = requested_voice if requested_voice in EDGE_VOICES else self._default_edge_voice(lang)
        return "edge_tts", voice, warning

    @staticmethod
    def _default_edge_voice(lang: str) -> str:
        if lang == "hindi":
            return "hi-IN-MadhurNeural"
        if lang == "hinglish":
            return "en-IN-PrabhatNeural"
        return "en-US-AndrewNeural"

    def synthesize(
        self,
        *,
        text: str,
        output_wav: Path | str,
        language: str = "English",
        voice_id: str | None = None,
        speed: float = 1.0,
        emotion: str = "neutral",
        provider: str | None = None,
        model_id: str | None = None,
        volume: float = 1.0,
        pronunciation_dict_id: str | None = None,
        credential_label: str = "default",
    ) -> TTSResult:
        out = Path(output_wav)
        out.parent.mkdir(parents=True, exist_ok=True)
        clean_text = (text or "").strip()
        if not clean_text:
            self._write_silence(out, 0.25)
            return TTSResult(str(out), 0.25, "silence", voice_id or "none")

        use_cartesia = (
            provider == "cartesia"
            or self.preferred_engine == "cartesia"
            or (voice_id is not None and len(voice_id) == 36 and voice_id.count("-") == 4)
        )
        if use_cartesia:
            cart = self.get_cartesia_provider(credential_label)
            if not cart.is_configured():
                raise RuntimeError("Cartesia provider selected, but CARTESIA_API_KEY is not set.")
            if not voice_id:
                raise RuntimeError("Cartesia voice_id must be selected from the live Voice Catalog or Voice Bible.")
            synth = cart.synthesize(
                text=clean_text,
                output_wav=out,
                voice_id=voice_id,
                model_id=model_id,
                language=language,
                speed=speed,
                volume=volume,
                emotion=emotion,
                pronunciation_dict_id=pronunciation_dict_id,
            )
            return TTSResult(
                audio_path=synth.audio_path,
                duration=synth.duration,
                engine_used=f"cartesia:{synth.model_id}",
                voice_id=synth.voice_id,
                warning=synth.warning,
            )

        engine, resolved_voice, warning = self.resolve_engine_and_voice(language, voice_id)
        adj_speed = self._emotion_speed(speed, emotion)

        if engine == "kokoro":
            try:
                dur = self._run_kokoro(clean_text, out, resolved_voice, adj_speed)
                return TTSResult(str(out), dur, "kokoro", resolved_voice, warning)
            except Exception as exc:
                warning = f"Kokoro synthesis failed ({exc}); fell back to Edge-TTS/SAPI."
                engine = "edge_tts"
                resolved_voice = self._default_edge_voice(language.lower())

        if engine == "edge_tts":
            try:
                dur = self._run_edge_tts(clean_text, out, resolved_voice, adj_speed)
                return TTSResult(str(out), dur, "edge_tts", resolved_voice, warning)
            except Exception as exc:
                fallback_warn = f"Edge-TTS failed ({exc}); fell back to offline synthesis."
                warning = f"{warning} | {fallback_warn}" if warning else fallback_warn

        # Offline fallback: Kokoro if available, else Windows SAPI, else clean speech-envelope tone
        if self.kokoro_available():
            try:
                k_voice = "hm_omega" if language.lower() == "hindi" else "am_michael"
                dur = self._run_kokoro(clean_text, out, k_voice, adj_speed)
                return TTSResult(str(out), dur, "kokoro_fallback", k_voice, warning)
            except Exception:
                pass

        try:
            dur = self._run_windows_sapi(clean_text, out, adj_speed)
            return TTSResult(str(out), dur, "windows_sapi", "sapi_default", warning)
        except Exception:
            dur = max(1.0, len(clean_text.split()) * 0.4)
            self._write_silence(out, dur)
            return TTSResult(str(out), dur, "silence_fallback", "none", warning)

    @staticmethod
    def _emotion_speed(base_speed: float, emotion: str) -> float:
        em = emotion.lower()
        if em in {"intense", "urgent", "shocked", "anxious"}:
            return round(min(1.25, base_speed * 1.06), 2)
        if em in {"emotional", "reflective", "sad", "resolved"}:
            return round(max(0.85, base_speed * 0.94), 2)
        return round(base_speed, 2)

    def _run_kokoro(self, text: str, out_wav: Path, voice: str, speed: float) -> float:
        lang_code = KOKORO_VOICES.get(voice, ("en-us", ""))[0]
        try:
            from kokoro_onnx import Kokoro

            k = Kokoro(str(self.model_path), str(self.voices_path))
            samples, sr = k.create(text, voice=voice, speed=speed, lang=lang_code)
            arr = self._trim_and_normalize(np.asarray(samples, dtype=np.float64), sr)
            wavfile.write(out_wav, sr, (arr * 32767).astype(np.int16))
            return round(len(arr) / sr, 3)
        except ImportError:
            if not KOKORO_VENV_PYTHON.exists():
                raise RuntimeError("kokoro_onnx not available in Python environment")
            payload = json.dumps(
                {
                    "text": text,
                    "out_wav": str(out_wav),
                    "voice": voice,
                    "speed": speed,
                    "lang": lang_code,
                    "model_path": str(self.model_path),
                    "voices_path": str(self.voices_path),
                }
            )
            script = (
                "import json, sys, numpy as np\n"
                "from scipy.io import wavfile\n"
                "from kokoro_onnx import Kokoro\n"
                "cfg = json.loads(sys.stdin.read())\n"
                "k = Kokoro(cfg['model_path'], cfg['voices_path'])\n"
                "samples, sr = k.create(cfg['text'], voice=cfg['voice'], speed=cfg['speed'], lang=cfg['lang'])\n"
                "x = np.asarray(samples, dtype=np.float64)\n"
                "idx = np.where(np.abs(x) > 0.006)[0]\n"
                "if len(idx): x = x[max(0, idx[0]-int(0.01*sr)):min(len(x), idx[-1]+int(0.03*sr))]\n"
                "x = x / (np.abs(x).max() + 1e-9) * 0.9\n"
                "wavfile.write(cfg['out_wav'], sr, (x * 32767).astype(np.int16))\n"
                "print(round(len(x) / sr, 3))\n"
            )
            res = subprocess.run(
                [str(KOKORO_VENV_PYTHON), "-c", script],
                input=payload,
                capture_output=True,
                text=True,
                check=False,
                timeout=60,
            )
            if res.returncode != 0:
                raise RuntimeError(res.stderr.strip() or "Kokoro subprocess error")
            return float(res.stdout.strip().splitlines()[-1])

    def _run_edge_tts(self, text: str, out_wav: Path, voice: str, speed: float) -> float:
        import edge_tts

        rate_pct = int(round((speed - 1.0) * 100))
        rate_str = f"{rate_pct:+d}%"
        tmp_mp3 = out_wav.with_suffix(".edge.mp3")

        async def _synth() -> None:
            comm = edge_tts.Communicate(text, voice=voice, rate=rate_str)
            await comm.save(str(tmp_mp3))

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            # Run in dedicated thread if inside FastAPI event loop
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(lambda: asyncio.run(_synth())).result(timeout=60)
        else:
            asyncio.run(_synth())

        # Convert MP3 -> 24kHz mono WAV and trim silence
        cmd = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(tmp_mp3),
            "-ar",
            "24000",
            "-ac",
            "1",
            str(out_wav),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if tmp_mp3.exists():
            tmp_mp3.unlink(missing_ok=True)
        if res.returncode != 0:
            raise RuntimeError(res.stderr)

        sr, data = wavfile.read(out_wav)
        arr = self._trim_and_normalize(data.astype(np.float64) / 32768.0, sr)
        wavfile.write(out_wav, sr, (arr * 32767).astype(np.int16))
        return round(len(arr) / sr, 3)

    def _run_windows_sapi(self, text: str, out_wav: Path, speed: float) -> float:
        rate = max(-5, min(5, int(round((speed - 1.0) * 10))))
        ps_cmd = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"$s.Rate = {rate}; "
            f"$s.SetOutputToWaveFile('{str(out_wav)}'); "
            f"$s.Speak([Console]::In.ReadToEnd()); "
            "$s.Dispose()"
        )
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            input=text,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        if res.returncode != 0 or not out_wav.exists():
            raise RuntimeError(res.stderr or "Windows SAPI failed")
        sr, data = wavfile.read(out_wav)
        return round(len(data) / sr, 3)

    @staticmethod
    def _trim_and_normalize(x: np.ndarray, sr: int) -> np.ndarray:
        if len(x) == 0:
            return x
        idx = np.where(np.abs(x) > 0.006)[0]
        if len(idx):
            a = max(0, idx[0] - int(0.01 * sr))
            b = min(len(x), idx[-1] + int(0.03 * sr))
            x = x[a:b]
        peak = np.abs(x).max()
        if peak > 1e-6:
            x = x / peak * 0.9
        return x

    @staticmethod
    def _write_silence(out_wav: Path, duration: float, sr: int = 24000) -> None:
        n = max(1, int(duration * sr))
        wavfile.write(out_wav, sr, np.zeros(n, dtype=np.int16))

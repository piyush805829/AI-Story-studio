"""Procedural royalty-free BGM and SFX synthesizer (NumPy/SciPy) with custom asset library support."""

from __future__ import annotations

from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, filtfilt

from app.config import ASSETS_DIR


SR = 44100


class SoundDesigner:
    """Produces genre-matched royalty-free background music and story sound effects."""

    @staticmethod
    def _lowpass(x: np.ndarray, cutoff: float, order: int = 3) -> np.ndarray:
        nyq = 0.5 * SR
        b, a = butter(order, min(0.95, cutoff / nyq), btype="low")
        return filtfilt(b, a, x)

    @staticmethod
    def _bandpass(x: np.ndarray, low: float, high: float, order: int = 2) -> np.ndarray:
        nyq = 0.5 * SR
        b, a = butter(order, [max(0.001, low / nyq), min(0.95, high / nyq)], btype="band")
        return filtfilt(b, a, x)

    def get_or_generate_music(
        self, genre: str, duration: float, out_path: Path | str, preference: str | None = None
    ) -> Path:
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)

        # Check user royalty-free library first
        music_dir = ASSETS_DIR / "music"
        if music_dir.exists():
            candidates = list(music_dir.glob("*.wav")) + list(music_dir.glob("*.mp3"))
            key = (preference or genre).lower().split()[0]
            for c in candidates:
                if key in c.stem.lower():
                    return c

        mood = self._resolve_mood(genre, preference)
        n = max(SR, int((duration + 1.0) * SR))
        t = np.linspace(0, n / SR, n, endpoint=False)

        if mood == "horror":
            # Deep dissonant drone + subtle metallic pulse
            drone = (
                0.35 * np.sin(2 * np.pi * 55.0 * t)
                + 0.25 * np.sin(2 * np.pi * 58.2 * t)
                + 0.15 * np.sin(2 * np.pi * 110.0 * t * (1 + 0.002 * np.sin(2 * np.pi * 0.25 * t)))
            )
            pulse = 0.12 * np.sin(2 * np.pi * 164.8 * t) * np.exp(-((t % 3.0) * 2.2))
            bed = self._lowpass(drone + pulse, 900.0)
        elif mood == "thriller":
            # Tension bass + rhythmic pulse
            bass = 0.35 * np.sin(2 * np.pi * 65.4 * t) + 0.20 * np.sin(2 * np.pi * 98.0 * t)
            tick = 0.18 * np.sin(2 * np.pi * 130.8 * t) * np.exp(-((t % 0.5) * 9.0))
            bed = self._lowpass(bass + tick, 1400.0)
        elif mood == "emotional":
            # Warm C-minor / Eb-major soft pad + gentle harmonic chime
            freqs = [261.63, 311.13, 392.0, 523.25]
            chord = np.zeros_like(t)
            for idx, f in enumerate(freqs):
                env = 0.5 + 0.5 * np.sin(2 * np.pi * (0.12 + idx * 0.03) * t)
                chord += (0.22 / len(freqs)) * env * np.sin(2 * np.pi * f * t)
            arpeg = 0.14 * np.sin(2 * np.pi * freqs[(t.astype(int) // 1) % len(freqs)] * t) if False else 0
            # Vectorized gentle arpeggio every 1.2s
            step_idx = (t / 1.2).astype(int) % len(freqs)
            step_freq = np.take(freqs, step_idx)
            local_t = t % 1.2
            arpeg = 0.14 * np.sin(2 * np.pi * step_freq * t) * np.exp(-local_t * 2.6)
            bed = self._lowpass(chord + arpeg, 2200.0)
        elif mood == "comedy":
            # Playful bouncy plucks
            notes = [329.63, 392.0, 440.0, 523.25, 440.0, 392.0]
            idx = (t / 0.38).astype(int) % len(notes)
            f = np.take(notes, idx)
            pluck = 0.25 * np.sin(2 * np.pi * f * t) * np.exp(-(t % 0.38) * 7.5)
            bass = 0.15 * np.sin(2 * np.pi * 130.81 * t) * np.exp(-(t % 0.76) * 4.0)
            bed = self._lowpass(pluck + bass, 2600.0)
        else:
            # Cinematic adventure / mystery / documentary warm underscore
            pad = (
                0.24 * np.sin(2 * np.pi * 73.42 * t)
                + 0.18 * np.sin(2 * np.pi * 110.0 * t)
                + 0.14 * np.sin(2 * np.pi * 146.83 * t)
                + 0.10 * np.sin(2 * np.pi * 220.0 * t)
            )
            swell = 0.65 + 0.35 * np.sin(2 * np.pi * 0.1 * t)
            bed = self._lowpass(pad * swell, 1800.0)

        # Fade in/out
        fade_n = min(int(1.2 * SR), n // 4)
        bed[:fade_n] *= np.linspace(0.0, 1.0, fade_n)
        bed[-fade_n:] *= np.linspace(1.0, 0.0, fade_n)
        peak = np.abs(bed).max()
        if peak > 1e-6:
            bed = bed / peak * 0.45

        wavfile.write(out, SR, (bed * 32767).astype(np.int16))
        return out

    def generate_sfx(self, cue_description: str, out_path: Path | str) -> Path:
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)

        # Check custom royalty-free SFX folder
        sfx_dir = ASSETS_DIR / "sound_effects"
        desc_l = cue_description.lower()
        if sfx_dir.exists():
            for c in list(sfx_dir.glob("*.wav")) + list(sfx_dir.glob("*.mp3")):
                if any(tok in c.stem.lower() for tok in desc_l.split() if len(tok) > 3):
                    return c

        rng = np.random.default_rng(abs(hash(desc_l)) % (2**31))

        if any(k in desc_l for k in ("notification", "chime", "whatsapp", "ping", "vibration")):
            dur = 0.9
            n = int(dur * SR)
            t = np.linspace(0, dur, n, endpoint=False)
            note1 = np.sin(2 * np.pi * 1046.5 * t) * np.exp(-t * 14) * (t < 0.14)
            t2 = np.maximum(0.0, t - 0.11)
            note2 = np.sin(2 * np.pi * 1318.5 * t) * np.exp(-t2 * 10) * (t >= 0.11)
            y = 0.55 * (note1 + note2)
        elif any(k in desc_l for k in ("clock", "tick")):
            dur = 3.2
            n = int(dur * SR)
            y = np.zeros(n)
            for idx_t in np.arange(0.1, dur - 0.1, 0.5):
                idx = int(idx_t * SR)
                bn = int(0.035 * SR)
                bt = np.linspace(0, 0.035, bn, endpoint=False)
                click = (rng.normal(0, 0.5, bn) + np.sin(2 * np.pi * 1850 * bt)) * np.exp(-bt * 95)
                y[idx : idx + bn] += self._bandpass(click, 900, 4200) * 0.65
        elif any(k in desc_l for k in ("glass", "shatter")):
            dur = 2.2
            n = int(dur * SR)
            t = np.linspace(0, dur, n, endpoint=False)
            boom = np.sin(2 * np.pi * (95 * np.exp(-t * 3.0) + 34) * t) * np.exp(-t * 2.0)
            sparkle = self._bandpass(rng.normal(0, 0.8, n), 2200, 9500) * np.exp(-t * 3.5)
            y = boom * 0.65 + sparkle * 0.55
        elif any(k in desc_l for k in ("footstep", "step", "walk")):
            dur = 1.6
            n = int(dur * SR)
            y = np.zeros(n)
            for hit in (0.15, 0.65, 1.15):
                idx = int(hit * SR)
                burst_n = int(0.12 * SR)
                burst = rng.normal(0, 1, burst_n) * np.exp(-np.linspace(0, 12, burst_n))
                burst = self._bandpass(burst, 90, 900)
                y[idx : idx + burst_n] += burst * 0.8
        elif any(k in desc_l for k in ("thunder", "impact", "hit", "sting", "slam")):
            dur = 2.0
            n = int(dur * SR)
            t = np.linspace(0, dur, n, endpoint=False)
            boom = np.sin(2 * np.pi * (85 * np.exp(-t * 2.5) + 32) * t) * np.exp(-t * 1.8)
            noise = self._lowpass(rng.normal(0, 0.6, n), 700) * np.exp(-t * 1.4)
            y = boom * 0.7 + noise * 0.5
        elif any(k in desc_l for k in ("door", "creak", "latch")):
            dur = 1.4
            n = int(dur * SR)
            t = np.linspace(0, dur, n, endpoint=False)
            creak = np.sin(2 * np.pi * (240 + 90 * np.sin(2 * np.pi * 6 * t)) * t)
            y = self._bandpass(creak, 180, 1400) * np.sin(np.pi * t / dur) * 0.5
        elif any(k in desc_l for k in ("rain", "drizzle")):
            dur = 3.5
            n = int(dur * SR)
            y = self._bandpass(rng.normal(0, 0.35, n), 400, 5500)
        elif any(k in desc_l for k in ("wind", "ambien", "room", "air", "quiet")):
            dur = 3.5
            n = int(dur * SR)
            t = np.linspace(0, dur, n, endpoint=False)
            mod = 0.55 + 0.45 * np.sin(2 * np.pi * 0.45 * t)
            y = self._lowpass(rng.normal(0, 0.3, n), 480) * mod
        elif any(k in desc_l for k in ("heartbeat", "pulse")):
            dur = 2.0
            n = int(dur * SR)
            y = np.zeros(n)
            for beat in (0.1, 0.35, 0.95, 1.2):
                idx = int(beat * SR)
                bn = int(0.18 * SR)
                bt = np.linspace(0, 0.18, bn, endpoint=False)
                thump = np.sin(2 * np.pi * 52 * bt) * np.exp(-bt * 16)
                y[idx : idx + bn] += thump
        else:
            dur = 1.2
            n = int(dur * SR)
            t = np.linspace(0, dur, n, endpoint=False)
            y = self._lowpass(rng.normal(0, 0.25, n), 650) * np.sin(np.pi * t / dur)

        fade = min(int(0.08 * SR), len(y) // 4)
        y[:fade] *= np.linspace(0.0, 1.0, fade)
        y[-fade:] *= np.linspace(1.0, 0.0, fade)
        peak = np.abs(y).max()
        if peak > 1e-6:
            y = y / peak * 0.55

        wavfile.write(out, SR, (y * 32767).astype(np.int16))
        return out

    @staticmethod
    def _resolve_mood(genre: str, pref: str | None) -> str:
        text = f"{genre} {pref or ''}".lower()
        if "horror" in text or "eerie" in text:
            return "horror"
        if "thriller" in text or "suspense" in text or "mystery" in text:
            return "thriller"
        if any(k in text for k in ("emotion", "romance", "sad", "piano", "soft")):
            return "emotional"
        if "comedy" in text or "playful" in text:
            return "comedy"
        return "cinematic"

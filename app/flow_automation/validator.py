"""Video and image asset validator using FFprobe, FFmpeg blackdetect, and Pillow."""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image


@dataclass
class ClipValidationResult:
    valid: bool
    file_path: str
    duration: float = 0.0
    width: int = 0
    height: int = 0
    fps: float = 0.0
    codec: str = ""
    black_segments: list[tuple[float, float]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "file_path": self.file_path,
            "duration": self.duration,
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "codec": self.codec,
            "black_segments": self.black_segments,
            "errors": self.errors,
            "warnings": self.warnings,
        }


class ClipValidator:
    """Validates generated Flow clips and reference images."""

    @staticmethod
    def _parse_fps(rate_str: str) -> float:
        if not rate_str or rate_str == "0/0":
            return 0.0
        if "/" in rate_str:
            num, den = rate_str.split("/", 1)
            try:
                d = float(den)
                return round(float(num) / d, 3) if d else 0.0
            except ValueError:
                return 0.0
        try:
            return float(rate_str)
        except ValueError:
            return 0.0

    def probe_video(self, path: Path | str) -> dict[str, Any]:
        p = Path(path)
        cmd = [
            "ffprobe",
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(p),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"ffprobe failed for {p}: {res.stderr.strip()}")
        return json.loads(res.stdout)

    def detect_black_frames(self, path: Path | str, min_black_dur: float = 0.4) -> list[tuple[float, float]]:
        p = Path(path)
        cmd = [
            "ffmpeg",
            "-hide_banner",
            "-i",
            str(p),
            "-vf",
            f"blackdetect=d={min_black_dur}:pix_th=0.10",
            "-an",
            "-f",
            "null",
            "-",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        segments: list[tuple[float, float]] = []
        for match in re.finditer(
            r"black_start:([0-9.]+)\s+black_end:([0-9.]+)", res.stderr or ""
        ):
            segments.append((float(match.group(1)), float(match.group(2))))
        return segments

    def validate_video(
        self,
        path: Path | str,
        *,
        expected_aspect: str | None = None,
        min_duration: float = 0.5,
        check_black: bool = True,
    ) -> ClipValidationResult:
        p = Path(path)
        if not p.exists() or p.stat().st_size < 1024:
            return ClipValidationResult(
                valid=False,
                file_path=str(p),
                errors=[f"Clip missing or too small: {p}"],
            )
        try:
            info = self.probe_video(p)
        except Exception as exc:
            return ClipValidationResult(
                valid=False, file_path=str(p), errors=[str(exc)]
            )

        vstreams = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
        if not vstreams:
            return ClipValidationResult(
                valid=False, file_path=str(p), errors=["No video stream found"]
            )
        vs = vstreams[0]
        fmt = info.get("format", {})
        duration = float(fmt.get("duration") or vs.get("duration") or 0.0)
        width = int(vs.get("width") or 0)
        height = int(vs.get("height") or 0)
        fps = self._parse_fps(vs.get("avg_frame_rate") or vs.get("r_frame_rate") or "0")
        codec = str(vs.get("codec_name") or "")

        errors: list[str] = []
        warnings: list[str] = []
        if duration < min_duration:
            errors.append(f"Clip duration {duration:.2f}s is below minimum {min_duration:.2f}s")
        if width <= 0 or height <= 0:
            errors.append(f"Invalid dimensions {width}x{height}")

        if expected_aspect and width > 0 and height > 0:
            target_ratio = {"9:16": 9 / 16, "16:9": 16 / 9, "1:1": 1.0}.get(expected_aspect)
            if target_ratio:
                actual_ratio = width / height
                if abs(actual_ratio - target_ratio) > 0.15:
                    warnings.append(
                        f"Aspect ratio mismatch: clip is {width}x{height} ({actual_ratio:.2f}), expected {expected_aspect} ({target_ratio:.2f}); editor will crop/fit."
                    )

        black_segs: list[tuple[float, float]] = []
        if check_black and not errors:
            black_segs = self.detect_black_frames(p)
            black_total = sum(e - s for s, e in black_segs)
            if duration > 0 and black_total >= duration * 0.85:
                errors.append("Clip is predominantly black frames")
            elif black_segs:
                warnings.append(f"Detected {len(black_segs)} dark/black segment(s): {black_segs}")

        return ClipValidationResult(
            valid=len(errors) == 0,
            file_path=str(p),
            duration=round(duration, 3),
            width=width,
            height=height,
            fps=fps,
            codec=codec,
            black_segments=black_segs,
            errors=errors,
            warnings=warnings,
        )

    @staticmethod
    def validate_image(path: Path | str) -> tuple[bool, str]:
        p = Path(path)
        if not p.exists() or p.stat().st_size < 256:
            return False, f"Image missing or empty: {p}"
        try:
            with Image.open(p) as im:
                w, h = im.size
                if w < 64 or h < 64:
                    return False, f"Image too small ({w}x{h}): {p}"
                return True, f"{w}x{h} {im.format}"
        except Exception as exc:
            return False, f"Invalid image {p}: {exc}"

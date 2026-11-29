"""Color grading presets and FFmpeg filtergraph builder preserving natural skin tones."""

from __future__ import annotations

from app.config import COLOR_GRADE_PRESETS


class ColorGrader:
    """Produces consistent genre-matched FFmpeg color grading filters."""

    @staticmethod
    def build_filter(genre: str) -> str:
        preset = COLOR_GRADE_PRESETS.get(genre, COLOR_GRADE_PRESETS["Thriller"])
        filters = [
            f"eq={preset['eq']}",
            f"colorbalance={preset['colorbalance']}",
        ]
        if preset.get("vignette"):
            filters.append(f"vignette=angle={preset['vignette']}")
        return ",".join(filters)

    @staticmethod
    def describe_grade(genre: str) -> str:
        preset = COLOR_GRADE_PRESETS.get(genre, COLOR_GRADE_PRESETS["Thriller"])
        return preset["description"]

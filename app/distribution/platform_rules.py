"""Platform upload & formatting compliance validator (Reels, YouTube Shorts, YouTube Full Film)."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.config import PLATFORM_REQUIREMENTS
from app.flow_automation.validator import ClipValidationResult


@dataclass
class ComplianceResult:
    eligible: bool
    platform: str
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class PlatformComplianceValidator:
    """Checks current platform requirements before and after rendering."""

    def check_pre_export(
        self,
        *,
        platform: str,
        estimated_duration: float,
        aspect_ratio: str,
    ) -> ComplianceResult:
        rules = PLATFORM_REQUIREMENTS[platform]
        errors: list[str] = []
        warnings: list[str] = []

        if aspect_ratio not in rules["allowed_aspects"]:
            errors.append(
                f"{rules['display_name']} requires aspect {rules['allowed_aspects']}, got {aspect_ratio}."
            )
        if estimated_duration < rules["min_duration_sec"]:
            errors.append(
                f"{rules['display_name']} minimum duration is {rules['min_duration_sec']}s, got {estimated_duration:.2f}s."
            )
        if estimated_duration > rules["max_duration_sec"]:
            errors.append(
                f"{rules['display_name']} maximum duration is {rules['max_duration_sec']}s, got {estimated_duration:.2f}s."
            )

        if platform == "youtube_shorts" and estimated_duration > rules.get("content_id_strict_after_sec", 60.0):
            warnings.append(
                "YouTube Shorts >60s are subject to strict Content ID blocking if copyrighted audio is used; ensure royalty-free/original audio."
            )
        if platform == "instagram_reels" and estimated_duration > rules.get("recommended_max_sec", 180.0):
            warnings.append(
                "Instagram Reels >180s are accepted (up to 20 min) but receive reduced non-follower discovery."
            )

        return ComplianceResult(eligible=len(errors) == 0, platform=platform, errors=errors, warnings=warnings)

    def check_post_export(
        self,
        *,
        platform: str,
        clip_res: ClipValidationResult,
    ) -> ComplianceResult:
        rules = PLATFORM_REQUIREMENTS[platform]
        errors = list(clip_res.errors)
        warnings = list(clip_res.warnings)

        if clip_res.duration > rules["max_duration_sec"]:
            errors.append(
                f"Exported runtime {clip_res.duration:.2f}s exceeds {rules['display_name']} limit {rules['max_duration_sec']}s."
            )
        if clip_res.duration < rules["min_duration_sec"]:
            errors.append(
                f"Exported runtime {clip_res.duration:.2f}s is under {rules['display_name']} minimum {rules['min_duration_sec']}s."
            )

        expected_res = rules["default_resolution"]
        actual_res = f"{clip_res.width}x{clip_res.height}"
        if actual_res != expected_res:
            errors.append(f"Expected resolution {expected_res}, got {actual_res}.")

        return ComplianceResult(eligible=len(errors) == 0, platform=platform, errors=errors, warnings=warnings)

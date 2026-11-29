"""Central configuration, constants, presets, and environment discovery for AI Story Studio."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
APP_DIR = BASE_DIR / "app"
ASSETS_DIR = BASE_DIR / "assets"
PROJECTS_DIR = BASE_DIR / "projects"
DATABASE_DIR = BASE_DIR / "database"
LOGS_DIR = BASE_DIR / "logs"
DEFAULT_DB_PATH = DATABASE_DIR / "story_studio.db"

# Local Kokoro / Whisper discovery
FACELESS_HOME = Path(os.environ.get("FACELESS_HOME", Path.home() / ".faceless-shorts"))
KOKORO_DIR = Path(os.environ.get("KOKORO_DIR", FACELESS_HOME / "kokoro"))
KOKORO_VENV_PYTHON = Path(
    os.environ.get("KOKORO_VENV_PYTHON", FACELESS_HOME / "venv" / "Scripts" / "python.exe")
)
WINDOWS_FONTS_DIR = Path(r"C:\Windows\Fonts")

SUPPORTED_GENRES = [
    "Horror",
    "Thriller",
    "Mystery",
    "Adventure",
    "Fantasy",
    "Sci-fi",
    "Emotional",
    "Romance",
    "Comedy",
    "Documentary",
    "Historical",
    "Moral stories",
    "Mythological fiction",
]

SUPPORTED_FORMATS: dict[str, dict[str, Any]] = {
    "YouTube Shorts 9:16": {"aspect": "9:16", "width": 1080, "height": 1920, "fps": 30, "preset": "youtube_shorts"},
    "Instagram Reels 9:16": {"aspect": "9:16", "width": 1080, "height": 1920, "fps": 30, "preset": "instagram_reels"},
    "YouTube 16:9": {"aspect": "16:9", "width": 1920, "height": 1080, "fps": 30, "preset": "youtube_landscape"},
    "Square 1:1": {"aspect": "1:1", "width": 1080, "height": 1080, "fps": 30, "preset": "custom_square"},
}

EXPORT_PRESETS: dict[str, dict[str, Any]] = {
    "youtube_shorts": {
        "name": "YouTube Shorts",
        "aspect": "9:16",
        "width": 1080,
        "height": 1920,
        "fps": 30,
        "video_codec": "libx264",
        "crf": 19,
        "preset": "medium",
        "audio_codec": "aac",
        "audio_bitrate": "192k",
        "pixel_format": "yuv420p",
        "target_lufs": -14.0,
    },
    "instagram_reels": {
        "name": "Instagram Reels",
        "aspect": "9:16",
        "width": 1080,
        "height": 1920,
        "fps": 30,
        "video_codec": "libx264",
        "crf": 20,
        "preset": "medium",
        "audio_codec": "aac",
        "audio_bitrate": "160k",
        "pixel_format": "yuv420p",
        "target_lufs": -14.0,
    },
    "youtube_landscape": {
        "name": "YouTube Landscape",
        "aspect": "16:9",
        "width": 1920,
        "height": 1080,
        "fps": 30,
        "video_codec": "libx264",
        "crf": 18,
        "preset": "medium",
        "audio_codec": "aac",
        "audio_bitrate": "192k",
        "pixel_format": "yuv420p",
        "target_lufs": -14.0,
    },
    "custom_square": {
        "name": "Square 1:1",
        "aspect": "1:1",
        "width": 1080,
        "height": 1080,
        "fps": 30,
        "video_codec": "libx264",
        "crf": 20,
        "preset": "medium",
        "audio_codec": "aac",
        "audio_bitrate": "160k",
        "pixel_format": "yuv420p",
        "target_lufs": -14.0,
    },
    "youtube_full_film_24": {
        "name": "YouTube Full Film (24fps)",
        "aspect": "16:9",
        "width": 1920,
        "height": 1080,
        "fps": 24,
        "video_codec": "libx264",
        "crf": 18,
        "preset": "medium",
        "audio_codec": "aac",
        "audio_bitrate": "192k",
        "pixel_format": "yuv420p",
        "target_lufs": -14.0,
    },
}

# Verified current platform distribution limits (checked 2026-11-29)
PLATFORM_REQUIREMENTS: dict[str, dict[str, Any]] = {
    "instagram_reels": {
        "display_name": "Instagram Reels",
        "allowed_aspects": ["9:16"],
        "default_resolution": "1080x1920",
        "fps": 30,
        "min_duration_sec": 3.0,
        "max_duration_sec": 1200.0,  # 20 min native / 15 min API
        "recommended_max_sec": 180.0,  # >3 min gets less non-follower recommendation
        "container": "mp4",
        "video_codec": "h264",
        "audio_codec": "aac",
    },
    "youtube_shorts": {
        "display_name": "YouTube Shorts",
        "allowed_aspects": ["9:16", "1:1"],
        "default_resolution": "1080x1920",
        "fps": 30,
        "min_duration_sec": 3.0,
        "max_duration_sec": 180.0,  # Official YouTube Shorts 3-minute max
        "content_id_strict_after_sec": 60.0,  # Shorts >60s blocked if Content ID claimed
        "container": "mp4",
        "video_codec": "h264",
        "audio_codec": "aac",
    },
    "youtube_full_film": {
        "display_name": "YouTube Full Film",
        "allowed_aspects": ["16:9"],
        "default_resolution": "1920x1080",
        "supported_fps": [24, 30],
        "min_duration_sec": 10.0,
        "max_duration_sec": 43200.0,
        "container": "mp4",
        "video_codec": "h264",
        "audio_codec": "aac",
    },
}

DEFAULT_SETTINGS = {
    "format": "YouTube Shorts 9:16",
    "aspect": "9:16",
    "resolution": "1080p",
    "fps": 30,
    "duration_seconds": 75,
    "language": "Hinglish",
    "visual_style": "Cinematic realistic",
    "generation_mode": "Automatic",
    "max_attempts_per_shot": 2,
    "default_credit_budget": 100.0,
    "default_flow_model": "Omni 1.2 Flash",
}

# Verified live Google Flow capabilities (inspected at https://flow.google.com)
# Note: Always re-verify credit prices in the live Flow UI before submitting paid generations.
FLOW_MODEL_CAPABILITIES: dict[str, dict[str, Any]] = {
    "Omni 1.2 Flash": {
        "supports_ingredients": True,
        "supports_start_end_frames": True,
        "supported_aspects": ["16:9", "9:16"],
        "supported_resolutions": ["360p", "720p"],
        "clip_durations_sec": list(range(3, 16)),
        "default_clip_duration_sec": 8,
        "max_prompt_chars": 1500,
    },
    "Omni 1.1 Flash": {
        "supports_ingredients": True,
        "supports_start_end_frames": True,
        "supported_aspects": ["16:9", "9:16"],
        "supported_resolutions": ["360p", "720p"],
        "clip_durations_sec": [4, 6, 8, 10],
        "default_clip_duration_sec": 8,
        "max_prompt_chars": 1500,
    },
    "Veo 3.1 - Lite": {
        "supports_ingredients": True,
        "supports_start_end_frames": True,
        "supported_aspects": ["16:9", "9:16"],
        "supported_resolutions": ["720p"],
        "clip_durations_sec": [8],
        "default_clip_duration_sec": 8,
        "max_prompt_chars": 1500,
    },
    "Veo 3.1 - Fast": {
        "supports_ingredients": True,
        "supports_start_end_frames": True,
        "supported_aspects": ["16:9", "9:16"],
        "supported_resolutions": ["720p"],
        "clip_durations_sec": [8],
        "default_clip_duration_sec": 8,
        "max_prompt_chars": 1500,
    },
    "Veo 3.1 - Quality": {
        "supports_ingredients": True,
        "supports_start_end_frames": True,
        "supported_aspects": ["16:9", "9:16"],
        "supported_resolutions": ["720p"],
        "clip_durations_sec": [8],
        "default_clip_duration_sec": 8,
        "max_prompt_chars": 1500,
    },
    "Nano Banana 2.1": {
        "supports_ingredients": True,
        "supports_start_end_frames": False,
        "supported_aspects": ["16:9", "4:3", "1:1", "3:4", "9:16"],
        "clip_durations_sec": [0],
        "default_clip_duration_sec": 0,
        "max_prompt_chars": 1500,
    },
    "Nano Banana Pro": {
        "supports_ingredients": True,
        "supports_start_end_frames": False,
        "supported_aspects": ["16:9", "4:3", "1:1", "3:4", "9:16"],
        "clip_durations_sec": [0],
        "default_clip_duration_sec": 0,
        "max_prompt_chars": 1500,
    },
}

CAPTION_PRESETS: dict[str, dict[str, Any]] = {
    "Cinematic minimal": {
        "font_name": "Segoe UI",
        "font_file": "segoeui.ttf",
        "font_size": 46,
        "primary_color": "&H00FFFFFF",
        "highlight_color": "&H00B8E8FF",
        "outline_color": "&H00101010",
        "back_color": "&H66000000",
        "bold": 0,
        "outline": 2,
        "shadow": 1,
        "alignment": 2,
        "margin_v_9_16": 220,
        "margin_v_16_9": 70,
        "max_words_per_line": 6,
    },
    "Bold social-media captions": {
        "font_name": "Impact",
        "font_file": "impact.ttf",
        "font_size": 62,
        "primary_color": "&H00FFFFFF",
        "highlight_color": "&H0000E5FF",
        "outline_color": "&H00000000",
        "back_color": "&H80000000",
        "bold": 1,
        "outline": 4,
        "shadow": 2,
        "alignment": 2,
        "margin_v_9_16": 340,
        "margin_v_16_9": 95,
        "max_words_per_line": 3,
    },
    "Documentary subtitles": {
        "font_name": "Georgia",
        "font_file": "georgia.ttf",
        "font_size": 44,
        "primary_color": "&H00F2F2F2",
        "highlight_color": "&H0080D8FF",
        "outline_color": "&H00141414",
        "back_color": "&H88000000",
        "bold": 0,
        "outline": 2,
        "shadow": 1,
        "alignment": 2,
        "margin_v_9_16": 190,
        "margin_v_16_9": 65,
        "max_words_per_line": 7,
    },
    "Horror typography": {
        "font_name": "Times New Roman",
        "font_file": "timesbd.ttf",
        "font_size": 52,
        "primary_color": "&H00E6E6E6",
        "highlight_color": "&H003B3BFF",
        "outline_color": "&H00050505",
        "back_color": "&H77000000",
        "bold": 1,
        "outline": 3,
        "shadow": 3,
        "alignment": 2,
        "margin_v_9_16": 260,
        "margin_v_16_9": 80,
        "max_words_per_line": 4,
    },
    "Storytelling captions": {
        "font_name": "Trebuchet MS",
        "font_file": "trebucbd.ttf",
        "font_size": 52,
        "primary_color": "&H00FFFFFF",
        "highlight_color": "&H0066F0FF",
        "outline_color": "&H00121212",
        "back_color": "&H66000000",
        "bold": 1,
        "outline": 3,
        "shadow": 2,
        "alignment": 2,
        "margin_v_9_16": 280,
        "margin_v_16_9": 85,
        "max_words_per_line": 4,
    },
}

COLOR_GRADE_PRESETS: dict[str, dict[str, Any]] = {
    "Horror": {
        "description": "Dark atmosphere, controlled shadows, cool steel-teal tones",
        "eq": "contrast=1.12:brightness=-0.05:saturation=0.72:gamma=0.94",
        "colorbalance": "rs=-0.06:gs=-0.01:bs=0.08:rm=-0.05:gm=0.0:bm=0.05:rh=-0.03:gh=0.0:bh=0.04",
        "vignette": "PI/5",
    },
    "Thriller": {
        "description": "Controlled saturation, deeper shadows and strong contrast",
        "eq": "contrast=1.15:brightness=-0.03:saturation=0.82:gamma=0.95",
        "colorbalance": "rs=-0.04:gs=0.0:bs=0.05:rm=0.0:gm=0.0:bm=0.02:rh=0.02:gh=0.0:bh=-0.02",
        "vignette": "PI/6",
    },
    "Mystery": {
        "description": "Moody cool shadows with subtle amber highlights",
        "eq": "contrast=1.10:brightness=-0.03:saturation=0.85:gamma=0.96",
        "colorbalance": "rs=-0.04:gs=0.0:bs=0.06:rm=-0.01:gm=0.0:bm=0.02:rh=0.04:gh=0.02:bh=-0.03",
        "vignette": "PI/6",
    },
    "Fantasy": {
        "description": "Atmospheric lighting, rich colors and cinematic contrast",
        "eq": "contrast=1.08:brightness=0.01:saturation=1.14:gamma=1.02",
        "colorbalance": "rs=-0.02:gs=0.01:bs=0.05:rm=0.02:gm=0.01:bm=0.03:rh=0.06:gh=0.03:bh=-0.02",
        "vignette": "PI/7",
    },
    "Emotional": {
        "description": "Soft contrast, natural skin tones and warmer highlights",
        "eq": "contrast=1.03:brightness=0.01:saturation=0.96:gamma=1.03",
        "colorbalance": "rs=0.02:gs=0.01:bs=-0.02:rm=0.03:gm=0.01:bm=-0.02:rh=0.05:gh=0.02:bh=-0.03",
        "vignette": None,
    },
    "Romance": {
        "description": "Warm golden highlights, gentle contrast, flattering skin tones",
        "eq": "contrast=1.02:brightness=0.02:saturation=1.04:gamma=1.04",
        "colorbalance": "rs=0.03:gs=0.01:bs=-0.02:rm=0.04:gm=0.01:bm=-0.02:rh=0.06:gh=0.02:bh=-0.03",
        "vignette": None,
    },
    "Adventure": {
        "description": "Vibrant natural contrast with crisp highlights",
        "eq": "contrast=1.09:brightness=0.01:saturation=1.10:gamma=1.0",
        "colorbalance": "rs=-0.02:gs=0.01:bs=0.02:rm=0.01:gm=0.0:bm=0.0:rh=0.04:gh=0.02:bh=-0.02",
        "vignette": None,
    },
    "Sci-fi": {
        "description": "Clean cyan shadows and crisp neutral highlights",
        "eq": "contrast=1.12:brightness=-0.01:saturation=0.95:gamma=0.98",
        "colorbalance": "rs=-0.06:gs=0.02:bs=0.08:rm=-0.02:gm=0.01:bm=0.04:rh=0.01:gh=0.03:bh=0.04",
        "vignette": "PI/7",
    },
    "Comedy": {
        "description": "Bright, clean, natural warmth",
        "eq": "contrast=1.04:brightness=0.03:saturation=1.08:gamma=1.02",
        "colorbalance": "rs=0.01:gs=0.01:bs=-0.01:rm=0.02:gm=0.01:bm=-0.01:rh=0.03:gh=0.02:bh=-0.01",
        "vignette": None,
    },
    "Documentary": {
        "description": "Neutral, faithful color with clean contrast",
        "eq": "contrast=1.05:brightness=0.0:saturation=0.94:gamma=1.0",
        "colorbalance": "rs=0.0:gs=0.0:bs=0.0:rm=0.0:gm=0.0:bm=0.0:rh=0.01:gh=0.01:bh=0.0",
        "vignette": None,
    },
    "Historical": {
        "description": "Warm sepia-tinted highlights and grounded shadows",
        "eq": "contrast=1.07:brightness=-0.01:saturation=0.88:gamma=0.98",
        "colorbalance": "rs=0.02:gs=0.01:bs=-0.03:rm=0.03:gm=0.01:bm=-0.02:rh=0.05:gh=0.03:bh=-0.04",
        "vignette": "PI/6",
    },
    "Moral stories": {
        "description": "Warm storybook clarity with balanced natural skin tones",
        "eq": "contrast=1.04:brightness=0.02:saturation=1.02:gamma=1.02",
        "colorbalance": "rs=0.01:gs=0.01:bs=-0.01:rm=0.02:gm=0.01:bm=-0.01:rh=0.04:gh=0.02:bh=-0.02",
        "vignette": None,
    },
    "Mythological fiction": {
        "description": "Epic golden highlights with deep atmospheric shadows",
        "eq": "contrast=1.11:brightness=0.0:saturation=1.12:gamma=0.99",
        "colorbalance": "rs=0.01:gs=0.0:bs=-0.02:rm=0.03:gm=0.01:bm=-0.02:rh=0.07:gh=0.04:bh=-0.04",
        "vignette": "PI/6",
    },
}

PROJECT_SUBDIRS = [
    "01_STORY",
    "02_SCREENPLAY",
    "03_CHARACTERS",
    "04_ENVIRONMENTS",
    "05_STORYBOARD",
    "06_FLOW_PROMPTS",
    "07_GENERATED_CLIPS",
    "08_AUDIO",
    "09_SUBTITLES",
    "10_TIMELINE",
    "11_PREVIEWS",
    "12_FINAL_EXPORT",
]

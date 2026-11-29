"""Manages editable per-story project folder structure (01_STORY .. 12_FINAL_EXPORT)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

from app.config import PROJECTS_DIR, PROJECT_SUBDIRS


def slugify(text: str, max_len: int = 48) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip()).strip("_").lower()
    if not cleaned:
        cleaned = "untitled_story"
    return cleaned[:max_len].strip("_") or "untitled_story"


class ProjectWorkspace:
    """Provides deterministic read/write paths for every editable project asset."""

    def __init__(self, project_dir: Path | str) -> None:
        self.root = Path(project_dir)
        self.ensure_layout()

    @classmethod
    def create_for_story(cls, slug: str, projects_root: Path | None = None) -> "ProjectWorkspace":
        base = projects_root or PROJECTS_DIR
        base.mkdir(parents=True, exist_ok=True)
        candidate = base / slug
        idx = 2
        while candidate.exists() and any(candidate.iterdir()):
            candidate = base / f"{slug}_{idx}"
            idx += 1
        return cls(candidate)

    def ensure_layout(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        for sub in PROJECT_SUBDIRS:
            (self.root / sub).mkdir(parents=True, exist_ok=True)

    def subdir(self, name: str) -> Path:
        p = self.root / name
        p.mkdir(parents=True, exist_ok=True)
        return p

    def write_json(self, subdir_name: str, filename: str, data: Any) -> Path:
        path = self.subdir(subdir_name) / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    def read_json(self, subdir_name: str, filename: str) -> Any | None:
        path = self.root / subdir_name / filename
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def copy_asset(self, src_path: Path | str, subdir_name: str, dest_name: str | None = None) -> Path:
        src = Path(src_path)
        if not src.exists():
            raise FileNotFoundError(f"Asset not found: {src}")
        dest = self.subdir(subdir_name) / (dest_name or src.name)
        if src.resolve() != dest.resolve():
            shutil.copy2(src, dest)
        return dest

    def summary(self) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for sub in PROJECT_SUBDIRS:
            p = self.root / sub
            if p.exists():
                out[sub] = sorted(str(f.relative_to(self.root)) for f in p.rglob("*") if f.is_file())
            else:
                out[sub] = []
        return out

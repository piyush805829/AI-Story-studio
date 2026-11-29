"""SQLite database manager tracking all production stages and supporting crash/disconnect recovery."""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from app.config import DEFAULT_DB_PATH
from app.models import utc_now_iso


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS stories (
    story_id TEXT PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    genre TEXT NOT NULL,
    language TEXT NOT NULL,
    video_format TEXT NOT NULL,
    aspect_ratio TEXT NOT NULL,
    target_duration_seconds INTEGER NOT NULL,
    visual_style TEXT NOT NULL,
    credit_budget REAL NOT NULL DEFAULT 100.0,
    credits_spent REAL NOT NULL DEFAULT 0.0,
    flow_model TEXT NOT NULL DEFAULT 'Omni 1.2 Flash',
    caption_style TEXT NOT NULL DEFAULT 'Storytelling captions',
    stage TEXT NOT NULL DEFAULT 'created',
    project_dir TEXT NOT NULL,
    request_json TEXT NOT NULL,
    concept_json TEXT,
    screenplay_json TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS characters (
    character_id TEXT NOT NULL,
    story_id TEXT NOT NULL,
    name TEXT NOT NULL,
    tts_voice_id TEXT NOT NULL,
    approved INTEGER NOT NULL DEFAULT 0,
    profile_json TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (story_id, character_id),
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS locations (
    location_id TEXT NOT NULL,
    story_id TEXT NOT NULL,
    name TEXT NOT NULL,
    approved INTEGER NOT NULL DEFAULT 0,
    profile_json TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (story_id, location_id),
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS scenes (
    story_id TEXT NOT NULL,
    scene_number INTEGER NOT NULL,
    scene_title TEXT NOT NULL,
    location_id TEXT NOT NULL,
    estimated_duration REAL NOT NULL,
    scene_json TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (story_id, scene_number),
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS shots (
    story_id TEXT NOT NULL,
    shot_id TEXT NOT NULL,
    scene_number INTEGER NOT NULL,
    shot_number INTEGER NOT NULL,
    estimated_duration REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'planned',
    shot_json TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (story_id, shot_id),
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS prompts (
    prompt_id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    shot_id TEXT NOT NULL,
    prompt_type TEXT NOT NULL,
    model_name TEXT NOT NULL,
    prompt_text TEXT NOT NULL,
    ingredients_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS generations (
    generation_id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    shot_id TEXT NOT NULL,
    job_type TEXT NOT NULL,
    prompt_id TEXT,
    model_name TEXT NOT NULL,
    attempt INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 2,
    estimated_credits REAL,
    actual_credits REAL,
    status TEXT NOT NULL DEFAULT 'queued',
    output_path TEXT,
    error_message TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS audio_assets (
    audio_id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    track TEXT NOT NULL,
    shot_id TEXT,
    scene_number INTEGER,
    speaker_id TEXT,
    tts_engine TEXT,
    voice_id TEXT,
    start_time REAL NOT NULL,
    end_time REAL NOT NULL,
    duration REAL NOT NULL,
    file_path TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS video_assets (
    asset_id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    shot_id TEXT NOT NULL,
    generation_id TEXT,
    file_path TEXT NOT NULL,
    duration REAL NOT NULL,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    fps REAL NOT NULL,
    codec TEXT NOT NULL,
    is_valid INTEGER NOT NULL DEFAULT 1,
    is_active INTEGER NOT NULL DEFAULT 1,
    validation_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS timeline_elements (
    element_id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    track TEXT NOT NULL,
    shot_id TEXT,
    asset_path TEXT NOT NULL,
    start_time REAL NOT NULL,
    end_time REAL NOT NULL,
    duration REAL NOT NULL,
    source_in REAL NOT NULL DEFAULT 0.0,
    source_out REAL,
    volume REAL NOT NULL DEFAULT 1.0,
    transition TEXT NOT NULL DEFAULT 'cut',
    effects_json TEXT NOT NULL DEFAULT '[]',
    metadata_json TEXT NOT NULL DEFAULT '{}',
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS render_jobs (
    render_id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    preset_id TEXT NOT NULL,
    status TEXT NOT NULL,
    output_path TEXT,
    thumbnail_path TEXT,
    report_json TEXT,
    error_message TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS qc_reports (
    qc_id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    passed INTEGER NOT NULL,
    report_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS episodes (
    story_id TEXT NOT NULL,
    episode_id TEXT NOT NULL,
    episode_number INTEGER NOT NULL,
    episode_title TEXT NOT NULL,
    start_scene INTEGER NOT NULL,
    end_scene INTEGER NOT NULL,
    estimated_duration REAL NOT NULL,
    episode_json TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (story_id, episode_id),
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS platform_exports (
    export_id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    platform TEXT NOT NULL,
    episode_id TEXT NOT NULL,
    episode_number INTEGER,
    status TEXT NOT NULL DEFAULT 'pending',
    runtime REAL NOT NULL DEFAULT 0.0,
    aspect_ratio TEXT NOT NULL,
    resolution TEXT NOT NULL,
    fps INTEGER NOT NULL DEFAULT 30,
    file_path TEXT,
    thumbnail_path TEXT,
    subtitle_path TEXT,
    publishing_json TEXT,
    errors_json TEXT NOT NULL DEFAULT '[]',
    warnings_json TEXT NOT NULL DEFAULT '[]',
    needs_rebuild INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS shot_dependencies (
    story_id TEXT NOT NULL,
    shot_id TEXT NOT NULL,
    export_id TEXT NOT NULL,
    platform TEXT NOT NULL,
    episode_id TEXT NOT NULL,
    PRIMARY KEY (story_id, shot_id, export_id),
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS continuity_reports (
    continuity_id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    passed INTEGER NOT NULL,
    report_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS voice_bible (
    story_id TEXT NOT NULL,
    character_id TEXT NOT NULL,
    character_name TEXT NOT NULL,
    role_type TEXT NOT NULL DEFAULT 'supporting',
    provider TEXT NOT NULL DEFAULT 'cartesia',
    model_id TEXT NOT NULL DEFAULT 'sonic-3.6',
    voice_id TEXT NOT NULL DEFAULT '',
    voice_name TEXT NOT NULL DEFAULT '',
    language TEXT NOT NULL DEFAULT 'hi',
    speaking_style TEXT NOT NULL DEFAULT '',
    default_speed REAL NOT NULL DEFAULT 1.0,
    default_volume REAL NOT NULL DEFAULT 1.0,
    default_emotion TEXT NOT NULL DEFAULT 'Neutral',
    pronunciation_notes TEXT NOT NULL DEFAULT '',
    sample_audio_path TEXT,
    approved INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (story_id, character_id),
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS voice_auditions (
    audition_id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    character_id TEXT NOT NULL,
    role_type TEXT NOT NULL,
    provider TEXT NOT NULL,
    model_id TEXT NOT NULL,
    voice_id TEXT NOT NULL,
    voice_name TEXT NOT NULL,
    language TEXT NOT NULL,
    speed REAL NOT NULL DEFAULT 1.0,
    volume REAL NOT NULL DEFAULT 1.0,
    emotion TEXT NOT NULL DEFAULT 'Suspense',
    test_script TEXT NOT NULL,
    audio_path TEXT NOT NULL,
    duration REAL NOT NULL DEFAULT 0.0,
    char_count INTEGER NOT NULL DEFAULT 0,
    approved INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS pronunciation_dictionary (
    entry_id TEXT NOT NULL,
    story_id TEXT NOT NULL,
    original_word TEXT NOT NULL,
    spoken_pronunciation TEXT NOT NULL,
    pronunciation_notes TEXT NOT NULL DEFAULT '',
    language TEXT NOT NULL DEFAULT 'hi',
    scope TEXT NOT NULL DEFAULT 'global',
    case_sensitive INTEGER NOT NULL DEFAULT 0,
    cartesia_dict_id TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (story_id, entry_id),
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS speech_lines (
    line_id TEXT NOT NULL,
    story_id TEXT NOT NULL,
    scene_number INTEGER NOT NULL,
    shot_id TEXT NOT NULL,
    track TEXT NOT NULL,
    character_id TEXT NOT NULL,
    original_text TEXT NOT NULL,
    spoken_text TEXT NOT NULL,
    emotion_direction TEXT NOT NULL DEFAULT 'Neutral',
    speed REAL NOT NULL DEFAULT 1.0,
    volume REAL NOT NULL DEFAULT 1.0,
    pronunciation_override TEXT NOT NULL DEFAULT '',
    provider TEXT NOT NULL DEFAULT 'cartesia',
    model_id TEXT NOT NULL DEFAULT 'sonic-3.6',
    voice_id TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    audio_path TEXT,
    prev_audio_path TEXT,
    duration REAL NOT NULL DEFAULT 0.0,
    whisper_transcript TEXT,
    asr_similarity REAL,
    asr_flagged INTEGER NOT NULL DEFAULT 0,
    char_count INTEGER NOT NULL DEFAULT 0,
    estimated_credits REAL NOT NULL DEFAULT 0.0,
    error_message TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (story_id, line_id),
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS tts_usage_log (
    usage_id TEXT PRIMARY KEY,
    story_id TEXT NOT NULL,
    credential_label TEXT NOT NULL DEFAULT 'default',
    provider TEXT NOT NULL,
    model_id TEXT NOT NULL,
    voice_id TEXT NOT NULL,
    line_id TEXT,
    char_count INTEGER NOT NULL DEFAULT 0,
    estimated_credits REAL NOT NULL DEFAULT 0.0,
    actual_credits REAL,
    purpose TEXT NOT NULL DEFAULT 'line_generation',
    created_at TEXT NOT NULL,
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS voice_credit_limits (
    story_id TEXT PRIMARY KEY,
    credit_limit REAL NOT NULL DEFAULT 25000.0,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (story_id) REFERENCES stories(story_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_generations_story_status ON generations(story_id, status);
CREATE INDEX IF NOT EXISTS idx_shots_story_status ON shots(story_id, status);
CREATE INDEX IF NOT EXISTS idx_video_assets_story_shot ON video_assets(story_id, shot_id, is_active);
CREATE INDEX IF NOT EXISTS idx_platform_exports_story ON platform_exports(story_id, platform);
CREATE INDEX IF NOT EXISTS idx_shot_deps_story_shot ON shot_dependencies(story_id, shot_id);
CREATE INDEX IF NOT EXISTS idx_speech_lines_story ON speech_lines(story_id, scene_number, shot_id);
CREATE INDEX IF NOT EXISTS idx_tts_usage_story ON tts_usage_log(story_id, created_at);
"""


class StudioDatabase:
    """SQLite repository for all AI Story Studio state and recovery operations."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)

    # ------------------------------------------------------------------
    # Stories
    # ------------------------------------------------------------------
    def create_story(
        self,
        *,
        story_id: str,
        slug: str,
        title: str,
        genre: str,
        language: str,
        video_format: str,
        aspect_ratio: str,
        target_duration_seconds: int,
        visual_style: str,
        credit_budget: float,
        flow_model: str,
        caption_style: str,
        project_dir: str,
        request_data: dict[str, Any],
    ) -> None:
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO stories (
                    story_id, slug, title, genre, language, video_format, aspect_ratio,
                    target_duration_seconds, visual_style, credit_budget, credits_spent,
                    flow_model, caption_style, stage, project_dir, request_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0.0, ?, ?, 'created', ?, ?, ?, ?)
                """,
                (
                    story_id,
                    slug,
                    title,
                    genre,
                    language,
                    video_format,
                    aspect_ratio,
                    target_duration_seconds,
                    visual_style,
                    credit_budget,
                    flow_model,
                    caption_style,
                    project_dir,
                    json.dumps(request_data, ensure_ascii=False),
                    now,
                    now,
                ),
            )

    def get_story(self, story_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM stories WHERE story_id = ?", (story_id,)).fetchone()
            return dict(row) if row else None

    def get_story_by_slug(self, slug: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM stories WHERE slug = ?", (slug,)).fetchone()
            return dict(row) if row else None

    def list_stories(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM stories ORDER BY updated_at DESC").fetchall()
            return [dict(r) for r in rows]

    def delete_story(self, story_id: str) -> bool:
        with self.connect() as conn:
            cur = conn.execute("DELETE FROM stories WHERE story_id = ?", (story_id,))
            return cur.rowcount > 0

    def update_story_stage(
        self,
        story_id: str,
        stage: str,
        *,
        title: str | None = None,
        concept_data: dict[str, Any] | None = None,
        screenplay_data: dict[str, Any] | None = None,
    ) -> None:
        now = utc_now_iso()
        sets = ["stage = ?", "updated_at = ?"]
        params: list[Any] = [stage, now]
        if title is not None:
            sets.append("title = ?")
            params.append(title)
        if concept_data is not None:
            sets.append("concept_json = ?")
            params.append(json.dumps(concept_data, ensure_ascii=False))
        if screenplay_data is not None:
            sets.append("screenplay_json = ?")
            params.append(json.dumps(screenplay_data, ensure_ascii=False))
        params.append(story_id)
        with self.connect() as conn:
            conn.execute(f"UPDATE stories SET {', '.join(sets)} WHERE story_id = ?", params)

    def add_credits_spent(self, story_id: str, delta: float) -> float:
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                "UPDATE stories SET credits_spent = credits_spent + ?, updated_at = ? WHERE story_id = ?",
                (delta, now, story_id),
            )
            row = conn.execute(
                "SELECT credits_spent FROM stories WHERE story_id = ?", (story_id,)
            ).fetchone()
            return float(row["credits_spent"]) if row else 0.0

    # ------------------------------------------------------------------
    # Characters & Locations
    # ------------------------------------------------------------------
    def upsert_characters(self, story_id: str, characters: list[dict[str, Any]]) -> None:
        now = utc_now_iso()
        with self.connect() as conn:
            for ch in characters:
                approved = 1 if ch.get("reference_views", {}).get("approved") else 0
                conn.execute(
                    """
                    INSERT INTO characters (character_id, story_id, name, tts_voice_id, approved, profile_json, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(story_id, character_id) DO UPDATE SET
                        name = excluded.name,
                        tts_voice_id = excluded.tts_voice_id,
                        approved = excluded.approved,
                        profile_json = excluded.profile_json,
                        updated_at = excluded.updated_at
                    """,
                    (
                        ch["character_id"],
                        story_id,
                        ch["name"],
                        ch.get("tts_voice_id", "am_michael"),
                        approved,
                        json.dumps(ch, ensure_ascii=False),
                        now,
                    ),
                )

    def get_characters(self, story_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT profile_json FROM characters WHERE story_id = ? ORDER BY character_id",
                (story_id,),
            ).fetchall()
            return [json.loads(r["profile_json"]) for r in rows]

    def upsert_locations(self, story_id: str, locations: list[dict[str, Any]]) -> None:
        now = utc_now_iso()
        with self.connect() as conn:
            for loc in locations:
                approved = 1 if loc.get("approved") else 0
                conn.execute(
                    """
                    INSERT INTO locations (location_id, story_id, name, approved, profile_json, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(story_id, location_id) DO UPDATE SET
                        name = excluded.name,
                        approved = excluded.approved,
                        profile_json = excluded.profile_json,
                        updated_at = excluded.updated_at
                    """,
                    (
                        loc["location_id"],
                        story_id,
                        loc["name"],
                        approved,
                        json.dumps(loc, ensure_ascii=False),
                        now,
                    ),
                )

    def get_locations(self, story_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT profile_json FROM locations WHERE story_id = ? ORDER BY location_id",
                (story_id,),
            ).fetchall()
            return [json.loads(r["profile_json"]) for r in rows]

    # ------------------------------------------------------------------
    # Scenes, Shots, Prompts
    # ------------------------------------------------------------------
    def save_scenes(self, story_id: str, scenes: list[dict[str, Any]]) -> None:
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute("DELETE FROM scenes WHERE story_id = ?", (story_id,))
            for sc in scenes:
                conn.execute(
                    """
                    INSERT INTO scenes (story_id, scene_number, scene_title, location_id, estimated_duration, scene_json, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        story_id,
                        sc["scene_number"],
                        sc["scene_title"],
                        sc["location_id"],
                        sc["estimated_duration"],
                        json.dumps(sc, ensure_ascii=False),
                        now,
                    ),
                )

    def get_scenes(self, story_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT scene_json FROM scenes WHERE story_id = ? ORDER BY scene_number",
                (story_id,),
            ).fetchall()
            return [json.loads(r["scene_json"]) for r in rows]

    def upsert_shots(self, story_id: str, shots: list[dict[str, Any]]) -> None:
        now = utc_now_iso()
        with self.connect() as conn:
            for sh in shots:
                conn.execute(
                    """
                    INSERT INTO shots (story_id, shot_id, scene_number, shot_number, estimated_duration, status, shot_json, updated_at)
                    VALUES (?, ?, ?, ?, ?, COALESCE(?, 'planned'), ?, ?)
                    ON CONFLICT(story_id, shot_id) DO UPDATE SET
                        scene_number = excluded.scene_number,
                        shot_number = excluded.shot_number,
                        estimated_duration = excluded.estimated_duration,
                        shot_json = excluded.shot_json,
                        updated_at = excluded.updated_at
                    """,
                    (
                        story_id,
                        sh["shot_id"],
                        sh["scene_number"],
                        sh["shot_number"],
                        sh["estimated_duration"],
                        sh.get("status", "planned"),
                        json.dumps(sh, ensure_ascii=False),
                        now,
                    ),
                )

    def get_shots(self, story_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT status, shot_json FROM shots WHERE story_id = ? ORDER BY scene_number, shot_number",
                (story_id,),
            ).fetchall()
            result = []
            for r in rows:
                data = json.loads(r["shot_json"])
                data["db_status"] = r["status"]
                result.append(data)
            return result

    def set_shot_status(self, story_id: str, shot_id: str, status: str) -> None:
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                "UPDATE shots SET status = ?, updated_at = ? WHERE story_id = ? AND shot_id = ?",
                (status, now, story_id, shot_id),
            )

    def record_prompt(
        self,
        *,
        story_id: str,
        shot_id: str,
        prompt_type: str,
        model_name: str,
        prompt_text: str,
        ingredients: list[str] | None = None,
    ) -> str:
        prompt_id = f"prm_{uuid.uuid4().hex[:12]}"
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO prompts (prompt_id, story_id, shot_id, prompt_type, model_name, prompt_text, ingredients_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    prompt_id,
                    story_id,
                    shot_id,
                    prompt_type,
                    model_name,
                    prompt_text,
                    json.dumps(ingredients or [], ensure_ascii=False),
                    utc_now_iso(),
                ),
            )
        return prompt_id

    # ------------------------------------------------------------------
    # Generations & Recovery
    # ------------------------------------------------------------------
    def enqueue_generation(
        self,
        *,
        story_id: str,
        shot_id: str,
        job_type: str,
        model_name: str,
        prompt_id: str | None = None,
        max_attempts: int = 2,
        estimated_credits: float | None = None,
        metadata: dict[str, Any] | None = None,
        generation_id: str | None = None,
    ) -> str:
        gen_id = generation_id or f"gen_{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO generations (
                    generation_id, story_id, shot_id, job_type, prompt_id, model_name,
                    attempt, max_attempts, estimated_credits, status, metadata_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?, 'queued', ?, ?, ?)
                """,
                (
                    gen_id,
                    story_id,
                    shot_id,
                    job_type,
                    prompt_id,
                    model_name,
                    max_attempts,
                    estimated_credits,
                    json.dumps(metadata or {}, ensure_ascii=False),
                    now,
                    now,
                ),
            )
        return gen_id

    def get_generations(self, story_id: str, *, job_type: str | None = None) -> list[dict[str, Any]]:
        with self.connect() as conn:
            if job_type:
                rows = conn.execute(
                    "SELECT * FROM generations WHERE story_id = ? AND job_type = ? ORDER BY created_at",
                    (story_id, job_type),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM generations WHERE story_id = ? ORDER BY created_at",
                    (story_id,),
                ).fetchall()
            return [dict(r) for r in rows]

    def get_generation(self, generation_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM generations WHERE generation_id = ?", (generation_id,)
            ).fetchone()
            return dict(row) if row else None

    def get_completed_generation_for_shot(
        self, story_id: str, shot_id: str, job_type: str = "video_clip"
    ) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM generations
                WHERE story_id = ? AND shot_id = ? AND job_type = ? AND status = 'completed'
                ORDER BY updated_at DESC LIMIT 1
                """,
                (story_id, shot_id, job_type),
            ).fetchone()
            return dict(row) if row else None

    def update_generation(
        self,
        generation_id: str,
        *,
        status: str | None = None,
        attempt: int | None = None,
        output_path: str | None = None,
        actual_credits: float | None = None,
        estimated_credits: float | None = None,
        error_message: str | None = None,
    ) -> None:
        sets = ["updated_at = ?"]
        params: list[Any] = [utc_now_iso()]
        if status is not None:
            sets.append("status = ?")
            params.append(status)
        if attempt is not None:
            sets.append("attempt = ?")
            params.append(attempt)
        if output_path is not None:
            sets.append("output_path = ?")
            params.append(output_path)
        if actual_credits is not None:
            sets.append("actual_credits = ?")
            params.append(actual_credits)
        if estimated_credits is not None:
            sets.append("estimated_credits = ?")
            params.append(estimated_credits)
        if error_message is not None:
            sets.append("error_message = ?")
            params.append(error_message)
        params.append(generation_id)
        with self.connect() as conn:
            conn.execute(f"UPDATE generations SET {', '.join(sets)} WHERE generation_id = ?", params)

    def recover_interrupted_jobs(self, story_id: str) -> dict[str, int]:
        """Reset interrupted in_progress or paused_login jobs back to queued without touching completed work."""
        now = utc_now_iso()
        with self.connect() as conn:
            cur = conn.execute(
                """
                UPDATE generations
                SET status = 'queued', error_message = COALESCE(error_message, 'Recovered after interruption'), updated_at = ?
                WHERE story_id = ? AND status IN ('in_progress', 'paused_login', 'paused_budget')
                """,
                (now, story_id),
            )
            recovered = cur.rowcount
            completed = conn.execute(
                "SELECT COUNT(*) AS c FROM generations WHERE story_id = ? AND status = 'completed'",
                (story_id,),
            ).fetchone()["c"]
            queued = conn.execute(
                "SELECT COUNT(*) AS c FROM generations WHERE story_id = ? AND status = 'queued'",
                (story_id,),
            ).fetchone()["c"]
            return {"recovered": recovered, "completed_preserved": completed, "queued_total": queued}

    # ------------------------------------------------------------------
    # Video & Audio Assets
    # ------------------------------------------------------------------
    def save_video_asset(
        self,
        *,
        story_id: str,
        shot_id: str,
        file_path: str,
        duration: float,
        width: int,
        height: int,
        fps: float,
        codec: str,
        is_valid: bool,
        generation_id: str | None = None,
        validation_data: dict[str, Any] | None = None,
        deactivate_previous: bool = True,
    ) -> str:
        asset_id = f"vid_{uuid.uuid4().hex[:12]}"
        with self.connect() as conn:
            if deactivate_previous:
                conn.execute(
                    "UPDATE video_assets SET is_active = 0 WHERE story_id = ? AND shot_id = ?",
                    (story_id, shot_id),
                )
            conn.execute(
                """
                INSERT INTO video_assets (
                    asset_id, story_id, shot_id, generation_id, file_path, duration,
                    width, height, fps, codec, is_valid, is_active, validation_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    asset_id,
                    story_id,
                    shot_id,
                    generation_id,
                    file_path,
                    duration,
                    width,
                    height,
                    fps,
                    codec,
                    1 if is_valid else 0,
                    json.dumps(validation_data or {}, ensure_ascii=False),
                    utc_now_iso(),
                ),
            )
        return asset_id

    def get_active_video_assets(self, story_id: str) -> dict[str, dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM video_assets WHERE story_id = ? AND is_active = 1",
                (story_id,),
            ).fetchall()
            return {r["shot_id"]: dict(r) for r in rows}

    def replace_audio_assets(self, story_id: str, assets: list[dict[str, Any]]) -> None:
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute("DELETE FROM audio_assets WHERE story_id = ?", (story_id,))
            for a in assets:
                conn.execute(
                    """
                    INSERT INTO audio_assets (
                        audio_id, story_id, track, shot_id, scene_number, speaker_id,
                        tts_engine, voice_id, start_time, end_time, duration, file_path,
                        metadata_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        a.get("audio_id") or f"aud_{uuid.uuid4().hex[:12]}",
                        story_id,
                        a["track"],
                        a.get("shot_id"),
                        a.get("scene_number"),
                        a.get("speaker_id"),
                        a.get("tts_engine"),
                        a.get("voice_id"),
                        a["start_time"],
                        a["end_time"],
                        a["duration"],
                        a["file_path"],
                        json.dumps(a.get("metadata", {}), ensure_ascii=False),
                        now,
                    ),
                )

    def get_audio_assets(self, story_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM audio_assets WHERE story_id = ? ORDER BY start_time",
                (story_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Timeline, Render Jobs, QC
    # ------------------------------------------------------------------
    def replace_timeline_elements(self, story_id: str, elements: list[dict[str, Any]]) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM timeline_elements WHERE story_id = ?", (story_id,))
            for el in elements:
                conn.execute(
                    """
                    INSERT INTO timeline_elements (
                        element_id, story_id, track, shot_id, asset_path, start_time, end_time,
                        duration, source_in, source_out, volume, transition, effects_json, metadata_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        el["element_id"],
                        story_id,
                        el["track"],
                        el.get("shot_id"),
                        el["asset_path"],
                        el["start_time"],
                        el["end_time"],
                        el["duration"],
                        el.get("source_in", 0.0),
                        el.get("source_out"),
                        el.get("volume", 1.0),
                        el.get("transition", "cut"),
                        json.dumps(el.get("effects", []), ensure_ascii=False),
                        json.dumps(el.get("metadata", {}), ensure_ascii=False),
                    ),
                )

    def get_timeline_elements(self, story_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM timeline_elements WHERE story_id = ? ORDER BY track, start_time",
                (story_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def create_render_job(self, story_id: str, preset_id: str) -> str:
        render_id = f"rnd_{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO render_jobs (render_id, story_id, preset_id, status, created_at, updated_at)
                VALUES (?, ?, ?, 'running', ?, ?)
                """,
                (render_id, story_id, preset_id, now, now),
            )
        return render_id

    def update_render_job(
        self,
        render_id: str,
        *,
        status: str,
        output_path: str | None = None,
        thumbnail_path: str | None = None,
        report_data: dict[str, Any] | None = None,
        error_message: str | None = None,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE render_jobs
                SET status = ?, output_path = ?, thumbnail_path = ?, report_json = ?, error_message = ?, updated_at = ?
                WHERE render_id = ?
                """,
                (
                    status,
                    output_path,
                    thumbnail_path,
                    json.dumps(report_data, ensure_ascii=False) if report_data else None,
                    error_message,
                    utc_now_iso(),
                    render_id,
                ),
            )

    def get_render_jobs(self, story_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM render_jobs WHERE story_id = ? ORDER BY created_at DESC",
                (story_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def save_qc_report(self, story_id: str, passed: bool, report_data: dict[str, Any]) -> str:
        qc_id = f"qc_{uuid.uuid4().hex[:12]}"
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO qc_reports (qc_id, story_id, passed, report_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (qc_id, story_id, 1 if passed else 0, json.dumps(report_data, ensure_ascii=False), utc_now_iso()),
            )
        return qc_id

    def get_latest_qc_report(self, story_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM qc_reports WHERE story_id = ? ORDER BY created_at DESC LIMIT 1",
                (story_id,),
            ).fetchone()
            if not row:
                return None
            data = dict(row)
            data["report"] = json.loads(data["report_json"])
            return data

    # ------------------------------------------------------------------
    # Multi-Platform Episodes, Dependencies & Platform Exports
    # ------------------------------------------------------------------
    def save_episodes(self, story_id: str, episodes: list[dict[str, Any]]) -> None:
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute("DELETE FROM episodes WHERE story_id = ?", (story_id,))
            for ep in episodes:
                conn.execute(
                    """
                    INSERT INTO episodes (
                        story_id, episode_id, episode_number, episode_title,
                        start_scene, end_scene, estimated_duration, episode_json, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        story_id,
                        ep["episode_id"],
                        ep["episode_number"],
                        ep["episode_title"],
                        ep["start_scene"],
                        ep["end_scene"],
                        ep["estimated_duration"],
                        json.dumps(ep, ensure_ascii=False),
                        now,
                    ),
                )

    def get_episodes(self, story_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT episode_json FROM episodes WHERE story_id = ? ORDER BY episode_number",
                (story_id,),
            ).fetchall()
            return [json.loads(r["episode_json"]) for r in rows]

    def upsert_platform_export(self, record: dict[str, Any]) -> None:
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO platform_exports (
                    export_id, story_id, platform, episode_id, episode_number, status,
                    runtime, aspect_ratio, resolution, fps, file_path, thumbnail_path,
                    subtitle_path, publishing_json, errors_json, warnings_json, needs_rebuild, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(export_id) DO UPDATE SET
                    status = excluded.status,
                    runtime = excluded.runtime,
                    aspect_ratio = excluded.aspect_ratio,
                    resolution = excluded.resolution,
                    fps = excluded.fps,
                    file_path = excluded.file_path,
                    thumbnail_path = excluded.thumbnail_path,
                    subtitle_path = excluded.subtitle_path,
                    publishing_json = excluded.publishing_json,
                    errors_json = excluded.errors_json,
                    warnings_json = excluded.warnings_json,
                    needs_rebuild = excluded.needs_rebuild,
                    updated_at = excluded.updated_at
                """,
                (
                    record["export_id"],
                    record["story_id"],
                    record["platform"],
                    record["episode_id"],
                    record.get("episode_number"),
                    record.get("status", "pending"),
                    record.get("runtime", 0.0),
                    record.get("aspect_ratio", "9:16"),
                    record.get("resolution", "1080x1920"),
                    record.get("fps", 30),
                    record.get("file_path"),
                    record.get("thumbnail_path"),
                    record.get("subtitle_path"),
                    json.dumps(record.get("publishing_metadata"), ensure_ascii=False)
                    if record.get("publishing_metadata")
                    else None,
                    json.dumps(record.get("errors", []), ensure_ascii=False),
                    json.dumps(record.get("warnings", []), ensure_ascii=False),
                    1 if record.get("needs_rebuild") else 0,
                    now,
                ),
            )
            deps = record.get("depends_on_shots", [])
            conn.execute(
                "DELETE FROM shot_dependencies WHERE story_id = ? AND export_id = ?",
                (record["story_id"], record["export_id"]),
            )
            for shot_id in deps:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO shot_dependencies (story_id, shot_id, export_id, platform, episode_id)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (record["story_id"], shot_id, record["export_id"], record["platform"], record["episode_id"]),
                )

    def get_platform_exports(
        self, story_id: str, *, platform: str | None = None
    ) -> list[dict[str, Any]]:
        with self.connect() as conn:
            if platform:
                rows = conn.execute(
                    "SELECT * FROM platform_exports WHERE story_id = ? AND platform = ? ORDER BY COALESCE(episode_number, 999), export_id",
                    (story_id, platform),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM platform_exports WHERE story_id = ? ORDER BY platform, COALESCE(episode_number, 999), export_id",
                    (story_id,),
                ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                d["errors"] = json.loads(d.pop("errors_json") or "[]")
                d["warnings"] = json.loads(d.pop("warnings_json") or "[]")
                pub = d.pop("publishing_json", None)
                d["publishing_metadata"] = json.loads(pub) if pub else None
                d["needs_rebuild"] = bool(d["needs_rebuild"])
                dep_rows = conn.execute(
                    "SELECT shot_id FROM shot_dependencies WHERE story_id = ? AND export_id = ?",
                    (story_id, d["export_id"]),
                ).fetchall()
                d["depends_on_shots"] = [dr["shot_id"] for dr in dep_rows]
                out.append(d)
            return out

    def mark_affected_exports_stale(self, story_id: str, shot_id: str) -> list[str]:
        """When a source shot changes, mark ONLY exports depending on that shot as needing rebuild."""
        now = utc_now_iso()
        with self.connect() as conn:
            dep_rows = conn.execute(
                "SELECT export_id FROM shot_dependencies WHERE story_id = ? AND shot_id = ?",
                (story_id, shot_id),
            ).fetchall()
            affected = [r["export_id"] for r in dep_rows]
            for eid in affected:
                conn.execute(
                    "UPDATE platform_exports SET needs_rebuild = 1, updated_at = ? WHERE export_id = ?",
                    (now, eid),
                )
            return affected

    def save_continuity_report(self, story_id: str, passed: bool, report_data: dict[str, Any]) -> str:
        cid = f"cnt_{uuid.uuid4().hex[:12]}"
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO continuity_reports (continuity_id, story_id, passed, report_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (cid, story_id, 1 if passed else 0, json.dumps(report_data, ensure_ascii=False), utc_now_iso()),
            )
        return cid

    def get_latest_continuity_report(self, story_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM continuity_reports WHERE story_id = ? ORDER BY created_at DESC LIMIT 1",
                (story_id,),
            ).fetchone()
            if not row:
                return None
            data = dict(row)
            data["report"] = json.loads(data["report_json"])
            return data

    # ------------------------------------------------------------------
    # Voice Bible, Auditions, Pronunciation Dict, Speech Lines & Cost
    # ------------------------------------------------------------------
    def upsert_voice_bible_entry(self, entry: dict[str, Any]) -> None:
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO voice_bible (
                    story_id, character_id, character_name, role_type, provider, model_id,
                    voice_id, voice_name, language, speaking_style, default_speed,
                    default_volume, default_emotion, pronunciation_notes, sample_audio_path,
                    approved, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(story_id, character_id) DO UPDATE SET
                    character_name = excluded.character_name,
                    role_type = excluded.role_type,
                    provider = excluded.provider,
                    model_id = excluded.model_id,
                    voice_id = excluded.voice_id,
                    voice_name = excluded.voice_name,
                    language = excluded.language,
                    speaking_style = excluded.speaking_style,
                    default_speed = excluded.default_speed,
                    default_volume = excluded.default_volume,
                    default_emotion = excluded.default_emotion,
                    pronunciation_notes = excluded.pronunciation_notes,
                    sample_audio_path = COALESCE(excluded.sample_audio_path, voice_bible.sample_audio_path),
                    approved = excluded.approved,
                    updated_at = excluded.updated_at
                """,
                (
                    entry["story_id"],
                    entry["character_id"],
                    entry["character_name"],
                    entry.get("role_type", "supporting"),
                    entry.get("provider", "cartesia"),
                    entry.get("model_id", "sonic-3.6"),
                    entry.get("voice_id", ""),
                    entry.get("voice_name", ""),
                    entry.get("language", "hi"),
                    entry.get("speaking_style", ""),
                    float(entry.get("default_speed", 1.0)),
                    float(entry.get("default_volume", 1.0)),
                    entry.get("default_emotion", "Neutral"),
                    entry.get("pronunciation_notes", ""),
                    entry.get("sample_audio_path"),
                    1 if entry.get("approved") else 0,
                    now,
                ),
            )

    def get_voice_bible(self, story_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM voice_bible WHERE story_id = ? ORDER BY CASE role_type WHEN 'narrator' THEN 0 WHEN 'protagonist' THEN 1 WHEN 'antagonist' THEN 2 ELSE 3 END, character_id",
                (story_id,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["approved"] = bool(d["approved"])
                out.append(d)
            return out

    def save_voice_audition(self, item: dict[str, Any]) -> str:
        aid = item.get("audition_id") or f"aud_{uuid.uuid4().hex[:10]}"
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO voice_auditions (
                    audition_id, story_id, character_id, role_type, provider, model_id,
                    voice_id, voice_name, language, speed, volume, emotion, test_script,
                    audio_path, duration, char_count, approved, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    aid,
                    item["story_id"],
                    item["character_id"],
                    item["role_type"],
                    item["provider"],
                    item["model_id"],
                    item["voice_id"],
                    item["voice_name"],
                    item["language"],
                    float(item.get("speed", 1.0)),
                    float(item.get("volume", 1.0)),
                    item.get("emotion", "Suspense"),
                    item["test_script"],
                    item["audio_path"],
                    float(item.get("duration", 0.0)),
                    int(item.get("char_count", 0)),
                    1 if item.get("approved") else 0,
                    utc_now_iso(),
                ),
            )
        return aid

    def get_voice_auditions(self, story_id: str, *, character_id: str | None = None) -> list[dict[str, Any]]:
        with self.connect() as conn:
            if character_id:
                rows = conn.execute(
                    "SELECT * FROM voice_auditions WHERE story_id = ? AND character_id = ? ORDER BY created_at DESC",
                    (story_id, character_id),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM voice_auditions WHERE story_id = ? ORDER BY character_id, created_at DESC",
                    (story_id,),
                ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["approved"] = bool(d["approved"])
                out.append(d)
            return out

    def mark_audition_approved(self, story_id: str, audition_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM voice_auditions WHERE story_id = ? AND audition_id = ?",
                (story_id, audition_id),
            ).fetchone()
            if not row:
                return None
            aud = dict(row)
            conn.execute(
                "UPDATE voice_auditions SET approved = 0 WHERE story_id = ? AND character_id = ?",
                (story_id, aud["character_id"]),
            )
            conn.execute(
                "UPDATE voice_auditions SET approved = 1 WHERE audition_id = ?",
                (audition_id,),
            )
            return aud

    def upsert_pronunciation_entry(
        self,
        *,
        story_id: str,
        entry_id: str,
        original_word: str,
        spoken_pronunciation: str,
        pronunciation_notes: str = "",
        language: str = "hi",
        scope: str = "global",
        case_sensitive: bool = False,
    ) -> None:
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO pronunciation_dictionary (
                    entry_id, story_id, original_word, spoken_pronunciation,
                    pronunciation_notes, language, scope, case_sensitive, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(story_id, entry_id) DO UPDATE SET
                    original_word = excluded.original_word,
                    spoken_pronunciation = excluded.spoken_pronunciation,
                    pronunciation_notes = excluded.pronunciation_notes,
                    language = excluded.language,
                    scope = excluded.scope,
                    case_sensitive = excluded.case_sensitive,
                    updated_at = excluded.updated_at
                """,
                (
                    entry_id,
                    story_id,
                    original_word,
                    spoken_pronunciation,
                    pronunciation_notes,
                    language,
                    scope,
                    1 if case_sensitive else 0,
                    now,
                ),
            )

    def get_pronunciation_entry(self, story_id: str, entry_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM pronunciation_dictionary WHERE story_id = ? AND entry_id = ?",
                (story_id, entry_id),
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            d["case_sensitive"] = bool(d["case_sensitive"])
            return d

    def get_pronunciation_dictionary(self, story_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM pronunciation_dictionary WHERE story_id = ? ORDER BY scope, original_word",
                (story_id,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["case_sensitive"] = bool(d["case_sensitive"])
                out.append(d)
            return out

    def set_pronunciation_cartesia_dict_id(self, story_id: str, cartesia_dict_id: str) -> None:
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                "UPDATE pronunciation_dictionary SET cartesia_dict_id = ?, updated_at = ? WHERE story_id = ?",
                (cartesia_dict_id, now, story_id),
            )

    def upsert_speech_line(self, line: dict[str, Any]) -> None:
        now = utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO speech_lines (
                    line_id, story_id, scene_number, shot_id, track, character_id,
                    original_text, spoken_text, emotion_direction, speed, volume,
                    pronunciation_override, provider, model_id, voice_id, status,
                    audio_path, prev_audio_path, duration, whisper_transcript,
                    asr_similarity, asr_flagged, char_count, estimated_credits,
                    error_message, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(story_id, line_id) DO UPDATE SET
                    scene_number = excluded.scene_number,
                    shot_id = excluded.shot_id,
                    track = excluded.track,
                    character_id = excluded.character_id,
                    original_text = excluded.original_text,
                    spoken_text = excluded.spoken_text,
                    emotion_direction = excluded.emotion_direction,
                    speed = excluded.speed,
                    volume = excluded.volume,
                    pronunciation_override = excluded.pronunciation_override,
                    provider = excluded.provider,
                    model_id = excluded.model_id,
                    voice_id = excluded.voice_id,
                    status = excluded.status,
                    audio_path = excluded.audio_path,
                    prev_audio_path = excluded.prev_audio_path,
                    duration = excluded.duration,
                    whisper_transcript = excluded.whisper_transcript,
                    asr_similarity = excluded.asr_similarity,
                    asr_flagged = excluded.asr_flagged,
                    char_count = excluded.char_count,
                    estimated_credits = excluded.estimated_credits,
                    error_message = excluded.error_message,
                    updated_at = excluded.updated_at
                """,
                (
                    line["line_id"],
                    line["story_id"],
                    int(line["scene_number"]),
                    line["shot_id"],
                    line["track"],
                    line["character_id"],
                    line["original_text"],
                    line["spoken_text"],
                    line.get("emotion_direction", "Neutral"),
                    float(line.get("speed", 1.0)),
                    float(line.get("volume", 1.0)),
                    line.get("pronunciation_override", ""),
                    line.get("provider", "cartesia"),
                    line.get("model_id", "sonic-3.6"),
                    line.get("voice_id", ""),
                    line.get("status", "pending"),
                    line.get("audio_path"),
                    line.get("prev_audio_path"),
                    float(line.get("duration", 0.0)),
                    line.get("whisper_transcript"),
                    line.get("asr_similarity"),
                    1 if line.get("asr_flagged") else 0,
                    int(line.get("char_count", 0)),
                    float(line.get("estimated_credits", 0.0)),
                    line.get("error_message"),
                    now,
                ),
            )

    def get_speech_lines(self, story_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM speech_lines WHERE story_id = ? ORDER BY scene_number, shot_id, track, line_id",
                (story_id,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["asr_flagged"] = bool(d["asr_flagged"])
                out.append(d)
            return out

    def get_speech_line(self, story_id: str, line_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM speech_lines WHERE story_id = ? AND line_id = ?",
                (story_id, line_id),
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            d["asr_flagged"] = bool(d["asr_flagged"])
            return d

    def log_tts_usage(
        self,
        *,
        story_id: str,
        provider: str,
        model_id: str,
        voice_id: str,
        char_count: int,
        estimated_credits: float,
        actual_credits: float | None = None,
        line_id: str | None = None,
        credential_label: str = "default",
        purpose: str = "line_generation",
    ) -> str:
        uid = f"tts_{uuid.uuid4().hex[:12]}"
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO tts_usage_log (
                    usage_id, story_id, credential_label, provider, model_id, voice_id,
                    line_id, char_count, estimated_credits, actual_credits, purpose, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uid,
                    story_id,
                    credential_label,
                    provider,
                    model_id,
                    voice_id,
                    line_id,
                    char_count,
                    estimated_credits,
                    actual_credits,
                    purpose,
                    utc_now_iso(),
                ),
            )
        return uid

    def get_tts_usage_summary(self, story_id: str) -> dict[str, Any]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM tts_usage_log WHERE story_id = ? ORDER BY created_at DESC",
                (story_id,),
            ).fetchall()
            history = [dict(r) for r in rows]
            total_chars = sum(int(r["char_count"]) for r in history)
            total_est = sum(float(r["estimated_credits"]) for r in history)
            lim_row = conn.execute(
                "SELECT credit_limit FROM voice_credit_limits WHERE story_id = ?",
                (story_id,),
            ).fetchone()
            limit = float(lim_row["credit_limit"]) if lim_row else 25000.0
            return {
                "story_id": story_id,
                "total_chars": total_chars,
                "total_estimated_credits": round(total_est, 2),
                "credit_limit": limit,
                "remaining_project_budget": round(max(0.0, limit - total_est), 2),
                "history": history,
            }

    def set_voice_credit_limit(self, story_id: str, credit_limit: float) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO voice_credit_limits (story_id, credit_limit, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(story_id) DO UPDATE SET credit_limit = excluded.credit_limit, updated_at = excluded.updated_at
                """,
                (story_id, float(credit_limit), utc_now_iso()),
            )

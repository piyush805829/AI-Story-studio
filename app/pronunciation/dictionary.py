"""Project-level Pronunciation Dictionary Manager with Cartesia Sonic 3.x sync."""

from __future__ import annotations

import uuid
from typing import Any

from app.database.db import StudioDatabase
from app.tts.providers import CartesiaTTSProvider


class PronunciationDictionaryManager:
    """Stores project-level pronunciation entries and syncs them with Cartesia pronunciation_dicts."""

    def __init__(self, db: StudioDatabase, cartesia_provider: CartesiaTTSProvider | None = None) -> None:
        self.db = db
        self.cartesia = cartesia_provider or CartesiaTTSProvider()

    def upsert_entry(
        self,
        *,
        story_id: str,
        original_word: str,
        spoken_pronunciation: str,
        pronunciation_notes: str = "",
        language: str = "hi",
        scope: str = "global",
        case_sensitive: bool = False,
        entry_id: str | None = None,
    ) -> dict[str, Any]:
        eid = entry_id or f"pdict_item_{uuid.uuid4().hex[:10]}"
        self.db.upsert_pronunciation_entry(
            story_id=story_id,
            entry_id=eid,
            original_word=original_word.strip(),
            spoken_pronunciation=spoken_pronunciation.strip(),
            pronunciation_notes=pronunciation_notes.strip(),
            language=language.strip(),
            scope=scope.strip() or "global",
            case_sensitive=case_sensitive,
        )
        return self.db.get_pronunciation_entry(story_id, eid)

    def list_entries(self, story_id: str, *, scope: str | None = None) -> list[dict[str, Any]]:
        entries = self.db.get_pronunciation_dictionary(story_id)
        if not scope:
            return entries
        return [e for e in entries if e["scope"] in ("global", scope)]

    def sync_to_cartesia(self, story_id: str, *, scope: str = "global") -> dict[str, Any]:
        """Create or update a Cartesia Pronunciation Dictionary for Sonic 3.x."""
        if not self.cartesia.is_configured():
            return {"synced": False, "reason": "CARTESIA_API_KEY not configured"}

        entries = self.list_entries(story_id, scope=scope)
        if not entries:
            return {"synced": False, "reason": "No pronunciation entries to sync"}

        existing_dict_id = next((e["cartesia_dict_id"] for e in entries if e.get("cartesia_dict_id")), None)
        res = self.cartesia.create_or_update_pronunciation_dict(
            name=f"{story_id}_{scope}",
            items=entries,
            dict_id=existing_dict_id,
        )
        dict_id = res.get("id")
        if dict_id:
            self.db.set_pronunciation_cartesia_dict_id(story_id, dict_id)
        return {"synced": bool(dict_id), "cartesia_dict_id": dict_id, "item_count": len(entries)}

    @staticmethod
    def apply_text_fallback_overrides(text: str, entries: list[dict[str, Any]]) -> str:
        """Apply safe text/IPA overrides when a model doesn't support server-side pronunciation_dict_id."""
        import re

        out = text
        for e in entries:
            orig = e["original_word"]
            spoken = e["spoken_pronunciation"]
            if not orig or not spoken:
                continue
            flags = 0 if e.get("case_sensitive") else re.IGNORECASE
            out = re.sub(rf"\b{re.escape(orig)}\b", spoken, out, flags=flags)
        return out

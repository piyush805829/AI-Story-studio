"""Voice Director managing permanent Voice Bibles, Voice Audition Studio, Line QC, and Cost Control."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import numpy as np
from scipy.io import wavfile

from app.database.db import StudioDatabase
from app.media_manager.project_fs import ProjectWorkspace
from app.pronunciation.checker import ScriptQualityChecker
from app.pronunciation.dictionary import PronunciationDictionaryManager
from app.tts.emotions import EMOTION_DIRECTION_MAP, resolve_emotion_direction
from app.tts.providers import CartesiaTTSProvider


class VoiceDirector:
    """Coordinates Voice Bible, Audition Studio, Pronunciation QA, Line Generation, and Audio Sync."""

    def __init__(self, db: StudioDatabase, cartesia: CartesiaTTSProvider | None = None) -> None:
        self.db = db
        self.cartesia = cartesia or CartesiaTTSProvider()
        self.dict_mgr = PronunciationDictionaryManager(db, self.cartesia)
        self.checker = ScriptQualityChecker()

    def _workspace(self, story_id: str) -> ProjectWorkspace:
        story = self.db.get_story(story_id)
        if not story:
            raise ValueError(f"Story not found: {story_id}")
        return ProjectWorkspace(story["project_dir"])

    # ------------------------------------------------------------------
    # Permanent Voice Bible
    # ------------------------------------------------------------------
    def init_voice_bible(self, story_id: str) -> list[dict[str, Any]]:
        """Seed permanent Voice Bible roles (Narrator + Story Characters) without overwriting approved voices."""
        existing = {e["character_id"]: e for e in self.db.get_voice_bible(story_id)}
        chars = self.db.get_characters(story_id)
        ws = self._workspace(story_id)

        if "narrator" not in existing:
            self.db.upsert_voice_bible_entry(
                {
                    "story_id": story_id,
                    "character_id": "narrator",
                    "character_name": "Story Narrator",
                    "role_type": "narrator",
                    "provider": "cartesia",
                    "model_id": "sonic-3.6",
                    "voice_id": "",
                    "voice_name": "Pending Audition",
                    "language": "hi",
                    "speaking_style": "Intimate, suspenseful, measured Indian thriller storyteller",
                    "default_speed": 0.98,
                    "default_volume": 1.0,
                    "default_emotion": "Suspense",
                    "pronunciation_notes": "Distinct from protagonist voice; Hindi in Devanagari, English words in English script.",
                    "approved": False,
                }
            )

        for idx, ch in enumerate(chars):
            cid = ch["character_id"]
            if cid in existing:
                continue
            name_l = ch["name"].lower()
            if idx == 0:
                role_type = "protagonist"
            elif "11:59" in name_l or "alternate" in name_l or "antagonist" in name_l:
                role_type = "antagonist"
            else:
                role_type = "supporting"

            self.db.upsert_voice_bible_entry(
                {
                    "story_id": story_id,
                    "character_id": cid,
                    "character_name": ch["name"],
                    "role_type": role_type,
                    "provider": "cartesia",
                    "model_id": "sonic-3.6",
                    "voice_id": "",
                    "voice_name": "Pending Audition",
                    "language": "hi",
                    "speaking_style": ch.get("voice_characteristics", ""),
                    "default_speed": 0.96 if role_type == "antagonist" else 1.0,
                    "default_volume": 1.0,
                    "default_emotion": "Urgency" if role_type == "antagonist" else "Conversational",
                    "pronunciation_notes": (
                        "Preserve underlying identity with subtly darker/tenser pacing."
                        if role_type == "antagonist"
                        else ""
                    ),
                    "approved": False,
                }
            )

        bible = self.db.get_voice_bible(story_id)
        ws.write_json("08_AUDIO", "voice_bible.json", bible)
        return bible

    def update_voice_bible_entry(self, story_id: str, entry: dict[str, Any]) -> list[dict[str, Any]]:
        payload = dict(entry)
        payload["story_id"] = story_id

        # Enforce narrator != protagonist voice continuity rule when both have assigned voice IDs
        bible_map = {b["character_id"]: b for b in self.db.get_voice_bible(story_id)}
        if payload.get("voice_id"):
            role = payload.get("role_type") or bible_map.get(payload["character_id"], {}).get("role_type")
            if role == "narrator":
                protag = next((b for b in bible_map.values() if b["role_type"] == "protagonist"), None)
                if protag and protag.get("voice_id") and protag["voice_id"] == payload["voice_id"]:
                    raise ValueError("Continuity rule: Narrator must not share the same voice_id as the Protagonist.")
            elif role == "protagonist":
                narr = bible_map.get("narrator")
                if narr and narr.get("voice_id") and narr["voice_id"] == payload["voice_id"]:
                    raise ValueError("Continuity rule: Protagonist must not sound identical to the Narrator.")

        self.db.upsert_voice_bible_entry(payload)
        ws = self._workspace(story_id)
        bible = self.db.get_voice_bible(story_id)
        ws.write_json("08_AUDIO", "voice_bible.json", bible)
        return bible

    # ------------------------------------------------------------------
    # Voice Audition Studio
    # ------------------------------------------------------------------
    def list_catalog_voices(self, *, language: str | None = "hi") -> list[dict[str, Any]]:
        voices = self.cartesia.list_voices(language=language)
        return [
            {
                "voice_id": v.voice_id,
                "name": v.name,
                "language": v.language,
                "gender": v.gender,
                "description": v.description,
                "provider": v.provider,
            }
            for v in voices
        ]

    def generate_audition_sample(
        self,
        *,
        story_id: str,
        character_id: str,
        role_type: str,
        voice_id: str,
        voice_name: str,
        test_script: str,
        model_id: str = "sonic-3.6",
        language: str = "hi",
        speed: float = 1.0,
        volume: float = 1.0,
        emotion: str = "Suspense",
        credential_label: str = "default",
    ) -> dict[str, Any]:
        self._check_spending_limit(story_id, len(test_script))
        ws = self._workspace(story_id)
        aud_dir = ws.subdir("08_AUDIO") / "auditions"
        aud_dir.mkdir(parents=True, exist_ok=True)
        safe_v = re.sub(r"[^a-zA-Z0-9_-]+", "_", voice_name or voice_id)[:24]
        out_wav = aud_dir / f"{character_id}_{safe_v}_{model_id.replace('.', '_')}.wav"

        cart = CartesiaTTSProvider(credential_label=credential_label) if credential_label != "default" else self.cartesia
        synth = cart.synthesize(
            text=test_script,
            output_wav=out_wav,
            voice_id=voice_id,
            model_id=model_id,
            language=language,
            speed=speed,
            volume=volume,
            emotion=emotion,
        )

        self.db.log_tts_usage(
            story_id=story_id,
            credential_label=credential_label,
            provider="cartesia",
            model_id=synth.model_id,
            voice_id=voice_id,
            char_count=synth.char_count,
            estimated_credits=synth.estimated_credits,
            purpose=f"audition:{character_id}",
        )
        item = {
            "story_id": story_id,
            "character_id": character_id,
            "role_type": role_type,
            "provider": "cartesia",
            "model_id": synth.model_id,
            "voice_id": voice_id,
            "voice_name": voice_name,
            "language": language,
            "speed": speed,
            "volume": volume,
            "emotion": emotion,
            "test_script": test_script,
            "audio_path": str(out_wav),
            "duration": synth.duration,
            "char_count": synth.char_count,
            "approved": False,
        }
        aid = self.db.save_voice_audition(item)
        item["audition_id"] = aid
        return item

    def approve_audition(self, story_id: str, audition_id: str) -> dict[str, Any]:
        aud = self.db.mark_audition_approved(story_id, audition_id)
        if not aud:
            raise ValueError(f"Audition not found: {audition_id}")

        bible_map = {b["character_id"]: b for b in self.db.get_voice_bible(story_id)}
        existing = bible_map.get(aud["character_id"], {})
        updated_entry = {
            "story_id": story_id,
            "character_id": aud["character_id"],
            "character_name": existing.get("character_name", aud["character_id"]),
            "role_type": existing.get("role_type", aud["role_type"]),
            "provider": aud["provider"],
            "model_id": aud["model_id"],
            "voice_id": aud["voice_id"],
            "voice_name": aud["voice_name"],
            "language": aud["language"],
            "speaking_style": existing.get("speaking_style", ""),
            "default_speed": aud["speed"],
            "default_volume": aud["volume"],
            "default_emotion": aud["emotion"],
            "pronunciation_notes": existing.get("pronunciation_notes", ""),
            "sample_audio_path": aud["audio_path"],
            "approved": True,
        }
        bible = self.update_voice_bible_entry(story_id, updated_entry)

        # Also sync approved voice_id to CharacterBible so multi-platform reuse stays consistent
        chars = self.db.get_characters(story_id)
        changed = False
        for ch in chars:
            if ch["character_id"] == aud["character_id"]:
                ch["tts_voice_id"] = aud["voice_id"]
                changed = True
        if changed:
            self.db.upsert_characters(story_id, chars)
            ws = self._workspace(story_id)
            ws.write_json("03_CHARACTERS", "character_bible.json", {"story_id": story_id, "characters": chars})

        return {"approved_audition": aud, "voice_bible": bible}

    # ------------------------------------------------------------------
    # Script Lines, Quality Check & Line-Level Generation
    # ------------------------------------------------------------------
    def sync_script_lines(self, story_id: str, *, custom_spoken_map: dict[str, str] | None = None) -> list[dict[str, Any]]:
        """Populate per-line speech records from storyboard without overwriting approved lines or original screenplay."""
        self.init_voice_bible(story_id)
        bible = {b["character_id"]: b for b in self.db.get_voice_bible(story_id)}
        existing = {l["line_id"]: l for l in self.db.get_speech_lines(story_id)}
        shots = self.db.get_shots(story_id)

        for sh in shots:
            if (sh.get("narration") or "").strip():
                lid = f"nar_{sh['shot_id']}"
                prev = existing.get(lid, {})
                vb = bible.get("narrator", {})
                spoken = (
                    (custom_spoken_map or {}).get(lid)
                    or prev.get("spoken_text")
                    or sh["narration"].strip()
                )
                self.db.upsert_speech_line(
                    {
                        "line_id": lid,
                        "story_id": story_id,
                        "scene_number": sh["scene_number"],
                        "shot_id": sh["shot_id"],
                        "track": "narration",
                        "character_id": "narrator",
                        "original_text": sh["narration"].strip(),
                        "spoken_text": spoken,
                        "emotion_direction": prev.get("emotion_direction") or vb.get("default_emotion", "Suspense"),
                        "speed": prev.get("speed") or vb.get("default_speed", 0.98),
                        "volume": prev.get("volume") or vb.get("default_volume", 1.0),
                        "pronunciation_override": prev.get("pronunciation_override", ""),
                        "provider": vb.get("provider", "cartesia"),
                        "model_id": vb.get("model_id", "sonic-3.6"),
                        "voice_id": vb.get("voice_id", ""),
                        "status": prev.get("status", "pending"),
                        "audio_path": prev.get("audio_path"),
                        "prev_audio_path": prev.get("prev_audio_path"),
                        "duration": prev.get("duration", 0.0),
                        "whisper_transcript": prev.get("whisper_transcript"),
                        "asr_similarity": prev.get("asr_similarity"),
                        "asr_flagged": prev.get("asr_flagged", False),
                        "char_count": len(spoken),
                        "estimated_credits": float(len(spoken)),
                        "error_message": prev.get("error_message"),
                    }
                )

            for idx, dlg in enumerate(sh.get("dialogue", [])):
                lid = f"dlg_{sh['shot_id']}_{idx}"
                prev = existing.get(lid, {})
                cid = dlg["speaker_id"]
                vb = bible.get(cid, {})
                spoken = (
                    (custom_spoken_map or {}).get(lid)
                    or prev.get("spoken_text")
                    or dlg["text"].strip()
                )
                default_em = resolve_emotion_direction(dlg.get("emotion")).direction
                self.db.upsert_speech_line(
                    {
                        "line_id": lid,
                        "story_id": story_id,
                        "scene_number": sh["scene_number"],
                        "shot_id": sh["shot_id"],
                        "track": "dialogue",
                        "character_id": cid,
                        "original_text": dlg["text"].strip(),
                        "spoken_text": spoken,
                        "emotion_direction": prev.get("emotion_direction") or default_em,
                        "speed": prev.get("speed") or vb.get("default_speed", 1.0),
                        "volume": prev.get("volume") or vb.get("default_volume", 1.0),
                        "pronunciation_override": prev.get("pronunciation_override", ""),
                        "provider": vb.get("provider", "cartesia"),
                        "model_id": vb.get("model_id", "sonic-3.6"),
                        "voice_id": vb.get("voice_id", ""),
                        "status": prev.get("status", "pending"),
                        "audio_path": prev.get("audio_path"),
                        "prev_audio_path": prev.get("prev_audio_path"),
                        "duration": prev.get("duration", 0.0),
                        "whisper_transcript": prev.get("whisper_transcript"),
                        "asr_similarity": prev.get("asr_similarity"),
                        "asr_flagged": prev.get("asr_flagged", False),
                        "char_count": len(spoken),
                        "estimated_credits": float(len(spoken)),
                        "error_message": prev.get("error_message"),
                    }
                )
        return self.db.get_speech_lines(story_id)

    def run_script_qa(self, story_id: str) -> dict[str, Any]:
        lines = self.sync_script_lines(story_id)
        chars = [c["name"] for c in self.db.get_characters(story_id)]
        dict_words = {e["original_word"] for e in self.db.get_pronunciation_dictionary(story_id)}
        return self.checker.inspect_lines(lines, character_names=chars, dictionary_words=dict_words)

    def update_speech_line(self, story_id: str, line_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        line = self.db.get_speech_line(story_id, line_id)
        if not line:
            raise ValueError(f"Speech line not found: {line_id}")
        for k in ("spoken_text", "emotion_direction", "speed", "volume", "pronunciation_override", "status", "voice_id", "model_id"):
            if k in updates and updates[k] is not None:
                line[k] = updates[k]
        line["char_count"] = len(line["spoken_text"])
        line["estimated_credits"] = float(line["char_count"])
        self.db.upsert_speech_line(line)
        return self.db.get_speech_line(story_id, line_id)

    def generate_line(
        self,
        story_id: str,
        line_id: str,
        *,
        force_overwrite_approved: bool = False,
        run_asr_check: bool = True,
        credential_label: str = "default",
    ) -> dict[str, Any]:
        line = self.db.get_speech_line(story_id, line_id)
        if not line:
            raise ValueError(f"Speech line not found: {line_id}")

        if line["status"] == "approved" and not force_overwrite_approved:
            raise RuntimeError(
                f"Line {line_id} is already approved. Confirm overwrite (force_overwrite_approved=True) before regenerating."
            )

        bible = {b["character_id"]: b for b in self.db.get_voice_bible(story_id)}
        vb = bible.get(line["character_id"], {})
        voice_id = line["voice_id"] or vb.get("voice_id", "")
        model_id = line["model_id"] or vb.get("model_id", "sonic-3.6")
        if not voice_id:
            raise RuntimeError(f"No Cartesia voice_id assigned for {line['character_id']}. Approve a voice in Audition Studio first.")

        # Apply project pronunciation dictionary + line-level override without changing original_text
        entries = self.dict_mgr.list_entries(story_id, scope=line["character_id"])
        cartesia_dict_id = next((e["cartesia_dict_id"] for e in entries if e.get("cartesia_dict_id")), None)
        transcript = line["spoken_text"]
        if line.get("pronunciation_override"):
            transcript = line["pronunciation_override"].strip()
        if not cartesia_dict_id and entries:
            transcript = self.dict_mgr.apply_text_fallback_overrides(transcript, entries)

        self._check_spending_limit(story_id, len(transcript))

        ws = self._workspace(story_id)
        sub = "narration" if line["track"] == "narration" else "dialogue"
        target_dir = ws.subdir("08_AUDIO") / "cartesia_lines" / sub
        target_dir.mkdir(parents=True, exist_ok=True)
        out_wav = target_dir / f"{line_id}.wav"

        # Preserve previous audio for A/B comparison
        prev_wav = line.get("audio_path")
        if out_wav.exists():
            backup = target_dir / f"{line_id}_prev.wav"
            shutil.copy2(out_wav, backup)
            prev_wav = str(backup)

        line["status"] = "generating"
        self.db.upsert_speech_line(line)

        try:
            cart = CartesiaTTSProvider(credential_label=credential_label) if credential_label != "default" else self.cartesia
            synth = cart.synthesize(
                text=transcript,
                output_wav=out_wav,
                voice_id=voice_id,
                model_id=model_id,
                language=vb.get("language", "hi"),
                speed=float(line.get("speed", 1.0)),
                volume=float(line.get("volume", 1.0)),
                emotion=line.get("emotion_direction", "Neutral"),
                pronunciation_dict_id=cartesia_dict_id,
            )
            self.db.log_tts_usage(
                story_id=story_id,
                credential_label=credential_label,
                provider="cartesia",
                model_id=synth.model_id,
                voice_id=voice_id,
                line_id=line_id,
                char_count=synth.char_count,
                estimated_credits=synth.estimated_credits,
                purpose="line_generation",
            )

            # Audio QC + optional Whisper ASR comparison (flags mismatches; NEVER auto-approves!)
            qc_notes = self._check_wav_quality(out_wav)
            asr_text, sim, flagged = ("", None, False)
            if run_asr_check:
                asr_text, sim, flagged = self._run_asr_qc(out_wav, transcript)
            if qc_notes:
                flagged = True

            line.update(
                {
                    "voice_id": voice_id,
                    "model_id": synth.model_id,
                    "status": "needs_review",
                    "audio_path": str(out_wav),
                    "prev_audio_path": prev_wav,
                    "duration": synth.duration,
                    "whisper_transcript": asr_text,
                    "asr_similarity": sim,
                    "asr_flagged": flagged,
                    "char_count": synth.char_count,
                    "estimated_credits": synth.estimated_credits,
                    "error_message": "; ".join(qc_notes) if qc_notes else "",
                }
            )
            self.db.upsert_speech_line(line)
            return self.db.get_speech_line(story_id, line_id)
        except Exception as exc:
            line["status"] = "failed"
            line["error_message"] = str(exc)
            self.db.upsert_speech_line(line)
            raise

    def apply_approved_audio_to_project(self, story_id: str) -> dict[str, Any]:
        """Replace approved speech segments in 08_AUDIO/audio_plan.json with zero overlap & no video regen."""
        ws = self._workspace(story_id)
        audio_plan = ws.read_json("08_AUDIO", "audio_plan.json")
        if not audio_plan:
            raise RuntimeError("No existing audio_plan.json found. Generate audio plan first.")

        lines = {l["line_id"]: l for l in self.db.get_speech_lines(story_id)}
        shots_list = self.db.get_shots(story_id)
        shot_order = {s["shot_id"]: idx for idx, s in enumerate(shots_list)}
        shot_durs: dict[str, float] = {s["shot_id"]: float(s["estimated_duration"]) for s in shots_list}
        replaced: list[str] = []

        # Sort speech segments strictly chronologically by (shot order, narration before dialogue, start_time)
        speech_segs = [s for s in audio_plan.get("segments", []) if s.get("track") in ("narration", "dialogue")]
        speech_segs.sort(
            key=lambda s: (
                shot_order.get(s.get("shot_id", ""), 99999),
                0 if s.get("track") == "narration" else 1,
                float(s.get("start_time", 0.0)),
                s.get("segment_id", ""),
            )
        )

        # Group by shot and copy/fit approved WAVs cleanly
        segs_by_shot: dict[str, list[dict[str, Any]]] = {}
        for seg in speech_segs:
            sid = seg["segment_id"]
            line = lines.get(sid)
            if line and line["status"] == "approved" and line.get("audio_path"):
                src_wav = Path(line["audio_path"])
                if src_wav.exists():
                    sub = "narration" if seg["track"] == "narration" else "dialogue"
                    dest_wav = (
                        Path(seg["asset_path"])
                        if seg.get("asset_path")
                        else (ws.subdir("08_AUDIO") / sub / f"{sid}.wav")
                    )
                    dest_wav.parent.mkdir(parents=True, exist_ok=True)
                    if src_wav.resolve() != dest_wav.resolve():
                        shutil.copy2(src_wav, dest_wav)
                    seg["asset_path"] = str(dest_wav)
                    seg["tts_engine"] = f"{line['provider']}:{line['model_id']}"
                    seg["voice_id"] = line["voice_id"]
                    seg["duration"] = round(float(line["duration"]), 3)
                    seg["text"] = line["spoken_text"]
                    replaced.append(sid)
            segs_by_shot.setdefault(seg.get("shot_id", ""), []).append(seg)

        # Ensure every shot window has enough visual room for its sequential speech without rushing (>1.08x)
        lead_in = 0.15
        inter_gap = 0.22
        crossfade_overlap = 0.35
        tail_margin = 0.40  # exceeds 0.35s crossfade so voices finish cleanly inside visual shot window
        shots_updated = False
        for idx, sh in enumerate(shots_list):
            sh_id = sh["shot_id"]
            sh_segs = segs_by_shot.get(sh_id, [])
            if not sh_segs:
                continue
            speech_sum = sum(float(s["duration"]) for s in sh_segs)
            gaps_sum = inter_gap * max(0, len(sh_segs) - 1)
            # Account for crossfade trim at shot start if this shot transitions in via crossfade
            start_offset = 0.35 if (idx > 0 and sh.get("transition") == "crossfade") else lead_in
            needed = start_offset + speech_sum + gaps_sum + tail_margin
            avail = shot_durs[sh_id]
            if needed > avail:
                # Try ultra-gentle tempo <= 1.08x first ONLY if tiny (< 8% over), otherwise extend shot duration
                if needed / max(avail, 1.0) <= 1.08:
                    speech_budget = max(0.8, avail - start_offset - gaps_sum - tail_margin)
                    tempo = speech_sum / speech_budget
                    for seg in sh_segs:
                        if seg.get("asset_path") and Path(seg["asset_path"]).exists():
                            self._apply_atempo(Path(seg["asset_path"]), tempo)
                            seg["duration"] = round(float(seg["duration"]) / tempo, 3)
                else:
                    # Keep natural Cartesia pacing intact; expand shot window (TimelineEditor slows/pads existing clip)
                    new_shot_dur = round(max(avail, needed), 2)
                    shot_durs[sh_id] = new_shot_dur
                    sh["estimated_duration"] = new_shot_dur
                    shots_updated = True

        # Recompute shot windows matching TimelineEditor's 0.35s crossfade overlap
        shot_windows: dict[str, tuple[float, float]] = {}
        cur = 0.0
        for idx, sh in enumerate(shots_list):
            d = float(shot_durs[sh["shot_id"]])
            tr = sh.get("transition", "cut") if idx > 0 else "cut"
            sh_start = round(max(0.0, cur - (crossfade_overlap if tr == "crossfade" else 0.0)), 3)
            sh_end = round(sh_start + d, 3)
            shot_windows[sh["shot_id"]] = (sh_start, sh_end)
            cur = sh_end

        last_speech_end = 0.0
        for idx_seg, seg in enumerate(speech_segs):
            sh_id = seg.get("shot_id", "")
            sh_start, _sh_end = shot_windows.get(sh_id, (float(seg.get("start_time", 0.0)), cur))
            start_t = round(max(sh_start + lead_in, last_speech_end + inter_gap), 3)
            dur = round(float(seg["duration"]), 3)
            end_t = round(start_t + dur, 3)
            seg["start_time"] = start_t
            seg["end_time"] = end_t
            last_speech_end = end_t

        total_timeline_dur = round(max(cur, last_speech_end + tail_margin), 3)
        for seg in audio_plan.get("segments", []):
            if seg.get("track") == "music":
                seg["start_time"] = 0.0
                seg["end_time"] = total_timeline_dur
                seg["duration"] = total_timeline_dur

        if shots_updated:
            self.db.upsert_shots(story_id, shots_list)
            sb = ws.read_json("05_STORYBOARD", "storyboard.json")
            if sb and isinstance(sb.get("shots"), list):
                for s in sb["shots"]:
                    if s["shot_id"] in shot_durs:
                        s["estimated_duration"] = shot_durs[s["shot_id"]]
                sb["total_duration"] = round(sum(shot_durs[s["shot_id"]] for s in shots_list), 2)
                ws.write_json("05_STORYBOARD", "storyboard.json", sb)
            # Keep episode estimated_duration consistent with updated shots
            eps = self.db.get_episodes(story_id)
            if eps:
                for ep in eps:
                    req = ep.get("required_shots") or []
                    if req:
                        ep["estimated_duration"] = round(sum(shot_durs.get(sid, 0.0) for sid in req), 2)
                self.db.save_episodes(story_id, eps)

        audio_plan["tts_engine"] = "cartesia"
        ws.write_json("08_AUDIO", "audio_plan.json", audio_plan)

        # Update audio_assets DB
        self.db.replace_audio_assets(
            story_id,
            [
                {
                    "audio_id": seg["segment_id"],
                    "track": seg["track"],
                    "shot_id": seg.get("shot_id"),
                    "scene_number": seg.get("scene_number"),
                    "speaker_id": seg.get("speaker_id"),
                    "tts_engine": seg.get("tts_engine"),
                    "voice_id": seg.get("voice_id"),
                    "start_time": seg["start_time"],
                    "end_time": seg["end_time"],
                    "duration": seg["duration"],
                    "file_path": seg.get("asset_path", ""),
                    "metadata": {"text": seg.get("text", ""), "volume": seg.get("volume", 1.0)},
                }
                for seg in audio_plan.get("segments", [])
            ],
        )

        # Mark existing platform exports stale so audio re-syncs without touching video clips
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE platform_exports SET needs_rebuild = 1 WHERE story_id = ?",
                (story_id,),
            )

        return {"replaced_segments": replaced, "count": len(replaced), "shots_updated": shots_updated}

    # ------------------------------------------------------------------
    # Cost & QC Helpers
    # ------------------------------------------------------------------
    def _check_spending_limit(self, story_id: str, upcoming_chars: int) -> None:
        summary = self.db.get_tts_usage_summary(story_id)
        if summary["total_estimated_credits"] + upcoming_chars > summary["credit_limit"]:
            raise RuntimeError(
                f"TTS spending limit reached ({summary['total_estimated_credits']:.0f} + {upcoming_chars} > limit {summary['credit_limit']:.0f} credits). Increase limit or approve before continuing."
            )

    @staticmethod
    def _check_wav_quality(wav_path: Path) -> list[str]:
        issues: list[str] = []
        sr, data = wavfile.read(wav_path)
        if len(data) == 0 or sr <= 0:
            return ["Generated WAV is empty"]
        arr = data.astype(np.float64) / 32768.0
        peak = float(np.abs(arr).max())
        rms = float(np.sqrt(np.mean(arr**2)))
        if peak >= 0.995:
            issues.append(f"Peak clipping detected ({peak:.3f})")
        if rms < 0.005:
            issues.append(f"Audio too quiet / possible silence (RMS={rms:.4f})")
        return issues

    @staticmethod
    def _decode_16k_mono(wav_path: Path) -> np.ndarray:
        cmd = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(wav_path),
            "-ar",
            "16000",
            "-ac",
            "1",
            "-f",
            "f32le",
            "pipe:1",
        ]
        res = subprocess.run(cmd, capture_output=True, check=True)
        return np.frombuffer(res.stdout, dtype=np.float32)

    @classmethod
    def _run_asr_qc(cls, wav_path: Path, expected_text: str) -> tuple[str, float | None, bool]:
        try:
            from faster_whisper import WhisperModel

            model = getattr(cls, "_whisper_cache", None)
            if model is None:
                model = WhisperModel("small", device="cpu", compute_type="int8")
                cls._whisper_cache = model
            audio_np = cls._decode_16k_mono(wav_path)
            segs, _ = model.transcribe(audio_np, language="hi", vad_filter=False)
            heard = " ".join(s.text.strip() for s in segs).strip()
            a = re.sub(r"\s+", " ", expected_text.lower()).strip()
            b = re.sub(r"\s+", " ", heard.lower()).strip()
            sim = round(SequenceMatcher(None, a, b).ratio(), 3)
            # Flag for human review if cross-script or low overlap (note: ASR does not guarantee pronunciation)
            flagged = sim < 0.45
            return heard, sim, flagged
        except Exception:
            return "", None, False

    @staticmethod
    def _apply_atempo(wav_path: Path, tempo: float) -> None:
        if tempo <= 1.02:
            return
        tmp = wav_path.with_suffix(".tmp.wav")
        cmd = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(wav_path),
            "-filter:a",
            f"atempo={min(1.4, max(0.75, tempo)):.3f}",
            str(tmp),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode == 0 and tmp.exists():
            tmp.replace(wav_path)
        elif tmp.exists():
            tmp.unlink(missing_ok=True)

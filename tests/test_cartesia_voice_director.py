"""Unit tests for Cartesia Voice Director, Hindi/Hinglish Pronunciation Engine, and Cost Guardrails (0 real credits)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.models import StoryRequest
from app.pronunciation.checker import ScriptQualityChecker
from app.studio_orchestrator import StudioOrchestrator
from app.tts.emotions import resolve_emotion_direction
from app.tts.providers import SynthesisOutput
from app.voice_director.director import VoiceDirector


class FakeCartesiaProvider:
    provider_id = "cartesia"
    SUPPORTED_MODELS = ["sonic-3.6", "sonic-3.5", "sonic-3"]

    def is_configured(self) -> bool:
        return True

    def list_voices(self, *, language: str | None = None):
        return []

    def create_or_update_pronunciation_dict(self, *, name, items, dict_id=None):
        return {"id": dict_id or "pdict_mock_01", "items": items}

    def synthesize(self, *, text, output_wav, voice_id, model_id="sonic-3.6", language="hi", speed=1.0, volume=1.0, emotion=None, pronunciation_dict_id=None):
        out = Path(output_wav)
        out.parent.mkdir(parents=True, exist_ok=True)
        sr = 24000
        t = np.linspace(0, 1.2, int(sr * 1.2), endpoint=False)
        wave = (0.25 * np.sin(2 * np.pi * 220 * t) * 32767).astype(np.int16)
        wavfile.write(out, sr, wave)
        spec = resolve_emotion_direction(emotion)
        return SynthesisOutput(
            audio_path=str(out),
            duration=1.2,
            provider="cartesia",
            model_id=model_id or "sonic-3.6",
            voice_id=voice_id,
            char_count=len(text),
            estimated_credits=float(len(text)),
            emotion_used=spec.cartesia_emotion,
            emotion_notes=spec.notes,
        )


class TestCartesiaVoiceDirector(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.orch = StudioOrchestrator(
            db_path=self.tmp_path / "voice_test.db",
            projects_root=self.tmp_path / "projects",
        )
        self.fake_cart = FakeCartesiaProvider()
        self.vd = VoiceDirector(self.orch.db, cartesia=self.fake_cart)

        snap = self.orch.create_story_project(
            StoryRequest(
                story_idea="Piyush gets a message at 11:59 PM from his own number.",
                genre="Thriller",
                language="Hinglish",
                duration_seconds=20,
                video_format="YouTube Shorts 9:16",
            ),
            include_ref_image_jobs=False,
        )
        self.story_id = snap["story"]["story_id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_01_script_checker_preserves_hinglish_and_flags_romanized(self) -> None:
        checker = ScriptQualityChecker()
        lines = [
            {
                "line_id": "L1",
                "scene_number": 1,
                "character_id": "narrator",
                "original_text": "मुझे पता है कि something is wrong, लेकिन raat 11:59 पर phone आया।",
            }
        ]
        qa = checker.inspect_lines(lines, character_names=["Piyush"])
        self.assertEqual(qa["flagged_line_count"], 1)
        cats = {f["category"] for f in qa["flagged_lines"][0]["flags"]}
        self.assertIn("romanized_hindi", cats)
        self.assertIn("numbers_and_times", cats)
        self.assertIn("english_code_mix", cats)
        suggested = qa["flagged_lines"][0]["suggested_spoken_text"]
        self.assertIn("रात", suggested)
        self.assertIn("something", suggested)
        self.assertIn("wrong", suggested)

    def test_02_voice_bible_narrator_protagonist_separation_and_approval(self) -> None:
        self.vd.init_voice_bible(self.story_id)
        test_text = "मुझे पता है कि something is wrong।"
        a_nar = self.vd.generate_audition_sample(
            story_id=self.story_id,
            character_id="narrator",
            role_type="narrator",
            voice_id="voice_nar_01",
            voice_name="Neeraj",
            test_script=test_text,
        )
        self.vd.approve_audition(self.story_id, a_nar["audition_id"])

        # Attempting to assign the same voice_id to Protagonist must fail continuity check
        a_pro_same = self.vd.generate_audition_sample(
            story_id=self.story_id,
            character_id="char_01",
            role_type="protagonist",
            voice_id="voice_nar_01",
            voice_name="Neeraj",
            test_script=test_text,
        )
        with self.assertRaises(ValueError):
            self.vd.approve_audition(self.story_id, a_pro_same["audition_id"])

        # Distinct protagonist voice succeeds
        a_pro_diff = self.vd.generate_audition_sample(
            story_id=self.story_id,
            character_id="char_01",
            role_type="protagonist",
            voice_id="voice_pro_02",
            voice_name="piyush",
            test_script=test_text,
        )
        self.vd.approve_audition(self.story_id, a_pro_diff["audition_id"])
        vb = {b["character_id"]: b for b in self.orch.db.get_voice_bible(self.story_id)}
        self.assertTrue(vb["narrator"]["approved"])
        self.assertTrue(vb["char_01"]["approved"])
        self.assertNotEqual(vb["narrator"]["voice_id"], vb["char_01"]["voice_id"])

    def test_03_line_generation_protection_and_budget_limit(self) -> None:
        self.vd.init_voice_bible(self.story_id)
        lines = self.vd.sync_script_lines(self.story_id)
        a_nar = self.vd.generate_audition_sample(
            story_id=self.story_id,
            character_id="narrator",
            role_type="narrator",
            voice_id="voice_nar_01",
            voice_name="Neeraj",
            test_script="Test script",
        )
        self.vd.approve_audition(self.story_id, a_nar["audition_id"])

        nar_line = next(l for l in lines if l["track"] == "narration")
        gen = self.vd.generate_line(self.story_id, nar_line["line_id"], run_asr_check=False)
        self.assertEqual(gen["status"], "needs_review")
        self.assertTrue(Path(gen["audio_path"]).exists())

        # Approve line, then confirm overwriting without force raises RuntimeError
        self.vd.update_speech_line(self.story_id, nar_line["line_id"], {"status": "approved"})
        with self.assertRaises(RuntimeError):
            self.vd.generate_line(self.story_id, nar_line["line_id"], run_asr_check=False)

        # Spending limit guardrail pauses before exceeding limit
        self.orch.db.set_voice_credit_limit(self.story_id, 5.0)
        with self.assertRaises(RuntimeError):
            self.vd.generate_line(
                self.story_id, nar_line["line_id"], force_overwrite_approved=True, run_asr_check=False
            )

    def test_04_emotion_mapping_honesty(self) -> None:
        wh = resolve_emotion_direction("Whispering")
        self.assertEqual(wh.cartesia_emotion, "calm")
        self.assertEqual(wh.post_filter, "whisper_eq")
        susp = resolve_emotion_direction("Suspense")
        self.assertEqual(susp.cartesia_emotion, "mysterious")

    def test_05_non_overlapping_speech_application(self) -> None:
        from app.models import AudioPlan, AudioSegment

        self.vd.init_voice_bible(self.story_id)
        shots = self.orch.db.get_shots(self.story_id)
        sh = shots[0]
        # Seed a second dialogue segment sharing the exact same shot as narration, initially overlapping
        ws_dir = Path(self.orch.db.get_story(self.story_id)["project_dir"]) / "08_AUDIO"
        ws_dir.mkdir(parents=True, exist_ok=True)
        seg1_wav = ws_dir / "narration" / f"nar_{sh['shot_id']}.wav"
        seg2_wav = ws_dir / "dialogue" / f"dlg_{sh['shot_id']}_0.wav"
        src1_wav = ws_dir / "cartesia_lines" / "narration" / f"nar_{sh['shot_id']}.wav"
        src2_wav = ws_dir / "cartesia_lines" / "dialogue" / f"dlg_{sh['shot_id']}_0.wav"
        self.fake_cart.synthesize(text="Line 1", output_wav=seg1_wav, voice_id="v_nar")
        self.fake_cart.synthesize(text="Line 2", output_wav=seg2_wav, voice_id="v_pro")
        self.fake_cart.synthesize(text="Line 1", output_wav=src1_wav, voice_id="v_nar")
        self.fake_cart.synthesize(text="Line 2", output_wav=src2_wav, voice_id="v_pro")

        plan = AudioPlan(
            story_id=self.story_id,
            language="Hinglish",
            tts_engine="edge_tts",
            narration_voice="v_nar",
            music_mood="Tense",
            segments=[
                AudioSegment(
                    segment_id=f"nar_{sh['shot_id']}",
                    track="narration",
                    shot_id=sh["shot_id"],
                    scene_number=sh["scene_number"],
                    text="Line 1",
                    voice_id="v_nar",
                    tts_engine="edge_tts",
                    start_time=0.15,
                    end_time=2.50,
                    duration=2.35,
                    asset_path=str(seg1_wav),
                ),
                AudioSegment(
                    segment_id=f"dlg_{sh['shot_id']}_0",
                    track="dialogue",
                    speaker_id="char_01",
                    shot_id=sh["shot_id"],
                    scene_number=sh["scene_number"],
                    text="Line 2",
                    voice_id="v_pro",
                    tts_engine="edge_tts",
                    start_time=1.00,  # Overlapping on purpose
                    end_time=3.00,
                    duration=2.00,
                    asset_path=str(seg2_wav),
                ),
            ],
        )
        (ws_dir / "audio_plan.json").write_text(plan.model_dump_json(indent=2), encoding="utf-8")

        # Put two approved speech lines in DB matching those segment IDs
        self.orch.db.upsert_speech_line(
            {
                "story_id": self.story_id,
                "line_id": f"nar_{sh['shot_id']}",
                "shot_id": sh["shot_id"],
                "scene_number": sh["scene_number"],
                "track": "narration",
                "character_id": "narrator",
                "voice_id": "v_nar",
                "model_id": "sonic-3.6",
                "original_text": "Line 1",
                "spoken_text": "लाइन एक",
                "status": "approved",
                "audio_path": str(src1_wav),
                "duration": 1.2,
            }
        )
        self.orch.db.upsert_speech_line(
            {
                "story_id": self.story_id,
                "line_id": f"dlg_{sh['shot_id']}_0",
                "shot_id": sh["shot_id"],
                "scene_number": sh["scene_number"],
                "track": "dialogue",
                "character_id": "char_01",
                "voice_id": "v_pro",
                "model_id": "sonic-3.6",
                "original_text": "Line 2",
                "spoken_text": "लाइन दो",
                "status": "approved",
                "audio_path": str(src2_wav),
                "duration": 1.2,
            }
        )

        self.vd.apply_approved_audio_to_project(self.story_id)
        updated = AudioPlan.model_validate_json((ws_dir / "audio_plan.json").read_text(encoding="utf-8"))
        sp = sorted([s for s in updated.segments if s.track in ("narration", "dialogue")], key=lambda s: s.start_time)
        self.assertEqual(len(sp), 2)
        self.assertLess(sp[0].end_time, sp[1].start_time)
        self.assertGreaterEqual(sp[1].start_time - sp[0].end_time, 0.20)


if __name__ == "__main__":
    unittest.main()

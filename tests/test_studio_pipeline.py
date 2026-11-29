"""Comprehensive unit and end-to-end tests for AI Story Studio (0 Google Flow credits spent)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.dashboard import server
from app.flow_automation.validator import ClipValidator
from app.models import ExportRequest, StoryRequest
from app.studio_orchestrator import StudioOrchestrator
from app.tts.engine import TTSEngine


class TestAIStoryStudio(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.db_path = self.tmp_path / "test_studio.db"
        self.projects_dir = self.tmp_path / "projects"
        self.orch = StudioOrchestrator(db_path=self.db_path, projects_root=self.projects_dir)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_01_story_bibles_storyboard_and_budget_guardrails(self) -> None:
        req = StoryRequest(
            story_idea="A watchmaker finds a pocket watch running backwards before a storm",
            genre="Mystery",
            language="English",
            duration_seconds=24,
            video_format="YouTube Shorts 9:16",
            credit_budget=15.0,
        )
        snap = self.orch.create_story_project(req)
        story_id = snap["story"]["story_id"]

        self.assertEqual(snap["concept"]["aspect_ratio"], "9:16")
        self.assertGreaterEqual(len(snap["screenplay"]["scenes"]), 4)
        self.assertGreaterEqual(len(snap["characters"]), 1)
        self.assertGreaterEqual(len(snap["locations"]), 1)

        # Verify Storyboard duration closely matches requested 24s and respects clip limits
        shots = snap["shots"]
        self.assertGreaterEqual(len(shots), 4)
        total_sb = sum(s["estimated_duration"] for s in shots)
        self.assertAlmostEqual(total_sb, 24.0, delta=0.5)
        for s in shots:
            self.assertLessEqual(s["estimated_duration"], 8.5)
            self.assertIn("flow_prompt", s)
            self.assertTrue(len(s["flow_prompt"]) > 30)

        # Visual storyboard image exists
        ws = self.orch.get_workspace(story_id)
        self.assertTrue((ws.subdir("05_STORYBOARD") / "storyboard.png").exists())
        self.assertTrue((ws.subdir("06_FLOW_PROMPTS") / "flow_agent_packet.json").exists())

        # Budget guardrail: unverified cost (None) pauses before spending credits
        video_jobs = [g for g in snap["generations"] if g["job_type"] == "video_clip"]
        ok_none, msg_none = self.orch.flow_queue.check_budget_for_job(
            story_id, video_jobs[0]["generation_id"], verified_credit_cost=None
        )
        self.assertFalse(ok_none)
        self.assertIn("not verified", msg_none.lower())

        # Budget guardrail: cost exceeding budget pauses
        ok_over, msg_over = self.orch.flow_queue.check_budget_for_job(
            story_id, video_jobs[1]["generation_id"], verified_credit_cost=20.0
        )
        self.assertFalse(ok_over)
        self.assertIn("exceeded", msg_over.lower())

    def test_02_recovery_preserves_completed_and_skips_regeneration(self) -> None:
        req = StoryRequest(
            story_idea="A courier delivers a sealed envelope to an abandoned lighthouse",
            genre="Thriller",
            language="English",
            duration_seconds=20,
            video_format="YouTube Shorts 9:16",
        )
        snap = self.orch.create_story_project(req, include_ref_image_jobs=False)
        story_id = snap["story"]["story_id"]
        gens = self.orch.db.get_generations(story_id)
        self.assertGreaterEqual(len(gens), 4)

        # Simulate first job completed, second interrupted in_progress
        self.orch.db.update_generation(gens[0]["generation_id"], status="completed", output_path="fake.mp4")
        self.orch.db.update_generation(gens[1]["generation_id"], status="in_progress", attempt=1)

        rec = self.orch.recover_project(story_id)
        self.assertEqual(rec["recovered"], 1)
        self.assertEqual(rec["completed_preserved"], 1)
        self.assertEqual(self.orch.db.get_generation(gens[0]["generation_id"])["status"], "completed")
        self.assertEqual(self.orch.db.get_generation(gens[1]["generation_id"])["status"], "queued")

        # Rebuilding queue must NOT re-queue completed job
        ws = self.orch.get_workspace(story_id)
        from app.models import CharacterBible, EnvironmentBible, Storyboard

        chars = CharacterBible(story_id=story_id, characters=self.orch.db.get_characters(story_id))
        envs = EnvironmentBible(story_id=story_id, locations=self.orch.db.get_locations(story_id))
        sb = Storyboard(story_id=story_id, total_duration=20.0, shots=self.orch.db.get_shots(story_id))
        self.orch.flow_queue.build_queue(
            story_id, ws, chars, envs, sb, include_reference_images=False
        )
        completed_for_first = [
            g for g in self.orch.db.get_generations(story_id) if g["shot_id"] == gens[0]["shot_id"]
        ]
        self.assertEqual(len(completed_for_first), 1)
        self.assertEqual(completed_for_first[0]["status"], "completed")

    def test_03_tts_engine_language_reporting_and_local_kokoro(self) -> None:
        tts = TTSEngine()
        # Hinglish honestly reports Kokoro limitation and routes to configurable alternative
        eng, voice, warn = tts.resolve_engine_and_voice("Hinglish")
        self.assertEqual(eng, "edge_tts")
        self.assertIsNotNone(warn)

        # Local Kokoro synthesizes real WAV for English (and Hindi if Kokoro is installed locally)
        if tts.kokoro_available():
            out_en = self.tmp_path / "test_en.wav"
            res_en = tts.synthesize(text="The train stopped in total darkness.", output_wav=out_en, language="English")
            self.assertEqual(res_en.engine_used, "kokoro")
            self.assertTrue(out_en.exists())
            self.assertGreater(res_en.duration, 0.5)

    def test_04_full_end_to_end_mock_render_and_rerender(self) -> None:
        req = StoryRequest(
            story_idea="A midnight metro commuter realizes the empty train reflection is smiling back",
            genre="Horror",
            language="English",
            duration_seconds=20,
            video_format="YouTube Shorts 9:16",
            caption_style="Horror typography",
        )
        snap = self.orch.create_story_project(req)
        story_id = snap["story"]["story_id"]

        # 1. Mock Flow Generation (0 Flow credits)
        gen_res = self.orch.run_mock_generation(story_id)
        self.assertGreater(gen_res["completed"], 0)
        self.assertEqual(gen_res["failed"], 0)

        # 2. Audio Production (TTS + BGM + SFX)
        audio_plan = self.orch.generate_audio(story_id)
        self.assertGreater(len(audio_plan.segments), 2)
        self.assertTrue(Path(audio_plan.music_path).exists())

        # 3. Timeline + Subtitles + Final Render + QC (use_whisper=False for fast deterministic unit test;
        # Whisper alignment is also verified separately)
        report = self.orch.render_final_video(
            story_id,
            export_req=ExportRequest(preset_id="youtube_shorts", caption_style="Horror typography"),
            use_whisper=False,
        )
        mp4 = Path(report.final_export_path)
        self.assertTrue(mp4.exists())
        self.assertTrue(Path(report.thumbnail_path).exists())
        self.assertIsNotNone(report.qc_report)
        self.assertTrue(report.qc_report.passed, msg=f"QC errors: {report.qc_report.errors}")

        validator = ClipValidator()
        vcheck = validator.validate_video(mp4, expected_aspect="9:16", check_black=True)
        self.assertTrue(vcheck.valid, msg=vcheck.errors)
        self.assertEqual(vcheck.width, 1080)
        self.assertEqual(vcheck.height, 1920)
        self.assertAlmostEqual(vcheck.fps, 30.0, delta=0.5)

        # 4. Re-render as Instagram Reels WITHOUT regenerating clips
        report2 = self.orch.render_final_video(
            story_id,
            export_req=ExportRequest(preset_id="instagram_reels", caption_style="Bold social-media captions"),
            rebuild_timeline=False,
            use_whisper=False,
        )
        self.assertTrue(Path(report2.final_export_path).exists())
        self.assertIn("instagram_reels", report2.final_export_path)

    def test_05_dashboard_api_endpoints(self) -> None:
        # Point server singleton at isolated temp orchestrator
        old_orch = server.orchestrator
        server.orchestrator = self.orch
        try:
            client = TestClient(server.app)
            r_home = client.get("/")
            self.assertEqual(r_home.status_code, 200)
            self.assertIn("AI Story Studio", r_home.text)

            r_meta = client.get("/api/meta")
            self.assertEqual(r_meta.status_code, 200)
            self.assertIn("Horror", r_meta.json()["genres"])

            r_create = client.post(
                "/api/stories",
                json={
                    "story_idea": "A street musician hears his own melody echoing from an empty roof",
                    "genre": "Emotional",
                    "language": "English",
                    "duration_seconds": 18,
                    "video_format": "YouTube Shorts 9:16",
                },
            )
            self.assertEqual(r_create.status_code, 200)
            sid = r_create.json()["story"]["story_id"]

            r_mock = client.post(f"/api/stories/{sid}/mock-generate")
            self.assertEqual(r_mock.status_code, 200)
            self.assertEqual(r_mock.json()["failed"], 0)

            r_audio = client.post(f"/api/stories/{sid}/audio", json={"speed": 1.0})
            self.assertEqual(r_audio.status_code, 200)

            r_tl = client.post(f"/api/stories/{sid}/timeline", json={"use_whisper": False})
            self.assertEqual(r_tl.status_code, 200)

            r_rec = client.post(f"/api/stories/{sid}/recover")
            self.assertEqual(r_rec.status_code, 200)
        finally:
            server.orchestrator = old_orch

    def test_06_whisper_subtitle_alignment(self) -> None:
        from app.models import AudioPlan, AudioSegment, Timeline
        from app.media_manager.project_fs import ProjectWorkspace
        from app.subtitle_engine.subtitles import SubtitleEngine

        tts = TTSEngine()
        if not tts.kokoro_available():
            self.skipTest("Local Kokoro model not installed")

        ws = ProjectWorkspace(self.tmp_path / "whisper_proj")
        wav_path = ws.subdir("08_AUDIO") / "line.wav"
        res = tts.synthesize(
            text="The midnight train stopped silently.",
            output_wav=wav_path,
            language="English",
        )
        plan = AudioPlan(
            story_id="story_wh",
            language="English",
            tts_engine=res.engine_used,
            narration_voice=res.voice_id,
            music_mood="Thriller",
            segments=[
                AudioSegment(
                    segment_id="nar_1",
                    track="narration",
                    text="The midnight train stopped silently.",
                    start_time=0.2,
                    end_time=round(0.2 + res.duration, 3),
                    duration=res.duration,
                    asset_path=str(wav_path),
                )
            ],
        )
        tl = Timeline(
            story_id="story_wh",
            total_duration=round(0.5 + res.duration, 3),
            elements=[],
        )
        sub_info = SubtitleEngine().generate_subtitles(
            audio_plan=plan, timeline=tl, workspace=ws, use_whisper=True
        )
        self.assertTrue(sub_info["whisper_used"], "Expected faster-whisper to run locally")
        self.assertGreaterEqual(sub_info["word_count"], 5)
        self.assertTrue(Path(sub_info["srt_path"]).exists())
        self.assertTrue(Path(sub_info["ass_path"]).exists())


if __name__ == "__main__":
    unittest.main()

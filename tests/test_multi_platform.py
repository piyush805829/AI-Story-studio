"""Acceptance tests for Multi-Platform Storytelling Engine (3 Reels, 3 Shorts, 1 Full Film)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.dashboard import server
from app.distribution.platform_rules import PlatformComplianceValidator
from app.flow_automation.queue_manager import MockFlowAdapter
from app.flow_automation.validator import ClipValidator
from app.models import StoryRequest
from app.studio_orchestrator import StudioOrchestrator


class TestMultiPlatformStorytelling(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.orch = StudioOrchestrator(
            db_path=self.tmp_path / "mp_studio.db",
            projects_root=self.tmp_path / "projects",
        )
        self.validator = ClipValidator()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_01_shorts_eligibility_rejects_over_180s_reels(self) -> None:
        comp = PlatformComplianceValidator()
        # 240s video is valid on Instagram Reels (up to 20 min) with discovery warning,
        # but MUST be rejected for YouTube Shorts (max 180s).
        reels_res = comp.check_pre_export(
            platform="instagram_reels", estimated_duration=240.0, aspect_ratio="9:16"
        )
        shorts_res = comp.check_pre_export(
            platform="youtube_shorts", estimated_duration=240.0, aspect_ratio="9:16"
        )
        self.assertTrue(reels_res.eligible)
        self.assertTrue(len(reels_res.warnings) > 0)
        self.assertFalse(shorts_res.eligible)
        self.assertTrue(any("180" in e for e in shorts_res.errors))

    def test_02_master_story_3_reels_3_shorts_1_full_film_and_stale_rebuild(self) -> None:
        req = StoryRequest(
            story_idea="A late-night metro passenger finds an old brass key on an empty train seat",
            genre="Thriller",
            language="English",
            duration_seconds=36,
            video_format="YouTube 16:9",
            story_title="The Last Metro Key",
            multi_platform=True,
            requested_episodes=3,
        )
        snap = self.orch.create_story_project(req, include_ref_image_jobs=False)
        story_id = snap["story"]["story_id"]

        # 1. Verify Master Story + 3 Episodes + 10-point Continuity Manager
        self.assertEqual(len(snap["episodes"]), 3)
        self.assertGreaterEqual(len(snap["screenplay"]["scenes"]), 6)
        self.assertTrue(snap["latest_continuity"]["report"]["passed"])

        # Chronological non-overlapping scene coverage across episodes
        covered: list[int] = []
        for ep in snap["episodes"]:
            covered.extend(range(ep["start_scene"], ep["end_scene"] + 1))
        self.assertEqual(covered, [sc["scene_number"] for sc in snap["screenplay"]["scenes"]])

        # Verify shared center-safe 16:9 framing on master shots (single generation for all 3 platforms)
        for sh in snap["shots"]:
            self.assertEqual(sh["aspect_ratio"], "16:9")
            self.assertEqual(sh["framing_strategy"], "center_safe_16_9")
            self.assertIn("full_film", sh["used_in_outputs"])

        # 2. Generate shared clips ONCE + master audio ONCE
        gen_res = self.orch.run_mock_generation(story_id)
        self.assertEqual(gen_res["failed"], 0)
        self.assertEqual(gen_res["completed"], len(snap["shots"]))

        audio_plan = self.orch.generate_audio(story_id)
        self.assertGreater(len(audio_plan.segments), 3)

        # 3. Export ALL THREE connected platform formats
        all_out = self.orch.export_all_platforms(story_id, full_film_fps=24, use_whisper=False)
        reels = all_out["instagram_reels"]
        shorts = all_out["youtube_shorts"]
        full_film = all_out["youtube_full_film"]

        self.assertEqual(len(reels), 3)
        self.assertEqual(len(shorts), 3)
        self.assertEqual(full_film["status"], "completed")

        # Validate every Reels MP4 (9:16 1080x1920 @ 30fps) & publishing metadata
        for r in reels:
            self.assertEqual(r["status"], "completed", msg=r["errors"])
            vc = self.validator.validate_video(r["file_path"], expected_aspect="9:16", check_black=False)
            self.assertTrue(vc.valid, msg=vc.errors)
            self.assertEqual((vc.width, vc.height), (1080, 1920))
            self.assertAlmostEqual(vc.fps, 30.0, delta=0.5)
            self.assertTrue(Path(r["subtitle_path"]).exists())
            self.assertTrue(Path(r["thumbnail_path"]).exists())
            self.assertFalse(r["publishing_metadata"]["auto_publish"])

        # Validate every Shorts MP4 (9:16 1080x1920 @ 30fps, <= 180s, distinct adaptation)
        for idx, sh_ex in enumerate(shorts):
            self.assertEqual(sh_ex["status"], "completed", msg=sh_ex["errors"])
            vc = self.validator.validate_video(sh_ex["file_path"], expected_aspect="9:16", check_black=False)
            self.assertTrue(vc.valid, msg=vc.errors)
            self.assertEqual((vc.width, vc.height), (1080, 1920))
            self.assertLessEqual(vc.duration, 180.0)
            self.assertIn("#Shorts", sh_ex["publishing_metadata"]["title"])
            self.assertEqual(sh_ex["publishing_metadata"]["related_full_film_title"], "The Last Metro Key")
            # Distinct file & distinct subtitle/adaptation from Reels
            self.assertNotEqual(sh_ex["file_path"], reels[idx]["file_path"])

        # Validate Full Film (16:9 1920x1080 @ 24fps, complete story, chapters metadata)
        vc_ff = self.validator.validate_video(full_film["file_path"], expected_aspect="16:9", check_black=False)
        self.assertTrue(vc_ff.valid, msg=vc_ff.errors)
        self.assertEqual((vc_ff.width, vc_ff.height), (1920, 1080))
        self.assertAlmostEqual(vc_ff.fps, 24.0, delta=0.5)
        self.assertEqual(len(full_film["publishing_metadata"]["chapters"]), 3)
        self.assertTrue(bool(full_film["publishing_metadata"]["thumbnail_prompt"]))

        # Full film runtime should be approximately the sum of episodes (no duplicated episode content)
        sum_reels_dur = sum(r["runtime"] for r in reels)
        self.assertAlmostEqual(vc_ff.duration, sum_reels_dur, delta=3.0)

        # 4. Shared Asset Dependency Tracking: replace shot S01_SH01 -> ONLY ep_01 & full_film go stale!
        ws = self.orch.get_workspace(story_id)
        replacement_clip = ws.subdir("11_PREVIEWS") / "replacement_s01_sh01.mp4"
        MockFlowAdapter._render_mock_video(
            replacement_clip,
            label="REPLACED S01_SH01",
            duration=float(snap["shots"][0]["estimated_duration"]),
            width=960,
            height=540,
            seed_idx=4,
        )
        rep_res = self.orch.replace_shot_clip(story_id, "S01_SH01", replacement_clip)
        self.assertTrue(rep_res["valid"])
        affected = set(rep_res["affected_exports"])
        self.assertEqual(
            affected,
            {f"{story_id}__reels__ep_01", f"{story_id}__shorts__ep_01", f"{story_id}__full_film"},
        )

        rebuilt = self.orch.rebuild_stale_exports(story_id, use_whisper=False)
        self.assertEqual(len(rebuilt), 3)

        # Confirm zero stale exports remain
        exports_after = self.orch.db.get_platform_exports(story_id)
        self.assertFalse(any(e["needs_rebuild"] for e in exports_after))

    def test_03_distribution_api_routes(self) -> None:
        old_orch = server.orchestrator
        server.orchestrator = self.orch
        try:
            client = TestClient(server.app)
            r_create = client.post(
                "/api/stories",
                json={
                    "story_idea": "Two siblings unlock an attic radio that broadcasts tomorrow's news",
                    "genre": "Sci-fi",
                    "language": "English",
                    "duration_seconds": 36,
                    "video_format": "YouTube 16:9",
                    "multi_platform": True,
                    "requested_episodes": 3,
                },
            )
            self.assertEqual(r_create.status_code, 200)
            sid = r_create.json()["story"]["story_id"]
            self.assertEqual(len(r_create.json()["episodes"]), 3)

            r_plan = client.post(f"/api/stories/{sid}/distribution/plan", json={"requested_episodes": 3})
            self.assertEqual(r_plan.status_code, 200)
            self.assertTrue(r_plan.json()["continuity"]["passed"])
        finally:
            server.orchestrator = old_orch


if __name__ == "__main__":
    unittest.main()

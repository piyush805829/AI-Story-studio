"""CLI entry point for AI Story Studio orchestration, Flow clip registration, and dashboard server."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.models import ExportRequest, StoryRequest
from app.studio_orchestrator import StudioOrchestrator


def main() -> None:
    ap = argparse.ArgumentParser(description="AI Story Studio CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_srv = sub.add_parser("serve", help="Run the FastAPI dashboard server")
    p_srv.add_argument("--host", default="127.0.0.1")
    p_srv.add_argument("--port", type=int, default=8765)

    p_new = sub.add_parser("create", help="Create a new story project")
    p_new.add_argument("--idea", required=True)
    p_new.add_argument("--genre", default="Thriller")
    p_new.add_argument("--language", default="Hinglish")
    p_new.add_argument("--duration", type=int, default=75)
    p_new.add_argument("--format", default="YouTube Shorts 9:16")
    p_new.add_argument("--title", default=None)
    p_new.add_argument("--model", default="Omni 1.2 Flash")
    p_new.add_argument("--budget", type=float, default=100.0)
    p_new.add_argument("--multi-platform", action="store_true")
    p_new.add_argument("--episodes", type=int, default=None)

    sub.add_parser("list", help="List existing stories")

    p_del = sub.add_parser("delete", help="Delete a story project and its files")
    p_del.add_argument("story_id")
    p_del.add_argument("--keep-files", action="store_true", help="Keep files on disk, only delete from DB")

    p_rec = sub.add_parser("recover", help="Recover interrupted jobs for a story")
    p_rec.add_argument("story_id")

    p_reg = sub.add_parser("register-clip", help="Validate and register a downloaded Flow clip")
    p_reg.add_argument("story_id")
    p_reg.add_argument("shot_id")
    p_reg.add_argument("clip_path")
    p_reg.add_argument("--credits", type=float, default=0.0)

    p_ref = sub.add_parser("register-ref", help="Validate and register a character/env reference image")
    p_ref.add_argument("story_id")
    p_ref.add_argument("job_type", choices=["character_ref", "environment_ref"])
    p_ref.add_argument("key_id")
    p_ref.add_argument("image_path")
    p_ref.add_argument("--credits", type=float, default=0.0)

    p_mock = sub.add_parser("mock-run", help="Run full offline mock pipeline (0 Flow credits)")
    p_mock.add_argument("story_id")

    p_aud = sub.add_parser("audio", help="Generate narration, dialogue, music, and SFX")
    p_aud.add_argument("story_id")
    p_aud.add_argument("--voice", default=None)
    p_aud.add_argument("--speed", type=float, default=1.0)

    p_rnd = sub.add_parser("render", help="Build timeline/captions and render final MP4")
    p_rnd.add_argument("story_id")
    p_rnd.add_argument("--preset", default="youtube_shorts")
    p_rnd.add_argument("--no-captions", action="store_true")
    p_rnd.add_argument("--no-grade", action="store_true")

    p_pe = sub.add_parser("plan-episodes", help="Divide master story into episodes & check continuity")
    p_pe.add_argument("story_id")
    p_pe.add_argument("--episodes", type=int, default=None)

    p_ex = sub.add_parser("export-all", help="Export Instagram Reels, YouTube Shorts, and YouTube Full Film")
    p_ex.add_argument("story_id")
    p_ex.add_argument("--fps", type=int, default=24)

    p_rs = sub.add_parser("rebuild-stale", help="Rebuild only exports affected by updated shots")
    p_rs.add_argument("story_id")

    args = ap.parse_args()
    orch = StudioOrchestrator()

    if args.cmd == "serve":
        import uvicorn

        uvicorn.run("app.dashboard.server:app", host=args.host, port=args.port, reload=False)
        return

    if args.cmd == "create":
        snap = orch.create_story_project(
            StoryRequest(
                story_idea=args.idea,
                genre=args.genre,
                language=args.language,
                duration_seconds=args.duration,
                video_format=args.format,
                story_title=args.title,
                flow_model=args.model,
                credit_budget=args.budget,
                multi_platform=args.multi_platform,
                requested_episodes=args.episodes,
            )
        )
        print(json.dumps({"story_id": snap["story"]["story_id"], "project_dir": snap["story"]["project_dir"], "shots": len(snap["shots"])}, indent=2))
        return

    if args.cmd == "list":
        print(json.dumps(orch.db.list_stories(), indent=2))
        return

    if args.cmd == "delete":
        res = orch.delete_story_project(args.story_id, delete_files=not args.keep_files)
        print(json.dumps(res, indent=2))
        return

    if args.cmd == "recover":
        print(json.dumps(orch.recover_project(args.story_id), indent=2))
        return

    if args.cmd == "register-clip":
        res = orch.replace_shot_clip(args.story_id, args.shot_id, args.clip_path)
        print(json.dumps(res, indent=2))
        return

    if args.cmd == "register-ref":
        ws = orch.get_workspace(args.story_id)
        ok, msg, saved = orch.flow_queue.register_reference_image(
            story_id=args.story_id,
            job_type=args.job_type,
            key_id=args.key_id,
            image_path=args.image_path,
            actual_credits=args.credits,
            workspace=ws,
        )
        print(json.dumps({"valid": ok, "message": msg, "path": saved}, indent=2))
        return

    if args.cmd == "mock-run":
        gen = orch.run_mock_generation(args.story_id)
        aud = orch.generate_audio(args.story_id)
        rep = orch.render_final_video(args.story_id)
        print(json.dumps({"generation": gen, "audio_segments": len(aud.segments), "export": rep.final_export_path, "qc_passed": rep.qc_report.passed if rep.qc_report else None}, indent=2))
        return

    if args.cmd == "audio":
        plan = orch.generate_audio(args.story_id, narration_voice=args.voice, speed=args.speed)
        print(json.dumps({"segments": len(plan.segments), "warnings": plan.warnings}, indent=2))
        return

    if args.cmd == "render":
        rep = orch.render_final_video(
            args.story_id,
            export_req=ExportRequest(
                preset_id=args.preset,
                burn_captions=not args.no_captions,
                apply_color_grade=not args.no_grade,
            ),
        )
        print(json.dumps(rep.model_dump(), indent=2))
        return

    if args.cmd == "plan-episodes":
        print(json.dumps(orch.plan_distribution(args.story_id, requested_episodes=args.episodes), indent=2))
        return

    if args.cmd == "export-all":
        print(json.dumps(orch.export_all_platforms(args.story_id, full_film_fps=args.fps), indent=2))
        return

    if args.cmd == "rebuild-stale":
        print(json.dumps(orch.rebuild_stale_exports(args.story_id), indent=2))
        return


if __name__ == "__main__":
    main()

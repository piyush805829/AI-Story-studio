"""Unified AI Story Studio Orchestrator coordinating all 11 production stages and recovery."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from app.audio_director.director import AudioDirector
from app.character_bible.bible import CharacterBibleBuilder
from app.config import DEFAULT_DB_PATH, PROJECTS_DIR
from app.database.db import StudioDatabase
from app.distribution.engine import DistributionEngine
from app.environment_design.bible import EnvironmentBibleBuilder
from app.flow_automation.queue_manager import FlowQueueManager, MockFlowAdapter
from app.media_manager.project_fs import ProjectWorkspace
from app.models import (
    AudioPlan,
    CharacterBible,
    EnvironmentBible,
    ExportRequest,
    RenderReport,
    Screenplay,
    Storyboard,
    StoryConcept,
    StoryRequest,
    Timeline,
)
from app.rendering.qc import QualityController
from app.rendering.renderer import FinalRenderer
from app.screenplay.engine import ScreenplayEngine
from app.storyboard.planner import StoryboardPlanner
from app.subtitle_engine.subtitles import SubtitleEngine
from app.timeline_editor.editor import TimelineEditor
from app.tts.engine import TTSEngine
from app.voice_director.director import VoiceDirector


class StudioOrchestrator:
    """High-level coordinator connecting SQLite, filesystem workspace, and all production engines."""

    def __init__(
        self,
        db_path: Path | str | None = None,
        projects_root: Path | str | None = None,
        tts_engine: str = "auto",
    ) -> None:
        self.db = StudioDatabase(db_path or DEFAULT_DB_PATH)
        self.projects_root = Path(projects_root) if projects_root else PROJECTS_DIR
        self.director = StoryDirectorImport()
        self.screenplay_engine = ScreenplayEngine()
        self.char_builder = CharacterBibleBuilder()
        self.env_builder = EnvironmentBibleBuilder()
        self.storyboard_planner = StoryboardPlanner()
        self.flow_queue = FlowQueueManager(self.db)
        self.audio_director = AudioDirector(self.db, tts_engine=TTSEngine(tts_engine))
        self.timeline_editor = TimelineEditor(self.db)
        self.subtitle_engine = SubtitleEngine()
        self.qc = QualityController(self.db)
        self.renderer = FinalRenderer(self.db, self.qc)
        self.distribution = DistributionEngine(self.db)
        self.voice_director = VoiceDirector(self.db)

    def create_story_project(
        self,
        request: StoryRequest,
        *,
        custom_concept: dict[str, Any] | None = None,
        custom_screenplay: dict[str, Any] | None = None,
        custom_characters: list[dict[str, Any]] | None = None,
        custom_locations: list[dict[str, Any]] | None = None,
        custom_shots: list[dict[str, Any]] | None = None,
        include_ref_image_jobs: bool = True,
    ) -> dict[str, Any]:
        concept = self.director.develop_concept(request, custom_concept=custom_concept)
        workspace = ProjectWorkspace.create_for_story(concept.slug, self.projects_root)

        self.db.create_story(
            story_id=concept.story_id,
            slug=workspace.root.name,
            title=concept.story_title,
            genre=concept.genre,
            language=concept.language,
            video_format=concept.video_format,
            aspect_ratio=concept.aspect_ratio,
            target_duration_seconds=concept.target_duration_seconds,
            visual_style=concept.visual_style,
            credit_budget=request.credit_budget,
            flow_model=request.flow_model,
            caption_style=request.caption_style,
            project_dir=str(workspace.root),
            request_data=request.model_dump(),
        )

        # Copy any user-supplied reference media into project workspace
        for idx, ref_img in enumerate(request.reference_images):
            p = Path(ref_img)
            if p.exists():
                workspace.copy_asset(p, "03_CHARACTERS", f"user_ref_{idx}{p.suffix}")

        workspace.write_json("01_STORY", "request.json", request.model_dump())
        workspace.write_json("01_STORY", "story_concept.json", concept.model_dump())
        self.db.update_story_stage(
            concept.story_id, "story_developed", title=concept.story_title, concept_data=concept.model_dump()
        )

        # Phase 2: Screenplay
        screenplay = self.screenplay_engine.build_screenplay(
            concept,
            request,
            multi_platform=request.multi_platform,
            custom_screenplay=custom_screenplay,
        )
        workspace.write_json("02_SCREENPLAY", "screenplay.json", screenplay.model_dump())
        self.db.save_scenes(concept.story_id, [s.model_dump() for s in screenplay.scenes])
        self.db.update_story_stage(
            concept.story_id, "screenplay_ready", screenplay_data=screenplay.model_dump()
        )

        # Phase 3: Character & Environment Bibles
        characters = self.char_builder.build_bible(
            concept, screenplay, request, custom_characters=custom_characters
        )
        environments = self.env_builder.build_bible(
            concept, screenplay, custom_locations=custom_locations
        )
        workspace.write_json("03_CHARACTERS", "character_bible.json", characters.model_dump())
        workspace.write_json("04_ENVIRONMENTS", "environment_bible.json", environments.model_dump())
        self.db.upsert_characters(concept.story_id, [c.model_dump() for c in characters.characters])
        self.db.upsert_locations(concept.story_id, [l.model_dump() for l in environments.locations])
        self.db.update_story_stage(concept.story_id, "bibles_ready")

        # Phase 4: Storyboard & Shot Prompts
        storyboard = self.storyboard_planner.build_storyboard(
            concept,
            screenplay,
            characters,
            environments,
            flow_model=request.flow_model,
            multi_platform=request.multi_platform,
            custom_shots=custom_shots,
        )
        workspace.write_json("05_STORYBOARD", "storyboard.json", storyboard.model_dump())
        self.storyboard_planner.render_visual_storyboard(
            storyboard, workspace.subdir("05_STORYBOARD") / "storyboard.png"
        )
        workspace.write_json(
            "06_FLOW_PROMPTS",
            "shot_prompts.json",
            [
                {
                    "shot_id": s.shot_id,
                    "scene_number": s.scene_number,
                    "duration": s.estimated_duration,
                    "model": s.flow_model,
                    "aspect_ratio": s.aspect_ratio,
                    "reference_images": s.reference_images,
                    "flow_prompt": s.flow_prompt,
                }
                for s in storyboard.shots
            ],
        )
        self.db.upsert_shots(concept.story_id, [s.model_dump() for s in storyboard.shots])

        # Phase 5 Queue
        self.flow_queue.build_queue(
            concept.story_id,
            workspace,
            characters,
            environments,
            storyboard,
            include_reference_images=include_ref_image_jobs,
        )
        if request.multi_platform:
            self.distribution.plan_distribution(
                concept.story_id, requested_episodes=request.requested_episodes
            )
        self.db.update_story_stage(concept.story_id, "queued_for_flow")
        return self.get_project_snapshot(concept.story_id)

    def get_workspace(self, story_id: str) -> ProjectWorkspace:
        story = self.db.get_story(story_id)
        if not story:
            raise ValueError(f"Story not found: {story_id}")
        return ProjectWorkspace(story["project_dir"])

    def delete_story_project(self, story_id: str, delete_files: bool = True) -> dict[str, Any]:
        story = self.db.get_story(story_id)
        if not story:
            raise ValueError(f"Story not found: {story_id}")
        project_dir_str = story.get("project_dir")
        project_dir = Path(project_dir_str) if project_dir_str else None

        # Delete database entry (cascades to all relational tables)
        deleted_db = self.db.delete_story(story_id)

        # Delete physical files on disk if requested
        files_removed = False
        if delete_files and project_dir and project_dir.exists():
            import shutil
            shutil.rmtree(project_dir, ignore_errors=True)
            files_removed = not project_dir.exists()

        return {
            "story_id": story_id,
            "deleted_from_db": deleted_db,
            "files_removed": files_removed,
            "project_dir": str(project_dir) if project_dir else None,
        }

    def get_project_snapshot(self, story_id: str) -> dict[str, Any]:
        story = self.db.get_story(story_id)
        if not story:
            raise ValueError(f"Story not found: {story_id}")
        ws = ProjectWorkspace(story["project_dir"])
        concept = json.loads(story["concept_json"]) if story.get("concept_json") else None
        screenplay = json.loads(story["screenplay_json"]) if story.get("screenplay_json") else None
        characters = self.db.get_characters(story_id)
        locations = self.db.get_locations(story_id)
        shots = self.db.get_shots(story_id)
        generations = self.db.get_generations(story_id)
        video_assets = self.db.get_active_video_assets(story_id)
        audio_assets = self.db.get_audio_assets(story_id)
        timeline = ws.read_json("10_TIMELINE", "timeline.json")
        render_jobs = self.db.get_render_jobs(story_id)
        qc = self.db.get_latest_qc_report(story_id)
        flow_packet = ws.read_json("06_FLOW_PROMPTS", "flow_agent_packet.json")

        total_clips = sum(1 for g in generations if g["job_type"] == "video_clip")
        done_clips = sum(
            1 for g in generations if g["job_type"] == "video_clip" and g["status"] == "completed"
        )
        episodes = self.db.get_episodes(story_id)
        platform_exports = self.db.get_platform_exports(story_id)
        latest_continuity = self.db.get_latest_continuity_report(story_id)
        completed_exports = sum(1 for e in platform_exports if e["status"] == "completed")
        stale_exports = sum(1 for e in platform_exports if e.get("needs_rebuild"))
        full_film_rec = next((e for e in platform_exports if e["platform"] == "youtube_full_film"), None)

        return {
            "story": story,
            "concept": concept,
            "screenplay": screenplay,
            "characters": characters,
            "locations": locations,
            "shots": shots,
            "generations": generations,
            "generation_progress": {
                "clips_completed": done_clips,
                "clips_total": total_clips,
                "percent": round((done_clips / total_clips) * 100, 1) if total_clips else 0.0,
            },
            "video_assets": video_assets,
            "audio_assets": audio_assets,
            "audio_plan": ws.read_json("08_AUDIO", "audio_plan.json"),
            "timeline": timeline,
            "flow_packet": flow_packet,
            "render_jobs": render_jobs,
            "latest_qc": qc,
            "episodes": episodes,
            "platform_exports": platform_exports,
            "latest_continuity": latest_continuity,
            "distribution_summary": {
                "total_episodes": len(episodes),
                "completed_episodes_reels": sum(
                    1 for e in platform_exports if e["platform"] == "instagram_reels" and e["status"] == "completed"
                ),
                "completed_episodes_shorts": sum(
                    1 for e in platform_exports if e["platform"] == "youtube_shorts" and e["status"] == "completed"
                ),
                "pending_renders": sum(
                    1 for e in platform_exports if e["status"] in ("pending", "failed") or e.get("needs_rebuild")
                ),
                "stale_exports": stale_exports,
                "full_film_status": full_film_rec["status"] if full_film_rec else "not_planned",
                "shared_assets": len(video_assets),
                "export_progress_percent": round((completed_exports / len(platform_exports)) * 100, 1)
                if platform_exports
                else 0.0,
            },
            "voice_bible": self.db.get_voice_bible(story_id),
            "voice_auditions": self.db.get_voice_auditions(story_id),
            "pronunciation_dictionary": self.db.get_pronunciation_dictionary(story_id),
            "speech_lines": self.db.get_speech_lines(story_id),
            "tts_usage": self.db.get_tts_usage_summary(story_id),
            "files": ws.summary(),
        }

    def run_mock_generation(self, story_id: str, simulated_cost: float = 0.0) -> dict[str, Any]:
        ws = self.get_workspace(story_id)
        adapter = MockFlowAdapter(self.flow_queue)
        summary = adapter.run_all_queued(story_id, ws, simulated_cost_per_clip=simulated_cost)
        self.db.update_story_stage(story_id, "clips_ready")
        return summary

    def recover_project(self, story_id: str) -> dict[str, int]:
        res = self.db.recover_interrupted_jobs(story_id)
        ws = self.get_workspace(story_id)
        self.flow_queue.write_browser_agent_packet(story_id, ws)
        return res

    def replace_shot_clip(self, story_id: str, shot_id: str, clip_path: Path | str) -> dict[str, Any]:
        ws = self.get_workspace(story_id)
        gens = [g for g in self.db.get_generations(story_id, job_type="video_clip") if g["shot_id"] == shot_id]
        gen_id = gens[-1]["generation_id"] if gens else None
        res = self.flow_queue.register_generated_clip(
            story_id=story_id,
            shot_id=shot_id,
            clip_path=clip_path,
            generation_id=gen_id,
            workspace=ws,
        )
        affected = self.db.mark_affected_exports_stale(story_id, shot_id) if res.valid else []
        out = res.to_dict()
        out["affected_exports"] = affected
        return out

    def plan_distribution(
        self,
        story_id: str,
        *,
        requested_episodes: int | None = None,
        custom_episodes: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        return self.distribution.plan_distribution(
            story_id, requested_episodes=requested_episodes, custom_episodes=custom_episodes
        )

    def export_reels_batch(self, story_id: str, *, use_whisper: bool = True) -> list[dict[str, Any]]:
        return self.distribution.export_batch_reels(story_id, use_whisper=use_whisper)

    def export_shorts_batch(self, story_id: str, *, use_whisper: bool = True) -> list[dict[str, Any]]:
        return self.distribution.export_batch_shorts(story_id, use_whisper=use_whisper)

    def export_full_film(
        self, story_id: str, *, fps: int = 24, use_whisper: bool = True
    ) -> dict[str, Any]:
        return self.distribution.export_youtube_full_film(story_id, fps=fps, use_whisper=use_whisper)

    def export_all_platforms(
        self, story_id: str, *, full_film_fps: int = 24, use_whisper: bool = True
    ) -> dict[str, Any]:
        return self.distribution.export_all_platforms(
            story_id, full_film_fps=full_film_fps, use_whisper=use_whisper
        )

    def rebuild_stale_exports(self, story_id: str, *, use_whisper: bool = True) -> list[dict[str, Any]]:
        return self.distribution.rebuild_stale_exports(story_id, use_whisper=use_whisper)

    def generate_audio(
        self,
        story_id: str,
        *,
        narration_voice: str | None = None,
        music_preference: str | None = None,
        speed: float = 1.0,
    ) -> AudioPlan:
        story = self.db.get_story(story_id)
        if not story:
            raise ValueError(f"Story not found: {story_id}")
        ws = ProjectWorkspace(story["project_dir"])
        concept = StoryConcept.model_validate(json.loads(story["concept_json"]))
        screenplay = Screenplay.model_validate(json.loads(story["screenplay_json"]))
        characters = CharacterBible(story_id=story_id, characters=self.db.get_characters(story_id))
        storyboard = Storyboard(
            story_id=story_id,
            total_duration=sum(float(s["estimated_duration"]) for s in self.db.get_shots(story_id)),
            shots=self.db.get_shots(story_id),
        )
        plan = self.audio_director.produce_audio(
            story_id=story_id,
            concept=concept,
            screenplay=screenplay,
            characters=characters,
            storyboard=storyboard,
            workspace=ws,
            narration_voice=narration_voice,
            music_preference=music_preference,
            speed=speed,
        )
        self.db.update_story_stage(story_id, "audio_ready")
        return plan

    def build_timeline_and_subtitles(
        self,
        story_id: str,
        *,
        caption_style: str | None = None,
        use_whisper: bool = True,
    ) -> dict[str, Any]:
        story = self.db.get_story(story_id)
        if not story:
            raise ValueError(f"Story not found: {story_id}")
        ws = ProjectWorkspace(story["project_dir"])
        concept = StoryConcept.model_validate(json.loads(story["concept_json"]))
        storyboard = Storyboard(
            story_id=story_id,
            total_duration=sum(float(s["estimated_duration"]) for s in self.db.get_shots(story_id)),
            shots=self.db.get_shots(story_id),
        )
        audio_raw = ws.read_json("08_AUDIO", "audio_plan.json")
        if not audio_raw:
            raise RuntimeError("Audio plan missing. Generate audio first.")
        audio_plan = AudioPlan.model_validate(audio_raw)

        style = caption_style or story["caption_style"] or "Storytelling captions"
        timeline = self.timeline_editor.build_timeline(
            story_id=story_id,
            concept=concept,
            storyboard=storyboard,
            audio_plan=audio_plan,
            workspace=ws,
            caption_style=style,
        )
        subs = self.subtitle_engine.generate_subtitles(
            audio_plan=audio_plan,
            timeline=timeline,
            workspace=ws,
            caption_style=style,
            use_whisper=use_whisper,
        )
        self.db.update_story_stage(story_id, "timeline_ready")
        return {"timeline": timeline.model_dump(), "subtitles": subs}

    def render_final_video(
        self,
        story_id: str,
        *,
        export_req: ExportRequest | None = None,
        rebuild_timeline: bool = True,
        use_whisper: bool = True,
    ) -> RenderReport:
        story = self.db.get_story(story_id)
        if not story:
            raise ValueError(f"Story not found: {story_id}")
        ws = ProjectWorkspace(story["project_dir"])
        concept = StoryConcept.model_validate(json.loads(story["concept_json"]))
        storyboard = Storyboard(
            story_id=story_id,
            total_duration=sum(float(s["estimated_duration"]) for s in self.db.get_shots(story_id)),
            shots=self.db.get_shots(story_id),
        )
        if rebuild_timeline or not ws.read_json("10_TIMELINE", "timeline.json"):
            cap_style = export_req.caption_style if export_req else None
            self.build_timeline_and_subtitles(story_id, caption_style=cap_style, use_whisper=use_whisper)

        timeline = Timeline.model_validate(ws.read_json("10_TIMELINE", "timeline.json"))
        if export_req and export_req.caption_style and export_req.caption_style != timeline.caption_style:
            audio_plan = AudioPlan.model_validate(ws.read_json("08_AUDIO", "audio_plan.json"))
            self.subtitle_engine.generate_subtitles(
                audio_plan=audio_plan,
                timeline=timeline,
                workspace=ws,
                caption_style=export_req.caption_style,
                use_whisper=use_whisper,
            )

        srt_path = ws.subdir("09_SUBTITLES") / "captions.srt"
        ass_path = ws.subdir("09_SUBTITLES") / "captions.ass"
        return self.renderer.render(
            story_id=story_id,
            concept=concept,
            storyboard=storyboard,
            timeline=timeline,
            workspace=ws,
            export_req=export_req,
            ass_path=ass_path,
            srt_path=srt_path,
        )

    def open_export_folder(self, story_id: str) -> str:
        ws = self.get_workspace(story_id)
        export_dir = ws.subdir("12_FINAL_EXPORT")
        subprocess.Popen(["explorer.exe", str(export_dir)])
        return str(export_dir)


def StoryDirectorImport():
    from app.story_director.director import StoryDirector

    return StoryDirector()

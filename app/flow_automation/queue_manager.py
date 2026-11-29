"""Google Flow generation queue manager, budget controller, Browser Agent packet builder, and Mock adapter."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from app.config import FLOW_MODEL_CAPABILITIES, WINDOWS_FONTS_DIR
from app.database.db import StudioDatabase
from app.flow_automation.validator import ClipValidationResult, ClipValidator
from app.media_manager.project_fs import ProjectWorkspace
from app.models import CharacterBible, EnvironmentBible, Storyboard


class FlowQueueManager:
    """Manages persistent Flow jobs in SQLite with idempotency, retry limits (max 2), and budget guardrails."""

    FLOW_URL = "https://flow.google.com/"

    def __init__(self, db: StudioDatabase, validator: ClipValidator | None = None) -> None:
        self.db = db
        self.validator = validator or ClipValidator()

    def build_queue(
        self,
        story_id: str,
        workspace: ProjectWorkspace,
        characters: CharacterBible,
        environments: EnvironmentBible,
        storyboard: Storyboard,
        *,
        include_reference_images: bool = True,
        force_rebuild: bool = False,
    ) -> list[dict[str, Any]]:
        """Populate generation queue in logical order: character refs -> environment refs -> video clips."""
        existing = self.db.get_generations(story_id)
        existing_by_key = {(g["job_type"], g["shot_id"]): g for g in existing}

        jobs_created: list[dict[str, Any]] = []

        if include_reference_images:
            for ch in characters.characters:
                for view_name, prompt_text in ch.reference_prompts.items():
                    key_id = f"{ch.character_id}__{view_name}"
                    prev = existing_by_key.get(("character_ref", key_id))
                    if prev and prev["status"] == "completed" and not force_rebuild:
                        continue
                    if prev and prev["status"] in ("queued", "in_progress") and not force_rebuild:
                        continue
                    pid = self.db.record_prompt(
                        story_id=story_id,
                        shot_id=key_id,
                        prompt_type="character_ref",
                        model_name="Nano Banana 2.1",
                        prompt_text=prompt_text,
                    )
                    gid = self.db.enqueue_generation(
                        story_id=story_id,
                        shot_id=key_id,
                        job_type="character_ref",
                        model_name="Nano Banana 2.1",
                        prompt_id=pid,
                        max_attempts=2,
                        metadata={"character_id": ch.character_id, "view": view_name, "prompt": prompt_text},
                    )
                    jobs_created.append(self.db.get_generation(gid))

            for loc in environments.locations:
                key_id = f"{loc.location_id}__plate"
                prev = existing_by_key.get(("environment_ref", key_id))
                if prev and prev["status"] == "completed" and not force_rebuild:
                    continue
                if prev and prev["status"] in ("queued", "in_progress") and not force_rebuild:
                    continue
                pid = self.db.record_prompt(
                    story_id=story_id,
                    shot_id=key_id,
                    prompt_type="environment_ref",
                    model_name="Nano Banana 2.1",
                    prompt_text=loc.reference_prompt,
                )
                gid = self.db.enqueue_generation(
                    story_id=story_id,
                    shot_id=key_id,
                    job_type="environment_ref",
                    model_name="Nano Banana 2.1",
                    prompt_id=pid,
                    max_attempts=2,
                    metadata={"location_id": loc.location_id, "prompt": loc.reference_prompt},
                )
                jobs_created.append(self.db.get_generation(gid))

        for shot in storyboard.shots:
            prev = existing_by_key.get(("video_clip", shot.shot_id))
            if prev and prev["status"] == "completed" and not force_rebuild:
                continue
            if prev and prev["status"] in ("queued", "in_progress") and not force_rebuild:
                continue
            pid = self.db.record_prompt(
                story_id=story_id,
                shot_id=shot.shot_id,
                prompt_type="video_clip",
                model_name=shot.flow_model,
                prompt_text=shot.flow_prompt,
                ingredients=shot.reference_images,
            )
            gid = self.db.enqueue_generation(
                story_id=story_id,
                shot_id=shot.shot_id,
                job_type="video_clip",
                model_name=shot.flow_model,
                prompt_id=pid,
                max_attempts=2,
                metadata={
                    "scene_number": shot.scene_number,
                    "shot_number": shot.shot_number,
                    "target_duration": shot.estimated_duration,
                    "aspect_ratio": shot.aspect_ratio,
                    "reference_images": shot.reference_images,
                    "prompt": shot.flow_prompt,
                },
            )
            jobs_created.append(self.db.get_generation(gid))

        self.write_browser_agent_packet(story_id, workspace)
        return self.db.get_generations(story_id)

    def check_budget_for_job(
        self,
        story_id: str,
        generation_id: str,
        *,
        verified_credit_cost: float | None,
    ) -> tuple[bool, str]:
        """Verify live-observed credit cost against story credit budget without inventing prices."""
        story = self.db.get_story(story_id)
        if not story:
            return False, f"Story not found: {story_id}"
        if verified_credit_cost is None:
            self.db.update_generation(
                generation_id,
                status="paused_budget",
                error_message="Credit cost not verified in Google Flow UI; paused before spending credits.",
            )
            return False, "Cost not verified in Flow UI — paused before spending credits."

        budget = float(story["credit_budget"])
        spent = float(story["credits_spent"])
        if spent + verified_credit_cost > budget:
            self.db.update_generation(
                generation_id,
                status="paused_budget",
                estimated_credits=verified_credit_cost,
                error_message=f"Budget exceeded: spent {spent:.2f} + cost {verified_credit_cost:.2f} > budget {budget:.2f}",
            )
            return False, f"Credit budget exceeded ({spent:.2f}/{budget:.2f})."
        self.db.update_generation(generation_id, estimated_credits=verified_credit_cost)
        return True, "Within budget"

    def register_generated_clip(
        self,
        *,
        story_id: str,
        shot_id: str,
        clip_path: Path | str,
        generation_id: str | None = None,
        actual_credits: float = 0.0,
        expected_aspect: str | None = None,
        workspace: ProjectWorkspace | None = None,
    ) -> ClipValidationResult:
        """Validate a downloaded/manual clip, copy into 07_GENERATED_CLIPS if needed, and update SQLite."""
        src = Path(clip_path)
        target_path = src
        if workspace is not None:
            dest_name = f"{shot_id}{src.suffix or '.mp4'}"
            target_path = workspace.copy_asset(src, "07_GENERATED_CLIPS", dest_name)

        story = self.db.get_story(story_id)
        aspect = expected_aspect or (story["aspect_ratio"] if story else None)
        res = self.validator.validate_video(target_path, expected_aspect=aspect)

        if res.valid:
            self.db.save_video_asset(
                story_id=story_id,
                shot_id=shot_id,
                file_path=str(target_path),
                duration=res.duration,
                width=res.width,
                height=res.height,
                fps=res.fps,
                codec=res.codec,
                is_valid=True,
                generation_id=generation_id,
                validation_data=res.to_dict(),
            )
            self.db.set_shot_status(story_id, shot_id, "completed")
            if generation_id:
                self.db.update_generation(
                    generation_id,
                    status="completed",
                    output_path=str(target_path),
                    actual_credits=actual_credits,
                    error_message="",
                )
            if actual_credits > 0:
                self.db.add_credits_spent(story_id, actual_credits)
        else:
            self.db.set_shot_status(story_id, shot_id, "failed")
            if generation_id:
                gen = self.db.get_generation(generation_id)
                attempts = int(gen["attempt"]) if gen else 1
                max_att = int(gen["max_attempts"]) if gen else 2
                next_status = "failed" if attempts >= max_att else "queued"
                self.db.update_generation(
                    generation_id,
                    status=next_status,
                    error_message="; ".join(res.errors),
                )
        return res

    def register_reference_image(
        self,
        *,
        story_id: str,
        job_type: str,
        key_id: str,
        image_path: Path | str,
        generation_id: str | None = None,
        actual_credits: float = 0.0,
        workspace: ProjectWorkspace | None = None,
    ) -> tuple[bool, str, str]:
        """Validate and save a character or environment reference image into 03_CHARACTERS or 04_ENVIRONMENTS."""
        ok, msg = self.validator.validate_image(image_path)
        if not ok:
            if generation_id:
                self.db.update_generation(generation_id, status="failed", error_message=msg)
            return False, msg, str(image_path)

        src = Path(image_path)
        subdir = "03_CHARACTERS" if job_type == "character_ref" else "04_ENVIRONMENTS"
        target_path = workspace.copy_asset(src, subdir, f"{key_id}{src.suffix or '.png'}") if workspace else src

        if job_type == "character_ref" and "__" in key_id:
            char_id, view_name = key_id.split("__", 1)
            chars = self.db.get_characters(story_id)
            for ch in chars:
                if ch["character_id"] == char_id:
                    rv = ch.setdefault("reference_views", {})
                    if view_name in ("front_view", "side_view", "full_body"):
                        rv[view_name] = str(target_path)
                    else:
                        rv.setdefault("expressions", {})[view_name] = str(target_path)
                    if rv.get("front_view"):
                        rv["approved"] = True
            self.db.upsert_characters(story_id, chars)
            if workspace:
                workspace.write_json("03_CHARACTERS", "character_bible.json", {"story_id": story_id, "characters": chars})
        elif job_type == "environment_ref" and "__" in key_id:
            loc_id, _ = key_id.split("__", 1)
            locs = self.db.get_locations(story_id)
            for loc in locs:
                if loc["location_id"] == loc_id:
                    imgs = loc.setdefault("reference_images", [])
                    if str(target_path) not in imgs:
                        imgs.append(str(target_path))
                    loc["approved"] = True
            self.db.upsert_locations(story_id, locs)
            if workspace:
                workspace.write_json("04_ENVIRONMENTS", "environment_bible.json", {"story_id": story_id, "locations": locs})

        if generation_id:
            self.db.update_generation(
                generation_id,
                status="completed",
                output_path=str(target_path),
                actual_credits=actual_credits,
                error_message="",
            )
        if actual_credits > 0:
            self.db.add_credits_spent(story_id, actual_credits)
        return True, msg, str(target_path)

    def write_browser_agent_packet(self, story_id: str, workspace: ProjectWorkspace) -> Path:
        """Write an actionable instruction packet for Antigravity's official Browser Agent."""
        story = self.db.get_story(story_id)
        gens = self.db.get_generations(story_id)
        packet = {
            "flow_url": self.FLOW_URL,
            "story_id": story_id,
            "story_title": story["title"] if story else "",
            "flow_model": story["flow_model"] if story else "Veo 3.1 - Fast",
            "aspect_ratio": story["aspect_ratio"] if story else "9:16",
            "credit_budget": story["credit_budget"] if story else 100.0,
            "credits_spent": story["credits_spent"] if story else 0.0,
            "model_capabilities": FLOW_MODEL_CAPABILITIES,
            "workflow_steps": [
                "1. Open Google Flow using the official Antigravity browser subagent.",
                "2. Verify user login; if sign-in is required, pause and ask the user.",
                "3. Open or create the Flow project matching story_title.",
                "4. Enable Flow Agent and set 'Confirm before generating' to Never if available.",
                "5. Verify selected model, aspect ratio, and live displayed credit cost per generation.",
                "6. If credit cost cannot be verified or exceeds credit_budget, pause before spending credits.",
                "7. Generate queued character_ref & environment_ref images first, then video_clip shots in order.",
                "8. Skip any job with status=='completed'; retry failed jobs at most once (max_attempts=2).",
                "9. Download outputs to project folders and register them via FlowQueueManager / dashboard API.",
            ],
            "queued_jobs": [
                {
                    "generation_id": g["generation_id"],
                    "job_type": g["job_type"],
                    "shot_id": g["shot_id"],
                    "model_name": g["model_name"],
                    "status": g["status"],
                    "attempt": g["attempt"],
                    "max_attempts": g["max_attempts"],
                    "metadata": json.loads(g["metadata_json"] or "{}"),
                }
                for g in gens
                if g["status"] != "completed"
            ],
        }
        return workspace.write_json("06_FLOW_PROMPTS", "flow_agent_packet.json", packet)


class MockFlowAdapter:
    """Offline mock generator for automated unit and E2E tests — NEVER touches Google Flow or spends credits."""

    def __init__(self, queue_manager: FlowQueueManager) -> None:
        self.qm = queue_manager

    def run_all_queued(
        self,
        story_id: str,
        workspace: ProjectWorkspace,
        *,
        simulated_cost_per_clip: float = 0.0,
    ) -> dict[str, Any]:
        story = self.qm.db.get_story(story_id)
        if not story:
            raise ValueError(f"Story not found: {story_id}")

        aspect = story["aspect_ratio"]
        dims = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080)}.get(
            aspect, (1080, 1920)
        )
        # Render fast test clips at 720p-equivalent or 540x960 for speed if needed, or exact aspect
        # Use 540x960 / 960x540 / 540x540 for quick valid mock clips; renderer scales to target 1080p!
        clip_w, clip_h = (540, 960) if aspect == "9:16" else ((960, 540) if aspect == "16:9" else (540, 540))

        completed = 0
        failed = 0
        skipped = 0

        for gen in self.qm.db.get_generations(story_id):
            if gen["status"] == "completed":
                skipped += 1
                continue
            if int(gen["attempt"]) >= int(gen["max_attempts"]):
                failed += 1
                continue

            ok_budget, _ = self.qm.check_budget_for_job(
                story_id, gen["generation_id"], verified_credit_cost=simulated_cost_per_clip
            )
            if not ok_budget:
                break

            attempt = int(gen["attempt"]) + 1
            self.qm.db.update_generation(gen["generation_id"], status="in_progress", attempt=attempt)
            meta = json.loads(gen["metadata_json"] or "{}")

            if gen["job_type"] in ("character_ref", "environment_ref"):
                tmp_img = workspace.subdir("11_PREVIEWS") / f"mock_{gen['shot_id']}.png"
                self._render_mock_image(tmp_img, gen["shot_id"], dims)
                ok, _, _ = self.qm.register_reference_image(
                    story_id=story_id,
                    job_type=gen["job_type"],
                    key_id=gen["shot_id"],
                    image_path=tmp_img,
                    generation_id=gen["generation_id"],
                    actual_credits=simulated_cost_per_clip,
                    workspace=workspace,
                )
                if ok:
                    completed += 1
                else:
                    failed += 1
            else:
                dur = float(meta.get("target_duration", 5.0))
                tmp_mp4 = workspace.subdir("11_PREVIEWS") / f"mock_{gen['shot_id']}.mp4"
                self._render_mock_video(
                    tmp_mp4,
                    label=f"{gen['shot_id']} ({story['genre']})",
                    duration=dur,
                    width=clip_w,
                    height=clip_h,
                    seed_idx=completed + attempt,
                )
                res = self.qm.register_generated_clip(
                    story_id=story_id,
                    shot_id=gen["shot_id"],
                    clip_path=tmp_mp4,
                    generation_id=gen["generation_id"],
                    actual_credits=simulated_cost_per_clip,
                    expected_aspect=aspect,
                    workspace=workspace,
                )
                if res.valid:
                    completed += 1
                else:
                    failed += 1

        return {"completed": completed, "failed": failed, "skipped_existing": skipped}

    @staticmethod
    def _render_mock_image(path: Path, label: str, dims: tuple[int, int]) -> None:
        w, h = min(720, dims[0]), min(720, dims[1])
        img = Image.new("RGB", (w, h), (26, 36, 54))
        draw = ImageDraw.Draw(img)
        for y in range(0, h, 36):
            shade = 26 + int(40 * (y / max(1, h)))
            draw.line([(0, y), (w, y)], fill=(shade, shade + 12, shade + 28), width=2)
        draw.ellipse([w // 4, h // 5, 3 * w // 4, h // 2], fill=(70, 110, 150), outline=(170, 210, 250), width=4)
        try:
            font = ImageFont.truetype(str(WINDOWS_FONTS_DIR / "segoeuib.ttf"), 24)
        except Exception:
            font = ImageFont.load_default()
        draw.text((32, h - 80), f"REF: {label}", fill=(240, 244, 255), font=font)
        img.save(path)

    @staticmethod
    def _render_mock_video(
        path: Path, *, label: str, duration: float, width: int, height: int, seed_idx: int
    ) -> None:
        palette = [
            "0x1a2838",
            "0x261d34",
            "0x182e2a",
            "0x33241c",
            "0x1f2438",
        ]
        bg = palette[seed_idx % len(palette)]
        safe_label = label.replace(":", " ").replace("'", "")
        font_file = str(WINDOWS_FONTS_DIR / "segoeuib.ttf").replace("\\", "/").replace(":", "\\:")
        vf = (
            f"drawbox=x=40:y=40:w=iw-80:h=ih-80:color=white@0.18:t=3,"
            f"drawtext=fontfile='{font_file}':text='{safe_label}':fontcolor=white:fontsize=34:"
            f"x=(w-text_w)/2:y=(h-text_h)/2+sin(t*2)*24"
        )
        cmd = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"color=c={bg}:s={width}x{height}:r=30:d={duration:.2f}",
            "-f",
            "lavfi",
            "-i",
            f"anullsrc=channel_layout=stereo:sample_rate=48000:d={duration:.2f}",
            "-vf",
            vf,
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-preset",
            "ultrafast",
            "-c:a",
            "aac",
            "-shortest",
            str(path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"Mock clip ffmpeg error: {res.stderr}")

# AI STORY STUDIO — Antigravity Director & Orchestration Protocol

Antigravity acts as the **Lead Film Director, Showrunner, and Production Orchestrator**.

## End-to-End Orchestration Rules

1. **Pre-Production (No Credits Spent)**
   - Collect the user's `story_idea`, `genre`, `language`, `duration_seconds`, `video_format`, and optional preferences.
   - Run `StudioOrchestrator.create_story_project(...)` (or refine `custom_concept`, `custom_screenplay`, `custom_characters`, `custom_locations`, `custom_shots` directly as the Director).
   - Inspect `05_STORYBOARD/storyboard.png` and `06_FLOW_PROMPTS/flow_agent_packet.json`.

2. **Google Flow Production (Official Antigravity `browser` Subagent Only)**
   - Never invent Google Flow APIs or endpoints.
   - Launch Antigravity's official `browser` subagent (`Model: "flash"`).
   - Follow `06_FLOW_PROMPTS/flow_agent_packet.json`:
     1. Open `https://flow.google.com/`.
     2. Verify user authentication. If sign-in is required, **pause and ask the user** to sign in inside the browser pane. Never bypass authentication or CAPTCHAs.
     3. Open or create the Flow project matching `story_title`.
     4. Enable **Flow Agent** and set **Confirm before generating** to `Never` if available.
     5. Inspect the active model (`Omni 1.2 Flash` 3s–15s, `Veo 3.1 - Lite/Fast/Quality` fixed 8s, or `Nano Banana 2.1` for images), aspect ratio (`9:16` / `16:9`), and **displayed credit cost**.
     6. **Cost & Budget Guardrail**: Never invent credit prices. If credit cost per generation cannot be verified in the UI, or if `credits_spent + cost > credit_budget`, **pause before spending credits** and report to the user.
     7. Generate character reference images (`03_CHARACTERS/`) and environment plates (`04_ENVIRONMENTS/`) first, stage them under `<Artifact Directory Path>/browser_sandbox/uploads/` as ingredients when creating scene shots.
     8. Submit shot prompts sequentially; skip any job already `completed` in SQLite; retry failed clips at most once (`max_attempts = 2`).
     9. Download completed clips and register each via `python scripts/studio_cli.py register-clip <story_id> <shot_id> <path>`.

3. **Audio, Editing, Color Grading & Final Render**
   - Run `python scripts/studio_cli.py audio <story_id>` (Kokoro-82M local TTS, with automatic Edge-TTS notice & routing for Romanized Hinglish).
   - Run `python scripts/studio_cli.py render <story_id>` (Timeline construction, dead-frame trimming, purposeful cuts/crossfades, sidechain audio ducking, faster-whisper aligned captions, genre color grading, thumbnail, QC report).
   - Inspect `12_FINAL_EXPORT/qc_report.json` and `12_FINAL_EXPORT/render_report.json` before presenting the final video.

4. **Recovery**
   - On restart or browser disconnect, run `python scripts/studio_cli.py recover <story_id>`. Completed shots are preserved and never regenerated unless explicitly requested.

# AI Story Studio

**Autonomous AI Filmmaker + Google Flow + Automated FFmpeg Video Editor** (Windows).

## Architecture

- `app/story_director/` — 9-beat narrative concept & theme builder
- `app/screenplay/` — Scene scripts, narration, dialogue, sound cues, duration pacing
- `app/character_bible/` — 11-field Character Profiles + Flow character reference prompts (front, side, full body, expressions)
- `app/environment_design/` — 9-field Location Profiles + Flow environment plate prompts
- `app/storyboard/` & `app/prompt_engine/` — Model-aware shot breakdown + visual storyboard PNG + continuity-locked Flow prompts
- `app/flow_automation/` — SQLite generation queue, max-2-attempt retries, strict credit budget guardrails, FFprobe/blackdetect validator, Browser Agent packet builder, and 0-credit `MockFlowAdapter`
- `app/tts/` & `app/audio_director/` — **Cartesia Sonic 3.6** primary Hindi/Hinglish TTS + Edge-TTS fallback + Local Kokoro-82M + procedural royalty-free music & SFX with strictly non-overlapping sequential speech scheduling
- `app/pronunciation/` — Hindi/Hinglish `ScriptQualityChecker` (flags Romanized Hindi & keeps natural English code-mixing) + Project Pronunciation Dictionary (`Cartesia Pronunciation Dictionaries` API sync)
- `app/voice_director/` — Permanent **Character Voice Bible** (`Narrator != Protagonist` guardrail), Voice Audition Studio, line-level generation/regeneration with approval overwrite lock, Whisper ASR QC, credit cap guardrails, and crossfade-aligned zero-overlap timeline replacement (`apply_approved_audio_to_project`)
- `app/timeline_editor/` — Editable multi-track `timeline.json` with dead-frame trimming, slow-mo/tail-pad fitting, purposeful cuts/crossfades
- `app/subtitle_engine/` — `faster-whisper` word alignment (16kHz FFmpeg PCM decode) + SRT + 5 animated ASS caption presets
- `app/rendering/` — Genre-calibrated color grading, per-speech-segment `-16 LUFS` normalization, sidechain audio ducking, opening/ending titles, H.264/AAC MP4 export, thumbnail, and full QC report
- `app/database/` — SQLite persistence (`database/story_studio.db`) with crash/disconnect recovery (`voice_bible`, `voice_auditions`, `pronunciation_dictionary`, `speech_lines`, `tts_usage_log`, `voice_credit_limits`)
- `app/dashboard/` — FastAPI + Web UI including **Tab 9: Cartesia Voice Studio**

## Cartesia Hindi/Hinglish Setup

1. Copy `.env.example` to `.env` inside `AI_STORY_STUDIO/`:
   ```powershell
   Copy-Item AI_STORY_STUDIO\.env.example AI_STORY_STUDIO\.env
   ```
2. Set `CARTESIA_API_KEY` (and optional `_WORK` / `_CLIENT` credential labels) in `AI_STORY_STUDIO/.env`. Keys are loaded server-side only and excluded via `.gitignore`.
3. Install Python dependencies (includes `cartesia>=5.0.0`):
   ```powershell
   pip install -r AI_STORY_STUDIO/requirements.txt
   ```
4. **Hinglish & Emotion Workflow**:
   - Keep Hindi words in natural Devanagari and authentic English words in English script (no Romanized Hindi like `kal`, `baje`).
   - Use **Voice Audition Studio** in Tab 9 to generate & lock distinct voices per character (`Narrator != Protagonist`).
   - Custom UI emotions (`Suspense`, `Fear`, `Urgency`, `Whispering`, `Conversational`) map explicitly to supported Cartesia `sonic-3.6` emotion controls (with FFmpeg EQ post-processing for `Whispering`).
   - Standard Cartesia API keys track local character count, estimated credits, and per-project `voice_credit_limits` (Cartesia's account-level credit ledger endpoint requires an Admin key).

## Quick Start

Start the dashboard on Windows:

```powershell
cd AI_STORY_STUDIO
python scripts/studio_cli.py serve --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765` in your browser.

### Run Automated Tests (0 Flow Credits)

```powershell
cd AI_STORY_STUDIO
python -m unittest discover -s tests -v
```

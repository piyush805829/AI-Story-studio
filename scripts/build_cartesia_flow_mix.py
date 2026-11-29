"""Build final render using Cartesia narration and Flow native dialogues on first priority."""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv()

from app.config import CAPTION_PRESETS
from app.media_manager.project_fs import ProjectWorkspace
from app.models import AudioPlan, CharacterBible, Storyboard, Timeline
from app.rendering.color_grader import ColorGrader
from app.rendering.qc import QualityController
from app.studio_orchestrator import StudioOrchestrator
from app.subtitle_engine.subtitles import SubtitleEngine
from app.tts.providers import CartesiaTTSProvider

def main():
    orch = StudioOrchestrator()
    story_id = "story_1b53639ec0"
    ws = orch.get_workspace(story_id)

    audio_dir = ws.subdir("08_AUDIO")
    cartesia_dir = audio_dir / "cartesia_narration"
    flow_audio_dir = audio_dir / "flow_native_audio"
    cartesia_dir.mkdir(parents=True, exist_ok=True)
    flow_audio_dir.mkdir(parents=True, exist_ok=True)

    cartesia = CartesiaTTSProvider()
    voice_id = "9b953e7b-86a8-42f0-b625-1434fb15392b"  # Neeraj: Deep male for excellent storytelling

    # 1. Cartesia Narration scripts timed according to the video
    narration_scripts = [
        {
            "id": "nar_01",
            "shot_id": "shot_01_01",
            "text": "India ke street food market mein aaj ek aisi jung shuru hone wali hai... jo history mein kabhi nahi hui!",
            "start_time": 0.5,
            "emotion": "mysterious",
        },
        {
            "id": "nar_02",
            "shot_id": "shot_02_01",
            "text": "Dhamake ke saath entry hoti hai SAMOSA The Sigma Warrior ki! Pure market ka king banne ka junoon!",
            "start_time": 5.5,
            "emotion": "intense",
        },
        {
            "id": "nar_03",
            "shot_id": "shot_03_01",
            "text": "Tabhi enter karta hai corporate villain MOMO!",
            "start_time": 13.2,
            "emotion": "mysterious",
        },
        {
            "id": "nar_04",
            "shot_id": "shot_04_01",
            "text": "Aur entry leta hai Mumbai gangster VADA PAV!",
            "start_time": 21.2,
            "emotion": "confident",
        },
        {
            "id": "nar_05",
            "shot_id": "shot_05_01",
            "text": "Supernatural food war shuru!",
            "start_time": 29.2,
            "emotion": "intense",
        },
        {
            "id": "nar_06",
            "shot_id": "shot_05_02",
            "text": "Vada Pav chala deta hai apna devastating pav tornado!",
            "start_time": 35.5,
            "emotion": "intense",
        },
        {
            "id": "nar_07",
            "shot_id": "shot_06_01",
            "text": "Lekin achanak aasmaan se utarti hai ek celestial plate!",
            "start_time": 40.5,
            "emotion": "shocked",
        },
        {
            "id": "nar_08",
            "shot_id": "shot_06_02",
            "text": "Asli villain toh abhi aaya hai... PANI PURI!",
            "start_time": 47.4,
            "emotion": "mysterious",
        },
    ]

    print("--- Synthesizing Cartesia Narration ---")
    cartesia_segments = []
    for item in narration_scripts:
        out_wav = cartesia_dir / f"{item['id']}.wav"
        res = cartesia.synthesize(
            text=item["text"],
            output_wav=out_wav,
            voice_id=voice_id,
            language="hi",
            emotion=item["emotion"],
            speed=1.05,
        )
        dur = res.duration
        cartesia_segments.append({
            "id": item["id"],
            "shot_id": item["shot_id"],
            "text": item["text"],
            "start_time": item["start_time"],
            "end_time": round(item["start_time"] + dur, 3),
            "duration": dur,
            "wav_path": str(out_wav),
        })
        print(f"[{item['id']}] ({dur:.2f}s) @ {item['start_time']}s: {item['text']}")

    # 2. Extract trimmed Flow native audio matching each shot's timeline window
    # Shot durations in timeline:
    # shot_01_01: 5.0s (offset 0.0)
    # shot_02_01: 8.0s (offset 5.0)
    # shot_03_01: 8.0s (offset 13.0)
    # shot_04_01: 8.0s (offset 21.0)
    # shot_05_01: 6.0s (offset 29.0)
    # shot_05_02: 5.0s (offset 35.0)
    # shot_06_01: 5.0s (offset 40.0)
    # shot_06_02: 5.0s (offset 45.0)
    shots_info = [
        ("shot_01_01", 0.0, 5.0),
        ("shot_02_01", 5.0, 8.0),
        ("shot_03_01", 13.0, 8.0),
        ("shot_04_01", 21.0, 8.0),
        ("shot_05_01", 29.0, 6.0),
        ("shot_05_02", 35.0, 5.0),
        ("shot_06_01", 40.0, 5.0),
        ("shot_06_02", 45.0, 5.0),
    ]

    print("\n--- Extracting Flow Native Audio Tracks ---")
    flow_audio_segments = []
    clips_dir = ws.subdir("07_GENERATED_CLIPS")
    for shot_id, start_t, dur in shots_info:
        clip_path = clips_dir / f"{shot_id}.mp4"
        out_wav = flow_audio_dir / f"{shot_id}_flow_audio.wav"
        # Extract audio matching exact shot duration
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(clip_path),
            "-t", f"{dur:.3f}",
            "-vn",
            "-acodec", "pcm_s16le",
            "-ar", "48000",
            "-ac", "2",
            str(out_wav)
        ]
        subprocess.run(cmd, check=True)
        flow_audio_segments.append({
            "shot_id": shot_id,
            "start_time": start_t,
            "end_time": round(start_t + dur, 3),
            "duration": dur,
            "wav_path": str(out_wav),
        })
        print(f"[{shot_id}] Extracted {dur:.1f}s native audio -> {out_wav.name}")

    # 3. Assemble Master Audio Mix with FFmpeg
    # Inputs:
    # - Flow native audio (8 inputs, delayed to start_t, mixed together at volume=1.0)
    # - Cartesia narration (8 inputs, delayed to start_t, mixed at volume=1.1)
    # - BGM (1 input, ducked smoothly during speech)
    print("\n--- Mixing Final Audio (Flow Native Dialogues + Cartesia Narration + Ducked BGM) ---")
    bgm_path = audio_dir / "bgm_underscore.wav"
    total_dur = 50.0

    # Build speech bus (Cartesia narration + Flow native audio)
    # Use anullsrc of total_dur as input 0 so the bus is guaranteed to be full 50.0s
    speech_inputs = ["-f", "lavfi", "-t", f"{total_dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
    filter_parts = ["[0:a]aformat=sample_fmts=fltp:channel_layouts=stereo[base]"]
    all_speech_labels = ["[base]"]

    # Cartesia inputs: 1 to 8
    for idx, c in enumerate(cartesia_segments, start=1):
        speech_inputs.extend(["-i", c["wav_path"]])
        delay_ms = int(round(c["start_time"] * 1000))
        lbl = f"[nar_{idx}]"
        filter_parts.append(f"[{idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,adelay={delay_ms}|{delay_ms},volume=1.20{lbl}")
        all_speech_labels.append(lbl)

    # Flow native audio inputs: 9 to 16
    flow_offset = len(cartesia_segments) + 1
    for idx, f in enumerate(flow_audio_segments):
        input_idx = flow_offset + idx
        speech_inputs.extend(["-i", f["wav_path"]])
        delay_ms = int(round(f["start_time"] * 1000))
        lbl = f"[flow_{idx}]"
        filter_parts.append(f"[{input_idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,adelay={delay_ms}|{delay_ms},volume=1.05{lbl}")
        all_speech_labels.append(lbl)

    total_inputs = len(all_speech_labels)
    filter_parts.append(f"{''.join(all_speech_labels)}amix=inputs={total_inputs}:duration=first:normalize=0[speech_bus]")

    speech_bus_wav = ws.subdir("11_PREVIEWS") / "speech_bus_flow_cartesia.wav"
    cmd_speech = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        *speech_inputs,
        "-filter_complex", ";".join(filter_parts),
        "-map", "[speech_bus]",
        "-t", f"{total_dur:.3f}",
        str(speech_bus_wav)
    ]
    subprocess.run(cmd_speech, check=True)
    print("Speech bus built successfully.")

    # Sidechain duck BGM under speech bus
    master_audio_wav = ws.subdir("11_PREVIEWS") / "master_audio_flow_cartesia.wav"
    bgm_bus_wav = ws.subdir("11_PREVIEWS") / "bgm_bus.wav"
    cmd_bgm = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-stream_loop", "-1",
        "-i", str(bgm_path),
        "-t", f"{total_dur:.3f}",
        "-af", f"aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume=0.20,afade=t=in:st=0:d=0.8,afade=t=out:st=48.8:d=1.2",
        str(bgm_bus_wav)
    ]
    subprocess.run(cmd_bgm, check=True)

    mix_filter = (
        "[1:a]asplit=2[sc_key][speech_mix];"
        "[0:a][sc_key]sidechaincompress=threshold=0.015:ratio=6:attack=40:release=350:makeup=1[bgm_ducked];"
        "[bgm_ducked][speech_mix]amix=inputs=2:duration=first:normalize=0,"
        "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[outa]"
    )
    cmd_mix = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(bgm_bus_wav),
        "-i", str(speech_bus_wav),
        "-filter_complex", mix_filter,
        "-map", "[outa]",
        "-t", f"{total_dur:.3f}",
        str(master_audio_wav)
    ]
    subprocess.run(cmd_mix, check=True)
    print(f"Master audio mix created: {master_audio_wav}")

    # 4. Generate synchronized subtitles incorporating Cartesia Narration and Flow Dialogues
    print("\n--- Generating Synchronized Captions ---")
    preset = CAPTION_PRESETS["Bold social-media captions"]
    sub_dir = ws.subdir("09_SUBTITLES")

    # Flow Dialogue lines with detected timestamps
    # shot_03_01: Momo: "They think they can handle the heat. Let them burn." (offset 13.0 + 2.34 = 15.34s to 19.56s)
    # shot_04_01: Vada Pav: "Aage aa tera Vada Pav! Chal rasta chhod!" (offset 21.0 + 2.90 = 23.90s to 27.84s)
    # shot_05_01: Battle Cry: "March, my glorious legion! Feel the burn!" (offset 29.0 + 2.54 = 31.54s to 34.0s)
    # shot_06_01: Stunned Reaction: "What is that thing? It is coming for us!" (offset 40.0 + 3.5s = 43.5s to 45.0s)
    # shot_06_02: Pani Puri: "Bow before the ultimate flavor, the universe shall be devoured!" (offset 45.0 + 2.0s = 47.0s to 49.5s)
    dialogue_events = [
        {"start": 15.34, "end": 19.56, "text": "They think they can handle the heat. Let them burn.", "speaker": "MOMO"},
        {"start": 23.90, "end": 27.84, "text": "Aage aa tera Vada Pav! Chal rasta chhod!", "speaker": "VADA PAV"},
        {"start": 31.54, "end": 34.50, "text": "March, my glorious legion! Feel the burn!", "speaker": "WARRIORS"},
        {"start": 43.20, "end": 45.00, "text": "What is that thing? It is coming for us!", "speaker": "WARRIORS"},
        {"start": 45.20, "end": 47.30, "text": "Bow before the ultimate flavor!", "speaker": "PANI PURI"},
    ]

    subtitle_blocks = []
    # Add Cartesia narration blocks
    for c in cartesia_segments:
        subtitle_blocks.append({
            "start": c["start_time"],
            "end": c["end_time"],
            "text": c["text"],
            "speaker": "NARRATOR",
        })
    # Add Flow dialogue blocks
    for d in dialogue_events:
        subtitle_blocks.append(d)

    subtitle_blocks.sort(key=lambda b: b["start"])

    # Chunk into 3-4 words for dynamic captions
    formatted_cues = []
    for block in subtitle_blocks:
        words = block["text"].split()
        max_words = 4
        dur_total = block["end"] - block["start"]
        dur_per_word = dur_total / max(1, len(words))

        for i in range(0, len(words), max_words):
            chunk = words[i:i + max_words]
            chunk_start = round(block["start"] + i * dur_per_word, 2)
            chunk_end = round(min(block["end"], chunk_start + len(chunk) * dur_per_word), 2)
            formatted_cues.append({
                "start": chunk_start,
                "end": chunk_end,
                "text": " ".join(chunk),
            })

    # Write SRT and ASS
    srt_path = sub_dir / "captions_flow_cartesia.srt"
    ass_path = sub_dir / "captions_flow_cartesia.ass"

    def sec_to_srt(s):
        hrs = int(s // 3600)
        mins = int((s % 3600) // 60)
        secs = int(s % 60)
        ms = int(round((s - int(s)) * 1000))
        return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"

    def sec_to_ass(s):
        hrs = int(s // 3600)
        mins = int((s % 3600) // 60)
        secs = int(s % 60)
        cs = int(round((s - int(s)) * 100))
        return f"{hrs:d}:{mins:02d}:{secs:02d}.{cs:02d}"

    with open(srt_path, "w", encoding="utf-8") as f:
        for idx, cue in enumerate(formatted_cues, 1):
            f.write(f"{idx}\n{sec_to_srt(cue['start'])} --> {sec_to_srt(cue['end'])}\n{cue['text']}\n\n")

    # Write ASS with bold styling
    ass_header = f"""[Script Info]
Title: THE WAR OF INDIAN SNACKS
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Impact,64,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,4,2,2,40,40,320,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(ass_header)
        for cue in formatted_cues:
            f.write(f"Dialogue: 0,{sec_to_ass(cue['start'])},{sec_to_ass(cue['end'])},Default,,0,0,0,,{cue['text']}\n")

    print(f"Generated {len(formatted_cues)} caption cues -> {ass_path.name}")

    # 5. Assemble Video + Audio + Color Grade + Burned Subtitles
    print("\n--- Rendering Final Video with Cartesia Narration & Flow Dialogues ---")
    assembled_video = ws.subdir("11_PREVIEWS") / "main" / "assembled_video.mp4"
    if not assembled_video.exists():
        assembled_video = ws.subdir("11_PREVIEWS") / "assembled_video.mp4"
    final_mp4 = ws.subdir("12_FINAL_EXPORT") / "the_war_of_indian_snacks_youtube_shorts.mp4"
    thumb_jpg = ws.subdir("12_FINAL_EXPORT") / "thumbnail.jpg"

    escaped_ass = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:")
    color_grade = ColorGrader.build_filter("Comedy")
    vf = f"{color_grade},ass='{escaped_ass}'"

    cmd_render = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(assembled_video),
        "-i", str(master_audio_wav),
        "-vf", vf,
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "libx264",
        "-crf", "19",
        "-preset", "medium",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        str(final_mp4)
    ]
    subprocess.run(cmd_render, check=True)

    # Extract thumbnail at 5.5s (Samosa explosive entrance)
    cmd_thumb = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", "5.5",
        "-i", str(final_mp4),
        "-vframes", "1",
        "-q:v", "2",
        str(thumb_jpg)
    ]
    subprocess.run(cmd_thumb, check=True)

    # QC check
    story = orch.db.get_story(story_id)
    characters = CharacterBible(story_id=story_id, characters=orch.db.get_characters(story_id))
    storyboard = Storyboard(story_id=story_id, total_duration=50.0, shots=orch.db.get_shots(story_id))
    timeline_raw = ws.read_json("10_TIMELINE", "timeline.json")
    timeline = Timeline.model_validate(timeline_raw)
    audio_raw = ws.read_json("08_AUDIO", "audio_plan.json")
    audio_plan = AudioPlan.model_validate(audio_raw)

    qc = QualityController(orch.db)
    qc_res = qc.run_qc(
        story_id=story_id,
        storyboard=storyboard,
        characters=characters,
        audio_plan=audio_plan,
        timeline=timeline,
        workspace=ws,
        final_video_path=final_mp4,
    )
    print("\nQC Status:", "PASSED" if qc_res.passed else "FAILED")
    for check in qc_res.checks:
        print(f"  [{check.name}]: {check.details}")

    print(f"\nFinal Video Successfully Exported: {final_mp4} ({final_mp4.stat().st_size} bytes)")

if __name__ == "__main__":
    main()

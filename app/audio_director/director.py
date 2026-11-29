"""Audio Director: synthesizes narration, character dialogue, BGM, and SFX into synchronized tracks."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from app.audio_director.sound_designer import SoundDesigner
from app.database.db import StudioDatabase
from app.media_manager.project_fs import ProjectWorkspace
from app.models import (
    AudioPlan,
    AudioSegment,
    CharacterBible,
    Screenplay,
    Storyboard,
    StoryConcept,
)
from app.tts.engine import TTSEngine


class AudioDirector:
    """Produces synchronized multi-track audio assets and a balanced master audio mix."""

    def __init__(
        self,
        db: StudioDatabase,
        tts_engine: TTSEngine | None = None,
        sound_designer: SoundDesigner | None = None,
    ) -> None:
        self.db = db
        self.tts = tts_engine or TTSEngine()
        self.sound = sound_designer or SoundDesigner()

    def produce_audio(
        self,
        *,
        story_id: str,
        concept: StoryConcept,
        screenplay: Screenplay,
        characters: CharacterBible,
        storyboard: Storyboard,
        workspace: ProjectWorkspace,
        narration_voice: str | None = None,
        music_preference: str | None = None,
        speed: float = 1.0,
    ) -> AudioPlan:
        audio_dir = workspace.subdir("08_AUDIO")
        nar_dir = audio_dir / "narration"
        dlg_dir = audio_dir / "dialogue"
        sfx_dir = audio_dir / "sfx"
        nar_dir.mkdir(parents=True, exist_ok=True)
        dlg_dir.mkdir(parents=True, exist_ok=True)
        sfx_dir.mkdir(parents=True, exist_ok=True)

        char_voice_map = {c.character_id: c.tts_voice_id for c in characters.characters}
        engine_used, resolved_nar_voice, lang_warning = self.tts.resolve_engine_and_voice(
            concept.language, narration_voice
        )

        segments: list[AudioSegment] = []
        warnings: list[str] = []
        if lang_warning:
            warnings.append(lang_warning)

        # Walk storyboard timeline so narration & dialogue align strictly sequentially with zero overlap
        cursor = 0.0
        last_speech_end = 0.0
        for shot in storyboard.shots:
            shot_start = round(cursor, 3)
            shot_end = round(cursor + shot.estimated_duration, 3)

            if shot.narration.strip():
                nar_wav = nar_dir / f"{shot.shot_id}_narration.wav"
                res = self.tts.synthesize(
                    text=shot.narration,
                    output_wav=nar_wav,
                    language=concept.language,
                    voice_id=resolved_nar_voice,
                    speed=speed,
                    emotion="storyteller",
                )
                if res.warning and res.warning not in warnings:
                    warnings.append(res.warning)

                # Schedule strictly after previous speech segment; reserve room if shot also has dialogue
                seg_start = round(max(shot_start + 0.15, last_speech_end + 0.18), 3)
                seg_dur = res.duration
                dialogue_reserve = 2.0 * len(shot.dialogue) if shot.dialogue else 0.0
                avail = max(1.0, shot_end - seg_start - 0.15 - dialogue_reserve)
                if seg_dur > avail:
                    tempo = min(1.30, seg_dur / avail)
                    self._apply_atempo(nar_wav, tempo)
                    seg_dur = round(seg_dur / tempo, 3)
                last_speech_end = round(seg_start + seg_dur, 3)

                segments.append(
                    AudioSegment(
                        segment_id=f"nar_{shot.shot_id}",
                        track="narration",
                        shot_id=shot.shot_id,
                        scene_number=shot.scene_number,
                        text=shot.narration,
                        voice_id=res.voice_id,
                        tts_engine=res.engine_used,
                        speed=speed,
                        start_time=seg_start,
                        end_time=last_speech_end,
                        duration=seg_dur,
                        volume=1.0,
                        asset_path=str(nar_wav),
                    )
                )

            for idx, dlg in enumerate(shot.dialogue):
                dlg_wav = dlg_dir / f"{shot.shot_id}_{dlg.speaker_id}_{idx}.wav"
                c_voice = char_voice_map.get(dlg.speaker_id, resolved_nar_voice)
                res = self.tts.synthesize(
                    text=dlg.text,
                    output_wav=dlg_wav,
                    language=concept.language,
                    voice_id=c_voice,
                    speed=speed,
                    emotion=dlg.emotion,
                )
                if res.warning and res.warning not in warnings:
                    warnings.append(res.warning)

                # Never overlap preceding narration or dialogue
                d_start = round(max(shot_start + 0.20, last_speech_end + 0.18), 3)
                d_dur = res.duration
                avail = max(0.8, shot_end - d_start - 0.10)
                if d_dur > avail:
                    tempo = min(1.30, d_dur / avail)
                    self._apply_atempo(dlg_wav, tempo)
                    d_dur = round(d_dur / tempo, 3)
                last_speech_end = round(d_start + d_dur, 3)

                segments.append(
                    AudioSegment(
                        segment_id=f"dlg_{shot.shot_id}_{idx}",
                        track="dialogue",
                        speaker_id=dlg.speaker_id,
                        shot_id=shot.shot_id,
                        scene_number=shot.scene_number,
                        text=dlg.text,
                        voice_id=res.voice_id,
                        tts_engine=res.engine_used,
                        speed=speed,
                        emotion=dlg.emotion,
                        start_time=d_start,
                        end_time=last_speech_end,
                        duration=d_dur,
                        volume=1.05,
                        asset_path=str(dlg_wav),
                    )
                )

            for s_idx, sfx_desc in enumerate(shot.sound_effects):
                sfx_wav = sfx_dir / f"{shot.shot_id}_sfx_{s_idx}.wav"
                actual_sfx = self.sound.generate_sfx(sfx_desc, sfx_wav)
                sfx_dur = self._probe_duration(actual_sfx)
                s_start = round(shot_start + (0.0 if s_idx == 0 else min(1.0, shot.estimated_duration * 0.4)), 3)
                segments.append(
                    AudioSegment(
                        segment_id=f"sfx_{shot.shot_id}_{s_idx}",
                        track="sfx",
                        shot_id=shot.shot_id,
                        scene_number=shot.scene_number,
                        text=sfx_desc,
                        start_time=s_start,
                        end_time=round(s_start + sfx_dur, 3),
                        duration=sfx_dur,
                        volume=0.35,
                        asset_path=str(actual_sfx),
                    )
                )

            cursor = shot_end

        total_dur = round(cursor, 3)
        bgm_path = self.sound.get_or_generate_music(
            concept.genre, total_dur, audio_dir / "bgm_underscore.wav", preference=music_preference
        )
        segments.append(
            AudioSegment(
                segment_id="bgm_main",
                track="music",
                text=f"{concept.genre} underscore",
                start_time=0.0,
                end_time=total_dur,
                duration=total_dur,
                volume=0.22,
                asset_path=str(bgm_path),
            )
        )

        plan = AudioPlan(
            story_id=story_id,
            language=concept.language,
            tts_engine=engine_used,
            narration_voice=resolved_nar_voice,
            music_mood=music_preference or concept.genre,
            music_path=str(bgm_path),
            segments=segments,
            warnings=warnings,
        )
        workspace.write_json("08_AUDIO", "audio_plan.json", plan.model_dump())

        self.db.replace_audio_assets(
            story_id,
            [
                {
                    "audio_id": seg.segment_id,
                    "track": seg.track,
                    "shot_id": seg.shot_id,
                    "scene_number": seg.scene_number,
                    "speaker_id": seg.speaker_id,
                    "tts_engine": seg.tts_engine,
                    "voice_id": seg.voice_id,
                    "start_time": seg.start_time,
                    "end_time": seg.end_time,
                    "duration": seg.duration,
                    "file_path": seg.asset_path or "",
                    "metadata": {"text": seg.text, "volume": seg.volume, "emotion": seg.emotion},
                }
                for seg in segments
            ],
        )
        return plan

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
            f"atempo={min(1.5, max(0.7, tempo)):.3f}",
            str(tmp),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode == 0 and tmp.exists():
            tmp.replace(wav_path)
        elif tmp.exists():
            tmp.unlink(missing_ok=True)

    @staticmethod
    def _probe_duration(path: Path) -> float:
        cmd = [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        try:
            return round(float(res.stdout.strip()), 3)
        except Exception:
            return 1.5

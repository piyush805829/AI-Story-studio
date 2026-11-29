"""Screenplay Engine: converts a StoryConcept into timed scenes with narration, dialogue, and sound cues."""

from __future__ import annotations

from typing import Any

from app.models import DialogueLine, SceneScript, Screenplay, SoundCue, StoryConcept, StoryRequest


class ScreenplayEngine:
    """Produces tightly paced screenplays calibrated to the requested duration and language."""

    def build_screenplay(
        self,
        concept: StoryConcept,
        request: StoryRequest,
        *,
        multi_platform: bool = False,
        custom_screenplay: dict[str, Any] | None = None,
    ) -> Screenplay:
        if custom_screenplay:
            data = dict(custom_screenplay)
            data.setdefault("story_id", concept.story_id)
            data.setdefault("title", concept.story_title)
            data.setdefault("language", concept.language)
            data.setdefault("total_estimated_duration", 0.0)
            sp = Screenplay.model_validate(data)
            sp.total_estimated_duration = round(
                sum(s.estimated_duration for s in sp.scenes), 2
            )
            return sp

        target = float(concept.target_duration_seconds)
        # Allocate 4 scenes for <= 50s shorts, 5 scenes for 51-110s, 6+ scenes for multi-platform/longer films
        if target <= 50:
            scene_count = 4
        elif target <= 110:
            scene_count = 5
        elif target <= 240:
            scene_count = 7
        else:
            scene_count = min(12, max(8, int(round(target / 25.0))))
        if multi_platform:
            scene_count = max(6, scene_count)

        weights = self._scene_weights(scene_count)
        durations = [round(target * w, 2) for w in weights]
        # Adjust rounding drift on last scene
        durations[-1] = round(max(3.0, durations[-1] + (target - sum(durations))), 2)

        lang = concept.language.strip().lower()
        idea = request.story_idea.strip().rstrip(".")
        protagonist_name = self._extract_protagonist_name(request.character_descriptions)

        scenes: list[SceneScript] = []
        templates = self._scene_blueprints(
            scene_count=scene_count,
            concept=concept,
            idea=idea,
            protagonist_name=protagonist_name,
            lang=lang,
            ending_pref=request.ending_preference,
        )

        for idx, (bp, dur) in enumerate(zip(templates, durations), start=1):
            dialogues = []
            if bp.get("dialogue_text"):
                dialogues.append(
                    DialogueLine(
                        speaker_id=bp.get("speaker_id", "char_01"),
                        speaker_name=bp.get("speaker_name", protagonist_name),
                        text=bp["dialogue_text"],
                        emotion=bp.get("emotion", "focused"),
                        estimated_duration=round(min(dur * 0.45, 3.2), 2),
                    )
                )
            scenes.append(
                SceneScript(
                    scene_number=idx,
                    scene_title=bp["title"],
                    location_id=bp["location_id"],
                    time_of_day=bp["time_of_day"],
                    scene_description=bp["description"],
                    narration=bp["narration"],
                    dialogues=dialogues,
                    emotional_expressions=bp["emotions"],
                    sound_cues=[
                        SoundCue(cue_type=c[0], description=c[1], timing_hint=c[2])
                        for c in bp["sound_cues"]
                    ],
                    estimated_duration=dur,
                )
            )

        return Screenplay(
            story_id=concept.story_id,
            title=concept.story_title,
            language=concept.language,
            total_estimated_duration=round(sum(s.estimated_duration for s in scenes), 2),
            scenes=scenes,
        )

    @staticmethod
    def _scene_weights(n: int) -> list[float]:
        if n == 4:
            return [0.18, 0.27, 0.33, 0.22]
        if n == 5:
            return [0.15, 0.22, 0.24, 0.23, 0.16]
        raw = [1.0] * n
        raw[0] = 0.75
        raw[-2] = 1.35
        raw[-1] = 0.9
        s = sum(raw)
        return [x / s for x in raw]

    @staticmethod
    def _extract_protagonist_name(char_desc: str | None) -> str:
        if not char_desc:
            return "Aarav"
        first_line = char_desc.strip().splitlines()[0]
        token = first_line.split(":")[0].split("-")[0].split(",")[0].strip()
        words = [w for w in token.split() if w.isalpha()]
        if words and len(words[0]) <= 18:
            return words[0].title()
        return "Aarav"

    @staticmethod
    def _scene_blueprints(
        *,
        scene_count: int,
        concept: StoryConcept,
        idea: str,
        protagonist_name: str,
        lang: str,
        ending_pref: str | None,
    ) -> list[dict[str, Any]]:
        is_hindi = lang == "hindi"
        is_hinglish = lang == "hinglish"
        genre = concept.genre.lower()
        end_line = ending_pref.strip() if ending_pref else None

        if is_hindi:
            hook_nar = f"एक पल पहले सब सामान्य था, लेकिन {idea} ने सब कुछ बदल दिया।"
            intro_nar = f"{protagonist_name} के पास पीछे हटने का कोई रास्ता नहीं था। हर संकेत एक ही सच की ओर इशारा कर रहा था।"
            rise_nar = "समय हाथ से फिसल रहा था, और हर अगले कदम पर खतरा और गहरा होता जा रहा था।"
            climax_nar = "आखिरकार सामने वही सच खड़ा था जिससे भागना नामुमकिन था।"
            res_nar = end_line or "जब धूल छंटी, तो खामोशी में एक ऐसा जवाब गूंज रहा था जो कभी भुलाया नहीं जा सकता।"
            dlg_1 = "यह यहीं नहीं रुक सकता... मुझे सच जानना ही होगा।"
            dlg_2 = "रुको! अगर यह कदम उठाया, तो वापसी नहीं होगी।"
        elif is_hinglish:
            hook_nar = f"Ek second pehle sab normal lag raha tha, par {idea} ne poori kahaani palat di."
            intro_nar = f"{protagonist_name} samajh chuka tha ki ab peeche hatne ka option nahi hai. Har clue ek hi raaz ki taraf ishara kar raha tha."
            rise_nar = "Waqt kam tha aur pressure har pal badhta ja raha tha. Ek galti sab kuch khatam kar sakti thi."
            climax_nar = "Aur phir aaya woh pal jahan sach aur khatre ke beech sirf ek faisla khada tha."
            res_nar = end_line or "Sab kuch shaant ho gaya, par us raat ka sach hamesha ke liye nishaan chhod gaya."
            dlg_1 = "Mujhe lagta tha yeh sirf ek ittefaq hai... par main galat tha."
            dlg_2 = "Ab jo hoga, dekha jayega. Peeche mudne ka waqt nikal chuka hai."
        else:
            hook_nar = f"Everything felt ordinary until the moment {idea} changed everything."
            intro_nar = f"{protagonist_name} knew walking away was no longer an option as the first warning signs surfaced."
            rise_nar = "With every passing second, the stakes tightened and every quiet shadow held a new threat."
            climax_nar = "At the breaking point, there was nowhere left to hide from the truth."
            res_nar = end_line or "When the silence returned, nothing about the world would ever look the same again."
            dlg_1 = "I thought I had time. I was wrong."
            dlg_2 = "No turning back now. Whatever is waiting, I finish this."

        base = [
            {
                "title": "Opening Hook",
                "location_id": "loc_01",
                "time_of_day": "Night" if genre in {"horror", "thriller", "mystery"} else "Golden hour",
                "description": f"High-impact opening frame establishing the immediate mystery/hook of {idea}.",
                "narration": hook_nar,
                "dialogue_text": None,
                "emotions": ["alert", "tense"],
                "sound_cues": [("ambience", "Deep atmospheric room tone and distant wind", "start"), ("sfx", "Sharp cinematic impact sting", "end")],
            },
            {
                "title": "Setup & Motivation",
                "location_id": "loc_01",
                "time_of_day": "Night" if genre in {"horror", "thriller", "mystery"} else "Dusk",
                "description": f"{protagonist_name} discovers the catalyst and commits to the path ahead.",
                "narration": intro_nar,
                "dialogue_text": dlg_1,
                "speaker_id": "char_01",
                "speaker_name": protagonist_name,
                "emotion": "concerned",
                "emotions": ["focused", "concerned"],
                "sound_cues": [("sfx", "Soft footsteps on hard floor", "start"), ("music_shift", "Low pulsing tension underscore enters", "mid")],
            },
            {
                "title": "Rising Tension",
                "location_id": "loc_02",
                "time_of_day": "Late night" if genre in {"horror", "thriller", "mystery"} else "Twilight",
                "description": f"Transition into the deeper conflict zone as obstacles close in around {protagonist_name}.",
                "narration": rise_nar,
                "dialogue_text": None,
                "emotions": ["anxious", "determined"],
                "sound_cues": [("ambience", "Rain or tense wind outside", "start"), ("sfx", "Heavy door creak or latch click", "mid")],
            },
            {
                "title": "Climax & Turn",
                "location_id": "loc_02",
                "time_of_day": "Late night",
                "description": "Face-to-face confrontation with the central revelation or antagonist force.",
                "narration": climax_nar,
                "dialogue_text": dlg_2,
                "speaker_id": "char_01",
                "speaker_name": protagonist_name,
                "emotion": "intense",
                "emotions": ["shocked", "determined"],
                "sound_cues": [("sfx", "Sudden resonant hit and heartbeat pulse", "mid"), ("music_shift", "Climax swell peaks then drops to silence", "end")],
            },
            {
                "title": "Resolution & Final Beat",
                "location_id": "loc_01",
                "time_of_day": "Dawn" if genre in {"emotional", "adventure", "moral stories", "romance"} else "Pre-dawn",
                "description": "Quiet aftermath sealing the emotional payoff and final visual image.",
                "narration": res_nar,
                "dialogue_text": None,
                "emotions": ["reflective", "resolved"],
                "sound_cues": [("ambience", "Quiet dawn air / lingering room tone", "start"), ("music_shift", "Resolving final chord fade-out", "end")],
            },
        ]

        if scene_count == 4:
            return [base[0], base[1], base[3], base[4]]
        if scene_count == 5:
            return base
        extra = []
        for idx in range(scene_count - 5):
            extra.append(
                {
                    "title": f"Escalation Beat {idx + 1}",
                    "location_id": "loc_02",
                    "time_of_day": "Night",
                    "description": f"Escalating discovery #{idx + 1} raising urgency before the climax.",
                    "narration": rise_nar,
                    "dialogue_text": None,
                    "emotions": ["tense", "vigilant"],
                    "sound_cues": [("sfx", "Subtle footsteps and distant rumble", "mid")],
                }
            )
        return [base[0], base[1], base[2]] + extra + [base[3], base[4]]

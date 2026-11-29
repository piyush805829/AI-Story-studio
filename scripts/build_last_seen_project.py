"""Builds the complete production-ready Master Story project: THE LAST SEEN — 11:59 PM (Phases 1-6)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.models import StoryRequest
from app.studio_orchestrator import StudioOrchestrator


STORY_ID = "story_last_seen_1159"


def main() -> None:
    orch = StudioOrchestrator()

    # Check if already created so script is idempotent
    existing = orch.db.get_story(STORY_ID)
    if existing:
        print(json.dumps({"status": "already_exists", "story_id": STORY_ID, "project_dir": existing["project_dir"]}, indent=2))
        return

    req = StoryRequest(
        story_idea=(
            "A young Indian man named Piyush receives a WhatsApp message from his own phone number "
            "warning him not to leave home after 11:59 PM. At 11:59 PM, a second message says "
            "'Ab woh tere peeche khada hai' and he faces an identical version of himself. Each night's "
            "warning saves someone from disaster but erases another loved one from existence due to a "
            "conservation-of-loss time loop."
        ),
        language="Hinglish",
        duration_seconds=82,
        video_format="YouTube 16:9",
        genre="Thriller",
        story_title="THE LAST SEEN — 11:59 PM",
        target_audience="Young Indian viewers (18-35) who love psychological sci-fi thrillers, mystery, and emotional twists",
        visual_style="Mixed cinematic style: gritty photorealistic South Delhi rain-lit realism shifting into surreal high-contrast temporal anomalies",
        narration_style="Intimate, tense, grounded Indian storyteller in natural Hinglish",
        voice_preference="en-IN-PrabhatNeural",
        background_music_preference="Suspenseful dark atmospheric drone, clock pulse, emotional piano resolution",
        ending_preference="Piyush shatters the loop anchor at 11:58:59 PM to bring everyone back, only for his phone to show Last Seen 11:59 PM with his own unsent draft.",
        caption_style="Storytelling captions",
        credit_budget=220.0,
        flow_model="Omni 1.2 Flash",
        multi_platform=True,
        requested_episodes=4,
    )

    custom_concept = {
        "story_id": STORY_ID,
        "slug": "the_last_seen_1159_pm",
        "story_title": "THE LAST SEEN — 11:59 PM",
        "genre": "Thriller",
        "logline": (
            "When Piyush receives midnight WhatsApp warnings from his own number, each life he saves "
            "erases someone else he loves — until he discovers the loop's first message came from himself."
        ),
        "main_theme": "Every attempt to outrun fate demands a hidden price; true courage means breaking the cycle rather than trading lives.",
        "target_audience": req.target_audience,
        "emotional_objective": "Hook viewers with eerie digital paranoia, escalate into heartbreaking loss, and deliver an earned mind-bending payoff.",
        "language": "Hinglish",
        "visual_style": req.visual_style,
        "video_format": "YouTube 16:9",
        "aspect_ratio": "16:9",
        "target_duration_seconds": 82,
        "structure": {
            "opening_hook": "11:54 PM: Piyush receives a WhatsApp message from his own number reading 'Aaj raat 11:59 ke baad ghar se bahar mat nikalna' — while his profile already shows 'Last seen today at 11:59 PM'.",
            "introduction": "Piyush, a 25-year-old South Delhi sound editor wearing a cracked silver Casio watch, thinks it is a prank by his best friend Rohan.",
            "character_motivation": "Protect the people he loves — Rohan, his younger sister Meera, and his mother — while uncovering who is hijacking his identity.",
            "conflict": "At 11:59 PM, a soaked, injured duplicate of Piyush appears behind him. Every night's warning prevents a deadly accident, but erases another person's existence from memory.",
            "rising_tension": "Night 1 saves Piyush from a truck crash, but Rohan vanishes from photos and chats. Night 2 saves Meera from a hostel fire, but Mom's portrait disappears.",
            "climax": "Night 3 in a surreal fractured corridor: 11:59 Piyush reveals the Conservation of Loss rule — he originally sent warnings out of grief, unaware each jump erases an anchor.",
            "twist": "Checking the raw message hash and watch crack, Piyush realizes the original first warning wasn't sent by the stranger — it loops from his own decision to break the timeline.",
            "resolution": "At 11:58:58 PM, Piyush shatters the temporal watch relay instead of sending another selfish warning, restoring Rohan, Meera, and Mom in warm morning light.",
            "ending": "Relief turns to chills as Piyush glances at his phone: his own chat still reads 'Last seen 11:59 PM' with the unsent draft already typed.",
        },
    }

    custom_screenplay = {
        "story_id": STORY_ID,
        "title": "THE LAST SEEN — 11:59 PM",
        "language": "Hinglish",
        "scenes": [
            {
                "scene_number": 1,
                "scene_title": "The Own-Number Warning",
                "location_id": "loc_study",
                "time_of_day": "11:54 PM Night",
                "scene_description": "Rain patters against Piyush's South Delhi studio window. Phone screen glows with a WhatsApp from his own number while his cracked Casio watch sits beside the keyboard.",
                "narration": "Raat ke gyarah bajkar chawvan minute. Mere hi number se mujhe ek WhatsApp aaya — 'Piyush, aaj raat 11:59 ke baad ghar se bahar mat nikalna.'",
                "dialogues": [
                    {
                        "speaker_id": "char_piyush",
                        "speaker_name": "Piyush",
                        "text": "Rohan, yeh tera hi prank hai na? Mere hi number se message kaise bhej diya?",
                        "emotion": "skeptical",
                        "estimated_duration": 2.8,
                    }
                ],
                "emotional_expressions": ["curious", "uneasy"],
                "sound_cues": [
                    {"cue_type": "ambience", "description": "Rain on window glass and subtle clock ticking", "timing_hint": "start"},
                    {"cue_type": "sfx", "description": "WhatsApp phone notification chime", "timing_hint": "start"},
                ],
                "estimated_duration": 14.0,
            },
            {
                "scene_number": 2,
                "scene_title": "11:59 PM — Behind You",
                "location_id": "loc_hallway",
                "time_of_day": "11:59 PM Midnight",
                "scene_description": "Piyush steps toward the front door to go downstairs, then freezes as his phone buzzes at 11:59 PM: 'Ab woh tere peeche khada hai.' He turns to face an injured, rain-soaked version of himself.",
                "narration": "Theek gyarah bajkar unsath minute par doosra message aaya — 'Maine tujhe warn kiya tha. Ab woh tere peeche khada hai.'",
                "dialogues": [
                    {
                        "speaker_id": "char_piyush_1159",
                        "speaker_name": "11:59 Piyush",
                        "text": "Darwaza mat kholna... baahar maut khadi hai.",
                        "emotion": "urgent",
                        "estimated_duration": 2.4,
                    }
                ],
                "emotional_expressions": ["shocked", "frozen"],
                "sound_cues": [
                    {"cue_type": "sfx", "description": "Sudden silence then heavy door latch and deep impact sting", "timing_hint": "mid"},
                    {"cue_type": "music_shift", "description": "Dark horror drone swells sharply", "timing_hint": "end"},
                ],
                "estimated_duration": 13.0,
            },
            {
                "scene_number": 3,
                "scene_title": "Morning After — Rohan Erased",
                "location_id": "loc_street",
                "time_of_day": "Morning Rain",
                "scene_description": "Outside the gate, tire skid marks and shattered barricade prove a truck crashed where Piyush would have walked. Back inside, Piyush opens his phone — Rohan's chat and face in their photo have vanished.",
                "narration": "Subah baahar truck accident dekh kar meri saans ruk gayi. Main bach gaya... par jab maine Rohan ko call kiya, toh uska number exist hi nahi karta tha.",
                "dialogues": [
                    {
                        "speaker_id": "char_piyush",
                        "speaker_name": "Piyush",
                        "text": "Photo mein toh hum dono the... phir yahan sirf main akela kyun hoon?",
                        "emotion": "panicked",
                        "estimated_duration": 2.7,
                    }
                ],
                "emotional_expressions": ["relieved", "horrified"],
                "sound_cues": [
                    {"cue_type": "ambience", "description": "Distant morning traffic and dripping rain", "timing_hint": "start"},
                    {"cue_type": "sfx", "description": "Tense heartbeat pulse and eerie electronic glitch", "timing_hint": "mid"},
                ],
                "estimated_duration": 12.0,
            },
            {
                "scene_number": 4,
                "scene_title": "Night 2 — Saving Meera, Losing Maa",
                "location_id": "loc_study",
                "time_of_day": "11:59 PM Night 2",
                "scene_description": "Night 2 warning alerts Piyush about Meera's hostel short-circuit. Meera picks up his video call safely — but behind Piyush on the wooden shelf, their mother's framed photo disappears.",
                "narration": "Doosri raat phir warning aayi. Maine Meera ko fire se bacha liya... par keemat Maa ki yaadon ne chukayi.",
                "dialogues": [
                    {
                        "speaker_id": "char_meera",
                        "speaker_name": "Meera",
                        "text": "Bhaiya main theek hoon... par aap Maa kisko bol rahe ho? Hum toh bachpan se sirf do hi log hain.",
                        "emotion": "confused",
                        "estimated_duration": 3.4,
                    }
                ],
                "emotional_expressions": ["desperate", "heartbroken"],
                "sound_cues": [
                    {"cue_type": "sfx", "description": "Phone vibration and soft emotional piano note", "timing_hint": "start"},
                    {"cue_type": "music_shift", "description": "Emotional minor strings underscore", "timing_hint": "mid"},
                ],
                "estimated_duration": 11.0,
            },
            {
                "scene_number": 5,
                "scene_title": "The Temporal Confrontation",
                "location_id": "loc_void_corridor",
                "time_of_day": "Surreal 11:58 PM",
                "scene_description": "The apartment hallway stretches into a flickering surreal temporal corridor lit by cyan and amber light. Piyush confronts 11:59 Piyush, noticing his unbroken ticking watch and fresh knuckle cut.",
                "narration": "Teesri raat maine intezaar nahi kiya. Main khud us waqt ke jaal ke saamne khada ho gaya.",
                "dialogues": [
                    {
                        "speaker_id": "char_piyush_1159",
                        "speaker_name": "11:59 Piyush",
                        "text": "Main tera dushman nahi hoon! Jis raat sab mare the, us dard ne mujhe yeh warning bhejne par majboor kiya... par har bachaav ek insaan ko timeline se mita deta hai.",
                        "emotion": "intense",
                        "estimated_duration": 4.2,
                    }
                ],
                "emotional_expressions": ["furious", "devastated"],
                "sound_cues": [
                    {"cue_type": "ambience", "description": "Low sub-bass temporal hum and echoing clock ticks", "timing_hint": "start"},
                ],
                "estimated_duration": 10.0,
            },
            {
                "scene_number": 6,
                "scene_title": "The Hidden Origin Clue",
                "location_id": "loc_void_corridor",
                "time_of_day": "11:58:40 PM",
                "scene_description": "Close inspection of Piyush's cracked Casio watch and the encrypted message hash: the loop's anchor isn't the stranger — Piyush realizes he must smash the relay before 11:59 PM.",
                "narration": "Tab mujhe samajh aaya — pehla message kisi anjaan ne nahi, khud is loop ne meri kamzori se bheja tha.",
                "dialogues": [
                    {
                        "speaker_id": "char_piyush",
                        "speaker_name": "Piyush",
                        "text": "Agar kisi ki zindagi ki keemat kisi aur ki yaad hai... toh main yeh loop aaj yahin khatam karunga!",
                        "emotion": "determined",
                        "estimated_duration": 3.0,
                    }
                ],
                "emotional_expressions": ["realization", "resolve"],
                "sound_cues": [
                    {"cue_type": "sfx", "description": "Accelerating clock ticks toward midnight", "timing_hint": "mid"},
                ],
                "estimated_duration": 7.0,
            },
            {
                "scene_number": 7,
                "scene_title": "Shattering 11:59 PM",
                "location_id": "loc_void_corridor",
                "time_of_day": "11:58:58 PM",
                "scene_description": "At 11:58:59 PM, Piyush slams the glowing unbroken temporal watch/device onto the concrete floor. Light fractures outward in slow motion, dissolving 11:59 Piyush into golden dust.",
                "narration": "Gyarah bajkar unsath minute hone se theek ek second pehle... maine us waqt ki ghadi tod di.",
                "dialogues": [],
                "emotional_expressions": ["fierce", "cathartic"],
                "sound_cues": [
                    {"cue_type": "sfx", "description": "Glass shatter and massive cinematic sub-drop then sudden silence", "timing_hint": "mid"},
                ],
                "estimated_duration": 7.0,
            },
            {
                "scene_number": 8,
                "scene_title": "Morning Restored — The Final Seen",
                "location_id": "loc_study",
                "time_of_day": "Golden Morning",
                "scene_description": "Warm sunlight fills the room. Mom's portrait is back on the shelf, Meera smiles in the doorway, and Rohan calls out. Piyush smiles in relief — then looks down at his WhatsApp: 'Last seen 11:59 PM' and an unsent draft.",
                "narration": "Subah sab wapas the — Maa, Meera, aur Rohan. Par jab maine apna phone dekha... toh kahani abhi khatam nahi hui thi.",
                "dialogues": [
                    {
                        "speaker_id": "char_rohan",
                        "speaker_name": "Rohan",
                        "text": "Oye Piyush! Neeche khada hoon kabse, jaldi aa!",
                        "emotion": "cheerful",
                        "estimated_duration": 2.0,
                    }
                ],
                "emotional_expressions": ["relieved", "chilled"],
                "sound_cues": [
                    {"cue_type": "music_shift", "description": "Warm piano resolution interrupted by one final chilling WhatsApp chime", "timing_hint": "end"},
                ],
                "estimated_duration": 8.0,
            },
        ],
    }

    custom_characters = [
        {
            "character_id": "char_piyush",
            "name": "Piyush Verma",
            "age_range": "25-27",
            "face_shape": "Oval South Asian face with light beard stubble and expressive dark eyes",
            "skin_tone": "Warm medium-wheatish Indian complexion",
            "hairstyle": "Slightly messy textured dark black hair with natural side volume",
            "clothing": "Dark olive zip-up hoodie over charcoal crew-neck tee, dark jeans, cracked-glass silver Casio wristwatch on left wrist",
            "body_type": "Lean average Indian build, 5ft 10in",
            "personality": "Observant, deeply loyal sound editor, rational until pushed by love for his family",
            "voice_characteristics": "Natural warm young Indian male voice, conversational Hinglish",
            "distinguishing_features": "Small healed pale scar on right knuckle, cracked-crystal silver Casio watch",
            "tts_voice_id": "en-IN-PrabhatNeural",
        },
        {
            "character_id": "char_piyush_1159",
            "name": "11:59 Piyush (Alternate)",
            "age_range": "25-27",
            "face_shape": "Identical oval South Asian face to Piyush Verma, hollow exhausted dark circles under eyes",
            "skin_tone": "Cool pale-lit medium-wheatish Indian complexion",
            "hairstyle": "Identical dark black hair, damp and flattened from rain",
            "clothing": "Identical dark olive zip-up hoodie (soaked shoulders, torn left cuff) over charcoal tee, unbroken glowing silver Casio wristwatch on left wrist",
            "body_type": "Identical lean build to Piyush Verma, tense hunched posture",
            "personality": "Haunted, desperate, carrying the grief of losing everyone in his original timeline",
            "voice_characteristics": "Same voice identity as Piyush but lower, raspy, urgent delivery",
            "distinguishing_features": "Fresh bleeding cut on right knuckle (same spot as Piyush's healed scar), unbroken glowing Casio watch",
            "tts_voice_id": "hi-IN-MadhurNeural",
        },
        {
            "character_id": "char_meera",
            "name": "Meera Verma",
            "age_range": "20-22",
            "face_shape": "Soft oval face with warm expressive eyes",
            "skin_tone": "Warm wheatish Indian complexion",
            "hairstyle": "Long dark brown hair tied in a loose half-ponytail",
            "clothing": "Soft mustard cotton kurta with casual denim jacket",
            "body_type": "Slender build",
            "personality": "Affectionate, grounded younger sister",
            "voice_characteristics": "Natural young Indian female voice, warm Hinglish",
            "distinguishing_features": "Small silver nose pin",
            "tts_voice_id": "en-IN-NeerjaNeural",
        },
        {
            "character_id": "char_rohan",
            "name": "Rohan Kapoor",
            "age_range": "25-27",
            "face_shape": "Friendly square-jawed South Asian face",
            "skin_tone": "Medium tan Indian complexion",
            "hairstyle": "Short neat fade haircut",
            "clothing": "Navy bomber jacket over white tee",
            "body_type": "Athletic average build",
            "personality": "Playful, loyal childhood best friend",
            "voice_characteristics": "Upbeat young Indian male voice",
            "distinguishing_features": "Thin silver chain bracelet",
            "tts_voice_id": "en-IN-PrabhatNeural",
        },
    ]

    custom_locations = [
        {
            "location_id": "loc_study",
            "name": "Piyush's South Delhi Studio Bedroom",
            "architecture": "Compact modern middle-class Delhi apartment room with wooden desk, audio monitor speakers, bookshelf, and rain-streaked balcony window",
            "time_of_day": "Night / Dawn",
            "lighting": "Warm desk lamp practical contrasted with cool cyan-blue rain light from window",
            "weather": "Heavy monsoon rain outside window",
            "color_palette": "Deep slate cyan, warm tungsten amber, muted olive shadows",
            "props": ["Dual audio studio desk", "framed mother portrait on shelf", "wall clock", "smartphone", "silver Casio watch"],
            "background_elements": ["Acoustic foam panels", "rain-blurred Delhi street lights outside"],
            "atmosphere": "Claustrophobic, intimate late-night focus",
        },
        {
            "location_id": "loc_hallway",
            "name": "Apartment Entryway & Narrow Stairwell",
            "architecture": "Cramped Indian apartment foyer with heavy teak main door, metal safety grille, tiled floor, flickering overhead tube light",
            "time_of_day": "11:59 PM Midnight",
            "lighting": "Harsh flickering overhead cool-white light casting sharp dramatic silhouettes",
            "weather": "Drafty wind and rain blowing under door gap",
            "color_palette": "Cold concrete grey, bruised teal shadows, stark pale highlight",
            "props": ["Main door latch", "shoe rack", "wall mirror near entrance"],
            "background_elements": ["Wet dark stairwell landing beyond grille"],
            "atmosphere": "Sudden claustrophobic dread",
        },
        {
            "location_id": "loc_street",
            "name": "Rain-Slicked Delhi Colony Lane",
            "architecture": "Narrow residential Delhi colony road lined with parked scooters, concrete boundary walls, and overhead cables",
            "time_of_day": "Overcast Wet Morning",
            "lighting": "Diffused overcast grey daylight reflecting in rain puddles",
            "weather": "Post-storm wet asphalt and mist",
            "color_palette": "Wet asphalt charcoal, muted streetlamp yellow, desaturated steel blue",
            "props": ["Broken orange traffic barrier", "fresh truck skid marks on wet road"],
            "background_elements": ["Residential apartment balconies", "blurred bystanders"],
            "atmosphere": "Uncanny aftermath realism",
        },
        {
            "location_id": "loc_void_corridor",
            "name": "Surreal Temporal Fracture Corridor",
            "architecture": "Piyush's apartment hallway impossibly elongated with floating clock fragments and fractured mirror reflections",
            "time_of_day": "11:58 PM Frozen Anomaly",
            "lighting": "High-contrast surreal cyan rim lighting against warm amber time-rift flares",
            "weather": "Suspended rain droplets frozen mid-air",
            "color_palette": "Electric cyan, deep obsidian black, molten amber time sparks",
            "props": ["Floating shattered watch glass", "glowing unbroken Casio watch"],
            "background_elements": ["Infinite repeating doorways flickering at 11:59"],
            "atmosphere": "Surreal psychological sci-fi climax",
        },
    ]

    # 12 tightly planned, shared 16:9 center-safe master shots covering all 8 scenes across 4 episodes!
    custom_shots = [
        # EPISODE 1: Scenes 1 & 2 (Shots 1-4, ~27s)
        {
            "scene_number": 1, "shot_number": 1, "shot_id": "S01_SH01", "estimated_duration": 7.0,
            "visual_description": "Close-up over-the-shoulder shot of Piyush at his desk in rain light, smartphone glowing with a WhatsApp message from his own number reading '11:59 PM' and cracked Casio watch beside keyboard.",
            "characters_present": ["char_piyush"],
            "character_actions": "Picks up glowing smartphone, squints skeptically at message while tapping cracked watch",
            "camera_angle": "Over-the-shoulder medium close-up", "camera_movement": "Slow push-in",
            "lens_characteristics": "35mm f/1.8 shallow depth of field",
            "lighting": "Warm desk lamp key + cool rain-blue window fill", "environment": "loc_study",
            "narration": "Raat ke gyarah bajkar chawvan minute. Mere hi number se mujhe ek WhatsApp aaya — 'Piyush, aaj raat 11:59 ke baad ghar se bahar mat nikalna.'",
            "dialogue": [],
            "sound_effects": ["Rain on window glass and subtle clock ticking", "WhatsApp phone notification chime"],
            "transition": "cut", "flow_model": "Omni 1.2 Flash", "aspect_ratio": "16:9", "framing_strategy": "center_safe_16_9",
        },
        {
            "scene_number": 1, "shot_number": 2, "shot_id": "S01_SH02", "estimated_duration": 7.0,
            "visual_description": "Medium close-up centered on Piyush smiling skeptically as he grabs his keys and talks to his phone, thinking Rohan is pranking him.",
            "characters_present": ["char_piyush"],
            "character_actions": "Half-smiles in disbelief, speaks while stepping back from desk toward entryway",
            "camera_angle": "Medium close-up eye level", "camera_movement": "Subtle handheld micro-drift",
            "lens_characteristics": "50mm f/1.8 natural portrait",
            "lighting": "Warm practical lamp with blue rim highlight", "environment": "loc_study",
            "narration": "",
            "dialogue": [{"speaker_id": "char_piyush", "speaker_name": "Piyush", "text": "Rohan, yeh tera hi prank hai na? Mere hi number se message kaise bhej diya?", "emotion": "skeptical", "estimated_duration": 2.8}],
            "sound_effects": [],
            "transition": "cut", "flow_model": "Omni 1.2 Flash", "aspect_ratio": "16:9", "framing_strategy": "center_safe_16_9",
        },
        {
            "scene_number": 2, "shot_number": 1, "shot_id": "S02_SH01", "estimated_duration": 6.0,
            "visual_description": "Centered medium shot in narrow apartment hallway: Piyush freezes with hand on door latch as overhead light flickers at 11:59 PM and phone buzzes.",
            "characters_present": ["char_piyush"],
            "character_actions": "Freezes mid-step, eyes widen reading second WhatsApp message, slowly begins turning around",
            "camera_angle": "Tight medium shot", "camera_movement": "Slow creep forward",
            "lens_characteristics": "35mm f/2.0 crisp foreground",
            "lighting": "Flickering cool overhead tube light casting deep doorway shadows", "environment": "loc_hallway",
            "narration": "Theek gyarah bajkar unsath minute par doosra message aaya — 'Maine tujhe warn kiya tha. Ab woh tere peeche khada hai.'",
            "dialogue": [],
            "sound_effects": ["Sudden silence then heavy door latch and deep impact sting"],
            "transition": "cut", "flow_model": "Omni 1.2 Flash", "aspect_ratio": "16:9", "framing_strategy": "center_safe_16_9",
        },
        {
            "scene_number": 2, "shot_number": 2, "shot_id": "S02_SH02", "estimated_duration": 7.0,
            "visual_description": "Dramatic centered reveal of 11:59 Piyush standing in dark stairwell shadow — identical face, soaked torn olive hoodie, fresh cut on right knuckle, unbroken glowing watch.",
            "characters_present": ["char_piyush_1159"],
            "character_actions": "Steps half into flickering light, breathing hard, speaks urgently while holding up injured hand",
            "camera_angle": "Low-angle medium close-up", "camera_movement": "Slow dolly-in",
            "lens_characteristics": "50mm f/1.4 shallow focus",
            "lighting": "Harsh cool backlight with cold cyan shadow contrast", "environment": "loc_hallway",
            "narration": "",
            "dialogue": [{"speaker_id": "char_piyush_1159", "speaker_name": "11:59 Piyush", "text": "Darwaza mat kholna... baahar maut khadi hai.", "emotion": "urgent", "estimated_duration": 2.4}],
            "sound_effects": [],
            "transition": "crossfade", "flow_model": "Omni 1.2 Flash", "aspect_ratio": "16:9", "framing_strategy": "center_safe_16_9",
        },
        # EPISODE 2: Scenes 3 & 4 (Shots 5-7, ~23s)
        {
            "scene_number": 3, "shot_number": 1, "shot_id": "S03_SH01", "estimated_duration": 6.0,
            "visual_description": "Centered wide-to-medium shot on wet overcast Delhi colony street: Piyush stares in shock at broken orange traffic barrier and fresh truck tire skid marks.",
            "characters_present": ["char_piyush"],
            "character_actions": "Stands motionless in rain-wet street staring down at skid marks",
            "camera_angle": "Wide establishing shot (center-safe subject)", "camera_movement": "Slow push-in",
            "lens_characteristics": "28mm f/2.8 deep street focus",
            "lighting": "Overcast cool grey morning daylight", "environment": "loc_street",
            "narration": "Subah baahar truck accident dekh kar meri saans ruk gayi. Main bach gaya...",
            "dialogue": [],
            "sound_effects": ["Distant morning traffic and dripping rain"],
            "transition": "cut", "flow_model": "Omni 1.2 Flash", "aspect_ratio": "16:9", "framing_strategy": "center_safe_16_9",
        },
        {
            "scene_number": 3, "shot_number": 2, "shot_id": "S03_SH02", "estimated_duration": 6.0,
            "visual_description": "Tight centered close-up of Piyush back in his studio holding a printed desk photo where his friend has vanished, leaving him standing alone.",
            "characters_present": ["char_piyush"],
            "character_actions": "Looks from phone screen to framed photo in growing panic",
            "camera_angle": "Close-up", "camera_movement": "Subtle handheld tremor",
            "lens_characteristics": "50mm f/1.8",
            "lighting": "Cool overcast window light", "environment": "loc_study",
            "narration": "par jab maine Rohan ko call kiya, toh uska number exist hi nahi karta tha.",
            "dialogue": [{"speaker_id": "char_piyush", "speaker_name": "Piyush", "text": "Photo mein toh hum dono the... phir yahan sirf main akela kyun hoon?", "emotion": "panicked", "estimated_duration": 2.7}],
            "sound_effects": ["Tense heartbeat pulse and eerie electronic glitch"],
            "transition": "cut", "flow_model": "Omni 1.2 Flash", "aspect_ratio": "16:9", "framing_strategy": "center_safe_16_9",
        },
        {
            "scene_number": 4, "shot_number": 1, "shot_id": "S04_SH01", "estimated_duration": 11.0,
            "visual_description": "Centered split-focus medium shot: Piyush on Night 2 video call with sister Meera (visible on phone screen in frame), while behind him on shelf an empty dusty rectangle marks where Mom's portrait disappeared.",
            "characters_present": ["char_piyush", "char_meera"],
            "character_actions": "Piyush turns slowly toward empty shelf space in heartbreak while holding Meera's call",
            "camera_angle": "Medium close-up", "camera_movement": "Slow push-in",
            "lens_characteristics": "35mm f/1.8",
            "lighting": "Low-key warm desk light with deep teal room shadows", "environment": "loc_study",
            "narration": "Doosri raat phir warning aayi. Maine Meera ko fire se bacha liya... par keemat Maa ki yaadon ne chukayi.",
            "dialogue": [{"speaker_id": "char_meera", "speaker_name": "Meera", "text": "Bhaiya main theek hoon... par aap Maa kisko bol rahe ho? Hum toh bachpan se sirf do hi log hain.", "emotion": "confused", "estimated_duration": 3.4}],
            "sound_effects": ["Phone vibration and soft emotional piano note"],
            "transition": "crossfade", "flow_model": "Omni 1.2 Flash", "aspect_ratio": "16:9", "framing_strategy": "center_safe_16_9",
        },
        # EPISODE 3: Scenes 5 & 6 (Shots 8-10, ~17s)
        {
            "scene_number": 5, "shot_number": 1, "shot_id": "S05_SH01", "estimated_duration": 5.0,
            "visual_description": "Surreal centered medium shot inside elongated temporal corridor with frozen rain droplets floating in cyan and amber light as Piyush steps forward to confront his double.",
            "characters_present": ["char_piyush", "char_piyush_1159"],
            "character_actions": "Both identical versions face each other in tense central framing",
            "camera_angle": "Centered over-the-shoulder two-shot", "camera_movement": "Slow tracking push",
            "lens_characteristics": "35mm f/1.4 cinematic anamorphic feel",
            "lighting": "Surreal cyan rim light vs warm amber rift glow", "environment": "loc_void_corridor",
            "narration": "Teesri raat maine intezaar nahi kiya. Main khud us waqt ke jaal ke saamne khada ho gaya.",
            "dialogue": [],
            "sound_effects": ["Low sub-bass temporal hum and echoing clock ticks"],
            "transition": "cut", "flow_model": "Omni 1.2 Flash", "aspect_ratio": "16:9", "framing_strategy": "center_safe_16_9",
        },
        {
            "scene_number": 5, "shot_number": 2, "shot_id": "S05_SH02", "estimated_duration": 5.0,
            "visual_description": "Intense centered close-up on 11:59 Piyush's exhausted face and bleeding knuckle as he confesses the Conservation of Loss rule.",
            "characters_present": ["char_piyush_1159"],
            "character_actions": "Speaks through grief and guilt, tears glistening in flickering cyan light",
            "camera_angle": "Tight close-up", "camera_movement": "Slow dolly-in",
            "lens_characteristics": "85mm f/1.4 shallow focus",
            "lighting": "Dramatic chiaroscuro cyan-amber split", "environment": "loc_void_corridor",
            "narration": "",
            "dialogue": [{"speaker_id": "char_piyush_1159", "speaker_name": "11:59 Piyush", "text": "Main tera dushman nahi hoon! Har bachaav ek insaan ko timeline se mita deta hai.", "emotion": "intense", "estimated_duration": 3.8}],
            "sound_effects": [],
            "transition": "cut", "flow_model": "Omni 1.2 Flash", "aspect_ratio": "16:9", "framing_strategy": "center_safe_16_9",
        },
        {
            "scene_number": 6, "shot_number": 1, "shot_id": "S06_SH01", "estimated_duration": 7.0,
            "visual_description": "Extreme close-up on the glowing unbroken silver Casio watch ticking toward 11:59, tilting up to Piyush's fierce eyes of realization.",
            "characters_present": ["char_piyush"],
            "character_actions": "Unclasps the temporal watch with fierce resolve as midnight ticks closer",
            "camera_angle": "Extreme close-up tilt up", "camera_movement": "Crisp upward tilt",
            "lens_characteristics": "50mm f/1.4",
            "lighting": "Pulsing amber watch glow on face", "environment": "loc_void_corridor",
            "narration": "Tab mujhe samajh aaya — pehla message khud is loop ne meri kamzori se bheja tha.",
            "dialogue": [{"speaker_id": "char_piyush", "speaker_name": "Piyush", "text": "Main yeh loop aaj yahin khatam karunga!", "emotion": "determined", "estimated_duration": 2.4}],
            "sound_effects": ["Accelerating clock ticks toward midnight"],
            "transition": "cut", "flow_model": "Omni 1.2 Flash", "aspect_ratio": "16:9", "framing_strategy": "center_safe_16_9",
        },
        # EPISODE 4: Scenes 7 & 8 (Shots 11-12, ~15s)
        {
            "scene_number": 7, "shot_number": 1, "shot_id": "S07_SH01", "estimated_duration": 7.0,
            "visual_description": "Centered slow-motion climax: Piyush smashes the glowing Casio watch against the floor at 11:58:59 PM; golden shockwave fractures darkness and dissolves 11:59 Piyush into light.",
            "characters_present": ["char_piyush", "char_piyush_1159"],
            "character_actions": "Slams watch down with all force, shields eyes as golden temporal wave restores reality",
            "camera_angle": "Low-angle centered medium shot", "camera_movement": "Dramatic pull-back",
            "lens_characteristics": "24mm f/2.0",
            "lighting": "Explosive warm golden light breaking through cyan darkness", "environment": "loc_void_corridor",
            "narration": "Gyarah bajkar unsath minute hone se theek ek second pehle... maine us waqt ki ghadi tod di.",
            "dialogue": [],
            "sound_effects": ["Glass shatter and massive cinematic sub-drop then sudden silence"],
            "transition": "crossfade", "flow_model": "Omni 1.2 Flash", "aspect_ratio": "16:9", "framing_strategy": "center_safe_16_9",
        },
        {
            "scene_number": 8, "shot_number": 1, "shot_id": "S08_SH01", "estimated_duration": 8.0,
            "visual_description": "Warm golden morning sunlight in Piyush's studio: Mom's framed photo is restored on the shelf, Meera smiles behind him, Rohan calls out — then Piyush looks down at his phone screen showing 'Last seen 11:59 PM' and an unsent draft.",
            "characters_present": ["char_piyush", "char_meera", "char_rohan"],
            "character_actions": "Smiles with tears of relief looking at restored family photo, then freezes subtly staring down at phone screen",
            "camera_angle": "Medium close-up pushing into tight phone-glance close-up", "camera_movement": "Slow push-in",
            "lens_characteristics": "35mm f/1.8 warm morning glow",
            "lighting": "Soft warm golden morning sunlight", "environment": "loc_study",
            "narration": "Subah sab wapas the — Maa, Meera, aur Rohan. Par jab maine apna phone dekha... toh kahani abhi khatam nahi hui thi.",
            "dialogue": [{"speaker_id": "char_rohan", "speaker_name": "Rohan", "text": "Oye Piyush! Neeche khada hoon kabse, jaldi aa!", "emotion": "cheerful", "estimated_duration": 2.0}],
            "sound_effects": ["Warm piano resolution interrupted by one final chilling WhatsApp chime"],
            "transition": "cut", "flow_model": "Omni 1.2 Flash", "aspect_ratio": "16:9", "framing_strategy": "center_safe_16_9",
        },
    ]

    custom_episodes = [
        {
            "episode_id": "ep_01",
            "episode_number": 1,
            "episode_title": "Part 1: The Own-Number Warning",
            "episode_synopsis": "At 11:54 PM in rainy Delhi, Piyush receives a WhatsApp from his own number. At 11:59 PM, he turns around to face an injured double standing behind him.",
            "start_scene": 1,
            "end_scene": 2,
            "opening_hook": "Raat 11:54 PM: Piyush gets a WhatsApp from his own number — while his status already reads 'Last seen 11:59 PM'.",
            "main_narrative_development": "Piyush dismisses the warning as Rohan's prank until 11:59 PM triggers the second message and doorway reveal.",
            "emotional_payoff": "Creeping digital paranoia snaps into terrifying face-to-face shock.",
            "cliffhanger": "11:59 Piyush whispers: 'Darwaza mat kholna... baahar maut khadi hai.'",
            "next_episode_connection": "Part 2 reveals the morning-after accident — and the devastating price of surviving it.",
            "estimated_duration": 27.0,
            "required_shots": ["S01_SH01", "S01_SH02", "S02_SH01", "S02_SH02"],
            "subtitle_text": "Part 1: The Own-Number Warning",
        },
        {
            "episode_id": "ep_02",
            "episode_number": 2,
            "episode_title": "Part 2: The Price of Survival",
            "episode_synopsis": "Piyush survives a deadly truck crash outside his gate, only to discover Rohan has been erased from memory. On Night 2, saving Meera erases their mother.",
            "start_scene": 3,
            "end_scene": 4,
            "opening_hook": "Piyush survived the crash — so why doesn't anyone remember his best friend Rohan?",
            "main_narrative_development": "Conservation of Loss strikes twice: saving Piyush erases Rohan; saving Meera erases Mom.",
            "emotional_payoff": "Heartbreaking realization when Meera asks 'Maa kaun?'",
            "cliffhanger": "Every warning saves one life and erases another.",
            "next_episode_connection": "Part 3 enters the surreal temporal corridor as Piyush confronts his 11:59 self.",
            "estimated_duration": 23.0,
            "required_shots": ["S03_SH01", "S03_SH02", "S04_SH01"],
            "subtitle_text": "Part 2: The Price of Survival",
        },
        {
            "episode_id": "ep_03",
            "episode_number": 3,
            "episode_title": "Part 3: The Mirror Paradox",
            "episode_synopsis": "Inside a frozen temporal corridor, 11:59 Piyush confesses why he sent the warnings — and Piyush uncovers the shocking clue inside his own watch.",
            "start_scene": 5,
            "end_scene": 6,
            "opening_hook": "Teesri raat Piyush ne intezaar nahi kiya — woh khud waqt ke jaal ke saamne khada ho gaya.",
            "main_narrative_development": "11:59 Piyush confesses grief drove him to bridge the timeline; Piyush discovers the unbroken watch is the loop anchor.",
            "emotional_payoff": "Fear turns into fierce resolve to end the parasitic loop.",
            "cliffhanger": "Clock hits 11:58:50 PM: 'Main yeh loop aaj yahin khatam karunga!'",
            "next_episode_connection": "Final Part 4: One strike before 11:59 PM decides everyone's fate.",
            "estimated_duration": 17.0,
            "required_shots": ["S05_SH01", "S05_SH02", "S06_SH01"],
            "subtitle_text": "Part 3: The Mirror Paradox",
        },
        {
            "episode_id": "ep_04",
            "episode_number": 4,
            "episode_title": "Part 4: 11:59 Broken",
            "episode_synopsis": "At 11:58:59 PM, Piyush shatters the temporal relay watch, restoring Rohan, Meera, and Mom in warm morning light — until one final WhatsApp detail chills the blood.",
            "start_scene": 7,
            "end_scene": 8,
            "opening_hook": "11:58:59 PM — One second left to bring everyone back.",
            "main_narrative_development": "Destroying the anchor dissolves 11:59 Piyush and restores the erased family and friend.",
            "emotional_payoff": "Warm reunion with Mom's photo, Meera, and Rohan — followed by the haunting 'Last seen 11:59 PM' twist.",
            "cliffhanger": None,
            "next_episode_connection": None,
            "estimated_duration": 15.0,
            "required_shots": ["S07_SH01", "S08_SH01"],
            "subtitle_text": "Part 4: 11:59 Broken",
        },
    ]

    snap = orch.create_story_project(
        req,
        custom_concept=custom_concept,
        custom_screenplay=custom_screenplay,
        custom_characters=custom_characters,
        custom_locations=custom_locations,
        custom_shots=custom_shots,
        include_ref_image_jobs=True,
    )

    # Apply our bespoke 4-episode breakdown + verify continuity
    dist_res = orch.plan_distribution(STORY_ID, custom_episodes=custom_episodes)

    # Save Director's rich Markdown deliverables inside the project folder
    ws = orch.get_workspace(STORY_ID)
    (ws.subdir("01_STORY") / "story_bible.md").write_text(
        "# THE LAST SEEN — 11:59 PM\n"
        "**Tagline:** *Har raat ek warning. Har warning ki ek keemat.*\n\n"
        f"**Logline:** {custom_concept['logline']}\n\n"
        "## Mystery & Twist Timeline\n"
        "- **Clue 1 (Ep 1, 11:54 PM):** Phone already says `Last seen today at 11:59 PM`; Piyush wears a cracked-crystal Casio watch and has a healed scar on his right knuckle.\n"
        "- **Clue 2 (Ep 1, 11:59 PM):** 11:59 Piyush has an *unbroken* watch and a *fresh bleeding* cut on the exact same right knuckle.\n"
        "- **Rule Reveal (Ep 2):** Conservation of Loss — saving Piyush erases Rohan; saving Meera erases Mom.\n"
        "- **Climax Reveal (Ep 3):** 11:59 Piyush sent warnings out of grief after losing everyone, unaware each temporal message erases a memory anchor.\n"
        "- **Final Twist (Ep 4):** Piyush shatters the watch relay at 11:58:59 PM, restoring Rohan, Meera, and Mom — only to notice his own WhatsApp draft still primed at `Last seen 11:59 PM`.\n",
        encoding="utf-8",
    )
    (ws.subdir("03_CHARACTERS") / "character_relationships.md").write_text(
        "# Character Relationships\n"
        "- **Piyush Verma <-> 11:59 Piyush:** Same man split by one catastrophic night; healed knuckle scar vs fresh wound, cracked watch vs unbroken temporal relay.\n"
        "- **Piyush <-> Rohan Kapoor:** Childhood best friends; Rohan is the first human price erased in Ep 2.\n"
        "- **Piyush <-> Meera Verma:** Protective brother-sister bond; Meera survives the Night 2 fire at the cost of Mom's existence.\n",
        encoding="utf-8",
    )
    (ws.subdir("05_STORYBOARD") / "visual_direction.md").write_text(
        "# Visual Direction Document — THE LAST SEEN (11:59 PM)\n"
        "- **Mixed Style Treatment:** Scenes 1–4 & 8 use gritty photorealistic South Delhi monsoon realism (`35mm/50mm` shallow depth, warm lamp vs cool rain contrast). Scenes 5–7 shift into surreal temporal sci-fi (`cyan rim + molten amber sparks, suspended rain`).\n"
        "- **Shared 16:9 Center-Safe Rule:** All 12 master shots are framed in 16:9 with characters & key props inside the central 9:16 safe window so Instagram Reels, YouTube Shorts, and the 16:9 YouTube Full Film reuse the same Flow clips cleanly.\n",
        encoding="utf-8",
    )

    print(
        json.dumps(
            {
                "story_id": STORY_ID,
                "project_dir": snap["story"]["project_dir"],
                "scenes": len(snap["screenplay"]["scenes"]),
                "shots": len(snap["shots"]),
                "episodes": len(dist_res["master_story"]["episodes"]),
                "continuity_passed": dist_res["continuity"]["passed"],
                "flow_jobs_queued": len(snap["generations"]),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

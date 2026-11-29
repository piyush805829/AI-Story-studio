"""Script to initialize 'THE WAR OF INDIAN SNACKS 🇮🇳💀' in AI Story Studio."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.models import StoryRequest
from app.studio_orchestrator import StudioOrchestrator

def main():
    orch = StudioOrchestrator()

    story_title = "THE WAR OF INDIAN SNACKS 🇮🇳💀"
    story_idea = (
        "In a fictional universe, Indian street foods are living characters. "
        "A massive war breaks out between Samosa, Momos and Vada Pav to decide who is the ultimate king. "
        "Supernatural powers clash until a giant celestial Pani Puri descends as the ultimate villain."
    )

    req = StoryRequest(
        story_idea=story_idea,
        story_title=story_title,
        genre="Comedy",
        language="Hinglish",
        duration_seconds=50,
        video_format="YouTube Shorts 9:16",
        visual_style=(
            "High-quality stylized 3D animation, absurdist internet brainrot aesthetic, "
            "hyper-expressive anthropomorphic food characters, cinematic lighting and dramatic camera movements, "
            "exaggerated action sequences, rich textures and detailed food surfaces, vibrant Indian street-market environments"
        ),
        target_audience="Instagram Reels & YouTube Shorts digital audience",
        caption_style="Bold social-media captions",
        flow_model="Omni 1.2 Flash",
        credit_budget=100.0,
    )

    custom_concept = {
        "story_title": story_title,
        "genre": "Comedy",
        "logline": "When a massive street-food war breaks out between Samosa, Momos, and Vada Pav, an ancient celestial titan arrives to claim the throne.",
        "main_theme": "Food supremacy, absurdist hyper-action, and unexpected cosmic showdown",
        "target_audience": "Instagram Reels & YouTube Shorts digital audience",
        "emotional_objective": "Hilarious absurdist comedy with intense hype and an unforgettable cliffhanger",
        "language": "Hinglish",
        "visual_style": req.visual_style,
        "video_format": "YouTube Shorts 9:16",
        "aspect_ratio": "9:16",
        "target_duration_seconds": 50,
        "structure": {
            "opening_hook": "Cinematic shot of bustling Chandni Chowk street food market abruptly freezing in time.",
            "introduction": "SAMOSA the Sigma Warrior enters dramatically through fire and explosions.",
            "character_motivation": "MOMO the billionaire villain and VADA PAV the Mumbai gangster arrive to contest the throne.",
            "conflict": "All three warriors clash to prove who rules the Indian street food empire.",
            "rising_tension": "Supernatural attacks escalate: potato missiles, schezwan chutney slime monsters, and pav tornadoes.",
            "climax": "A colossal celestial thali plate descends from storm clouds as lightning crackles.",
            "twist": "A mysterious voice roars 'CHUP! AB MAIN AAYA HOON...', silencing the battlefield.",
            "resolution": "Giant PANI PURI with blazing golden eyes awakens as the true cosmic threat.",
            "ending": "Dramatic cliffhanger leading directly into Episode 2.",
        },
    }

    custom_characters = [
        {
            "character_id": "char_samosa",
            "name": "SAMOSA",
            "age_range": "Sigma Warrior adult",
            "face_shape": "Triangular crispy golden pastry with chiseled jawline",
            "skin_tone": "Deep golden-brown flaky fried crust with shimmering oil sheen",
            "hairstyle": "Pinched crispy top crest",
            "clothing": "Jet-black sleek sunglasses, muscular bare torso with spicy potato abs",
            "body_type": "Sigma warrior, hyper-muscular bodybuilder physique",
            "personality": "Overconfident, powerful, aggressive sigma male chad",
            "voice_characteristics": "Deep, aggressive, masculine energetic voice",
            "distinguishing_features": "Always wearing black sunglasses; glowing spicy potato steam leaking from seams; catchphrase 'Main crispy nahi, dangerous hoon!'",
            "tts_voice_id": "en-IN-PrabhatNeural",
            "reference_prompts": {
                "front_view": (
                    "Front view character turn of SAMOSA, anthropomorphic 3D character, golden crispy triangular pastry body, "
                    "ultra-muscular bodybuilder physique, wearing sleek black sunglasses, confident smirk, stylized 3D CGI animation, "
                    "hyper-detailed crust texture, cinematic lighting, vertical 9:16 framing, solid studio backdrop."
                ),
                "expressions": (
                    "Model sheet of anthropomorphic SAMOSA expressions: aggressive roar, smirk behind black sunglasses, "
                    "fire in eyes, flexing potato biceps, stylized 3D animation, Pixar-meets-anime aesthetic."
                )
            }
        },
        {
            "character_id": "char_momo",
            "name": "MOMO",
            "age_range": "Suave billionaire corporate villain",
            "face_shape": "Round pleated steamed dumpling with calculating smirk",
            "skin_tone": "Translucent tender white dumpling dough with delicate pleated folds",
            "hairstyle": "Puckered top knot",
            "clothing": "Tailored midnight-black bespoke business suit, crimson silk necktie, gold pocket chain",
            "body_type": "Slender dapper corporate executive",
            "personality": "Calm, manipulative, sarcastic, ruthless corporate mastermind",
            "voice_characteristics": "Silky smooth, calculating, sarcastic villainous voice",
            "distinguishing_features": "Glowing crimson cybernetic eyes; holds an ornate gold-tipped cane; red schezwan mist; catchphrase 'Main chutney se nahi, duniya se control karta hoon.'",
            "tts_voice_id": "hi-IN-MadhurNeural",
            "reference_prompts": {
                "front_view": (
                    "Front view character turn of MOMO, anthropomorphic 3D character, white steamed dumpling body with delicate pleats, "
                    "wearing a sharp tailored black suit and crimson tie, holding a gold cane, red glowing sinister cybernetic eyes, "
                    "stylized 3D CGI animation, high fashion corporate villain aesthetic, vertical 9:16 framing."
                ),
                "expressions": (
                    "Model sheet of anthropomorphic MOMO expressions: cold calculating smirk, glowing crimson eyes widening, "
                    "sipping schezwan tea, adjusting suit cuffs, stylized 3D animation."
                )
            }
        },
        {
            "character_id": "char_vadapav",
            "name": "VADA PAV",
            "age_range": "Mumbai street gangster boss",
            "face_shape": "Hearty golden fried potato vada nested inside a soft pillowy white pav bun",
            "skin_tone": "Golden fried besan batter with crispy boondi droplets, soft floury bun",
            "hairstyle": "Red tapori cotton bandana tied around the top bun",
            "clothing": "Thick heavy 24K gold Cuban link chain, street gangster swagger",
            "body_type": "Heavyweight street brawler, massive muscular buttered arms",
            "personality": "Loud, funny, fearless Mumbai tapori gangster",
            "voice_characteristics": "Energetic, commanding Mumbai tapori Hinglish street dialect",
            "distinguishing_features": "Flanked by tiny cute mini-pav soldier minions with little green chili spears; garlic chutney aura; catchphrase 'Apun ka area hai, samjha kya?'",
            "tts_voice_id": "en-IN-PrabhatNeural",
            "reference_prompts": {
                "front_view": (
                    "Front view character turn of VADA PAV, anthropomorphic 3D character, golden fried potato vada in soft bun, "
                    "wearing heavy gold chain and red bandana, flexing massive buttered biceps, surrounded by three tiny pav soldiers, "
                    "stylized 3D CGI animation, vibrant lighting, vertical 9:16 framing."
                ),
                "expressions": (
                    "Model sheet of anthropomorphic VADA PAV expressions: shouting Mumbai swagger, cheeky gangster wink, "
                    "pointing finger gun, chomping green chili, stylized 3D animation."
                )
            }
        },
        {
            "character_id": "char_panipuri",
            "name": "PANI PURI",
            "age_range": "Ancient cosmic street food titan",
            "face_shape": "Spherical translucent-crisp golden semolina hollow shell filled with swirling spiced mint elixir",
            "skin_tone": "Crispy golden semolina crust with crackling electric energy veins",
            "hairstyle": "Cracked open crown pouring glowing spiced mint water",
            "clothing": "Hovering above an enormous celestial bronze-steel thali plate",
            "body_type": "Colossal giant floating orb kaiju",
            "personality": "Mysterious, omnipotent, ancient street food deity",
            "voice_characteristics": "Booming, deep otherworldly cosmic voice with heavy reverb",
            "distinguishing_features": "Blazing golden glowing god-eyes, swirling mint-teekha water vortex, crackling tamarind plasma lightning arcs",
            "tts_voice_id": "hi-IN-MadhurNeural",
            "reference_prompts": {
                "front_view": (
                    "Front view character turn of PANI PURI, anthropomorphic celestial titan 3D character, colossal golden crispy spherical puri "
                    "filled with glowing swirling green mint water, crackling golden electricity, blazing glowing golden eyes, hovering on a cosmic thali plate, "
                    "stylized 3D CGI animation, dramatic god-rays, vertical 9:16 framing."
                )
            }
        }
    ]

    custom_locations = [
        {
            "location_id": "loc_market",
            "name": "Chandni Chowk Neon Street Food Alley",
            "architecture": "Dense historic Indian street food market with chaotic stainless-steel carts, glowing signage, dangling wires, sizzling tawas and tandoors",
            "time_of_day": "Midnight",
            "lighting": "Vibrant warm amber street stall bulbs mixed with saturated magenta and teal neon glows, atmospheric steam and smoke haze",
            "weather": "Warm electric night with shimmering heat waves",
            "color_palette": "Fiery orange, turmeric gold, electric teal, deep midnight indigo",
            "props": ["Sizzling massive iron tawas", "hanging green chilies and lemons", "steaming bamboo momo baskets", "oil kadhais", "neon billboards"],
            "background_elements": ["Crowded vintage balconies", "tangled electric cables", "glowing Hindi typography shop signs"],
            "atmosphere": "Chaotic, hyper-energized, electric street festival ambiance",
            "reference_prompt": (
                "Cinematic shot of Chandni Chowk neon street food night market, vibrant steaming food stalls, sizzling iron tawas, "
                "glowing amber lanterns and teal neon Hindi signs, atmospheric haze, stylized 3D environment art, 9:16 vertical composition."
            )
        }
    ]

    custom_screenplay = {
        "title": story_title,
        "language": "Hinglish",
        "scenes": [
            {
                "scene_number": 1,
                "scene_title": "Scene 1 – THE FREEZE HOOK",
                "location_id": "loc_market",
                "time_of_day": "Midnight",
                "scene_description": "Vibrant bustling Indian night market suddenly freezes mid-motion. Sizzling oil droplets and steam hang motionless like diamonds.",
                "narration": "India mein aaj ek aisi jung hone wali hai... jo history mein kabhi nahi hui!",
                "dialogues": [],
                "emotional_expressions": ["dramatic suspense", "jaw-dropping time freeze"],
                "sound_cues": [
                    {"cue_type": "sfx", "description": "Street market sizzle cuts into vinyl record scratch", "timing_hint": "start"},
                    {"cue_type": "sfx", "description": "Dramatic time-freeze warp whoosh and deep sub-bass drop", "timing_hint": "middle"}
                ],
                "estimated_duration": 5.0
            },
            {
                "scene_number": 2,
                "scene_title": "Scene 2 – THE CHALLENGE",
                "location_id": "loc_market",
                "time_of_day": "Midnight",
                "scene_description": "Massive fiery fireball explosion shatters the street. SAMOSA strides out in slow motion, wearing black sunglasses and flexing spicy potato muscles.",
                "narration": "",
                "dialogues": [
                    {
                        "speaker_id": "char_samosa",
                        "speaker_name": "SAMOSA",
                        "text": "Main crispy nahi, dangerous hoon! Aaj se India ka king sirf ek hoga!",
                        "emotion": "aggressive",
                        "estimated_duration": 4.5
                    }
                ],
                "emotional_expressions": ["sigma chad confidence", "fearless intensity"],
                "sound_cues": [
                    {"cue_type": "sfx", "description": "Fiery explosion boom and roaring flames", "timing_hint": "start"},
                    {"cue_type": "sfx", "description": "Heavy distortion rock riff and sunglasses glint ding", "timing_hint": "middle"}
                ],
                "estimated_duration": 8.0
            },
            {
                "scene_number": 3,
                "scene_title": "Scene 3 – THE VILLAIN",
                "location_id": "loc_market",
                "time_of_day": "Midnight",
                "scene_description": "Matte-black luxury limousine drifts into the alley. Gullwing door opens upward, MOMO emerges in a sharp black suit with glowing red eyes and gold cane.",
                "narration": "",
                "dialogues": [
                    {
                        "speaker_id": "char_momo",
                        "speaker_name": "MOMO",
                        "text": "King? Bro, main toh already market khareed chuka hoon. Main chutney se nahi, duniya se control karta hoon.",
                        "emotion": "sarcastic",
                        "estimated_duration": 5.0
                    }
                ],
                "emotional_expressions": ["cold corporate superiority", "evil sarcastic smirk"],
                "sound_cues": [
                    {"cue_type": "sfx", "description": "Luxury supercar drift and tire screech", "timing_hint": "start"},
                    {"cue_type": "sfx", "description": "Cybernetic eye hum and dark synth riser", "timing_hint": "middle"}
                ],
                "estimated_duration": 8.0
            },
            {
                "scene_number": 4,
                "scene_title": "Scene 4 – THE GANGSTER",
                "location_id": "loc_market",
                "time_of_day": "Midnight",
                "scene_description": "VADA PAV smashes through wooden crates wearing a thick gold Cuban chain, buttered biceps flexed, backed by a marching squad of tiny pav soldiers.",
                "narration": "",
                "dialogues": [
                    {
                        "speaker_id": "char_vadapav",
                        "speaker_name": "VADA PAV",
                        "text": "Oye! Mumbai mein permission liya kya? Apun ka area hai, samjha kya?",
                        "emotion": "energetic",
                        "estimated_duration": 4.5
                    }
                ],
                "emotional_expressions": ["hyper-energetic tapori swagger", "street dominance"],
                "sound_cues": [
                    {"cue_type": "sfx", "description": "Loud Mumbai whistle and wooden crate smash", "timing_hint": "start"},
                    {"cue_type": "sfx", "description": "Festive dhol drum hit and gold chain rattle", "timing_hint": "middle"}
                ],
                "estimated_duration": 8.0
            },
            {
                "scene_number": 5,
                "scene_title": "Scene 5 – CHAOS",
                "location_id": "loc_market",
                "time_of_day": "Midnight",
                "scene_description": "All three unleash absurd supernatural powers: Samosa launches spicy potato missiles, Momo commands red chutney slime monsters, Vada Pav creates a massive pav tornado.",
                "narration": "",
                "dialogues": [],
                "emotional_expressions": ["hyper-expressive anime battle rage", "apocalyptic food chaos"],
                "sound_cues": [
                    {"cue_type": "sfx", "description": "Rapid sci-fi missile lock-on and rocket barrage", "timing_hint": "start"},
                    {"cue_type": "sfx", "description": "Roaring whirlwind tornado siren and meme bonk hits", "timing_hint": "middle"}
                ],
                "estimated_duration": 11.0
            },
            {
                "scene_number": 6,
                "scene_title": "Scene 6 – CLIFFHANGER",
                "location_id": "loc_market",
                "time_of_day": "Midnight",
                "scene_description": "A gigantic steel thali plate descends from stormy clouds like an alien mothership. A colossal PANI PURI reveals glowing golden eyes. The battle abruptly freezes in awe.",
                "narration": "Lekin asli villain toh abhi aaya hi nahi...",
                "dialogues": [
                    {
                        "speaker_id": "char_panipuri",
                        "speaker_name": "PANI PURI",
                        "text": "CHUP! AB MAIN AAYA HOON...",
                        "emotion": "intense",
                        "estimated_duration": 3.0
                    }
                ],
                "emotional_expressions": ["cosmic intimidation", "spine-chilling silence"],
                "sound_cues": [
                    {"cue_type": "sfx", "description": "Cosmic mothership engine hum and thunder crack", "timing_hint": "start"},
                    {"cue_type": "sfx", "description": "Eerie choir swell and dramatic cliffhanger bass drop", "timing_hint": "middle"}
                ],
                "estimated_duration": 10.0
            }
        ]
    }

    custom_shots = [
        {
            "scene_number": 1,
            "shot_number": 1,
            "shot_id": "shot_01_01",
            "estimated_duration": 5.0,
            "visual_description": "High-angle cinematic shot of vibrant Indian street food night market, sizzling tawas, colorful lights. Suddenly everything freezes mid-motion: smoke, oil droplets, vendors frozen.",
            "characters_present": [],
            "character_actions": "Market action halts abruptly in suspended animation.",
            "camera_angle": "High-angle establishing crane",
            "camera_movement": "Slow push-in snapping into dramatic frozen dolly zoom",
            "lens_characteristics": "24mm f/2.8 crisp wide-angle with suspended glowing particles",
            "lighting": "Warm amber street lamps, saturated teal and magenta neon glow",
            "environment": "Chandni Chowk street food market alley",
            "narration": "India mein aaj ek aisi jung hone wali hai... jo history mein kabhi nahi hui!",
            "sound_effects": ["Street sizzle vinyl scratch", "Time freeze sub-bass drop"],
            "transition": "cut",
            "flow_prompt": (
                "Cinematic 3D animation, bustling vibrant Chandni Chowk Indian street food night market, "
                "steaming metal tawas, hanging green chilies, glowing neon Hindi signs. Abrupt time-freeze effect: "
                "smoke and sizzling oil droplets suspended motionless in mid-air like sparkling gems, "
                "hyper-detailed 3D CGI animation, Pixar-meets-anime lighting, vertical 9:16 composition."
            ),
            "flow_model": "Omni 1.2 Flash",
            "aspect_ratio": "9:16",
        },
        {
            "scene_number": 2,
            "shot_number": 1,
            "shot_id": "shot_02_01",
            "estimated_duration": 8.0,
            "visual_description": "Fiery explosion blast clears. Muscular anthropomorphic golden SAMOSA strides through smoke in slow motion, wearing black sunglasses and flexing crispy potato abs.",
            "characters_present": ["char_samosa"],
            "character_actions": "Samosa walks with confident sigma swagger, adjusts black sunglasses, flexes chiseled potato-core biceps.",
            "camera_angle": "Low-angle heroic tilt up",
            "camera_movement": "Smooth low tracking push-in, snap zoom into sunglasses reflecting fire",
            "lens_characteristics": "50mm f/1.8 shallow depth with blazing orange anamorphic flares",
            "lighting": "Intense fiery rim-light, deep shadows, sparkling ember particles",
            "environment": "Street food alley with smoking explosion crater",
            "dialogue": [
                {
                    "speaker_id": "char_samosa",
                    "speaker_name": "SAMOSA",
                    "text": "Main crispy nahi, dangerous hoon! Aaj se India ka king sirf ek hoga!",
                    "emotion": "aggressive",
                    "estimated_duration": 4.5
                }
            ],
            "sound_effects": ["Fiery explosion blast", "Distortion rock riff and sunglasses glint ding"],
            "transition": "cut",
            "flow_prompt": (
                "Cinematic 3D animation, ultra-muscular anthropomorphic golden crispy Samosa character wearing sleek black sunglasses, "
                "walking like a sigma male chad out of an epic fireball explosion, flexing chiseled potato-core biceps, "
                "glowing orange embers swirling, hyper-detailed fried flaky pastry texture, dramatic low-angle heroic shot, 9:16 vertical composition."
            ),
            "flow_model": "Omni 1.2 Flash",
            "aspect_ratio": "9:16",
        },
        {
            "scene_number": 3,
            "shot_number": 1,
            "shot_id": "shot_03_01",
            "estimated_duration": 8.0,
            "visual_description": "Matte-black luxury limousine drifts into the alley with smoking tires. Gullwing door opens, MOMO steps out in bespoke black suit with glowing red eyes and gold cane.",
            "characters_present": ["char_momo"],
            "character_actions": "Momo steps out with elegant corporate villain posture, taps gold cane, smirks calculatingly with red cybernetic eyes glowing.",
            "camera_angle": "Dutch angle low tracking",
            "camera_movement": "Dynamic lateral tracking following Momo stepping out, snap zoom to glowing red eyes",
            "lens_characteristics": "35mm f/2.0 cinematic anamorphic lens with red horizontal flares",
            "lighting": "Moody neon cyan background with sharp crimson backlight",
            "environment": "Market alley near luxury supercar",
            "dialogue": [
                {
                    "speaker_id": "char_momo",
                    "speaker_name": "MOMO",
                    "text": "King? Bro, main toh already market khareed chuka hoon. Main chutney se nahi, duniya se control karta hoon.",
                    "emotion": "sarcastic",
                    "estimated_duration": 5.0
                }
            ],
            "sound_effects": ["Supercar drift tire screech", "Cybernetic eye hum and dark synth riser"],
            "transition": "cut",
            "flow_prompt": (
                "Cinematic 3D animation, anthropomorphic white steamed Momo dumpling character dressed in an immaculate bespoke black designer suit, "
                "crimson silk necktie, holding a gold-tipped cane, sinister glowing red eyes, stepping out of a matte-black luxury supercar, "
                "red spicy schezwan mist swirling around polished shoes, luxury corporate villain aesthetic, stylized 3D CGI, 9:16 vertical composition."
            ),
            "flow_model": "Omni 1.2 Flash",
            "aspect_ratio": "9:16",
        },
        {
            "scene_number": 4,
            "shot_number": 1,
            "shot_id": "shot_04_01",
            "estimated_duration": 8.0,
            "visual_description": "Wooden crates explode as VADA PAV crashes through wearing a thick gold Cuban chain and red bandana, backed by marching tiny pav soldiers.",
            "characters_present": ["char_vadapav"],
            "character_actions": "Vada Pav flexes buttered biceps, points menacingly at Samosa and Momo, mini pav soldiers march behind in swagger.",
            "camera_angle": "Low-angle wide gangster tilt",
            "camera_movement": "Whip pan tracking forward, rapid reaction punch-in on Vada Pav's expressive face",
            "lens_characteristics": "28mm wide lens, punchy contrast and saturated street colors",
            "lighting": "Warm yellow sodium street glow and golden rim-light",
            "environment": "Smashed wooden crate alley corner",
            "dialogue": [
                {
                    "speaker_id": "char_vadapav",
                    "speaker_name": "VADA PAV",
                    "text": "Oye! Mumbai mein permission liya kya? Apun ka area hai, samjha kya?",
                    "emotion": "energetic",
                    "estimated_duration": 4.5
                }
            ],
            "sound_effects": ["Mumbai police whistle and crate smash", "Dhol drum strike and gold chain jingle"],
            "transition": "cut",
            "flow_prompt": (
                "Cinematic 3D animation, muscular anthropomorphic Vada Pav character with fried golden potato core in soft pillowy bun, "
                "wearing thick gold Cuban link chain and red bandana, bursting through exploding wooden crates, accompanied by tiny cute marching pav soldiers "
                "holding miniature green chili spears, hyper-expressive Mumbai gangster attitude, vibrant street lighting, 9:16 vertical composition."
            ),
            "flow_model": "Omni 1.2 Flash",
            "aspect_ratio": "9:16",
        },
        {
            "scene_number": 5,
            "shot_number": 1,
            "shot_id": "shot_05_01",
            "estimated_duration": 6.0,
            "visual_description": "Supernatural battle erupts: Samosa launches spicy potato missiles from his shoulders, while Momo summons glowing red chutney slime monsters.",
            "characters_present": ["char_samosa", "char_momo"],
            "character_actions": "Samosa roars as spicy rockets launch with red chili smoke; Momo raises gold cane as schezwan slime beasts emerge.",
            "camera_angle": "Dynamic split-action lateral tracking",
            "camera_movement": "Fast lateral dolly with rapid whip pans between Samosa and Momo",
            "lens_characteristics": "35mm dynamic action lens with speed motion lines",
            "lighting": "Clashing fiery orange and crimson red explosive lighting",
            "environment": "Night market battlefield with flying sparks",
            "sound_effects": ["Spicy potato rocket launch barrage", "Schezwan slime monster roar and splat"],
            "transition": "cut",
            "flow_prompt": (
                "Cinematic 3D animation, hyper-chaotic anime-style food battle, muscular Samosa firing red-hot spicy potato missiles from his crispy shoulders "
                "with trails of chili smoke, while anthropomorphic Momo commands a wave of oozing glowing crimson schezwan chutney slime monsters with glowing red eyes, "
                "dynamic explosive sparks, hyper-detailed textures, 9:16 vertical framing."
            ),
            "flow_model": "Omni 1.2 Flash",
            "aspect_ratio": "9:16",
        },
        {
            "scene_number": 5,
            "shot_number": 2,
            "shot_id": "shot_05_02",
            "estimated_duration": 5.0,
            "visual_description": "Vada Pav spins like a turbocharged top, creating a massive golden pav and green mint chutney tornado sucking up street carts in a three-way collision.",
            "characters_present": ["char_vadapav", "char_samosa", "char_momo"],
            "character_actions": "Vada Pav spins at supersonic speed, forming a giant tornado vortex clashing with potato missiles and slime monsters.",
            "camera_angle": "Spiral rotational crane shot",
            "camera_movement": "Rapid rotational zoom with exaggerated anime impact shockwaves",
            "lens_characteristics": "20mm ultra-wide with vortex distortion and radial blur",
            "lighting": "Whirling green mint and golden energy vortex lighting",
            "environment": "Swirling street food vortex center",
            "sound_effects": ["Roaring cyclone whirlwind", "Giant meme bonk and thunderous triple clash impact"],
            "transition": "cut",
            "flow_prompt": (
                "Cinematic 3D animation, muscular Vada Pav spinning at supersonic speed into a colossal golden pav and spicy green mint chutney tornado, "
                "sweeping up street carts and neon signs, colliding directly with potato missiles and red chutney slime monsters in an explosive anime impact clash, "
                "shockwave rings, extreme kinetic action, 9:16 vertical composition."
            ),
            "flow_model": "Omni 1.2 Flash",
            "aspect_ratio": "9:16",
        },
        {
            "scene_number": 6,
            "shot_number": 1,
            "shot_id": "shot_06_01",
            "estimated_duration": 5.0,
            "visual_description": "The sky turns purple-golden as a colossal celestial steel thali plate descends from storm clouds like a giant UFO. Shadow covers all three frozen fighters.",
            "characters_present": ["char_samosa", "char_momo", "char_vadapav"],
            "character_actions": "All three warriors freeze in absolute horror, looking up at the colossal descending plate.",
            "camera_angle": "Wide dramatic crane looking up to sky",
            "camera_movement": "Dramatic crane down from stormy sky to the three stunned fighters",
            "lens_characteristics": "24mm f/2.0 with sweeping volumetric god-rays",
            "lighting": "Ominous violet thundercloud lighting with piercing golden celestial rays",
            "environment": "Shadowed street market under giant floating plate",
            "dialogue": [
                {
                    "speaker_id": "char_panipuri",
                    "speaker_name": "PANI PURI",
                    "text": "CHUP! AB MAIN AAYA HOON...",
                    "emotion": "intense",
                    "estimated_duration": 3.0
                }
            ],
            "sound_effects": ["Celestial UFO mothership rumble", "Deafening cosmic thunder crack"],
            "transition": "cut",
            "flow_prompt": (
                "Cinematic 3D animation, dramatic wide establishing shot, dark purple storm clouds parting as an enormous glowing celestial steel thali plate "
                "descends from the heavens like an alien mothership, casting deep shadows over Samosa, Momo, and Vada Pav staring up in pure disbelief and terror, "
                "volumetric golden light beams, epic scale, 9:16 vertical composition."
            ),
            "flow_model": "Omni 1.2 Flash",
            "aspect_ratio": "9:16",
        },
        {
            "scene_number": 6,
            "shot_number": 2,
            "shot_id": "shot_06_02",
            "estimated_duration": 5.0,
            "visual_description": "Reveal of the ultimate villain: Titanic golden crispy PANI PURI hovering with blazing golden god-eyes, swirling mint-teekha water aura and tamarind lightning.",
            "characters_present": ["char_panipuri"],
            "character_actions": "Colossal Pani Puri hovers menacingly, eyes blazing with divine energy, spicy mint water swirling in an orbital ring.",
            "camera_angle": "Dramatic low-angle god-shot",
            "camera_movement": "Heroic slow push-in up towards the glowing face of the titan Pani Puri",
            "lens_characteristics": "35mm anamorphic with blinding golden lens flares",
            "lighting": "Celestial golden and emerald mint radiance, crackling electric arcs",
            "environment": "Cosmic celestial plate platform above the clouds",
            "narration": "Lekin asli villain toh abhi aaya hi nahi...",
            "sound_effects": ["Deep Gregorian choir swell", "Dramatic cliffhanger orchestra hit and sub-drop"],
            "transition": "cut",
            "flow_prompt": (
                "Cinematic 3D animation, reveal of the ultimate villain: colossal anthropomorphic PANI PURI deity with blazing glowing golden eyes, "
                "crispy golden semolina shell with crackling emerald-mint lightning, swirling orbital rings of spicy teekha-pani water, "
                "hovering above an ornate celestial plate, epic anime cliffhanger ending, hyper-detailed 3D CGI, 9:16 vertical framing."
            ),
            "flow_model": "Omni 1.2 Flash",
            "aspect_ratio": "9:16",
        }
    ]

    print("Creating story project...")
    snap = orch.create_story_project(
        req,
        custom_concept=custom_concept,
        custom_screenplay=custom_screenplay,
        custom_characters=custom_characters,
        custom_locations=custom_locations,
        custom_shots=custom_shots,
        include_ref_image_jobs=True,
    )

    story_id = snap["story"]["story_id"]
    project_dir = snap["story"]["project_dir"]
    print(f"Project created successfully! Story ID: {story_id}")
    print(f"Project Dir: {project_dir}")
    print(f"Shots: {len(snap['shots'])}")
    print(f"Characters: {len(snap['characters'])}")
    print(f"Locations: {len(snap['locations'])}")

if __name__ == "__main__":
    main()

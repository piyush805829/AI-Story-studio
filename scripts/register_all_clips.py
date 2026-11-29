"""Register downloaded Flow assets (references and video clips) into Story Studio."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.studio_orchestrator import StudioOrchestrator

def main():
    orch = StudioOrchestrator()
    story_id = "story_1b53639ec0"
    ws = orch.get_workspace(story_id)
    downloads_dir = Path(r"C:\Users\admin\.gemini\antigravity\brain\adacab38-31e8-4353-82ad-dfae88572da9\browser_sandbox\downloads")

    ref_map = [
        ("character_ref", "char_samosa__front_view", "Muscular_samosa_character_standing_83796b70.png"),
        ("character_ref", "char_momo__front_view", "Anthropomorphic_dumpling_holding__b743bc5b.png"),
        ("character_ref", "char_vadapav__front_view", "Anthropomorphic_vada_pav_flexing__42597b94.png"),
        ("character_ref", "char_panipuri__front_view", "Titan_character_front_turn_view_e214d702.png"),
    ]

    print("--- Registering Reference Images ---")
    for job_type, key_id, filename in ref_map:
        img_path = downloads_dir / filename
        ok, msg, saved = orch.flow_queue.register_reference_image(
            story_id=story_id,
            job_type=job_type,
            key_id=key_id,
            image_path=img_path,
            actual_credits=0.0,
            workspace=ws,
        )
        print(f"[{'OK' if ok else 'FAIL'}] {key_id}: {msg} -> {saved}")

    clip_map = [
        ("shot_01_01", "Street_food_market_time_freeze_30096353.mp4"),
        ("shot_02_01", "Muscular_samosa_walking_from_exp__e7cd4a34.mp4"),
        ("shot_03_01", "Momo_dumpling_stepping_from_car_4c6331b1.mp4"),
        ("shot_04_01", "Anthropomorphic_Vada_Pav_burstin__11a24a45.mp4"),
        ("shot_05_01", "Samosa_and_Momo_food_battle_1c667720.mp4"),
        ("shot_05_02", "Muscular_Vada_Pav_spinning_super__87bad9b4.mp4"),
        ("shot_06_01", "Celestial_plate_descends_on_food_9e4958f9.mp4"),
        ("shot_06_02", "Colossal_deity_revealing_over_plate_11a2ebac.mp4"),
    ]

    print("\n--- Registering Video Clips ---")
    for shot_id, filename in clip_map:
        clip_path = downloads_dir / filename
        res = orch.replace_shot_clip(story_id, shot_id, clip_path)
        print(f"[{'OK' if res.get('valid') else 'FAIL'}] {shot_id}: {res.get('message')} | dur={res.get('duration')}s | path={res.get('path')}")

    # Update story stage to clips_ready
    orch.db.update_story_stage(story_id, "clips_ready")
    print("\nAll assets registered! Project stage updated to 'clips_ready'.")

if __name__ == "__main__":
    main()

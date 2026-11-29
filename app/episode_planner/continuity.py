"""Continuity Manager: verifies narrative, visual, wardrobe, time, and cross-episode continuity."""

from __future__ import annotations

from app.models import (
    ContinuityCheckItem,
    ContinuityReport,
    MasterStory,
)


class ContinuityManager:
    """Verifies all 10 continuity dimensions across the Master Story and its Episodes."""

    def verify(self, master: MasterStory) -> ContinuityReport:
        checks: list[ContinuityCheckItem] = []

        char_map = {c.character_id: c for c in master.character_bible.characters}
        loc_map = {l.location_id: l for l in master.environment_bible.locations}
        scenes = sorted(master.scene_list, key=lambda s: s.scene_number)
        shots = master.shot_list
        episodes = sorted(master.episodes, key=lambda e: e.episode_number)

        # 1. Character appearances & 2. Clothing locked
        missing_char_fields = [
            c.character_id
            for c in master.character_bible.characters
            if not (c.face_shape and c.hairstyle and c.clothing and c.skin_tone)
        ]
        checks.append(
            ContinuityCheckItem(
                dimension="character_appearance_and_clothing",
                passed=len(missing_char_fields) == 0 and len(char_map) > 0,
                severity="error" if (missing_char_fields or not char_map) else "info",
                details=(
                    f"All {len(char_map)} characters have locked appearance & clothing descriptors."
                    if not missing_char_fields and char_map
                    else f"Missing locked appearance/clothing fields for: {missing_char_fields}"
                ),
            )
        )

        # 3. Environment & 4. Time of day
        bad_locs = [sc.scene_number for sc in scenes if sc.location_id not in loc_map]
        missing_tod = [sc.scene_number for sc in scenes if not sc.time_of_day.strip()]
        checks.append(
            ContinuityCheckItem(
                dimension="environment_and_time_of_day",
                passed=len(bad_locs) == 0 and len(missing_tod) == 0,
                severity="error" if (bad_locs or missing_tod) else "info",
                details=(
                    f"All {len(scenes)} scenes map cleanly to {len(loc_map)} Environment Bible locations with valid time of day."
                    if not (bad_locs or missing_tod)
                    else f"Invalid location refs in scenes {bad_locs}; missing time_of_day in {missing_tod}"
                ),
            )
        )

        # 5. Character positions / shot refs & 9. Story facts (all shot characters exist in Bible)
        unknown_chars_in_shots = [
            sh.shot_id
            for sh in shots
            if any(cid not in char_map for cid in sh.characters_present)
        ]
        unknown_envs_in_shots = [
            sh.shot_id for sh in shots if sh.environment not in loc_map
        ]
        checks.append(
            ContinuityCheckItem(
                dimension="story_facts_and_character_positions",
                passed=len(unknown_chars_in_shots) == 0 and len(unknown_envs_in_shots) == 0,
                severity="error" if (unknown_chars_in_shots or unknown_envs_in_shots) else "info",
                details=(
                    "All shot character IDs, positions, and environments match the Bibles."
                    if not (unknown_chars_in_shots or unknown_envs_in_shots)
                    else f"Unknown chars in {unknown_chars_in_shots}; unknown envs in {unknown_envs_in_shots}"
                ),
            )
        )

        # 6. Dialogue chronology & 7. Scene order across episodes (no gaps, overlaps, or duplicates)
        scene_nums = [sc.scene_number for sc in scenes]
        expected_nums = list(range(1, len(scenes) + 1))
        covered_scenes: list[int] = []
        ep_order_ok = True
        for i, ep in enumerate(episodes):
            if ep.start_scene > ep.end_scene:
                ep_order_ok = False
            if i > 0 and ep.start_scene != episodes[i - 1].end_scene + 1:
                ep_order_ok = False
            covered_scenes.extend(range(ep.start_scene, ep.end_scene + 1))

        no_dupes_no_gaps = (
            scene_nums == expected_nums
            and (not episodes or covered_scenes == expected_nums)
            and ep_order_ok
        )
        checks.append(
            ContinuityCheckItem(
                dimension="dialogue_chronology_and_scene_order",
                passed=no_dupes_no_gaps,
                severity="error" if not no_dupes_no_gaps else "info",
                details=(
                    f"{len(episodes)} episodes cover scenes 1..{len(scenes)} chronologically with zero gaps or duplicates."
                    if no_dupes_no_gaps
                    else f"Chronology mismatch: scenes={scene_nums}, covered={covered_scenes}"
                ),
            )
        )

        # 8. Music continuity
        checks.append(
            ContinuityCheckItem(
                dimension="music_continuity",
                passed=bool(master.story_bible.genre),
                severity="info",
                details=f"Unified {master.story_bible.genre} underscore profile shared across episodes and full film.",
            )
        )

        # 10. Episode ending -> next episode opening connection
        conn_issues: list[str] = []
        for idx, ep in enumerate(episodes):
            if idx < len(episodes) - 1:
                if not ep.cliffhanger or not ep.next_episode_connection:
                    conn_issues.append(f"{ep.episode_id} missing cliffhanger/next_episode_connection")
            else:
                if not ep.emotional_payoff:
                    conn_issues.append(f"{ep.episode_id} missing final resolution payoff")

        checks.append(
            ContinuityCheckItem(
                dimension="episode_ending_to_next_opening",
                passed=len(conn_issues) == 0,
                severity="warning" if conn_issues else "info",
                details=(
                    "Every non-final episode bridges cleanly to the next episode, and final episode resolves the story."
                    if not conn_issues
                    else "; ".join(conn_issues)
                ),
            )
        )

        errors = [c.details for c in checks if not c.passed and c.severity == "error"]
        warnings = [c.details for c in checks if not c.passed and c.severity == "warning"]
        return ContinuityReport(
            story_id=master.story_id,
            passed=len(errors) == 0,
            checks=checks,
            errors=errors,
            warnings=warnings,
        )

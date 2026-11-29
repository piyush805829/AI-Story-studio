"""AI Episode Planner: divides one Master Screenplay into flexible, non-overlapping episodes."""

from __future__ import annotations

from typing import Any

from app.models import (
    EpisodeSpec,
    Screenplay,
    ShotPlan,
    Storyboard,
    StoryConcept,
)


class EpisodePlanner:
    """Recommends episode count & flexible durations while preserving chronological continuity."""

    def recommend_episode_count(self, screenplay: Screenplay) -> int:
        n_scenes = len(screenplay.scenes)
        dur = screenplay.total_estimated_duration
        if n_scenes <= 2:
            return 1
        if n_scenes <= 5:
            return 3
        if n_scenes <= 8:
            return 3 if dur <= 120 else 4
        return min(6, max(3, round(n_scenes / 2.2)))

    def plan_episodes(
        self,
        *,
        concept: StoryConcept,
        screenplay: Screenplay,
        storyboard: Storyboard,
        requested_episodes: int | None = None,
        custom_episodes: list[dict[str, Any]] | None = None,
    ) -> list[EpisodeSpec]:
        if custom_episodes:
            eps = [EpisodeSpec.model_validate(e) for e in custom_episodes]
            self._tag_shot_usage(storyboard.shots, eps)
            return eps

        scenes = sorted(screenplay.scenes, key=lambda s: s.scene_number)
        n = len(scenes)
        ep_count = requested_episodes or self.recommend_episode_count(screenplay)
        ep_count = max(1, min(ep_count, n))

        # Group scenes at natural narrative breaks without ever splitting a scene or forcing equal duration
        groups = self._partition_scenes(scenes, ep_count)
        shots_by_scene: dict[int, list[ShotPlan]] = {}
        for sh in storyboard.shots:
            shots_by_scene.setdefault(sh.scene_number, []).append(sh)

        episodes: list[EpisodeSpec] = []
        total_eps = len(groups)

        for idx, grp in enumerate(groups, start=1):
            start_sc = grp[0].scene_number
            end_sc = grp[-1].scene_number
            ep_id = f"ep_{idx:02d}"
            is_final = idx == total_eps

            ep_shots: list[ShotPlan] = []
            for sc in grp:
                ep_shots.extend(shots_by_scene.get(sc.scene_number, []))

            est_dur = round(sum(sh.estimated_duration for sh in ep_shots), 2)
            req_shot_ids = [sh.shot_id for sh in ep_shots]

            # Build subtitle text summary from chronological narration + dialogue inside this episode
            sub_chunks: list[str] = []
            for sc in grp:
                if sc.narration.strip():
                    sub_chunks.append(sc.narration.strip())
                for d in sc.dialogues:
                    sub_chunks.append(f"{d.speaker_name}: {d.text.strip()}")
            subtitle_text = " ".join(sub_chunks)

            first_sc = grp[0]
            last_sc = grp[-1]
            opening_hook = self._derive_opening_hook(concept, first_sc, idx, total_eps)
            cliffhanger = None if is_final else self._derive_cliffhanger(last_sc, idx)
            next_conn = (
                None
                if is_final
                else f"Continues directly into Part {idx + 1} from Scene {end_sc} ({last_sc.scene_title})."
            )
            payoff = (
                concept.structure.ending
                if is_final
                else f"Shifts the stakes at the close of {last_sc.scene_title}."
            )
            ep_title = self._episode_title(concept.story_title, grp, idx, is_final)
            synopsis = " ".join(sc.scene_description for sc in grp)

            episodes.append(
                EpisodeSpec(
                    episode_id=ep_id,
                    episode_number=idx,
                    episode_title=ep_title,
                    episode_synopsis=synopsis,
                    start_scene=start_sc,
                    end_scene=end_sc,
                    opening_hook=opening_hook,
                    main_narrative_development=f"{first_sc.scene_title} -> {last_sc.scene_title}",
                    emotional_payoff=payoff,
                    cliffhanger=cliffhanger,
                    next_episode_connection=next_conn,
                    estimated_duration=est_dur,
                    required_shots=req_shot_ids,
                    subtitle_text=subtitle_text,
                    export_status={"instagram_reels": "pending", "youtube_shorts": "pending"},
                )
            )

        self._tag_shot_usage(storyboard.shots, episodes)
        return episodes

    @staticmethod
    def _partition_scenes(scenes: list[Any], ep_count: int) -> list[list[Any]]:
        """Partition scenes chronologically into natural dramatic chunks (flexible durations)."""
        n = len(scenes)
        if ep_count == 1:
            return [scenes]
        if ep_count == n:
            return [[sc] for sc in scenes]

        # Prefer placing climax + resolution together or keeping hook clean in Ep 1
        # Compute breakpoints weighted by narrative structure rather than rigid equal duration
        groups: list[list[Any]] = []
        base = n // ep_count
        rem = n % ep_count
        cursor = 0
        for i in range(ep_count):
            # Give extra scenes to later/climax arcs so Ep 1 stays punchy and Final Ep resolves cleanly
            take = base + (1 if i >= ep_count - rem else 0)
            groups.append(scenes[cursor : cursor + take])
            cursor += take
        return [g for g in groups if g]

    @staticmethod
    def _derive_opening_hook(concept: StoryConcept, first_sc: Any, idx: int, total_eps: int) -> str:
        if idx == 1:
            return concept.structure.opening_hook
        if idx == total_eps:
            return f"Final Part: The truth behind {concept.story_title} reaches its breaking point."
        return f"Part {idx}: {first_sc.narration[:110].strip()}"

    @staticmethod
    def _derive_cliffhanger(last_sc: Any, idx: int) -> str:
        if last_sc.dialogues:
            return f'Cut right on: "{last_sc.dialogues[-1].text}" — leading into Part {idx + 1}.'
        return f"Suspense hold at the end of {last_sc.scene_title} before the next turn."

    @staticmethod
    def _episode_title(story_title: str, grp: list[Any], idx: int, is_final: bool) -> str:
        lead = grp[0].scene_title
        if is_final:
            return f"{story_title} — Part {idx}: Final Reckoning"
        return f"{story_title} — Part {idx}: {lead}"

    @staticmethod
    def _tag_shot_usage(shots: list[ShotPlan], episodes: list[EpisodeSpec]) -> None:
        shot_to_ep = {}
        for ep in episodes:
            for sid in ep.required_shots:
                shot_to_ep[sid] = ep.episode_id
        for sh in shots:
            used = []
            ep_id = shot_to_ep.get(sh.shot_id)
            if ep_id and not sh.is_connecting_shot:
                used.extend([f"{ep_id}_reels", f"{ep_id}_shorts"])
            used.append("full_film")
            sh.used_in_outputs = used

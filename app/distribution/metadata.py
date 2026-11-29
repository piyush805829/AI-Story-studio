"""Publishing metadata generator for Instagram Reels, YouTube Shorts, and YouTube Full Film."""

from __future__ import annotations

from app.media_manager.project_fs import ProjectWorkspace
from app.models import (
    EpisodeSpec,
    MasterStory,
    PublishingMetadata,
)


class PublishingMetadataGenerator:
    """Generates ready-to-review publishing packs (never auto-publishes without user authorization)."""

    def generate_for_reel(
        self, master: MasterStory, ep: EpisodeSpec, total_episodes: int, workspace: ProjectWorkspace
    ) -> PublishingMetadata:
        genre_tag = master.story_bible.genre.lower().replace(" ", "")
        lang_tag = master.story_bible.language.lower().replace(" ", "")
        teaser = ep.next_episode_connection or "Series Finale — Watch all parts!"
        caption = (
            f"{ep.episode_title} (Part {ep.episode_number}/{total_episodes})\n\n"
            f"{ep.episode_synopsis}\n\n"
            f"Next: {teaser}"
        )
        meta = PublishingMetadata(
            platform="instagram_reels",
            episode_id=ep.episode_id,
            episode_number=ep.episode_number,
            title=ep.episode_title,
            caption_or_description=caption,
            hashtags=[
                "#reels",
                "#aifilm",
                f"#{genre_tag}",
                f"#{lang_tag}story",
                "#storytelling",
                "#miniseries",
            ],
            part_number=f"Part {ep.episode_number} of {total_episodes}",
            next_episode_teaser=ep.next_episode_connection,
            auto_publish=False,
        )
        workspace.write_json(
            "12_FINAL_EXPORT",
            f"publishing_metadata/{ep.episode_id}_instagram_reels.json",
            meta.model_dump(),
        )
        return meta

    def generate_for_short(
        self, master: MasterStory, ep: EpisodeSpec, total_episodes: int, workspace: ProjectWorkspace
    ) -> PublishingMetadata:
        genre_tag = master.story_bible.genre.lower().replace(" ", "")
        desc = (
            f"{ep.episode_title} — Episode {ep.episode_number} of {total_episodes}.\n"
            f"{ep.opening_hook}\n\n"
            f"Watch the complete story: {master.story_bible.story_title} (Full Film)"
        )
        meta = PublishingMetadata(
            platform="youtube_shorts",
            episode_id=ep.episode_id,
            episode_number=ep.episode_number,
            title=f"{ep.episode_title} | Ep {ep.episode_number} #Shorts",
            caption_or_description=desc,
            hashtags=["#Shorts", f"#{genre_tag}", "#AIStory", "#ShortFilm"],
            part_number=f"Episode {ep.episode_number}/{total_episodes}",
            related_full_film_title=master.story_bible.story_title,
            auto_publish=False,
        )
        workspace.write_json(
            "12_FINAL_EXPORT",
            f"publishing_metadata/{ep.episode_id}_youtube_shorts.json",
            meta.model_dump(),
        )
        return meta

    def generate_for_full_film(
        self,
        master: MasterStory,
        episode_durations: dict[str, float],
        workspace: ProjectWorkspace,
    ) -> PublishingMetadata:
        chapters: list[dict[str, str]] = []
        cursor = 0.0
        for ep in sorted(master.episodes, key=lambda e: e.episode_number):
            chapters.append(
                {
                    "timestamp": self._fmt_chapter(cursor),
                    "title": ep.episode_title,
                }
            )
            cursor += episode_durations.get(ep.episode_id, ep.estimated_duration)

        char_names = ", ".join(c.name for c in master.character_bible.characters)
        credits = (
            f"Title: {master.story_bible.story_title}\n"
            f"Genre: {master.story_bible.genre} | Language: {master.story_bible.language}\n"
            f"Characters: {char_names}\n"
            "Produced with AI Story Studio (Antigravity + Google Flow + FFmpeg)"
        )
        desc = (
            f"{master.story_bible.logline}\n\n"
            f"Theme: {master.story_bible.main_theme}\n\n"
            "Chapters:\n"
            + "\n".join(f"{ch['timestamp']} - {ch['title']}" for ch in chapters)
            + f"\n\n{credits}"
        )
        thumb_prompt = (
            f"{master.story_bible.visual_style} dramatic 16:9 YouTube film thumbnail for "
            f"'{master.story_bible.story_title}' ({master.story_bible.genre}). "
            f"Featuring {char_names} in intense cinematic lighting, high contrast, expressive close-up, no clutter."
        )
        meta = PublishingMetadata(
            platform="youtube_full_film",
            episode_id="full_film",
            title=f"{master.story_bible.story_title} | Complete {master.story_bible.genre} AI Short Film",
            caption_or_description=desc,
            hashtags=[f"#{master.story_bible.genre.lower().replace(' ', '')}", "#AIShortFilm", "#AIStoryStudio"],
            chapters=chapters,
            tags=[
                master.story_bible.story_title,
                f"{master.story_bible.genre} short film",
                master.story_bible.language,
                "AI filmmaking",
                "Google Flow",
            ],
            thumbnail_prompt=thumb_prompt,
            credits=credits,
            auto_publish=False,
        )
        workspace.write_json(
            "12_FINAL_EXPORT",
            "publishing_metadata/youtube_full_film.json",
            meta.model_dump(),
        )
        return meta

    @staticmethod
    def _fmt_chapter(seconds: float) -> str:
        s = max(0, int(round(seconds)))
        m, s = divmod(s, 60)
        h, m = divmod(m, 60)
        if h > 0:
            return f"{h:d}:{m:02d}:{s:02d}"
        return f"{m:02d}:{s:02d}"

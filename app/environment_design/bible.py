"""Environment Bible Builder: defines recurring locations with locked lighting, palette, and props."""

from __future__ import annotations

from typing import Any

from app.models import EnvironmentBible, LocationProfile, Screenplay, StoryConcept


class EnvironmentBibleBuilder:
    """Constructs reusable LocationProfiles for visual continuity across scenes."""

    def build_bible(
        self,
        concept: StoryConcept,
        screenplay: Screenplay,
        *,
        custom_locations: list[dict[str, Any]] | None = None,
    ) -> EnvironmentBible:
        if custom_locations:
            locs = [LocationProfile.model_validate(loc) for loc in custom_locations]
            for loc in locs:
                if not loc.reference_prompt:
                    loc.reference_prompt = self._build_reference_prompt(loc, concept.visual_style)
            return EnvironmentBible(story_id=concept.story_id, locations=locs)

        seen: dict[str, str] = {}
        for sc in screenplay.scenes:
            if sc.location_id not in seen:
                seen[sc.location_id] = sc.time_of_day

        locations: list[LocationProfile] = []
        for idx, (loc_id, tod) in enumerate(seen.items()):
            loc = self._default_location(loc_id, tod, concept.genre, idx)
            loc.reference_prompt = self._build_reference_prompt(loc, concept.visual_style)
            locations.append(loc)

        return EnvironmentBible(story_id=concept.story_id, locations=locations)

    @staticmethod
    def _default_location(loc_id: str, time_of_day: str, genre: str, idx: int) -> LocationProfile:
        g = genre.lower()
        if g in {"horror", "thriller", "mystery"}:
            if idx == 0:
                return LocationProfile(
                    location_id=loc_id,
                    name="Rain-Slicked Quiet Street & Apartment Entrance",
                    architecture="Weathered concrete mid-rise building, narrow stairwell entry, wet asphalt pavement",
                    time_of_day=time_of_day,
                    lighting="Single flickering sodium streetlamp casting long dramatic shadows, cool moonlight fill",
                    weather="Light drizzle, damp reflective ground",
                    color_palette="Deep slate blue, muted charcoal, warm amber sodium highlight",
                    props=["Old iron gate", "flickering wall sconce", "wet newspaper", "metal mailbox"],
                    background_elements=["Misty alley depth", "distant blurred city windows", "overhead power lines"],
                    atmosphere="Quiet, suspenseful, claustrophobic urban stillness",
                )
            return LocationProfile(
                location_id=loc_id,
                name="Dimly Lit Interior Study / Corridor",
                architecture="Aged wooden doors, narrow hallway with peeling plaster and tall frosted window",
                time_of_day=time_of_day,
                lighting="Low-key practical desk lamp plus cool blue window rim light",
                weather="Indoor still air with rain streaks on window glass",
                color_palette="Dark walnut brown, deep shadow teal, warm tungsten practicals",
                props=["Wooden desk", "scattered notebooks", "brass table lamp", "half-ajar wooden door"],
                background_elements=["Bookshelves in shadow", "tall window with rain shadows"],
                atmosphere="Tense, secretive, heavy anticipation",
            )
        if g in {"emotional", "romance", "moral stories"}:
            return LocationProfile(
                location_id=loc_id,
                name="Warm Rooftop Terrace / Quiet Cafe Corner" if idx == 0 else "Lantern-Lit Evening Courtyard",
                architecture="Terracotta parapet wall, potted plants, warm brick facade",
                time_of_day=time_of_day,
                lighting="Soft golden-hour rim light and warm string-light bokeh",
                weather="Clear gentle breeze",
                color_palette="Warm amber, soft cream, muted indigo shadows",
                props=["Wooden table", "two ceramic cups", "string lights", "terracotta planters"],
                background_elements=["Soft city skyline glow", "swaying leaves"],
                atmosphere="Intimate, nostalgic, emotionally grounded",
            )
        if g == "sci-fi":
            return LocationProfile(
                location_id=loc_id,
                name="Minimalist Observation Deck" if idx == 0 else "Holographic Lab Corridor",
                architecture="Brushed dark titanium panels, floor-to-ceiling observation glass",
                time_of_day=time_of_day,
                lighting="Cool cyan strip lighting balanced with soft overhead diffused panels",
                weather="Controlled interior / atmospheric haze outside glass",
                color_palette="Obsidian grey, ice cyan, subtle amber warning accents",
                props=["Glass terminal console", "curved metallic railing"],
                background_elements=["Distant megastructure lights", "soft volumetric mist"],
                atmosphere="Sleek, tense, futuristic realism",
            )
        return LocationProfile(
            location_id=loc_id,
            name=f"Primary Story Setting ({loc_id})" if idx == 0 else f"Secondary Story Setting ({loc_id})",
            architecture="Detailed realistic architectural setting suited to the story world",
            time_of_day=time_of_day,
            lighting="Motivated cinematic three-point natural lighting with controlled contrast",
            weather="Clear atmospheric haze",
            color_palette="Balanced natural tones with warm highlights and rich shadows",
            props=["Key story prop on foreground surface", "textured environmental details"],
            background_elements=["Layered midground architecture", "softly defocused horizon"],
            atmosphere="Immersive, grounded cinematic realism",
        )

    @staticmethod
    def continuity_descriptor(loc: LocationProfile) -> str:
        props_str = ", ".join(loc.props[:4])
        return (
            f"{loc.name}, {loc.architecture}, {loc.time_of_day}, {loc.lighting}, "
            f"{loc.weather}, palette {loc.color_palette}, featuring {props_str}"
        )

    @staticmethod
    def _build_reference_prompt(loc: LocationProfile, visual_style: str) -> str:
        props = ", ".join(loc.props)
        bg = ", ".join(loc.background_elements)
        return (
            f"{visual_style} wide establishing environment plate, no people in frame. "
            f"Location: {loc.name}. Architecture: {loc.architecture}. "
            f"Time of day: {loc.time_of_day}. Lighting: {loc.lighting}. Weather: {loc.weather}. "
            f"Color palette: {loc.color_palette}. Key props: {props}. Background: {bg}. "
            f"Atmosphere: {loc.atmosphere}. Clean architectural composition, 35mm cinematic lens, no text."
        )

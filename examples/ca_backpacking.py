"""Adventure/travel Web Story: the cinematic SUMMIT stack.

Shows:

- `SUMMIT_THEME` with its Fraunces and Source Serif 4 fonts loaded from Google Fonts
- `BOTTOM_STACK_LAYOUT`, `CENTER_FOCUS_LAYOUT` and `CAPTION_BAND_LAYOUT`
- `hero_video_page`, `itinerary_page`, `process_step_page`, `data_chart_page`
  and `card_overlay_page`

The artwork in examples/assets/ is drawn by scripts/generate_assets.py.

Run with:
    uv run python examples/ca_backpacking.py

Output: examples/output/ca_backpacking.html (open it through a local web
server, e.g. ``python -m http.server -d examples``; AMP won't run from file://)
"""

from __future__ import annotations

import pathlib

from amp_stories import (
    BOTTOM_STACK_LAYOUT,
    CAPTION_BAND_LAYOUT,
    CENTER_FOCUS_LAYOUT,
    SUMMIT_THEME,
    ChartRow,
    Story,
    card_overlay_page,
    chapter_page,
    cta_page,
    data_chart_page,
    hero_video_page,
    itinerary_page,
    photo_page,
    process_step_page,
    stat_page,
    title_page,
)

OUTPUT = pathlib.Path(__file__).parent / "output" / "ca_backpacking.html"
ART = "../assets/ca_backpacking"  # relative to the output file
FONTS = (
    "https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700"
    "&family=Source+Serif+4:opsz,wght@8..60,400;8..60,600&display=swap"
)
THEME = SUMMIT_THEME

story = Story(
    title="California Backpacking",
    description="Three Sierra routes worth the extra miles, and how to plan your first overnight.",
    publisher="Trail Atlas",
    publisher_logo_src=f"{ART}/logo.png",
    poster_portrait_src=f"{ART}/poster.jpg",
    poster_landscape_src=f"{ART}/poster-landscape.jpg",
    canonical_url="https://example.com/stories/california-backpacking",
    supports_landscape=True,
    font_links=[FONTS],
    custom_css=THEME.generate_css(),
    pages=[
        title_page(
            "cover",
            "California Backpacking",
            subtitle="Three wilderness routes worth the extra miles",
            eyebrow="SUMMER FIELD NOTES",
            background_src=f"{ART}/dawn.svg",
            theme=THEME,
            layout=BOTTOM_STACK_LAYOUT,
        ),
        hero_video_page(
            "video-cover",
            f"{ART}/loop.mp4",
            "Granite mornings, cold lakes, long climbs",
            eyebrow="SIERRA LOOP",
            subtitle="How to plan a stronger first overnight route.",
            poster=f"{ART}/loop-poster.jpg",
            theme=THEME,
        ),
        chapter_page(
            "chapter-1",
            "Choose a route with one big payoff",
            chapter_number="PART I",
            background_src=f"{ART}/forest.svg",
            theme=THEME,
            layout=CENTER_FOCUS_LAYOUT,
        ),
        itinerary_page(
            "route-1",
            1,
            "Hetch Hetchy to Rancheria Falls",
            details=[
                "A strong first-night camp with reliable water.",
                "Big valley views early, waterfalls late.",
                "Good for testing longer mileage.",
            ],
            background_src=f"{ART}/granite.svg",
            theme=THEME,
        ),
        photo_page(
            "camp-photo",
            f"{ART}/camp.svg",
            eyebrow="AT CAMP",
            caption="Pitch before dark, and cook before the cold sets in.",
            theme=THEME,
            layout=CAPTION_BAND_LAYOUT,
        ),
        process_step_page(
            "step-1",
            "STEP 1",
            "Pack for the coldest hour, not the warmest",
            "Sierra camps can drop 30 degrees after sunset, so dry layers matter more than "
            "midday comfort.",
            background_src=f"{ART}/twilight.svg",
            theme=THEME,
        ),
        stat_page(
            "stat",
            "24 mi",
            "a good weekend distance",
            context="Far enough to feel remote, short enough to enjoy camp.",
            background_src=f"{ART}/topo.svg",
            theme=THEME,
            layout=CENTER_FOCUS_LAYOUT,
        ),
        data_chart_page(
            "chart",
            "A weekend, hour by hour",
            rows=[
                ChartRow("Camp & sleep", 22, "22 h"),
                ChartRow("Hiking", 11, "11 h"),
                ChartRow("Driving", 7, "7 h"),
                ChartRow("Breaks", 4, "4 h"),
            ],
            background_src=f"{ART}/alpenglow.svg",
            theme=THEME,
        ),
        card_overlay_page(
            "best-for",
            "Best for hikers moving beyond car camping",
            eyebrow="WHO THIS FITS",
            body=(
                "Pick routes with one big view, one dependable water source and one early "
                "bailout. That builds confidence without making the trip feel tame."
            ),
            background_src=f"{ART}/forest.svg",
            theme=THEME,
        ),
        cta_page(
            "finale",
            "Read the full route guide",
            body="Trail notes, elevation profiles and the packing list used for this series.",
            cta_text="Open guide",
            cta_url="https://example.com/guides/california-backpacking",
            background_src=f"{ART}/dawn.svg",
            theme=THEME,
        ),
    ],
)

if __name__ == "__main__":
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    story.save(str(OUTPUT))
    print(f"Saved -> {OUTPUT}")

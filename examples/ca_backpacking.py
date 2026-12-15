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
    description="How to plan your first night backpacking in the Sierra, from route to packing.",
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
            "California\nBackpacking",
            subtitle="Plan your first night in the Sierra",
            eyebrow="SUMMER FIELD NOTES",
            background_src=f"{ART}/dawn.svg",
            theme=THEME,
            layout=BOTTOM_STACK_LAYOUT,
        ),
        hero_video_page(
            "video-cover",
            f"{ART}/loop.mp4",
            "Granite mornings, cold lakes, long climbs",
            eyebrow="WHY GO",
            subtitle="One night out is all it takes.",
            poster=f"{ART}/loop-poster.jpg",
            theme=THEME,
        ),
        chapter_page(
            "chapter-1",
            "Choose a route with one big payoff",
            chapter_number="PART 1",
            background_src=f"{ART}/forest.svg",
            theme=THEME,
            layout=CENTER_FOCUS_LAYOUT,
        ),
        itinerary_page(
            "route-1",
            "OUR PICK",
            "Hetch Hetchy to\nRancheria Falls",
            details=[
                "6.5 miles each way",
                "Two waterfalls on the way in",
                "Reliable water at camp",
            ],
            background_src=f"{ART}/granite.svg",
            theme=THEME,
        ),
        photo_page(
            "camp-photo",
            f"{ART}/camp.svg",
            eyebrow="AT CAMP",
            caption="Pitch the tent before dark, and eat before the cold sets in.",
            theme=THEME,
            layout=CAPTION_BAND_LAYOUT,
        ),
        process_step_page(
            "step-1",
            "PART 2",
            "Pack for the coldest hour",
            "Sierra nights can drop 30°F after sunset. Bring one warm layer you never hike in.",
            background_src=f"{ART}/twilight.svg",
            theme=THEME,
        ),
        stat_page(
            "stat",
            "24 mi",
            "A two-day loop",
            context="Far enough to feel remote, short enough to enjoy camp.",
            background_src=f"{ART}/topo.svg",
            theme=THEME,
            layout=CENTER_FOCUS_LAYOUT,
        ),
        data_chart_page(
            "chart",
            "Your weekend,\nhour by hour",
            rows=[
                ChartRow("Camp", 22, "22 h"),
                ChartRow("Hiking", 11, "11 h"),
                ChartRow("Driving", 7, "7 h"),
                ChartRow("Breaks", 4, "4 h"),
            ],
            background_src=f"{ART}/alpenglow.svg",
            theme=THEME,
        ),
        card_overlay_page(
            "best-for",
            "Ready to go beyond car camping?",
            eyebrow="WHO IT'S FOR",
            body="Look for one big view, reliable water and an easy way out if plans change.",
            background_src=f"{ART}/forest.svg",
            theme=THEME,
        ),
        cta_page(
            "finale",
            "Get the full route guide",
            body="Trail notes, elevation profiles and our packing list.",
            cta_text="Open the guide",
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

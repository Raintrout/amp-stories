"""Editorial/news Web Story: the SIGNAL stack.

Shows:

- `SIGNAL_THEME` with its Merriweather headings loaded from Google Fonts
- `TOP_STACK_LAYOUT` and `CARD_OVERLAY_LAYOUT`
- news pages: `hero_video_page`, `timeline_step_page`, `fact_check_page` and
  `key_takeaways_page`

The artwork in examples/assets/ is drawn by scripts/generate_assets.py.

Run with:
    uv run python examples/breaking_news.py

Output: examples/output/breaking_news.html (open it through a local web
server, e.g. ``python -m http.server -d examples``; AMP won't run from file://)
"""

from __future__ import annotations

import pathlib

from amp_stories import (
    CARD_OVERLAY_LAYOUT,
    SIGNAL_THEME,
    TOP_STACK_LAYOUT,
    Story,
    card_overlay_page,
    cta_page,
    fact_check_page,
    hero_video_page,
    key_takeaways_page,
    timeline_step_page,
    title_page,
)

OUTPUT = pathlib.Path(__file__).parent / "output" / "breaking_news.html"
ART = "../assets/breaking_news"  # relative to the output file
FONTS = "https://fonts.googleapis.com/css2?family=Merriweather:wght@700;900&display=swap"
THEME = SIGNAL_THEME

story = Story(
    title="City Shutdown: What Happened Overnight",
    description="A substation fire darkened downtown. What failed, what's back and what's next.",
    publisher="Signal Desk",
    publisher_logo_src=f"{ART}/logo.png",
    poster_portrait_src=f"{ART}/poster.jpg",
    poster_landscape_src=f"{ART}/poster-landscape.jpg",
    canonical_url="https://example.com/stories/city-shutdown",
    supports_landscape=True,
    font_links=[FONTS],
    custom_css=THEME.generate_css(),
    pages=[
        title_page(
            "cover",
            "City Shutdown",
            subtitle="What happened overnight",
            eyebrow="LIVE BRIEFING",
            background_src=f"{ART}/city.svg",
            theme=THEME,
            layout=TOP_STACK_LAYOUT,
        ),
        hero_video_page(
            "hero-video",
            f"{ART}/loop.mp4",
            "Morning commuters face a second day of disruption",
            eyebrow="AT FIRST LIGHT",
            subtitle="Transit, schools and city offices opened late.",
            poster=f"{ART}/loop-poster.jpg",
            theme=THEME,
        ),
        timeline_step_page(
            "timeline-1",
            "5:42 AM",
            "A substation fire knocked out power downtown",
            body="Crews isolated the grid within 18 minutes to stop the outage spreading.",
            background_src=f"{ART}/substation.svg",
            theme=THEME,
        ),
        fact_check_page(
            "fact-check",
            "Claim: the whole city lost power.",
            "False",
            explanation="The outage was confined to the central business district.",
            background_src=f"{ART}/map.svg",
            theme=THEME,
        ),
        key_takeaways_page(
            "takeaways",
            "What matters now",
            [
                "Subway service is partly restored.",
                "Schools in the affected zone open two hours late.",
                "Hospital and water backup systems stayed online.",
            ],
            background_src=f"{ART}/transit.svg",
            theme=THEME,
            layout=CARD_OVERLAY_LAYOUT,
        ),
        card_overlay_page(
            "context",
            "Why recovery is taking longer",
            eyebrow="INSIDE THE FIX",
            body=(
                "Engineers are replacing the switching gear rather than resetting it, which "
                "lowers the risk of a second failure at the afternoon peak."
            ),
            background_src=f"{ART}/switchgear.svg",
            theme=THEME,
        ),
        cta_page(
            "finale",
            "Follow the live blog",
            body="Routes, reopening times and official advice, updated through the day.",
            cta_text="Open live updates",
            cta_url="https://example.com/live/city-shutdown",
            background_src=f"{ART}/city.svg",
            theme=THEME,
        ),
    ],
)

if __name__ == "__main__":
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    story.save(str(OUTPUT))
    print(f"Saved -> {OUTPUT}")

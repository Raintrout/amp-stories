"""Commerce/recommendation Web Story: the MARKET stack.

Shows:

- `MARKET_THEME` (system sans-serif, so no web fonts to load)
- `CARD_OVERLAY_LAYOUT`
- commerce pages: `product_page`, `comparison_page`, `deal_page` and
  `key_takeaways_page`

The artwork in examples/assets/ is drawn by scripts/generate_assets.py.

Run with:
    uv run python examples/shopping_story.py

Output: examples/output/shopping_story.html (open it through a local web
server, e.g. ``python -m http.server -d examples``; AMP won't run from file://)
"""

from __future__ import annotations

import pathlib

from amp_stories import (
    CARD_OVERLAY_LAYOUT,
    MARKET_THEME,
    Story,
    card_overlay_page,
    comparison_page,
    cta_page,
    deal_page,
    key_takeaways_page,
    product_page,
    title_page,
)

OUTPUT = pathlib.Path(__file__).parent / "output" / "shopping_story.html"
ART = "../assets/shopping_story"  # relative to the output file
THEME = MARKET_THEME

story = Story(
    title="Desk Setup Picks",
    description="Five desk upgrades that actually change the workday, from monitor to lamp.",
    publisher="Market Edit",
    publisher_logo_src=f"{ART}/logo.png",
    poster_portrait_src=f"{ART}/poster.jpg",
    poster_landscape_src=f"{ART}/poster-landscape.jpg",
    canonical_url="https://example.com/stories/desk-setup-picks",
    supports_landscape=True,
    custom_css=THEME.generate_css(),
    pages=[
        title_page(
            "cover",
            "Desk Setup Picks",
            subtitle="Five upgrades that actually change the workday",
            eyebrow="EDITOR'S SHORTLIST",
            background_src=f"{ART}/desk.svg",
            theme=THEME,
        ),
        card_overlay_page(
            "framework",
            "Build around one hero piece, not five small ones",
            eyebrow="BUYING RULE",
            body=(
                "Start with the thing you look at all day. Accessories should support the "
                "setup, not compete with it."
            ),
            background_src=f"{ART}/flatlay.svg",
            theme=THEME,
            layout=CARD_OVERLAY_LAYOUT,
        ),
        product_page(
            "product-1",
            "27-inch 4K Monitor",
            brand="NORTH STUDIO",
            price="$449",
            was_price="$599",
            image_src=f"{ART}/monitor.svg",
            theme=THEME,
        ),
        comparison_page(
            "compare",
            "$449",
            "Pro 4K panel",
            "$329",
            "Budget 1440p",
            eyebrow="WHICH MONITOR?",
            versus="VS",
            background_src=f"{ART}/compare.svg",
            theme=THEME,
        ),
        deal_page(
            "deal-1",
            "Mechanical Keyboard Bundle",
            badge="LIMITED DROP",
            description="Aluminium board, tactile switches and a matching desk mat in one kit.",
            was_price="$249",
            price="$179",
            background_src=f"{ART}/keyboard.svg",
            theme=THEME,
        ),
        key_takeaways_page(
            "takeaways",
            "What to prioritise",
            [
                "Buy the monitor first.",
                "Use the same keyboard and mouse at every desk.",
                "Add warm task lighting for late evenings.",
            ],
            background_src=f"{ART}/night.svg",
            theme=THEME,
            layout=CARD_OVERLAY_LAYOUT,
        ),
        cta_page(
            "finale",
            "See the full shopping guide",
            body="Detailed picks, other budgets and every accessory shown in this story.",
            cta_text="Open buying guide",
            cta_url="https://example.com/guides/desk-setup",
            background_src=f"{ART}/desk.svg",
            theme=THEME,
        ),
    ],
)

if __name__ == "__main__":
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    story.save(str(OUTPUT))
    print(f"Saved -> {OUTPUT}")

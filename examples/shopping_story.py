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
    title="Better Desk, Better Day",
    description="Three desk upgrades worth the money: a monitor, a keyboard and a good lamp.",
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
            "Better Desk,\nBetter Day",
            subtitle="Three upgrades worth the money",
            eyebrow="EDITOR'S PICKS",
            background_src=f"{ART}/desk.svg",
            theme=THEME,
        ),
        card_overlay_page(
            "framework",
            "Start with one\nhero piece",
            eyebrow="THE RULE",
            body="Upgrade what you look at all day first. Everything else should support it.",
            background_src=f"{ART}/flatlay.svg",
            theme=THEME,
            layout=CARD_OVERLAY_LAYOUT,
        ),
        product_page(
            "product-1",
            "27-inch 4K monitor",
            brand="NORTH STUDIO",
            price="$449",
            was_price="$599",
            image_src=f"{ART}/monitor.svg",
            theme=THEME,
        ),
        comparison_page(
            "compare",
            "$449",
            "Sharper 4K panel",
            "$329",
            "Budget 1440p",
            eyebrow="WHICH MONITOR?",
            versus="VS",
            background_src=f"{ART}/compare.svg",
            theme=THEME,
            layout=CARD_OVERLAY_LAYOUT,
        ),
        deal_page(
            "deal-1",
            "Keyboard bundle",
            badge="LIMITED DROP",
            description="Aluminum keyboard, tactile switches and a matching desk mat.",
            was_price="$249",
            price="$179",
            background_src=f"{ART}/keyboard.svg",
            theme=THEME,
        ),
        key_takeaways_page(
            "takeaways",
            "What to buy first",
            [
                "The monitor, then accessories",
                "One keyboard for every desk",
                "A warm lamp for late nights",
            ],
            background_src=f"{ART}/night.svg",
            theme=THEME,
            layout=CARD_OVERLAY_LAYOUT,
        ),
        cta_page(
            "finale",
            "Read the full guide",
            body="Every pick, more budgets and the accessories shown here.",
            cta_text="Open the guide",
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

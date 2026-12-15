"""Check rendered stories with the official AMP validator.

These tests shell out to ``npx amphtml-validator`` (which downloads the
validator rules from the AMP CDN), so they need Node and network access. They
are marked ``network`` and skipped by default; run them with::

    uv run pytest -m network
"""

from __future__ import annotations

import runpy
import shutil
import subprocess
import warnings
from pathlib import Path

import pytest

from amp_stories import (
    SIGNAL_THEME,
    AmpImg,
    AttachmentLink,
    ChartRow,
    InteractiveBinaryPoll,
    InteractiveOption,
    InteractivePoll,
    InteractiveQuiz,
    InteractiveResults,
    InteractiveSlider,
    Layer,
    Page,
    PageAttachment,
    Story,
    breaking_page,
    card_overlay_page,
    chapter_page,
    comparison_page,
    cta_page,
    data_chart_page,
    deal_page,
    fact_check_page,
    hero_video_page,
    itinerary_page,
    key_takeaways_page,
    listicle_page,
    photo_page,
    process_step_page,
    product_page,
    quote_page,
    stat_page,
    text_page,
    timeline_step_page,
    title_page,
    trip_page,
    update_page,
    video_page,
)

pytestmark = pytest.mark.network

VALIDATOR = "amphtml-validator@1.0.38"
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
IMG = "https://example.com/img.jpg"
VIDEO = "https://example.com/clip.mp4"
EP = "https://example.com/api/interactive"


def _validate(html: str, tmp_path: Path, name: str) -> None:
    if shutil.which("npx") is None:
        pytest.skip("npx (Node.js) is needed to run the AMP validator")
    path = tmp_path / f"{name}.html"
    path.write_text(html, encoding="utf-8")
    result = subprocess.run(
        ["npx", "--yes", VALIDATOR, str(path)],
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("example", ["ca_backpacking", "breaking_news", "shopping_story"])
def test_examples_are_valid_amp(example: str, tmp_path: Path) -> None:
    namespace = runpy.run_path(str(EXAMPLES / f"{example}.py"), run_name="example")
    _validate(namespace["story"].render(), tmp_path, example)


def _every_template() -> list[Page]:
    t = SIGNAL_THEME
    return [
        title_page("title", "Title", subtitle="Sub", eyebrow="EYE", background_src=IMG, theme=t),
        quote_page("quote", "A quote", attribution="Someone", background_src=IMG, theme=t),
        stat_page("stat", "42%", "of things", context="Context", background_src=IMG, theme=t),
        chapter_page("chapter", "Chapter", chapter_number=2, background_src=IMG, theme=t),
        photo_page("photo", IMG, overlay=True, caption="Caption", eyebrow="EYE", theme=t),
        video_page("video", VIDEO, poster=IMG, caption="Caption", theme=t),
        text_page("text", "Heading", "Body text", theme=t),
        trip_page("trip", 1, "Place", region="Region", highlight="Sight", theme=t),
        listicle_page("list", "List", ["One", "Two", "Three"], background_src=IMG, theme=t),
        comparison_page("compare", "$1", "Left", "$2", "Right", eyebrow="EYE", theme=t),
        breaking_page("breaking", "Headline", body="Body", background_src=IMG, theme=t),
        update_page("update", 1, "Headline", "Body", background_src=IMG, theme=t),
        itinerary_page("itinerary", 1, "Place", details=["a", "b"], background_src=IMG, theme=t),
        data_chart_page("chart", "Chart", [ChartRow("A", 3), ChartRow("B", 1, "one")], theme=t),
        product_page("product", "Thing", brand="BRAND", price="$9", was_price="$12", theme=t),
        deal_page("deal", "Deal", badge="SALE", price="$9", was_price="$12", theme=t),
        timeline_step_page("timeline", "9:00", "Headline", body="Body", theme=t),
        fact_check_page("fact", "Claim", "False", explanation="Why", theme=t),
        key_takeaways_page("takeaways", "Takeaways", ["One", "Two"], theme=t),
        process_step_page("step", "STEP 1", "Do this", "Because", theme=t),
        hero_video_page("hero", VIDEO, "Headline", eyebrow="EYE", poster=IMG, theme=t),
        card_overlay_page("card", "Heading", eyebrow="EYE", body="Body", theme=t),
        cta_page("cta", "Heading", body="Body", cta_text="Go", cta_url="https://example.com"),
    ]


def _interactive_page() -> Page:
    two = [InteractiveOption("Yes"), InteractiveOption("No")]
    accent = {"accent_color": "#ff5a5f"}
    components = [
        InteractiveBinaryPoll("Yes", "No", id="binary", endpoint=EP, **accent),
        InteractivePoll(options=two, id="poll", endpoint=EP, chip_style="flat", **accent),
        InteractiveQuiz(
            options=[InteractiveOption("A", correct=True), InteractiveOption("B")],
            id="quiz",
            endpoint=EP,
            **accent,
        ),
        InteractiveSlider(id="slider", endpoint=EP, **accent),
        InteractiveResults(two, chip_style="flat", **accent),
    ]
    return Page(
        "interactive",
        layers=[Layer("vertical", children=components)],  # type: ignore[arg-type]
        attachment=PageAttachment(links=[AttachmentLink("More", "https://example.com/more")]),
    )


def test_every_feature_is_valid_amp(tmp_path: Path) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        story = Story(
            title="Everything",
            description="Every template and interactive component on one story.",
            publisher="Publisher",
            publisher_logo_src="https://example.com/logo.png",
            poster_portrait_src="https://example.com/poster.jpg",
            poster_landscape_src="https://example.com/poster-landscape.jpg",
            canonical_url="https://example.com/everything.html",
            supports_landscape=True,
            font_links=["https://fonts.googleapis.com/css2?family=Merriweather:wght@700"],
            custom_css=SIGNAL_THEME.generate_css(),
            pages=[
                Page("first", layers=[Layer("fill", children=[AmpImg(IMG, alt="")])]),
                *_every_template(),
                _interactive_page(),
            ],
        )
        html = story.render()
    _validate(html, tmp_path, "everything")

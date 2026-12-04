"""Tests for RawHtml: verbatim layer markup that declares its AMP extensions."""

from __future__ import annotations

import warnings

import pytest

from amp_stories import AmpImg, AmpVideo, Layer, Page, RawHtml, Story
from amp_stories._validation import AmpStoriesWarning, ValidationError

MARKUP = '<div class="stat" style="color:#f60">1,476 <small>km</small></div>'


def _story(*layers: Layer) -> Story:
    return Story(
        title="T",
        publisher="P",
        publisher_logo_src="https://example.com/logo.png",
        poster_portrait_src="https://example.com/poster.jpg",
        canonical_url="https://example.com/story.html",
        pages=[Page(f"p{i}", layers=list(layers)) for i in range(4)],
    )


class TestRendering:
    def test_content_is_not_escaped(self) -> None:
        html = _story(Layer("fill", children=[RawHtml(MARKUP)])).render()
        assert MARKUP in html

    def test_to_node_renders_verbatim(self) -> None:
        assert RawHtml("<b>&amp; <i>x</i></b>").to_node().render() == "<b>&amp; <i>x</i></b>"


class TestScripts:
    def test_declared_extension_script_is_added(self) -> None:
        markup = '<amp-video src="https://example.com/c.mp4"></amp-video>'
        raw = RawHtml(markup, scripts=["amp-video"])
        html = _story(Layer("vertical", children=[raw])).render()
        assert 'custom-element="amp-video"' in html

    def test_no_scripts_by_default(self) -> None:
        html = _story(Layer("vertical", children=[RawHtml(MARKUP)])).render()
        assert 'custom-element="amp-video"' not in html

    def test_scripts_are_deduplicated_with_detected_ones(self) -> None:
        video = AmpVideo(src="https://example.com/c.mp4", width=720, height=1280)
        raw = RawHtml("<amp-video></amp-video>", scripts=["amp-video", "amp-story"])
        html = _story(Layer("fill", children=[video]), Layer("vertical", children=[raw])).render()
        assert html.count('custom-element="amp-video"') == 1
        assert html.count('custom-element="amp-story"') == 1

    def test_unknown_extension_is_rejected(self) -> None:
        with pytest.raises(ValidationError, match="amp-carousel"):
            RawHtml("<amp-carousel></amp-carousel>", scripts=["amp-carousel"])


class TestFillLayer:
    def test_raw_html_overlay_does_not_trigger_multiple_children_warning(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("error", AmpStoriesWarning)
            Layer("fill", children=[AmpImg("https://example.com/bg.jpg", alt=""), RawHtml(MARKUP)])

    def test_two_backgrounds_still_warn(self) -> None:
        with pytest.warns(AmpStoriesWarning, match="2 children"):
            Layer(
                "fill",
                children=[
                    AmpImg("https://example.com/a.jpg", alt=""),
                    AmpImg("https://example.com/b.jpg", alt=""),
                    RawHtml(MARKUP),
                ],
            )


class TestSerde:
    def test_round_trip(self) -> None:
        story = _story(
            Layer("fill", children=[AmpImg("https://example.com/bg.jpg", alt=""), RawHtml(MARKUP)]),
            Layer("vertical", children=[RawHtml("<amp-video></amp-video>", scripts=["amp-video"])]),
        )
        data = story.to_dict()
        restored = Story.from_dict(data)
        assert restored.render() == story.render()
        raw = restored.pages[0].layers[1].children[0]
        assert isinstance(raw, RawHtml) and raw.scripts == ["amp-video"]

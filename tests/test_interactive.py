"""Tests for interactive.py — amp-story-interactive components."""

from __future__ import annotations

import warnings

import pytest

from amp_stories._validation import ValidationError
from amp_stories.interactive import (
    InteractiveBinaryPoll,
    InteractiveOption,
    InteractivePoll,
    InteractiveQuiz,
    InteractiveResults,
    InteractiveSlider,
)

EP = "https://example.com/api"
REQ = {"id": "ix-1", "endpoint": EP}  # attributes AMP requires on all but results


def _two(correct: bool = False) -> list[InteractiveOption]:
    return [InteractiveOption("A", correct=correct), InteractiveOption("B")]


class TestInteractiveOption:
    def test_defaults(self) -> None:
        opt = InteractiveOption("Option A")
        assert opt.text == "Option A"
        assert opt.correct is False
        assert opt.confetti is None

    def test_correct_flag(self) -> None:
        opt = InteractiveOption("Yes", correct=True)
        assert opt.correct is True

    def test_confetti(self) -> None:
        opt = InteractiveOption("Fun", confetti="🎉")
        assert opt.confetti == "🎉"


# Every component that needs an id and an endpoint, built with only those missing.
SHARED = {
    "InteractiveBinaryPoll": lambda **kw: InteractiveBinaryPoll("A", "B", **kw),
    "InteractivePoll": lambda **kw: InteractivePoll(_two(), **kw),
    "InteractiveQuiz": lambda **kw: InteractiveQuiz(_two(correct=True), **kw),
    "InteractiveSlider": lambda **kw: InteractiveSlider(**kw),
}


@pytest.mark.parametrize("name", SHARED)
class TestRequiredAttributes:
    def test_renders_id_and_endpoint(self, name: str) -> None:
        attrs = SHARED[name](**REQ).to_node().attrs
        assert attrs["id"] == "ix-1"
        assert attrs["endpoint"] == EP
        assert "backend" not in attrs

    def test_missing_id_raises(self, name: str) -> None:
        with pytest.raises(ValidationError, match=rf"{name}\.id is required"):
            SHARED[name](endpoint=EP)

    def test_invalid_id_raises(self, name: str) -> None:
        with pytest.raises(ValidationError, match="valid HTML id"):
            SHARED[name](id="1 bad", endpoint=EP)

    def test_missing_endpoint_raises(self, name: str) -> None:
        with pytest.raises(ValidationError, match=rf"{name}\.endpoint is required"):
            SHARED[name](id="ix-1")

    @pytest.mark.parametrize("url", ["http://example.com/api", "/api", "https://"])
    def test_endpoint_must_be_absolute_https(self, name: str, url: str) -> None:
        with pytest.raises(ValidationError, match="absolute https"):
            SHARED[name](id="ix-1", endpoint=url)

    def test_backend_is_a_deprecated_alias(self, name: str) -> None:
        with pytest.warns(DeprecationWarning, match="backend is deprecated") as record:
            component = SHARED[name](id="ix-1", backend=EP)
        assert record[0].filename == __file__  # attributed to the caller
        assert component.endpoint == EP and component.backend is None
        assert component.to_node().attrs["endpoint"] == EP

    def test_endpoint_wins_over_backend(self, name: str) -> None:
        with pytest.warns(DeprecationWarning):
            component = SHARED[name](id="ix-1", backend="https://old.example/", endpoint=EP)
        assert component.endpoint == EP

    @pytest.mark.parametrize("style", ["shadow", "flat", "transparent"])
    def test_chip_style(self, name: str, style: str) -> None:
        assert SHARED[name](chip_style=style, **REQ).to_node().attrs["chip-style"] == style

    def test_no_chip_style_by_default(self, name: str) -> None:
        assert SHARED[name](**REQ).to_node().attrs.get("chip-style") is None

    def test_invalid_chip_style_raises(self, name: str) -> None:
        with pytest.raises(ValidationError, match=rf"{name}\.chip_style must be one of"):
            SHARED[name](chip_style="round", **REQ)

    def test_prompt_text_and_theme(self, name: str) -> None:
        attrs = SHARED[name](prompt_text="Pick one", theme="dark", **REQ).to_node().attrs
        assert attrs["prompt-text"] == "Pick one"
        assert attrs["theme"] == "dark"


class TestInteractiveBinaryPoll:
    def test_renders_binary_poll_tag(self) -> None:
        poll = InteractiveBinaryPoll("Yes", "No", **REQ)
        assert poll.to_node().tag == "amp-story-interactive-binary-poll"

    def test_option_attrs(self) -> None:
        node = InteractiveBinaryPoll("Agree", "Disagree", **REQ).to_node()
        assert node.attrs["option-1-text"] == "Agree"
        assert node.attrs["option-2-text"] == "Disagree"

    def test_empty_option_1_raises(self) -> None:
        with pytest.raises(ValidationError, match="option_1_text"):
            InteractiveBinaryPoll("", "B", **REQ)

    def test_empty_option_2_raises(self) -> None:
        with pytest.raises(ValidationError, match="option_2_text"):
            InteractiveBinaryPoll("A", "", **REQ)

    def test_whitespace_option_raises(self) -> None:
        with pytest.raises(ValidationError, match="option_1_text"):
            InteractiveBinaryPoll("   ", "B", **REQ)


class TestInteractivePoll:
    def test_renders_poll_tag(self) -> None:
        assert InteractivePoll(_two(), **REQ).to_node().tag == "amp-story-interactive-poll"

    def test_two_options_renders_attrs(self) -> None:
        node = InteractivePoll(_two(), **REQ).to_node()
        assert node.attrs["option-1-text"] == "A"
        assert node.attrs["option-2-text"] == "B"
        assert node.attrs.get("option-3-text") is None

    def test_four_options_allowed(self) -> None:
        opts = [InteractiveOption(c) for c in "ABCD"]
        assert InteractivePoll(opts, **REQ).to_node().attrs["option-4-text"] == "D"

    def test_confetti_attr_included(self) -> None:
        opts = [InteractiveOption("A", confetti="🎉"), InteractiveOption("B")]
        assert InteractivePoll(opts, **REQ).to_node().attrs["option-1-confetti"] == "🎉"

    def test_one_option_raises(self) -> None:
        with pytest.raises(ValidationError, match="2 and 4"):
            InteractivePoll([InteractiveOption("A")], **REQ)

    def test_five_options_raises(self) -> None:
        opts = [InteractiveOption(c) for c in "ABCDE"]
        with pytest.raises(ValidationError, match="2 and 4"):
            InteractivePoll(opts, **REQ)


class TestInteractiveQuiz:
    def test_renders_quiz_tag(self) -> None:
        quiz = InteractiveQuiz(_two(correct=True), **REQ)
        assert quiz.to_node().tag == "amp-story-interactive-quiz"

    def test_correct_option_attr(self) -> None:
        node = InteractiveQuiz(_two(correct=True), **REQ).to_node()
        assert node.attrs["option-1-correct"] is True
        assert node.attrs.get("option-2-correct") is None

    def test_no_correct_raises(self) -> None:
        with pytest.raises(ValidationError, match="exactly one correct"):
            InteractiveQuiz(_two(), **REQ)

    def test_two_correct_raises(self) -> None:
        opts = [InteractiveOption("A", correct=True), InteractiveOption("B", correct=True)]
        with pytest.raises(ValidationError, match="exactly one correct"):
            InteractiveQuiz(opts, **REQ)

    def test_too_few_options_raises(self) -> None:
        with pytest.raises(ValidationError, match="2 and 4"):
            InteractiveQuiz([InteractiveOption("A", correct=True)], **REQ)

    def test_confetti_attr_included(self) -> None:
        opts = [InteractiveOption("A", correct=True, confetti="🎉"), InteractiveOption("B")]
        assert InteractiveQuiz(opts, **REQ).to_node().attrs["option-1-confetti"] == "🎉"


class TestInteractiveSlider:
    def test_renders_slider_tag(self) -> None:
        assert InteractiveSlider(**REQ).to_node().tag == "amp-story-interactive-slider"

    def test_percentage_slider_by_default(self) -> None:
        attrs = InteractiveSlider(**REQ).to_node().attrs
        assert attrs.get("option-1-text") is None
        assert "emoji-start" not in attrs and "emoji-end" not in attrs

    def test_emoji_is_option_1_text(self) -> None:
        assert InteractiveSlider(emoji="😍", **REQ).to_node().attrs["option-1-text"] == "😍"

    def test_emoji_end_is_a_deprecated_alias(self) -> None:
        with pytest.warns(DeprecationWarning, match="emoji_start/emoji_end"):
            slider = InteractiveSlider(emoji_start="😢", emoji_end="😊", **REQ)
        assert slider.emoji == "😊"
        assert slider.emoji_start is None and slider.emoji_end is None
        assert "emoji-start" not in slider.to_node().attrs

    def test_emoji_start_alone(self) -> None:
        with pytest.warns(DeprecationWarning):
            slider = InteractiveSlider(emoji_start="😢", **REQ)
        assert slider.emoji == "😢"

    def test_emoji_wins_over_deprecated_fields(self) -> None:
        with pytest.warns(DeprecationWarning):
            slider = InteractiveSlider(emoji_end="😊", emoji="🔥", **REQ)
        assert slider.emoji == "🔥"


class TestInteractiveResults:
    def test_renders_results_tag(self) -> None:
        opts = [InteractiveOption("Good"), InteractiveOption("Great")]
        assert InteractiveResults(opts).to_node().tag == "amp-story-interactive-results"

    def test_results_category_attrs(self) -> None:
        opts = [InteractiveOption("Good"), InteractiveOption("Great")]
        node = InteractiveResults(opts).to_node()
        assert node.attrs["option-1-results-category"] == "Good"
        assert node.attrs["option-2-results-category"] == "Great"

    def test_needs_no_id_or_endpoint(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            attrs = InteractiveResults(_two()).to_node().attrs
        assert "endpoint" not in attrs and attrs.get("id") is None

    def test_confetti_raises(self) -> None:
        opts = [InteractiveOption("A", confetti="🎊"), InteractiveOption("B")]
        with pytest.raises(ValidationError, match="can't have confetti"):
            InteractiveResults(opts)

    def test_too_few_options_raises(self) -> None:
        with pytest.raises(ValidationError, match="2 and 4"):
            InteractiveResults([InteractiveOption("A")])

    def test_optional_id(self) -> None:
        assert InteractiveResults(_two(), id="res-1").to_node().attrs["id"] == "res-1"

    def test_prompt_text(self) -> None:
        results = InteractiveResults(_two(), prompt_text="Your result")
        assert results.to_node().attrs["prompt-text"] == "Your result"

    def test_theme(self) -> None:
        assert InteractiveResults(_two(), theme="dark").to_node().attrs["theme"] == "dark"

    @pytest.mark.parametrize("style", ["flat", "transparent"])
    def test_chip_style(self, style: str) -> None:
        results = InteractiveResults(_two(), chip_style=style)
        assert results.to_node().attrs["chip-style"] == style

    def test_shadow_chip_style_raises(self) -> None:
        # AMP allows shadow on polls and quizzes, but not on results.
        with pytest.raises(ValidationError, match="InteractiveResults.chip_style"):
            InteractiveResults(_two(), chip_style="shadow")


class TestAccentColor:
    SHARED = [
        lambda **kw: InteractiveBinaryPoll("Yes", "No", **REQ, **kw),
        lambda **kw: InteractivePoll(options=_two(), **REQ, **kw),
        lambda **kw: InteractiveQuiz(options=_two(correct=True), **REQ, **kw),
        lambda **kw: InteractiveSlider(**REQ, **kw),
        lambda **kw: InteractiveResults(_two(), **kw),
    ]

    @pytest.mark.parametrize("make", SHARED)
    def test_sets_css_variable(self, make) -> None:  # noqa: ANN001
        node = make(accent_color="#ff5a1f").to_node()
        assert node.attrs["style"] == "--interactive-accent-color:#ff5a1f"

    @pytest.mark.parametrize("make", SHARED)
    def test_absent_by_default(self, make) -> None:  # noqa: ANN001
        assert make().to_node().attrs.get("style") is None

    @pytest.mark.parametrize("make", SHARED)
    def test_bad_colour_raises(self, make) -> None:  # noqa: ANN001
        with pytest.raises(ValidationError, match="accent_color"):
            make(accent_color="orange")

    def test_rendered_attribute(self) -> None:
        html = InteractivePoll(options=_two(), accent_color="#123abc", **REQ).to_node().render()
        assert 'style="--interactive-accent-color:#123abc"' in html

"""amp-story-interactive element wrappers.

Provides five interactive component types that can be embedded in story pages
inside an ``amp-story-grid-layer``. All require the ``amp-story-interactive``
extension script, which is injected automatically by
:class:`~amp_stories.story.Story`.

AMP requires two attributes on the binary poll, poll, quiz and slider:

* ``id``: identifies the component, so a reader's answer can be stored and
  restored;
* ``endpoint``: an absolute ``https://`` URL of a server that stores and returns
  answer counts. AMP's documentation uses a public service,
  ``https://webstoriesinteractivity-beta.web.app/api/v1``; readers' answers are
  sent to whichever endpoint you choose.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from typing import Literal

from amp_stories._html import HtmlNode
from amp_stories._validation import (
    ValidationError,
    _user_stacklevel,
    validate_hex_color,
    validate_html_id,
    validate_literal,
)

InteractiveTheme = Literal["dark", "light"]
ChipStyle = Literal["shadow", "flat", "transparent"]
ResultsChipStyle = Literal["flat", "transparent"]  # AMP doesn't allow 'shadow' on results


@dataclass
class InteractiveOption:
    """A single option entry for polls, quizzes, and results components.

    Args:
        text: Display text for this option.
        correct: Whether this is the correct answer (used by :class:`InteractiveQuiz`).
        confetti: Confetti emoji displayed when this option is selected
            (polls and quizzes; AMP doesn't allow it on results).
    """

    text: str
    correct: bool = False
    confetti: str | None = None


def _deprecated(old: str, new: str) -> None:
    warnings.warn(
        f"{old} is deprecated; use {new} instead.",
        DeprecationWarning,
        stacklevel=_user_stacklevel(),
    )


def _check_shared(component: _Shared, cls_name: str) -> None:
    """Validate the ``id`` and ``endpoint`` attributes AMP requires.

    A value given in the deprecated ``backend`` field moves to ``endpoint``.
    """
    if component.backend is not None:
        _deprecated(f"{cls_name}.backend", "endpoint (the attribute AMP reads)")
        if component.endpoint is None:
            component.endpoint = component.backend
        component.backend = None

    if component.id is None:
        raise ValidationError(
            f"{cls_name}.id is required: AMP uses it to store and restore the reader's answer."
        )
    validate_html_id(component.id, f"{cls_name}.id")

    endpoint = component.endpoint
    if endpoint is None:
        raise ValidationError(
            f"{cls_name}.endpoint is required: AMP needs a server that stores answer "
            "counts, e.g. 'https://webstoriesinteractivity-beta.web.app/api/v1' "
            "(the public service from AMP's documentation)."
        )
    if not endpoint.startswith("https://") or len(endpoint) <= len("https://"):
        raise ValidationError(
            f"{cls_name}.endpoint must be an absolute https:// URL. Got: {endpoint!r}"
        )
    if component.chip_style is not None:
        validate_literal(component.chip_style, f"{cls_name}.chip_style", ChipStyle)
    if component.accent_color is not None:
        validate_hex_color(component.accent_color, f"{cls_name}.accent_color")


def _accent_style(color: str | None) -> str | None:
    # AMP tints selected options, bars and the slider with this CSS variable.
    return f"--interactive-accent-color:{color}" if color else None


def _shared_attrs(component: _Shared) -> dict[str, str | bool | None]:
    return {
        "id": component.id,
        "endpoint": component.endpoint,
        "prompt-text": component.prompt_text,
        "theme": component.theme,
        "chip-style": component.chip_style,
        "style": _accent_style(component.accent_color),
    }


@dataclass
class InteractiveBinaryPoll:
    """An ``<amp-story-interactive-binary-poll>`` element with exactly two options.

    Args:
        option_1_text: Text for the first option.
        option_2_text: Text for the second option.
        id: HTML id for the element (required by AMP).
        prompt_text: Question or prompt displayed above the component.
        theme: Visual theme — ``'dark'`` or ``'light'``.
        backend: Deprecated alias for *endpoint*.
        endpoint: Absolute ``https://`` URL that stores answer counts (required by AMP).
        chip_style: Option chip look — ``'shadow'`` (AMP's default), ``'flat'`` or
            ``'transparent'``.
        accent_color: ``#RRGGBB`` colour for selected options, result bars and the
            slider (sets AMP's ``--interactive-accent-color``).
    """

    option_1_text: str
    option_2_text: str
    id: str | None = None
    prompt_text: str | None = None
    theme: InteractiveTheme | None = None
    backend: str | None = None
    endpoint: str | None = None
    chip_style: ChipStyle | None = None
    accent_color: str | None = None

    def __post_init__(self) -> None:
        if not self.option_1_text.strip():
            raise ValidationError("InteractiveBinaryPoll.option_1_text must not be empty.")
        if not self.option_2_text.strip():
            raise ValidationError("InteractiveBinaryPoll.option_2_text must not be empty.")
        _check_shared(self, "InteractiveBinaryPoll")

    def to_node(self) -> HtmlNode:
        attrs: dict[str, str | bool | None] = {
            "option-1-text": self.option_1_text,
            "option-2-text": self.option_2_text,
            **_shared_attrs(self),
        }
        return HtmlNode("amp-story-interactive-binary-poll", attrs)


def _validate_poll_options(options: list[InteractiveOption], cls_name: str) -> None:
    if not 2 <= len(options) <= 4:
        raise ValidationError(
            f"{cls_name} requires between 2 and 4 options. Got: {len(options)}"
        )


@dataclass
class InteractivePoll:
    """An ``<amp-story-interactive-poll>`` element with 2–4 options.

    Args:
        options: List of 2–4 :class:`InteractiveOption` items.
        id: HTML id for the element (required by AMP).
        prompt_text: Question or prompt displayed above the component.
        theme: Visual theme — ``'dark'`` or ``'light'``.
        backend: Deprecated alias for *endpoint*.
        endpoint: Absolute ``https://`` URL that stores answer counts (required by AMP).
        chip_style: Option chip look — ``'shadow'`` (AMP's default), ``'flat'`` or
            ``'transparent'``.
        accent_color: ``#RRGGBB`` colour for selected options, result bars and the
            slider (sets AMP's ``--interactive-accent-color``).
    """

    options: list[InteractiveOption] = field(default_factory=list)
    id: str | None = None
    prompt_text: str | None = None
    theme: InteractiveTheme | None = None
    backend: str | None = None
    endpoint: str | None = None
    chip_style: ChipStyle | None = None
    accent_color: str | None = None

    def __post_init__(self) -> None:
        _validate_poll_options(self.options, "InteractivePoll")
        _check_shared(self, "InteractivePoll")

    def to_node(self) -> HtmlNode:
        attrs = _shared_attrs(self)
        for i, opt in enumerate(self.options, start=1):
            attrs[f"option-{i}-text"] = opt.text
            if opt.confetti is not None:
                attrs[f"option-{i}-confetti"] = opt.confetti
        return HtmlNode("amp-story-interactive-poll", attrs)


@dataclass
class InteractiveQuiz:
    """An ``<amp-story-interactive-quiz>`` element with 2–4 options, exactly one correct.

    Args:
        options: List of 2–4 :class:`InteractiveOption` items; exactly one must
            have ``correct=True``.
        id: HTML id for the element (required by AMP).
        prompt_text: Question or prompt displayed above the component.
        theme: Visual theme — ``'dark'`` or ``'light'``.
        backend: Deprecated alias for *endpoint*.
        endpoint: Absolute ``https://`` URL that stores answer counts (required by AMP).
        chip_style: Option chip look — ``'shadow'`` (AMP's default), ``'flat'`` or
            ``'transparent'``.
        accent_color: ``#RRGGBB`` colour for selected options, result bars and the
            slider (sets AMP's ``--interactive-accent-color``).
    """

    options: list[InteractiveOption] = field(default_factory=list)
    id: str | None = None
    prompt_text: str | None = None
    theme: InteractiveTheme | None = None
    backend: str | None = None
    endpoint: str | None = None
    chip_style: ChipStyle | None = None
    accent_color: str | None = None

    def __post_init__(self) -> None:
        _validate_poll_options(self.options, "InteractiveQuiz")
        correct_count = sum(1 for o in self.options if o.correct)
        if correct_count != 1:
            raise ValidationError(
                f"InteractiveQuiz requires exactly one correct option. "
                f"Got: {correct_count}"
            )
        _check_shared(self, "InteractiveQuiz")

    def to_node(self) -> HtmlNode:
        attrs = _shared_attrs(self)
        for i, opt in enumerate(self.options, start=1):
            attrs[f"option-{i}-text"] = opt.text
            if opt.correct:
                attrs[f"option-{i}-correct"] = True
            if opt.confetti is not None:
                attrs[f"option-{i}-confetti"] = opt.confetti
        return HtmlNode("amp-story-interactive-quiz", attrs)


@dataclass
class InteractiveSlider:
    """An ``<amp-story-interactive-slider>`` element.

    With *emoji*, readers drag that emoji along the slider; without it, the
    slider shows a percentage.

    Args:
        emoji_start: Deprecated; AMP has no start emoji. Use *emoji*.
        emoji_end: Deprecated; use *emoji*.
        id: HTML id for the element (required by AMP).
        prompt_text: Question or prompt displayed above the component.
        theme: Visual theme — ``'dark'`` or ``'light'``.
        backend: Deprecated alias for *endpoint*.
        endpoint: Absolute ``https://`` URL that stores answer counts (required by AMP).
        emoji: The emoji on the slider handle (rendered as ``option-1-text``).
        chip_style: Option chip look — ``'shadow'`` (AMP's default), ``'flat'`` or
            ``'transparent'``.
        accent_color: ``#RRGGBB`` colour for selected options, result bars and the
            slider (sets AMP's ``--interactive-accent-color``).
    """

    emoji_start: str | None = None
    emoji_end: str | None = None
    id: str | None = None
    prompt_text: str | None = None
    theme: InteractiveTheme | None = None
    backend: str | None = None
    endpoint: str | None = None
    emoji: str | None = None
    chip_style: ChipStyle | None = None
    accent_color: str | None = None

    def __post_init__(self) -> None:
        if self.emoji_start is not None or self.emoji_end is not None:
            _deprecated("InteractiveSlider.emoji_start/emoji_end", "emoji")
            if self.emoji is None:
                self.emoji = self.emoji_end if self.emoji_end is not None else self.emoji_start
            self.emoji_start = self.emoji_end = None
        _check_shared(self, "InteractiveSlider")

    def to_node(self) -> HtmlNode:
        attrs = _shared_attrs(self)
        attrs["option-1-text"] = self.emoji
        return HtmlNode("amp-story-interactive-slider", attrs)


_Shared = InteractiveBinaryPoll | InteractivePoll | InteractiveQuiz | InteractiveSlider


@dataclass
class InteractiveResults:
    """An ``<amp-story-interactive-results>`` display-only results card.

    It needs no ``endpoint``: it shows an outcome based on the reader's earlier
    poll and quiz answers in the same story.

    Args:
        options: Outcome text entries for the different result buckets.
        id: Optional HTML id for the element.
        prompt_text: Heading displayed above the results card.
        theme: Visual theme — ``'dark'`` or ``'light'``.
        chip_style: Option chip look — ``'flat'`` or ``'transparent'`` (AMP doesn't
            allow ``'shadow'`` on results).
        accent_color: ``#RRGGBB`` colour for the card's accents (sets AMP's
            ``--interactive-accent-color``).
    """

    options: list[InteractiveOption] = field(default_factory=list)
    id: str | None = None
    prompt_text: str | None = None
    theme: InteractiveTheme | None = None
    chip_style: ResultsChipStyle | None = None
    accent_color: str | None = None

    def __post_init__(self) -> None:
        _validate_poll_options(self.options, "InteractiveResults")
        if self.chip_style is not None:
            validate_literal(self.chip_style, "InteractiveResults.chip_style", ResultsChipStyle)
        if self.accent_color is not None:
            validate_hex_color(self.accent_color, "InteractiveResults.accent_color")
        if any(opt.confetti is not None for opt in self.options):
            raise ValidationError(
                "InteractiveResults options can't have confetti: AMP only allows it on "
                "polls and quizzes."
            )

    def to_node(self) -> HtmlNode:
        attrs: dict[str, str | bool | None] = {
            "id": self.id,
            "prompt-text": self.prompt_text,
            "theme": self.theme,
            "chip-style": self.chip_style,
            "style": _accent_style(self.accent_color),
        }
        for i, opt in enumerate(self.options, start=1):
            attrs[f"option-{i}-results-category"] = opt.text
        return HtmlNode("amp-story-interactive-results", attrs)

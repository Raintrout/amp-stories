"""Ken Burns presets (zoom-*/pan-*) on text or div elements emit a warning."""

from __future__ import annotations

import warnings

import pytest

from amp_stories import AmpImg, DivElement, TextElement, heading
from amp_stories._types import IMAGE_ONLY_ANIMATIONS, AnimateIn
from amp_stories._validation import AmpStoriesWarning

ENTRANCE: list[AnimateIn] = ["fly-in-bottom", "fade-in", "drop", "whoosh-in-left", "rotate-in-left"]


@pytest.mark.parametrize("effect", IMAGE_ONLY_ANIMATIONS)
def test_text_element_warns(effect: AnimateIn) -> None:
    with pytest.warns(AmpStoriesWarning, match=f"<h1> uses animate_in='{effect}'"):
        TextElement("h1", "1,476 km", animate_in=effect)


def test_helpers_warn_too() -> None:
    with pytest.warns(AmpStoriesWarning, match="Ken Burns"):
        heading("Big number", animate_in="zoom-in")


def test_div_element_warns() -> None:
    with pytest.warns(AmpStoriesWarning, match="DivElement uses animate_in='pan-left'"):
        DivElement(children=["x"], animate_in="pan-left")


@pytest.mark.parametrize("effect", ENTRANCE)
def test_entrance_presets_are_silent(effect: AnimateIn) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error", AmpStoriesWarning)
        TextElement("h1", "Hello", animate_in=effect)
        DivElement(children=["x"], animate_in=effect)


def test_images_may_use_ken_burns() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error", AmpStoriesWarning)
        AmpImg("https://example.com/a.jpg", alt="", animate_in="zoom-in")


def test_image_only_set_is_a_subset_of_valid_effects() -> None:
    from typing import get_args

    assert set(IMAGE_ONLY_ANIMATIONS) <= set(get_args(AnimateIn))

"""AmpStoriesWarnings are attributed to the caller's line, not library internals."""

from __future__ import annotations

import inspect
import warnings
from typing import TYPE_CHECKING

import pytest

from amp_stories import AmpImg, Layer, Page, Story, heading
from amp_stories._validation import AmpStoriesWarning

if TYPE_CHECKING:
    from collections.abc import Callable


def _capture(action: Callable[[], object]) -> list[warnings.WarningMessage]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        action()
    found = [w for w in caught if issubclass(w.category, AmpStoriesWarning)]
    assert found, "expected an AmpStoriesWarning"
    return found


def _one_page_story() -> Story:
    return Story(
        title="T",
        publisher="P",
        publisher_logo_src="https://example.com/logo.png",
        poster_portrait_src="https://example.com/poster.jpg",
        canonical_url="https://example.com/story.html",
        pages=[Page("p", layers=[Layer("fill", children=[AmpImg("https://e.com/a.jpg", alt="")])])],
    )


@pytest.mark.parametrize(
    "action",
    [
        pytest.param(lambda: AmpImg("https://example.com/a.jpg"), id="dataclass-post-init"),
        pytest.param(lambda: heading("x" * 250), id="helper-function"),
        pytest.param(
            lambda: Layer(
                "fill",
                children=[
                    AmpImg("https://e.com/a.jpg", alt=""),
                    AmpImg("https://e.com/b.jpg", alt=""),
                ],
            ),
            id="layer-post-init",
        ),
        pytest.param(lambda: _one_page_story().render(), id="story-render-validate"),
    ],
)
def test_warning_points_at_calling_code(action: Callable[[], object]) -> None:
    for w in _capture(action):
        assert w.filename == __file__, f"{w.message} reported at {w.filename}:{w.lineno}"


def test_warning_line_number_is_the_call_site() -> None:
    def make() -> None:
        AmpImg("https://example.com/a.jpg")  # the line the warning must report

    expected = inspect.getsourcelines(make)[1] + 1
    (w,) = _capture(make)
    assert w.lineno == expected


def test_filter_by_module_targets_the_caller() -> None:
    # Attribution to the caller makes module-scoped filters work as users expect.
    with warnings.catch_warnings():
        warnings.filterwarnings("error", category=AmpStoriesWarning, module=__name__)
        with pytest.raises(AmpStoriesWarning):
            AmpImg("https://example.com/a.jpg")

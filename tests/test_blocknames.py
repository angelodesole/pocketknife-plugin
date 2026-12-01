"""Tests for pocketknife.blocknames."""

from __future__ import annotations

import pytest

from pocketknife.blocknames import (
    COLOR_MODES,
    definition_color,
    dot_colors,
    text_color,
)


def test_definition_color_is_stable_and_distinct():
    color = definition_color("Door_80")
    assert color == definition_color("Door_80")
    assert color != definition_color("Door_90")
    assert all(isinstance(c, int) and 0 <= c <= 255 for c in color)


def test_definition_color_band():
    for i in range(200):
        rgb = definition_color(f"B{i}")
        assert max(rgb) == round(255 * 0.85)
        assert 1 - min(rgb) / max(rgb) == pytest.approx(0.65, abs=0.01)


@pytest.mark.parametrize(
    ("background", "expected"),
    [
        ((0, 0, 0), (255, 255, 255)),
        ((255, 255, 255), (0, 0, 0)),
        ((255, 255, 0), (0, 0, 0)),
        ((0, 0, 160), (255, 255, 255)),
    ],
)
def test_text_color(background, expected):
    assert text_color(background) == expected


def test_dot_colors():
    assert COLOR_MODES == ("Black", "ByDefinition")
    assert dot_colors("X", "Black") == ((0, 0, 0), (255, 255, 255))
    rgb = definition_color("X")
    assert dot_colors("X", "ByDefinition") == (rgb, text_color(rgb))

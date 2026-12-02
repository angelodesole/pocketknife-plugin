"""Tests for pocketknife.blocknames."""

from __future__ import annotations

import pytest

from pocketknife.blocknames import (
    COLOR_MODES,
    definition_color,
    dot_colors,
    group_points,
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


def test_group_points_empty_and_small():
    assert group_points([]) == []
    assert group_points([(0.0, 0.0, 0.0)] * 5, size=8) == [[0, 1, 2, 3, 4]]


def test_group_points_covers_every_index_once():
    points = [(float(i % 37), float(i // 37) * 3.0, 0.0) for i in range(1000)]
    groups = group_points(points, size=32)
    assert sorted(i for g in groups for i in g) == list(range(1000))
    assert all(16 <= len(g) <= 32 for g in groups)


def test_group_points_are_compact():
    # Two far clusters never share a group.
    points = [(float(i), 0.0, 0.0) for i in range(40)]
    points += [(10000.0 + i, 0.0, 0.0) for i in range(40)]
    for group in group_points(points, size=16):
        assert len({i < 40 for i in group}) == 1


def test_group_points_splits_longest_axis():
    points = [(0.0, float(i), 0.0) for i in range(8)]
    groups = group_points(points, size=4)
    assert sorted(sorted(g) for g in groups) == [[0, 1, 2, 3], [4, 5, 6, 7]]


def test_group_points_coincident_points():
    groups = group_points([(1.0, 1.0, 1.0)] * 100, size=10)
    assert sorted(i for g in groups for i in g) == list(range(100))
    assert all(len(g) <= 10 for g in groups)

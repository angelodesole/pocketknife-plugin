"""Tests for pocketknife.labeling."""

from __future__ import annotations

import math

import pytest

from pocketknife.labeling import (
    OrderSpec,
    bbox_center,
    cluster,
    format_label,
    labels_for,
    linear_order,
    order,
    parse_order,
    polar_order,
    start_angle,
)

T = 0.01


def _polar(degrees, radius=1.0, z=0.0):
    angle = math.radians(degrees)
    return (radius * math.cos(angle), radius * math.sin(angle), z)


# cluster


def test_cluster_chains_gaps_below_tolerance():
    assert cluster([0, 0.006, 0.012, 0.018, 1.0, 0.5], T) == [
        [0, 1, 2, 3],
        [5],
        [4],
    ]


def test_cluster_empty_and_ties():
    assert cluster([], T) == []
    assert cluster([1, 1, 1], T) == [[0, 1, 2]]


# linear


@pytest.fixture
def grid():
    """A 3x2 grid (x = 0, 1, 2; y = 0, 1) shuffled, with Y jitter."""
    return [
        (2.0, 1.004, 0.0),  # 0
        (0.0, 0.0, 0.0),  # 1
        (1.0, 0.996, 0.0),  # 2
        (2.0, 0.004, 0.0),  # 3
        (0.0, 1.0, 0.0),  # 4
        (1.0, -0.004, 0.0),  # 5
    ]


def test_linear_rows(grid):
    assert linear_order(grid, (1, 1, 1), "X", T) == [1, 5, 3, 4, 2, 0]


def test_linear_rows_negative_x(grid):
    assert linear_order(grid, (-1, 1, 1), "X", T) == [3, 5, 1, 0, 2, 4]


def test_linear_rows_negative_y(grid):
    assert linear_order(grid, (1, -1, 1), "X", T) == [4, 2, 0, 1, 5, 3]


def test_linear_columns(grid):
    assert linear_order(grid, (1, 1, 1), "Y", T) == [1, 4, 5, 2, 3, 0]


def test_linear_levels(grid):
    upper = [(x, y, 3.0) for x, y, _ in grid]
    points = grid + upper
    up = linear_order(points, (1, 1, 1), "X", T)
    assert up == [1, 5, 3, 4, 2, 0, 7, 11, 9, 10, 8, 6]
    down = linear_order(points, (1, 1, -1), "X", T)
    assert down == [7, 11, 9, 10, 8, 6, 1, 5, 3, 4, 2, 0]


def test_linear_ties_keep_input_order():
    points = [(1.0, 1.0, 0.0), (1.0, 1.0, 0.0), (0.0, 1.0, 0.0)]
    assert linear_order(points, (1, 1, 1), "X", T) == [2, 0, 1]


# polar


@pytest.fixture
def ring():
    return [_polar(90), _polar(0), _polar(270), _polar(180)]


def test_polar_ccw(ring):
    assert polar_order(ring, (0.0, 0.0), 0.0, False, 1, T) == [1, 0, 3, 2]


def test_polar_cw(ring):
    assert polar_order(ring, (0.0, 0.0), 0.0, True, 1, T) == [1, 2, 3, 0]


def test_polar_start_ray_wraps_to_first():
    near = (math.cos(-1e-12), math.sin(-1e-12), 0.0)
    points = [_polar(90), near]
    assert polar_order(points, (0.0, 0.0), 0.0, False, 1, T)[0] == 1
    assert polar_order(points, (0.0, 0.0), 0.0, True, 1, T)[0] == 1


def test_polar_same_ray_inner_first():
    offset = math.degrees(T / 4)
    points = [_polar(45 + offset, 2.0), _polar(45, 1.0), _polar(200)]
    assert polar_order(points, (0.0, 0.0), 0.0, False, 1, T) == [1, 0, 2]


def test_polar_centre_point_first():
    points = [_polar(10), (0.001, 0.0, 0.0), _polar(100)]
    assert polar_order(points, (0.0, 0.0), 0.0, False, 1, T) == [1, 0, 2]


def test_polar_levels_share_start(ring):
    upper = [(x, y, 5.0) for x, y, _ in ring]
    points = ring + upper
    assert polar_order(points, (0.0, 0.0), 0.0, False, -1, T) == [
        5,
        4,
        7,
        6,
        1,
        0,
        3,
        2,
    ]


def test_start_angle_nearest_to_origin():
    points = [(10.0, 10.0, 0.0), (0.0, 2.0, 0.0)]
    assert start_angle(points, (5.0, 2.0), None, T) == pytest.approx(math.pi)


def test_start_angle_nearest_at_centre():
    points = [(0.0, 0.0, 0.0), (3.0, 3.0, 0.0)]
    assert start_angle(points, (0.0, 0.0), None, T) == 0.0


def test_start_angle_picked():
    points = [(1.0, 0.0, 0.0)]
    assert start_angle(points, (0.0, 0.0), (0.0, 5.0, 0.0), T) == pytest.approx(
        math.pi / 2
    )
    assert start_angle(points, (0.0, 0.0), (0.0, 0.0, 7.0), T) is None


# order


def test_order_polar_default_centre(ring):
    shifted = [(x + 20, y + 10, z) for x, y, z in ring]
    spec = OrderSpec("Polar", (1, 1, 1), "X", False)
    # Nearest to the origin is 180 deg (index 3): it comes first.
    assert order(shifted, spec, T) == [3, 2, 1, 0]


def test_order_polar_picked_start_on_centre_falls_back(ring):
    spec = OrderSpec("Polar", (1, 1, 1), "X", False)
    shifted = [(x + 20, y + 10, z) for x, y, z in ring]
    assert order(shifted, spec, T, start_point=(20.0, 10.0, 0.0)) == [3, 2, 1, 0]


def test_order_linear(grid):
    spec = OrderSpec("Linear", (1, 1, 1), "X", True)
    assert order(grid, spec, T) == [1, 5, 3, 4, 2, 0]


def test_bbox_center():
    assert bbox_center([(0, 0, 0), (2, 4, 6), (1, 1, 1)]) == (1.0, 2.0, 3.0)


# parse_order


def test_parse_order_linear():
    assert parse_order("X,Y,Z") == OrderSpec("Linear", (1, 1, 1), "X", True)
    assert parse_order(" -y , x , -z ") == OrderSpec("Linear", (1, -1, -1), "Y", True)


def test_parse_order_polar():
    assert parse_order("CCW,-Z") == OrderSpec("Polar", (1, 1, -1), "X", False)
    assert parse_order("cw,z") == OrderSpec("Polar", (1, 1, 1), "X", True)


@pytest.mark.parametrize("text", ["X,Z,Y", "X,X,Z", "CW", "CW,X", "", "X,Y"])
def test_parse_order_invalid(text):
    with pytest.raises(ValueError):
        parse_order(text)


# labels


def test_format_label():
    assert format_label(7, "A-", "", 3) == "A-007"
    assert format_label(1234, "", "_t", 3) == "1234_t"
    assert format_label(5, "", "", 0) == "5"


def test_labels_for_input_order():
    assert labels_for([2, 0, 1], 1, "P", "", 2) == ["P02", "P03", "P01"]


def test_label_slots_keep_empty_slots():
    from pocketknife.labeling import label_slots

    points = [(1.0, 0.0, 0.0), None, (0.0, 0.0, 0.0)]
    spec = OrderSpec("Linear", (1, 1, 1), "X", True)
    labels, ranks = label_slots(points, spec, T, None, None, 1, "A", "", 2)
    assert labels == ["A02", None, "A01"]
    assert ranks == [1, None, 0]

"""Tests for pocketknife.groups."""

from __future__ import annotations

from pocketknife.groups import group_components


def test_ungrouped_objects_are_alone():
    assert group_components([[], [], []]) == [([0], None), ([1], None), ([2], None)]


def test_nested_groups_join_the_outer_group():
    assert group_components([[1], [1, 2], [1, 2], []]) == [
        ([0, 1, 2], 1),
        ([3], None),
    ]


def test_overlapping_groups_merge_tie_lowest_index():
    assert group_components([[1], [1, 2], [2]]) == [([0, 1, 2], 1)]


def test_main_group_has_most_members():
    assert group_components([[5], [3, 5], [3, 5], [3, 5]]) == [([0, 1, 2, 3], 5)]


def test_branch_order_follows_first_object():
    assert group_components([[], [7], [], [7]]) == [
        ([0], None),
        ([1, 3], 7),
        ([2], None),
    ]


def test_empty_input():
    assert group_components([]) == []

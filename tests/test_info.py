"""Tests for pocketknife.info."""

from __future__ import annotations

from pocketknife.info import DOCS_URL, info_lines


def test_info_lines_lists_sorted_unique_pk_commands():
    names = ["pkFootprint", "Line", "pkCleanCurves", "pkgThing", "pkCleanCurves"]
    assert info_lines("0.1.0", names) == [
        "Pocket Knife 0.1.0 by extrdd",
        "Docs: https://extrdd.com/docs/pocketknife",
        "Commands: pkCleanCurves, pkFootprint",
    ]


def test_info_lines_without_pk_commands():
    assert info_lines("0.1.0", ["Line"])[-1] == "Commands: none loaded"


def test_docs_url():
    assert DOCS_URL == "https://extrdd.com/docs/pocketknife"

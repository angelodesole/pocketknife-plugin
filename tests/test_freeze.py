"""Tests for pocketknife.freeze."""

from __future__ import annotations

import os
from datetime import date

import pytest

from pocketknife.freeze import NAME_MODES, freeze_folder, freeze_name

DAY = date(2026, 12, 1)


def test_freeze_folder():
    work = os.path.join("d", "city", "m.3dm")
    assert freeze_folder(work) == os.path.join("d", "city", "m_freeze")


@pytest.mark.parametrize(
    ("existing", "expected"),
    [
        ([], "m_001.3dm"),
        (
            ["m_001.3dm", "M_003.3DM", "m_261201.3dm", "m_002.3dmbak", "x_009.3dm"],
            "m_004.3dm",
        ),
        (["m_999.3dm"], "m_1000.3dm"),
    ],
)
def test_freeze_name_number(existing, expected):
    assert freeze_name("m", existing, "Number", DAY) == expected


@pytest.mark.parametrize(
    ("existing", "expected"),
    [
        ([], "m_261201.3dm"),
        (["m_261201.3dm"], "m_261201_2.3dm"),
        (["m_261201.3dm", "m_261201_3.3dm"], "m_261201_4.3dm"),
        (["m_261130.3dm"], "m_261201.3dm"),
    ],
)
def test_freeze_name_date(existing, expected):
    assert freeze_name("m", existing, "Date", DAY) == expected


def test_freeze_name_escapes_stem():
    existing = ["a+b (v2)_001.3dm"]
    assert freeze_name("a+b (v2)", existing, "Number", DAY) == "a+b (v2)_002.3dm"


def test_name_modes():
    assert NAME_MODES == ("Number", "Date")

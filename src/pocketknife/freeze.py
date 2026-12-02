"""File names for ``pkFreeze`` restore points. Pure Python."""

from __future__ import annotations

import os
import re
from datetime import date

NAME_MODES = ("Number", "Date")
EXTENSION = ".3dm"


def freeze_folder(work_path: str) -> str:
    """Returns the folder that holds the freezes of a working file.

    Args:
        work_path: Path of the working ``.3dm`` file.

    Returns:
        ``<folder>/<stem>_freeze`` next to the working file.
    """
    folder, file_name = os.path.split(work_path)
    stem = os.path.splitext(file_name)[0]
    return os.path.join(folder, f"{stem}_freeze")


def _suffixes(prefix: str, existing: list[str], pattern: str) -> list[str | None]:
    """Returns the first group of the names that match ``<prefix><pattern>.3dm``.

    Matching is case-insensitive, as file names on Windows.
    """
    regex = re.compile(
        rf"^{re.escape(prefix)}{pattern}{re.escape(EXTENSION)}$", re.IGNORECASE
    )
    return [m.group(1) for m in map(regex.match, existing) if m]


def freeze_name(stem: str, existing: list[str], mode: str, today: date) -> str:
    """Returns the file name of the next freeze.

    Earlier freezes are never overwritten and gaps left by deleted freezes are
    not reused: the next number is the highest one plus one.

    Args:
        stem: Working file name without extension.
        existing: Names of the files already in the freeze folder.
        mode: ``"Number"`` (``<stem>_001.3dm``) or ``"Date"``
            (``<stem>_yymmdd.3dm``, then ``_yymmdd_2``, ``_yymmdd_3``...).
        today: Date used by ``"Date"``.

    Returns:
        The file name, extension included.
    """
    if mode == "Date":
        base = f"{stem}_{today:%y%m%d}"
        # The plain name has no suffix and counts as 1.
        counts = [int(s) if s else 1 for s in _suffixes(base, existing, r"(?:_(\d+))?")]
        if not counts:
            return base + EXTENSION
        return f"{base}_{max(counts) + 1}{EXTENSION}"
    # Numbers have 3 to 5 digits, so a date freeze (6 digits) is not a number.
    numbers = [int(s) for s in _suffixes(stem, existing, r"_(\d{3,5})")]
    return f"{stem}_{max(numbers, default=0) + 1:03d}{EXTENSION}"

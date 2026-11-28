"""Plug-in information shown by ``pkInfo``. Pure Python."""

from __future__ import annotations

import re

AUTHOR = "extrdd"
# Keep equal to URL in tools/build_project.py.
DOCS_URL = "https://extrdd.com/docs/pocketknife"

_COMMAND = re.compile(r"^pk[A-Z]")


def info_lines(version: str, command_names: list[str]) -> list[str]:
    """Returns the lines ``pkInfo`` prints.

    Args:
        version: Pocket Knife version, such as ``"0.1.0"``.
        command_names: Names of the loaded Rhino commands.

    Returns:
        The title, the documentation link and the sorted Pocket Knife commands.
    """
    commands = sorted({name for name in command_names if _COMMAND.match(name)})
    return [
        f"Pocket Knife {version} by {AUTHOR}",
        f"Docs: {DOCS_URL}",
        "Commands: " + (", ".join(commands) if commands else "none loaded"),
    ]

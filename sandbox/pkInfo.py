#! python3
"""Open the Pocket Knife documentation and print the version and commands.

Pocket Knife command prototype. Run with _RunPythonScript.
"""

import os
import sys

_SRC = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
)
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
for _name in [m for m in sys.modules if m.split(".")[0] == "pocketknife"]:
    del sys.modules[_name]

import webbrowser  # noqa: E402

import Rhino  # noqa: E402

import pocketknife  # noqa: E402
from pocketknife.info import DOCS_URL, info_lines  # noqa: E402


def main():
    """Runs the command."""
    names = list(Rhino.Commands.Command.GetCommandNames(True, True))
    for line in info_lines(pocketknife.__version__, names):
        print(line)
    webbrowser.open(DOCS_URL)
    return Rhino.Commands.Result.Success


if __name__ == "__main__":
    main()

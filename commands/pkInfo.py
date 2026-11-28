#! python3
"""Open the Pocket Knife documentation and print the version and commands.

Pocket Knife command. Also runnable from the repository with _RunPythonScript.
"""

import os
import sys
import webbrowser

try:
    import pocketknife  # noqa: F401  Installed with the plug-in.
except ImportError:
    # Development: run from the repository with _RunPythonScript.
    sys.path.insert(
        0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
    )

import Rhino

import pocketknife
from pocketknife.info import DOCS_URL, info_lines


def main():
    """Runs the command."""
    names = list(Rhino.Commands.Command.GetCommandNames(True, True))
    for line in info_lines(pocketknife.__version__, names):
        print(line)
    webbrowser.open(DOCS_URL)
    return Rhino.Commands.Result.Success


if __name__ == "__main__":
    main()

#! python3
"""Show block definition names as dots, without adding objects.

Pocket Knife command. Also runnable from the repository with _RunPythonScript.
Run it again and press Enter to switch it off.
"""

import os
import sys

try:
    import pocketknife  # noqa: F401  Installed with the plug-in.
except ImportError:
    # Development: run from the repository with _RunPythonScript.
    sys.path.insert(
        0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
    )

import Rhino
import scriptcontext as sc
from Rhino.Input import GetResult

from pocketknife.blocknames import COLOR_MODES
from pocketknife.rhinoblocknames import STICKY_KEY, BlockNamesDisplay

_OPTIONS_KEY = "pkBlockNames.options"


def ask(is_on, color):
    """Asks for Show and Color on the command line.

    Args:
        is_on: Whether the dots are currently shown.
        color: The current colour mode.

    Returns:
        ``(show, color)``, or None when cancelled.
    """
    show = Rhino.Input.Custom.OptionToggle(not is_on, "Off", "On")
    color_index = COLOR_MODES.index(color)
    while True:
        getter = Rhino.Input.Custom.GetOption()
        getter.SetCommandPrompt("Block names (press Enter to accept)")
        getter.AcceptNothing(True)
        getter.AddOptionToggle("Show", show)
        color_option = getter.AddOptionList("Color", COLOR_MODES, color_index)
        result = getter.Get()
        if result == GetResult.Nothing:
            return show.CurrentValue, COLOR_MODES[color_index]
        if result != GetResult.Option:
            return None
        if getter.OptionIndex() == color_option:
            color_index = getter.Option().CurrentListOptionIndex


def main():
    """Runs the command."""
    doc = sc.doc
    conduit = sc.sticky.get(STICKY_KEY)
    stored = sc.sticky.get(_OPTIONS_KEY, COLOR_MODES[0])
    color = stored if stored in COLOR_MODES else COLOR_MODES[0]

    answer = ask(conduit is not None, color)
    if answer is None:
        return Rhino.Commands.Result.Cancel
    show, color = answer
    sc.sticky[_OPTIONS_KEY] = color

    if show:
        # A display left by an earlier run may come from an older module.
        if conduit is not None:
            conduit.stop()
        conduit = BlockNamesDisplay(color)
        sc.sticky[STICKY_KEY] = conduit
        conduit.start()
        count = conduit.rebuild(doc)
        print(f"pkBlockNames: on, {count} block instances.")
    else:
        if conduit is not None:
            conduit.stop()
            sc.sticky.pop(STICKY_KEY, None)
        print("pkBlockNames: off.")
    doc.Views.Redraw()
    return Rhino.Commands.Result.Success


if __name__ == "__main__":
    main()

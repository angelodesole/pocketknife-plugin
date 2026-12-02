#! python3
"""Write a restore point of the open model, staying on the working file.

Pocket Knife command. Also runnable from the repository with _RunPythonScript.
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

from datetime import date

import Rhino
import scriptcontext as sc
from Rhino.Input import GetResult

from pocketknife.freeze import NAME_MODES, freeze_folder, freeze_name

_KEY = "pkFreeze"


def ask(name_mode, save_current):
    """Asks for Name and SaveCurrent on the command line.

    Args:
        name_mode: Current naming mode, one of ``NAME_MODES``.
        save_current: Whether the working file is saved too.

    Returns:
        ``(name_mode, save_current)``, or None when cancelled.
    """
    save = Rhino.Input.Custom.OptionToggle(save_current, "No", "Yes")
    name_index = NAME_MODES.index(name_mode)
    while True:
        getter = Rhino.Input.Custom.GetOption()
        getter.SetCommandPrompt("Freeze (press Enter to freeze)")
        getter.AcceptNothing(True)
        name_option = getter.AddOptionList("Name", NAME_MODES, name_index)
        getter.AddOptionToggle("SaveCurrent", save)
        result = getter.Get()
        if result == GetResult.Nothing:
            return NAME_MODES[name_index], save.CurrentValue
        if result != GetResult.Option:
            return None
        if getter.OptionIndex() == name_option:
            name_index = getter.Option().CurrentListOptionIndex


def write_copy(doc, path):
    """Writes the document to a new file without changing the open document.

    Args:
        doc: The Rhino document.
        path: Path of the new file.

    Returns:
        True if the file was written.
    """
    options = Rhino.FileIO.FileWriteOptions()
    options.UpdateDocumentPath = False
    options.SuppressAllInput = True
    options.IncludePreviewImage = True
    options.IncludeHistory = True
    was_modified = doc.Modified
    try:
        written = doc.WriteFile(path, options)
    finally:
        doc.Modified = was_modified
    return bool(written) and os.path.isfile(path)


def main():
    """Runs the command."""
    doc = sc.doc
    work_path = doc.Path
    if not work_path:
        print("pkFreeze: Save the file first.")
        return Rhino.Commands.Result.Failure

    stored = sc.sticky.get(_KEY, {})
    name_mode = stored.get("Name", NAME_MODES[0])
    if name_mode not in NAME_MODES:
        name_mode = NAME_MODES[0]
    answer = ask(name_mode, bool(stored.get("SaveCurrent", False)))
    if answer is None:
        return Rhino.Commands.Result.Cancel
    name_mode, save_current = answer
    sc.sticky[_KEY] = {"Name": name_mode, "SaveCurrent": save_current}

    folder = freeze_folder(work_path)
    os.makedirs(folder, exist_ok=True)
    stem = os.path.splitext(os.path.basename(work_path))[0]
    path = os.path.join(
        folder, freeze_name(stem, os.listdir(folder), name_mode, date.today())
    )
    if os.path.exists(path):
        print(f"pkFreeze: {path} already exists, nothing written.")
        return Rhino.Commands.Result.Failure

    if not write_copy(doc, path):
        print(f"pkFreeze: could not write {path}.")
        return Rhino.Commands.Result.Failure

    if not save_current:
        print(f"pkFreeze: {path}")
        return Rhino.Commands.Result.Success
    if doc.Save():
        print(f"pkFreeze: {path}, working file saved.")
        return Rhino.Commands.Result.Success
    print(f"pkFreeze: {path}, but the working file could not be saved.")
    return Rhino.Commands.Result.Failure


if __name__ == "__main__":
    main()

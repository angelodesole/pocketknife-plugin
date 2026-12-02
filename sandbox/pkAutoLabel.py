#! python3
"""Number the selected objects in a spatial order and write the labels.

Prototype of a Pocket Knife command. Run it with _RunPythonScript.

The labels show as dots while the options change; Enter writes them to the
object Name or to a user text key, Esc writes nothing. Blocks and groups are
one entity each (``Groups=Members`` numbers group members one by one).
"""

from __future__ import annotations

import os
import sys

_SRC = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
)
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
for _name in [m for m in sys.modules if m.split(".")[0] == "pocketknife"]:
    del sys.modules[_name]

import Rhino  # noqa: E402
import scriptcontext as sc  # noqa: E402
from Rhino.Input import GetResult  # noqa: E402

from pocketknife.labeling import OrderSpec, bbox_center, labels_for, order  # noqa: E402
from pocketknife.rhinolabel import (  # noqa: E402
    TARGETS,
    LabelPreview,
    entities,
    entity_point,
    write_labels,
)
from pocketknife.rhinoutil import document_tolerance  # noqa: E402

_OPTIONS_KEY = "pkAutoLabel.options"

LISTS = {
    "Order": ("Linear", "Polar"),
    "First": ("X", "Y"),
    "XAxis": ("Pos", "Neg"),
    "YAxis": ("Pos", "Neg"),
    "ZAxis": ("Pos", "Neg"),
    "Direction": ("CW", "CCW"),
    "Center": ("Selection", "Pick"),
    "From": ("Origin", "Pick"),
    "Target": TARGETS,
    "Groups": ("Single", "Members"),
}
"""List options and their values; the first is the default."""

_LINEAR_ONLY = ("First", "XAxis", "YAxis")
_POLAR_ONLY = ("Direction", "Center", "From")


def default_options():
    """Returns the options, with values remembered from earlier runs."""
    stored = sc.sticky.get(_OPTIONS_KEY, {})
    options = {}
    for name, allowed in LISTS.items():
        value = stored.get(name)
        options[name] = value if value in allowed else allowed[0]
    # Picked points are not remembered.
    options["Center"] = "Selection"
    options["From"] = "Origin"
    options["Start"] = int(stored.get("Start", 1))
    options["Digits"] = int(stored.get("Digits", 3))
    options["Prefix"] = str(stored.get("Prefix", ""))
    options["Suffix"] = str(stored.get("Suffix", ""))
    options["Key"] = str(stored.get("Key", "Label")) or "Label"
    return options


def select_objects():
    """Asks for the objects to number; returns them, or None if cancelled."""
    getter = Rhino.Input.Custom.GetObject()
    getter.SetCommandPrompt("Select objects to label")
    getter.GroupSelect = True
    getter.SubObjectSelect = False
    getter.EnablePreSelect(True, True)
    if getter.GetMultiple(1, 0) != GetResult.Object:
        return None
    return [getter.Object(i).Object() for i in range(getter.ObjectCount)]


def ask_string(prompt, current, allow_empty):
    """Asks for a string; Esc keeps ``current``.

    Args:
        prompt: Command prompt.
        current: Current value.
        allow_empty: If True, Enter sets an empty string; otherwise Enter
            keeps ``current``.

    Returns:
        The new value.
    """
    getter = Rhino.Input.Custom.GetString()
    if allow_empty:
        # No default string: with one, Enter would return it, and a value
        # could never be cleared.
        shown = f"current {current!r}, " if current else ""
        getter.SetCommandPrompt(f"{prompt} ({shown}Enter for none, Esc keeps)")
    else:
        getter.SetCommandPrompt(prompt)
        getter.SetDefaultString(current)
    getter.AcceptNothing(True)
    result = getter.Get()
    if result == GetResult.String:
        return getter.StringResult()
    if result == GetResult.Nothing:
        return "" if allow_empty else current
    return current


def ask_point(prompt):
    """Asks for a point; returns ``(x, y, z)`` or None if cancelled."""
    getter = Rhino.Input.Custom.GetPoint()
    getter.SetCommandPrompt(prompt)
    if getter.Get() != GetResult.Point:
        return None
    point = getter.Point()
    return (point.X, point.Y, point.Z)


def spec_of(options):
    """Returns the OrderSpec of the current options."""
    signs = tuple(
        1 if options[name] == "Pos" else -1 for name in ("XAxis", "YAxis", "ZAxis")
    )
    return OrderSpec(
        options["Order"], signs, options["First"], options["Direction"] == "CW"
    )


def _unpack(result, option):
    """Returns ``(index, option)`` whether pythonnet returned a tuple or not."""
    if isinstance(result, tuple):
        return result[0], result[-1]
    return result, option


def main():
    """Runs the command."""
    doc = sc.doc
    objects = select_objects()
    if objects is None:
        return Rhino.Commands.Result.Cancel

    options = default_options()
    tolerance = 10.0 * document_tolerance()
    center = None
    start_point = None
    groups = entities(objects, options["Groups"] == "Single")
    points = [entity_point(entity) for entity in groups]

    preview = LabelPreview()
    preview.start()
    try:
        while True:
            ranks = order(points, spec_of(options), tolerance, center, start_point)
            labels = labels_for(
                ranks,
                options["Start"],
                options["Prefix"],
                options["Suffix"],
                options["Digits"],
            )
            preview.show(points, labels)
            doc.Views.Redraw()
            first, last = labels[ranks[0]], labels[ranks[-1]]

            getter = Rhino.Input.Custom.GetOption()
            getter.SetCommandPrompt(f"Labels {first}...{last} (press Enter to accept)")
            getter.AcceptNothing(True)
            lists = {}
            hidden = _POLAR_ONLY if options["Order"] == "Linear" else _LINEAR_ONLY
            for name, allowed in LISTS.items():
                if name in hidden:
                    continue
                index = getter.AddOptionList(
                    name, list(allowed), allowed.index(options[name])
                )
                lists[index] = name
            plain = {}
            for name in ("Prefix", "Suffix"):
                plain[getter.AddOption(name)] = name
            start = Rhino.Input.Custom.OptionInteger(options["Start"])
            start_index, start = _unpack(getter.AddOptionInteger("Start", start), start)
            digits = Rhino.Input.Custom.OptionInteger(options["Digits"], 0, 10)
            digits_index, digits = _unpack(
                getter.AddOptionInteger("Digits", digits), digits
            )
            tol = Rhino.Input.Custom.OptionDouble(tolerance, 1e-9, 1e12)
            tol_index, tol = _unpack(getter.AddOptionDouble("Tolerance", tol), tol)
            if options["Target"] == "UserText":
                plain[getter.AddOption("Key")] = "Key"

            result = getter.Get()
            if result == GetResult.Nothing:
                break
            if result != GetResult.Option:
                print("pkAutoLabel: cancelled, nothing written.")
                return Rhino.Commands.Result.Cancel
            index = getter.OptionIndex()
            if index in lists:
                name = lists[index]
                value = LISTS[name][getter.Option().CurrentListOptionIndex]
                options[name] = value
                if name == "Groups":
                    groups = entities(objects, value == "Single")
                    points = [entity_point(entity) for entity in groups]
                elif name == "Center":
                    center = None
                    if value == "Pick":
                        picked = ask_point("Centre of the rotation")
                        if picked is None:
                            options["Center"] = "Selection"
                        else:
                            center = (picked[0], picked[1])
                elif name == "From":
                    start_point = None
                    if value == "Pick":
                        start_point = ask_point("Point the labels start from")
                        if start_point is None:
                            options["From"] = "Origin"
            elif index in plain:
                name = plain[index]
                if name == "Key":
                    options["Key"] = ask_string("User text key", options["Key"], False)
                else:
                    options[name] = ask_string(name, options[name], True)
            elif index == start_index:
                options["Start"] = int(start.CurrentValue)
            elif index == digits_index:
                options["Digits"] = int(digits.CurrentValue)
            elif index == tol_index:
                tolerance = float(tol.CurrentValue)

            if start_point is not None and options["Order"] == "Polar":
                ref = center
                if ref is None:
                    ref = bbox_center(points)[:2]
                dx, dy = start_point[0] - ref[0], start_point[1] - ref[1]
                if (dx * dx + dy * dy) ** 0.5 < tolerance:
                    print("pkAutoLabel: start point on the centre, using Origin.")
                    start_point = None
                    options["From"] = "Origin"
    finally:
        preview.stop()
        doc.Views.Redraw()

    changed = write_labels(doc, groups, labels, options["Target"], options["Key"])
    stored = {name: options[name] for name in LISTS}
    for name in ("Start", "Digits", "Prefix", "Suffix", "Key"):
        stored[name] = options[name]
    sc.sticky[_OPTIONS_KEY] = stored
    print(
        f"pkAutoLabel: {len(labels)} labels, {first} to {last}."
        + ("" if changed == sum(len(e) for e in groups) else " Some objects failed.")
    )
    doc.Views.Redraw()
    return Rhino.Commands.Result.Success


if __name__ == "__main__":
    main()

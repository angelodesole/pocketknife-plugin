#! python3
"""Open gaps in curves around points, like a hidden-line break.

Pocket Knife command. Also runnable from the repository with _RunPythonScript.
Select curves and point objects (or pick points when none are selected).
Around the closest point on each curve within Tolerance, the stretch of the
curve inside a circle of diameter Gap is removed. Curves lying entirely
inside a gap are left untouched.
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
import System

from pocketknife.rhinogaps import gap_curves
from pocketknife.rhinoui import get_objects_with_options

ObjectType = Rhino.DocObjects.ObjectType
_MAX = 1e9


def _pick_points():
    """Asks for points one by one; returns a list, or None on Esc."""
    points = []

    def draw(sender, e):
        for point in points:
            e.Display.DrawPoint(
                point, Rhino.Display.PointStyle.X, 4, System.Drawing.Color.Red
            )

    while True:
        gp = Rhino.Input.Custom.GetPoint()
        gp.SetCommandPrompt("Pick gap point (Enter when done)")
        gp.AcceptNothing(True)
        gp.DynamicDraw += draw
        result = gp.Get()
        gp.DynamicDraw -= draw
        if result == Rhino.Input.GetResult.Point:
            points.append(gp.Point())
        elif result == Rhino.Input.GetResult.Nothing:
            return points
        else:
            return None


def main():
    """Runs the command."""
    doc = sc.doc
    tol = doc.ModelAbsoluteTolerance
    picked = get_objects_with_options(
        "Select curves and gap points",
        {"DeleteCutters": ("Yes", "No")},
        f"pkGapCurves_{int(doc.ModelUnitSystem)}",
        ObjectType.Curve | ObjectType.Point,
        number_options={
            # A gap of a few tolerances cuts nothing: its pieces are dropped.
            "Gap": (100 * tol, 4 * tol, _MAX),
            "Tolerance": (10 * tol, tol, _MAX),
        },
    )
    if picked is None:
        return Rhino.Commands.Result.Cancel
    objects, values = picked

    targets = [obj for obj in objects if obj.ObjectType == ObjectType.Curve]
    point_objects = [obj for obj in objects if obj.ObjectType == ObjectType.Point]
    if not targets:
        print("pkGapCurves: no curves selected.")
        return Rhino.Commands.Result.Cancel
    if point_objects:
        points = [obj.Geometry.Location for obj in point_objects]
    else:
        points = _pick_points()
        if points is None:
            return Rhino.Commands.Result.Cancel
        if not points:
            print("pkGapCurves: no points picked.")
            return Rhino.Commands.Result.Cancel

    result = gap_curves(
        [obj.Geometry for obj in targets],
        points,
        values["Gap"],
        values["Tolerance"],
        tol,
    )

    undo = doc.BeginUndoRecord("pkGapCurves")
    by_origin = {}
    not_added = set()
    try:
        for piece, origin in zip(result.pieces, result.origins):
            if origin in not_added:
                continue
            attributes = targets[origin].Attributes.Duplicate()
            curve_id = doc.Objects.AddCurve(piece, attributes)
            if curve_id == System.Guid.Empty:
                # Never lose geometry, never duplicate it: keep the input
                # and take back the pieces of it already added.
                not_added.add(origin)
                for added_id in by_origin.pop(origin, []):
                    doc.Objects.Delete(added_id, True)
            else:
                by_origin.setdefault(origin, []).append(curve_id)
        cut = [i for i in result.cut if i not in not_added]
        for i in cut:
            doc.Objects.Delete(targets[i], True)
        # Only points whose gap is on a curve actually replaced count as used.
        used = {j for i in cut for j in result.used_by[i]}
        if values["DeleteCutters"] == "Yes":
            for j in sorted(used):
                if j < len(point_objects):
                    doc.Objects.Delete(point_objects[j], True)
    finally:
        if undo:
            doc.EndUndoRecord(undo)

    failed = sorted(set(result.failed) | not_added)
    doc.Objects.UnselectAll()
    for ids in by_origin.values():
        for curve_id in ids:
            doc.Objects.Select(curve_id)
    for i in sorted(set(result.inside) | set(failed)):
        doc.Objects.Select(targets[i].Id)
    gaps = result.gaps
    if not_added:
        gaps -= sum(result.gap_counts[i] for i in not_added)
    missed = len(points) - len(used)
    print(
        f"pkGapCurves: {gaps} gaps in {len(cut)} curves; "
        f"{missed} points cut nothing; {len(result.inside)} curves inside a "
        "gap left untouched."
    )
    if failed:
        print(f"  {len(failed)} curve(s) could not be cut and were kept as they are.")
    doc.Views.Redraw()
    return Rhino.Commands.Result.Success


if __name__ == "__main__":
    main()

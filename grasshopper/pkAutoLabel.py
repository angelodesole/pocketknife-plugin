#! python3
"""Auto label: number entities in a linear or polar order.

Grasshopper component of Pocket Knife (Rhino 8, Python 3 Script component).
Inputs and outputs: see grasshopper/README.md.
"""

import sys

try:
    import pocketknife  # noqa: F401  Installed with the plug-in.
except ImportError:
    # Development: load the library from the local clone of the repository.
    sys.path.insert(0, r"C:\dev\pocketknife-plugin\src")

import Grasshopper
import Rhino

WARNING = Grasshopper.Kernel.GH_RuntimeMessageLevel.Warning


def warn(message):
    """Shows a warning balloon on the component."""
    ghenv.Component.AddRuntimeMessage(WARNING, message)  # noqa: F821


def branch_point(items):
    """Returns the centre of the union of the items' boxes, or None."""
    box = Rhino.Geometry.BoundingBox.Empty
    for item in items:
        if item is None:
            continue
        if isinstance(item, Rhino.Geometry.Point3d):
            item_box = Rhino.Geometry.BoundingBox(item, item)
        else:
            item_box = item.GetBoundingBox(True)
        box = Rhino.Geometry.BoundingBox.Union(box, item_box)
    if not box.IsValid:
        return None
    return (box.Center.X, box.Center.Y, box.Center.Z)


from Grasshopper import DataTree

from pocketknife.labeling import bbox_center, label_slots, parse_order
from pocketknife.rhinoutil import document_tolerance

# Inputs: G (geometry, tree), O (str), C (point), A (point), T (float),
# Pr (str), Su (str), S (int), D (int).
# Outputs are trees with the paths of G: one item per branch, None for an
# empty branch, so they pair with G branch by branch.
L, I, P = DataTree[object](), DataTree[object](), DataTree[object]()
text = "X,Y,Z" if not O else str(O)  # noqa: F821
try:
    spec = parse_order(text)
except ValueError as error:
    spec = None
    warn(str(error))

if spec is not None and G is not None:  # noqa: F821
    paths = list(G.Paths)  # noqa: F821
    points = [branch_point(list(branch)) for branch in G.Branches]  # noqa: F821
    skipped = sum(1 for point in points if point is None)
    if skipped:
        warn(f"{skipped} empty branch(es): no label.")
    tol = 10.0 * document_tolerance() if T is None else max(1e-9, float(T))  # noqa: F821
    center = None if C is None else (C.X, C.Y)  # noqa: F821
    start_point = None if A is None else (A.X, A.Y, A.Z)  # noqa: F821
    present = [point for point in points if point is not None]
    if start_point is not None and spec.mode == "Polar":
        reference = center if center is not None else bbox_center(present)[:2]
        dx, dy = start_point[0] - reference[0], start_point[1] - reference[1]
        if (dx * dx + dy * dy) ** 0.5 < tol:
            warn("Start point on the centre: starting from the origin.")
    labels, ranks = label_slots(
        points,
        spec,
        tol,
        center,
        start_point,
        1 if S is None else int(S),  # noqa: F821
        "" if Pr is None else str(Pr),  # noqa: F821
        "" if Su is None else str(Su),  # noqa: F821
        3 if D is None else max(0, int(D)),  # noqa: F821
    )
    for path, point, label, rank in zip(paths, points, labels, ranks):
        L.Add(label, path)
        I.Add(rank, path)
        P.Add(None if point is None else Rhino.Geometry.Point3d(*point), path)
ghenv.Component.Message = text  # noqa: F821

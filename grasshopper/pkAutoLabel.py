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


from pocketknife.labeling import bbox_center, labels_for, order, parse_order
from pocketknife.rhinoutil import document_tolerance

# Inputs: G (geometry, tree), O (str), C (point), A (point), T (float),
# Pr (str), Su (str), S (int), D (int).
L, I, P = [], [], []
text = "X,Y,Z" if not O else str(O)  # noqa: F821
try:
    spec = parse_order(text)
except ValueError as error:
    spec = None
    warn(str(error))

if spec is not None and G is not None:  # noqa: F821
    points = []
    skipped = 0
    for branch in G.Branches:  # noqa: F821
        point = branch_point(list(branch))
        if point is None:
            skipped += 1
        else:
            points.append(point)
    if skipped:
        warn(f"{skipped} empty branch(es) skipped.")
    tol = 10.0 * document_tolerance() if T is None else max(1e-9, float(T))  # noqa: F821
    center = None if C is None else (C.X, C.Y)  # noqa: F821
    start_point = None if A is None else (A.X, A.Y, A.Z)  # noqa: F821
    if start_point is not None:
        reference = center
        if reference is None:
            reference = bbox_center(points)[:2]
        dx, dy = start_point[0] - reference[0], start_point[1] - reference[1]
        if spec.mode == "Polar" and (dx * dx + dy * dy) ** 0.5 < tol:
            warn("Start point on the centre: starting from the origin.")
    ranks = order(points, spec, tol, center, start_point)
    L = labels_for(
        ranks,
        1 if S is None else int(S),  # noqa: F821
        "" if Pr is None else str(Pr),  # noqa: F821
        "" if Su is None else str(Su),  # noqa: F821
        3 if D is None else max(0, int(D)),  # noqa: F821
    )
    rank_of = [0] * len(ranks)
    for position, index in enumerate(ranks):
        rank_of[index] = position
    I = rank_of  # noqa: E741
    P = [Rhino.Geometry.Point3d(*p) for p in points]
ghenv.Component.Message = text  # noqa: F821

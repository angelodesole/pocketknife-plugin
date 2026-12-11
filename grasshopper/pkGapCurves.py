#! python3
"""Cut a gap in curves around points (a break for crossings or labels).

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

WARNING = Grasshopper.Kernel.GH_RuntimeMessageLevel.Warning


def warn(message):
    """Shows a warning balloon on the component."""
    ghenv.Component.AddRuntimeMessage(WARNING, message)  # noqa: F821


def as_list(value):
    """Returns the input as a list without None items."""
    if value is None:
        return []
    items = value if isinstance(value, (list, tuple)) else [value]
    return [item for item in items if item is not None]


from pocketknife.rhinogaps import gap_curves
from pocketknife.rhinoutil import document_tolerance

# Inputs: C (curves, list), P (points, list), G (gap diameter), T (distance).
curves = as_list(C)  # noqa: F821
points = as_list(P)  # noqa: F821

tolerance = document_tolerance()
gap = G if G is not None else 100 * tolerance  # noqa: F821
distance = T if T is not None else 10 * tolerance  # noqa: F821
if gap < 4 * tolerance:
    # A gap of a few tolerances cuts nothing: its pieces are dropped.
    gap = 4 * tolerance
    warn(f"Gap raised to the minimum {gap:g}.")

C, X = [], []
if curves:
    result = gap_curves(curves, points, gap, distance, tolerance)
    cut = set(result.cut)
    untouched = [i for i in range(len(curves)) if i not in cut]
    C = list(result.pieces) + [curves[i].DuplicateCurve() for i in untouched]
    X = list(result.origins) + untouched
    idle = len(points) - len(set(result.used))
    if idle:
        warn(f"{idle} point(s) cut nothing.")
    if result.inside:
        warn(f"{len(result.inside)} curve(s) inside a gap passed through.")
    if result.failed:
        warn(f"{len(result.failed)} curve(s) could not be cut: passed through.")
ghenv.Component.Message = f"{gap:g}"  # noqa: F821

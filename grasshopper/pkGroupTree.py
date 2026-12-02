#! python3
"""Group tree: referenced Rhino objects split into one branch per group.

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
import System
from Grasshopper import DataTree
from Grasshopper.Kernel.Data import GH_Path

from pocketknife.groups import group_components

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


# Input: O (Guid, list): ids of objects referenced from Rhino.
# Outputs: G (geometry), I (ids), N (group name per branch, None if ungrouped).
G, I, N = DataTree[object](), DataTree[object](), DataTree[object]()  # noqa: E741
doc = Rhino.RhinoDoc.ActiveDoc
objects = []
skipped = 0
for object_id in as_list(O):  # noqa: F821
    rhino_object = None
    if doc is not None and object_id != System.Guid.Empty:
        rhino_object = doc.Objects.FindId(object_id)
    if rhino_object is None:
        skipped += 1
    else:
        objects.append(rhino_object)
if skipped:
    warn(f"{skipped} item(s) skipped: not a Rhino object (reference them from Rhino).")

group_lists = []
for rhino_object in objects:
    groups = rhino_object.Attributes.GetGroupList()
    group_lists.append(list(groups) if groups is not None else [])

for branch, (members, main) in enumerate(group_components(group_lists)):
    path = GH_Path(branch)
    for index in members:
        G.Add(objects[index].Geometry, path)
        I.Add(objects[index].Id, path)
    group = None if main is None else doc.Groups.FindIndex(main)
    N.Add(None if group is None else group.Name, path)

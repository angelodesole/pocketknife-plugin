"""Entities, label writing and preview for ``pkAutoLabel`` (Rhino 8 only)."""

from __future__ import annotations

import Rhino.Geometry as rg

from pocketknife.blocknames import dot_colors
from pocketknife.rhinodots import DotsDisplay, color

TARGETS = ("Name", "UserText")


def _root(parents, item):
    """Returns the union-find root of an item, compressing the path."""
    while parents[item] != item:
        parents[item] = parents[parents[item]]
        item = parents[item]
    return item


def entities(objects, single_groups):
    """Splits objects into entities to number.

    Args:
        objects: Selected Rhino.DocObjects.RhinoObject items.
        single_groups: If True, objects sharing any group (directly or through
            other selected objects) are one entity. A block instance is
            always one object.

    Returns:
        Lists of objects, ordered by the position of each entity's first
        object in ``objects``.
    """
    if not single_groups:
        return [[rhino_object] for rhino_object in objects]
    parents = list(range(len(objects)))
    first_by_group = {}
    for index, rhino_object in enumerate(objects):
        groups = rhino_object.Attributes.GetGroupList()
        for group in groups if groups is not None else []:
            other = first_by_group.setdefault(group, index)
            a, b = _root(parents, index), _root(parents, other)
            if a != b:
                parents[max(a, b)] = min(a, b)
    by_root = {}
    result = []
    for index, rhino_object in enumerate(objects):
        root = _root(parents, index)
        if root not in by_root:
            by_root[root] = []
            result.append(by_root[root])
        by_root[root].append(rhino_object)
    return result


def entity_point(entity):
    """Returns the centre of an entity's world-aligned bounding box.

    Args:
        entity: List of Rhino.DocObjects.RhinoObject.

    Returns:
        ``(x, y, z)``; the origin if no object has a valid box.
    """
    box = rg.BoundingBox.Empty
    for rhino_object in entity:
        box = rg.BoundingBox.Union(box, rhino_object.Geometry.GetBoundingBox(True))
    if not box.IsValid:
        return (0.0, 0.0, 0.0)
    center = box.Center
    return (center.X, center.Y, center.Z)


def write_labels(doc, groups, labels, target, key):
    """Writes each label to every object of its entity, in one Undo step.

    Args:
        doc: The Rhino document.
        groups: Entities, as returned by ``entities``.
        labels: One label per entity.
        target: ``"Name"`` or ``"UserText"``.
        key: User text key, used with ``"UserText"``.

    Returns:
        The number of objects changed.
    """
    record = doc.BeginUndoRecord("pkAutoLabel")
    changed = 0
    try:
        for entity, label in zip(groups, labels):
            for rhino_object in entity:
                attributes = rhino_object.Attributes.Duplicate()
                if target == "Name":
                    attributes.Name = label
                else:
                    attributes.SetUserString(key, label)
                if doc.Objects.ModifyAttributes(rhino_object, attributes, True):
                    changed += 1
    finally:
        if record:
            doc.EndUndoRecord(record)
    return changed


class LabelPreview(DotsDisplay):
    """Draws the labels being chosen, as black dots."""

    label = "pkAutoLabel"

    def show(self, points, labels):
        """Replaces the dots with one per entity.

        Args:
            points: ``(x, y, z)`` per entity.
            labels: One label per entity.
        """
        dot, text = dot_colors("", "Black")
        dot, text = color(dot), color(text)
        self.set_dots(
            [
                (rg.Point3d(*point), label, dot, text)
                for point, label in zip(points, labels)
            ]
        )

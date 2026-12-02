"""Draws block names as dots in the viewports (Rhino 8 only).

The drawing is ``DotsDisplay``'s. Document events only mark the cache dirty;
the next redraw rebuilds it once, so pan and zoom only read the cache.
"""

from __future__ import annotations

import Rhino
import Rhino.Geometry as rg
import scriptcontext as sc

from pocketknife.blocknames import dot_colors
from pocketknife.rhinodots import DotsDisplay, color

STICKY_KEY = "pkBlockNames.conduit"

_EVENTS = (
    "AddRhinoObject",
    "DeleteRhinoObject",
    "UndeleteRhinoObject",
    "ReplaceRhinoObject",
    "ModifyObjectAttributes",
    "LayerTableEvent",
    "InstanceDefinitionTableEvent",
    "NewDocument",
    "EndOpenDocument",
    "ActiveDocumentChanged",
)


def _transformed_box(box, xform):
    """Returns the world-aligned box of a transformed box."""
    corners = []
    for corner in box.GetCorners():
        corners.append(xform * corner)
    return rg.BoundingBox(corners)


def _definition_box(definition, boxes):
    """Returns the bounding box of a block definition, nested blocks included.

    Args:
        definition: Rhino.DocObjects.InstanceDefinition.
        boxes: Cache of boxes by definition index, filled on the way.

    Returns:
        A Rhino.Geometry.BoundingBox, invalid for an empty definition.
    """
    cached = boxes.get(definition.Index)
    if cached is not None:
        return cached
    box = rg.BoundingBox.Empty
    for item in definition.GetObjects():
        if isinstance(item, Rhino.DocObjects.InstanceObject):
            inner = _definition_box(item.InstanceDefinition, boxes)
            if inner.IsValid:
                box = rg.BoundingBox.Union(
                    box, _transformed_box(inner, item.InstanceXform)
                )
        else:
            box = rg.BoundingBox.Union(box, item.Geometry.GetBoundingBox(True))
    boxes[definition.Index] = box
    return box


def _instance_objects(doc):
    """Returns the visible top-level block instances of a document."""
    settings = Rhino.DocObjects.ObjectEnumeratorSettings()
    settings.ObjectTypeFilter = Rhino.DocObjects.ObjectType.InstanceReference
    settings.VisibleFilter = True
    settings.HiddenObjects = False
    settings.LockedObjects = True
    settings.NormalObjects = True
    settings.ReferenceObjects = True
    settings.DeletedObjects = False
    result = []
    for rhino_object in doc.Objects.GetObjectList(settings):
        layer = doc.Layers[rhino_object.Attributes.LayerIndex]
        if layer is not None and layer.IsVisible:
            result.append(rhino_object)
    return result


class BlockNamesDisplay(DotsDisplay):
    """Draws the definition name of each visible block instance."""

    label = "pkBlockNames"

    def __init__(self, mode):
        """Initialises a display that draws nothing until started.

        Args:
            mode: One of ``pocketknife.blocknames.COLOR_MODES``.
        """
        super().__init__()
        self.mode = mode
        self.dirty = True
        self._doc_handler = self._on_event
        self._subscribed = []

    def _on_event(self, sender, e):
        """Document event handler: marks the cache dirty."""
        self.dirty = True

    def rebuild(self, doc):
        """Rebuilds the cache of dots.

        Args:
            doc: The Rhino document to read, or None.

        Returns:
            The number of dots.
        """
        self.dirty = False
        if doc is None:
            self.set_dots([])
            return 0
        boxes = {}
        colors = {}
        dots = []
        for rhino_object in _instance_objects(doc):
            definition = rhino_object.InstanceDefinition
            if definition is None:
                continue
            box = _definition_box(definition, boxes)
            if not box.IsValid:
                continue
            point = rhino_object.InstanceXform * box.Center
            name = definition.Name
            if name not in colors:
                dot, text = dot_colors(name, self.mode)
                colors[name] = (color(dot), color(text))
            dot, text = colors[name]
            dots.append((point, name, dot, text))
        self.set_dots(dots)
        return len(self.entries)

    def _before_draw(self):
        """Rebuilds if dirty; on error, reports once and switches off."""
        if not self.dirty:
            return True
        try:
            self.rebuild(Rhino.RhinoDoc.ActiveDoc)
        except Exception:
            self._fail()
            return False
        return True

    def _fail(self):
        """Prints the current exception and switches the display off."""
        super()._fail()
        sc.sticky.pop(STICKY_KEY, None)

    def start(self):
        """Subscribes to document and display events."""
        if not self._subscribed:
            for event_name in _EVENTS:
                event = getattr(Rhino.RhinoDoc, event_name, None)
                if event is None:
                    continue
                event += self._doc_handler
                self._subscribed.append(event_name)
        super().start()
        self.dirty = True

    def stop(self):
        """Unsubscribes from document and display events."""
        super().stop()
        for event_name in self._subscribed:
            event = getattr(Rhino.RhinoDoc, event_name)
            event -= self._doc_handler
        self._subscribed = []

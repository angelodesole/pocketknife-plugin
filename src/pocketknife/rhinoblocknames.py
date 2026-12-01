"""Display conduit that draws block names as dots (Rhino 8 only).

The conduit keeps a cache of dots. Document events only mark it dirty; the
next redraw rebuilds it once, so pan and zoom only read the cache.
"""

from __future__ import annotations

import traceback

import Rhino
import Rhino.Geometry as rg
import scriptcontext as sc
import System

from pocketknife.blocknames import dot_colors

STICKY_KEY = "pkBlockNames.conduit"
_CLASS_KEY = "pkBlockNames.class"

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


def _color(rgb):
    """Returns a System.Drawing.Color from an RGB tuple."""
    return System.Drawing.Color.FromArgb(rgb[0], rgb[1], rgb[2])


def _make_class():
    """Defines the conduit class.

    A Python class derived from a .NET class cannot be defined twice in one
    session, and the sandbox bootstrap re-imports this module at every run,
    so the class is defined once and kept in ``scriptcontext.sticky``.

    Returns:
        The BlockNamesConduit class.
    """

    class BlockNamesConduit(Rhino.Display.DisplayConduit):
        """Draws the definition name of each visible block instance."""

        def __init__(self, mode):
            """Initialises a disabled conduit.

            Args:
                mode: One of ``pocketknife.blocknames.COLOR_MODES``.
            """
            super().__init__()
            self.mode = mode
            self.dirty = True
            self.entries = []
            self.box = rg.BoundingBox.Empty
            self._handler = self._on_event
            self._subscribed = []

        def mark_dirty(self):
            """Asks for a rebuild at the next redraw."""
            self.dirty = True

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
            self.entries = []
            self.box = rg.BoundingBox.Empty
            self.dirty = False
            if doc is None:
                return 0
            boxes = {}
            colors = {}
            points = []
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
                    colors[name] = (_color(dot), _color(text))
                dot, text = colors[name]
                self.entries.append((point, name, dot, text))
                points.append(point)
            if points:
                self.box = rg.BoundingBox(points)
            return len(self.entries)

        def _refresh(self):
            """Rebuilds if dirty; on error, reports once and switches off."""
            if not self.dirty:
                return True
            try:
                self.rebuild(Rhino.RhinoDoc.ActiveDoc)
            except Exception:
                print("pkBlockNames: error, switched off.")
                print(traceback.format_exc())
                self.stop()
                sc.sticky.pop(STICKY_KEY, None)
                return False
            return True

        def CalculateBoundingBox(self, e):
            """Includes the dots in the view bounding box."""
            if self._refresh() and self.box.IsValid:
                e.IncludeBoundingBox(self.box)

        def DrawForeground(self, e):
            """Draws the dots on top of the geometry."""
            if not self._refresh():
                return
            view = e.Viewport.ParentView
            if (
                isinstance(view, Rhino.Display.RhinoPageView)
                and e.Viewport.Id == view.MainViewport.Id
            ):
                return
            display = e.Display
            for point, name, dot, text in self.entries:
                display.DrawDot(point, name, dot, text)

        def start(self):
            """Subscribes to document events and enables drawing."""
            if not self._subscribed:
                for event_name in _EVENTS:
                    event = getattr(Rhino.RhinoDoc, event_name, None)
                    if event is None:
                        continue
                    event += self._handler
                    self._subscribed.append(event_name)
            self.dirty = True
            self.Enabled = True

        def stop(self):
            """Disables drawing and unsubscribes from document events."""
            self.Enabled = False
            for event_name in self._subscribed:
                event = getattr(Rhino.RhinoDoc, event_name)
                event -= self._handler
            self._subscribed = []

    return BlockNamesConduit


def conduit_class():
    """Returns the conduit class, defined once per Rhino session."""
    cls = sc.sticky.get(_CLASS_KEY)
    if cls is None:
        cls = _make_class()
        sc.sticky[_CLASS_KEY] = cls
    return cls

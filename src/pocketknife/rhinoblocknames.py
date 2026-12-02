"""Draws block names as dots in the viewports (Rhino 8 only).

The display keeps a cache of dots, split into compact groups. Document
events only mark it dirty; the next redraw rebuilds it once, so pan and zoom
only read the cache, and groups outside the view are skipped.

It hooks the static ``DisplayPipeline.DrawForeground`` event instead of
subclassing ``DisplayConduit``: a Python subclass overrides every virtual
method, so Rhino would also call the per-object channels (``ObjectCulling``,
``PreDrawObject``) into Python for each object at every frame.
"""

from __future__ import annotations

import traceback

import Rhino
import Rhino.Geometry as rg
import scriptcontext as sc
import System

from pocketknife.blocknames import dot_colors, group_points

STICKY_KEY = "pkBlockNames.conduit"

GROUP_SIZE = 32
"""Largest group of dots culled together against the view."""

_CHAR_PIXELS = 4.0
"""Half the width of one dot character, in pixels, for the cull margin."""

_PAD_PIXELS = 12.0
"""Half the dot padding, in pixels, for the cull margin."""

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

_DRAW_DOT = (
    rg.TextDot,
    System.Drawing.Color,
    System.Drawing.Color,
    System.Drawing.Color,
)
"""Signature of the ``DrawDot`` overload used, resolved once per frame.

Prebuilt ``TextDot`` objects save converting the name at every call; with a
black border they draw exactly as ``DrawDot(point, text, dot, text)``.
"""

_BORDER = System.Drawing.Color.Black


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


def _inflated(box, margin):
    """Returns a box grown by ``margin`` on every side."""
    low, high = box.Min, box.Max
    return rg.BoundingBox(
        low.X - margin,
        low.Y - margin,
        low.Z - margin,
        high.X + margin,
        high.Y + margin,
        high.Z + margin,
    )


class BlockNamesDisplay:
    """Draws the definition name of each visible block instance."""

    def __init__(self, mode):
        """Initialises a display that draws nothing until started.

        Args:
            mode: One of ``pocketknife.blocknames.COLOR_MODES``.
        """
        self.mode = mode
        self.dirty = True
        self.entries = []
        self.groups = []
        self.margin_pixels = _PAD_PIXELS
        self._doc_handler = self._on_event
        self._draw_handler = self._on_draw
        self._subscribed = []
        self._drawing = False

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
        self.groups = []
        self.margin_pixels = _PAD_PIXELS
        self.dirty = False
        if doc is None:
            return 0
        boxes = {}
        colors = {}
        points = []
        longest = 0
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
                longest = max(longest, len(name))
            dot, text = colors[name]
            self.entries.append((rg.TextDot(name, point), dot, text))
            points.append(point)
        self.margin_pixels = _PAD_PIXELS + _CHAR_PIXELS * longest
        coordinates = [(p.X, p.Y, p.Z) for p in points]
        for indices in group_points(coordinates, GROUP_SIZE):
            box = rg.BoundingBox([points[i] for i in indices])
            self.groups.append((box, [self.entries[i] for i in indices]))
        return len(self.entries)

    def _refresh(self):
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
        print("pkBlockNames: error, switched off.")
        print(traceback.format_exc())
        self.stop()
        sc.sticky.pop(STICKY_KEY, None)

    def _visible(self, viewport, box):
        """Returns True if a group of dots may show in a viewport.

        The box is grown by the half width of the widest dot, measured in
        world units at the box centre, so dots anchored just outside the
        view still draw their visible part.
        """
        ok, pixels_per_unit = viewport.GetWorldToScreenScale(box.Center)
        if ok and pixels_per_unit > 0:
            box = _inflated(box, self.margin_pixels / pixels_per_unit)
        return viewport.IsVisible(box)

    def _on_draw(self, sender, e):
        """DrawForeground handler: draws the dots of the visible groups."""
        if not self._refresh():
            return
        viewport = e.Viewport
        view = viewport.ParentView
        if (
            isinstance(view, Rhino.Display.RhinoPageView)
            and viewport.Id == view.MainViewport.Id
        ):
            return
        try:
            draw_dot = e.Display.DrawDot.Overloads[_DRAW_DOT]
            for box, members in self.groups:
                if not self._visible(viewport, box):
                    continue
                for text_dot, dot, text in members:
                    draw_dot(text_dot, dot, text, _BORDER)
        except Exception:
            self._fail()

    def start(self):
        """Subscribes to document and display events."""
        if not self._subscribed:
            for event_name in _EVENTS:
                event = getattr(Rhino.RhinoDoc, event_name, None)
                if event is None:
                    continue
                event += self._doc_handler
                self._subscribed.append(event_name)
        if not self._drawing:
            Rhino.Display.DisplayPipeline.DrawForeground += self._draw_handler
            self._drawing = True
        self.dirty = True

    def stop(self):
        """Unsubscribes from document and display events."""
        if self._drawing:
            Rhino.Display.DisplayPipeline.DrawForeground -= self._draw_handler
            self._drawing = False
        for event_name in self._subscribed:
            event = getattr(Rhino.RhinoDoc, event_name)
            event -= self._doc_handler
        self._subscribed = []

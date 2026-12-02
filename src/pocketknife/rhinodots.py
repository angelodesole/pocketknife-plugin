"""Draws a list of text dots in the viewports, without objects (Rhino 8 only).

Shared by ``pkBlockNames`` and the ``pkAutoLabel`` preview. The dots are
split into compact groups; groups outside the view are skipped, so pan and
zoom only read the cache.

It hooks the static ``DisplayPipeline.DrawForeground`` event instead of
subclassing ``DisplayConduit``: a Python subclass overrides every virtual
method, so Rhino would also call the per-object channels (``ObjectCulling``,
``PreDrawObject``) into Python for each object at every frame.
"""

from __future__ import annotations

import traceback

import Rhino
import Rhino.Geometry as rg
import System

from pocketknife.blocknames import group_points

GROUP_SIZE = 32
"""Largest group of dots culled together against the view."""

_CHAR_PIXELS = 4.0
"""Half the width of one dot character, in pixels, for the cull margin."""

_PAD_PIXELS = 12.0
"""Half the dot padding, in pixels, for the cull margin."""

_DRAW_DOT = (
    rg.TextDot,
    System.Drawing.Color,
    System.Drawing.Color,
    System.Drawing.Color,
)
"""Signature of the ``DrawDot`` overload used, resolved once per frame.

Prebuilt ``TextDot`` objects save converting the text at every call; with a
black border they draw exactly as ``DrawDot(point, text, dot, text)``.
"""

_BORDER = System.Drawing.Color.Black


def color(rgb):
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


class DotsDisplay:
    """Draws a cached list of text dots in the model viewports."""

    label = "pkDots"
    """Name printed when drawing fails."""

    def __init__(self):
        """Initialises a display with no dots, not drawing."""
        self.entries = []
        self.groups = []
        self.margin_pixels = _PAD_PIXELS
        self._draw_handler = self._on_draw
        self._drawing = False

    def set_dots(self, dots):
        """Replaces the dots to draw.

        Args:
            dots: ``(point, text, dot_color, text_color)`` tuples, with a
                Rhino.Geometry.Point3d and System.Drawing.Color values.
        """
        self.entries = []
        self.groups = []
        longest = 0
        points = []
        for point, text, dot, text_color in dots:
            self.entries.append((rg.TextDot(text, point), dot, text_color))
            points.append(point)
            longest = max(longest, len(text))
        self.margin_pixels = _PAD_PIXELS + _CHAR_PIXELS * longest
        coordinates = [(p.X, p.Y, p.Z) for p in points]
        for indices in group_points(coordinates, GROUP_SIZE):
            box = rg.BoundingBox([points[i] for i in indices])
            self.groups.append((box, [self.entries[i] for i in indices]))

    def _before_draw(self):
        """Hook run before each frame; False skips the frame."""
        return True

    def _fail(self):
        """Prints the current exception and switches the display off."""
        print(f"{self.label}: error, switched off.")
        print(traceback.format_exc())
        self.stop()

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
        if not self._before_draw():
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
        """Starts drawing."""
        if not self._drawing:
            Rhino.Display.DisplayPipeline.DrawForeground += self._draw_handler
            self._drawing = True

    def stop(self):
        """Stops drawing."""
        if self._drawing:
            Rhino.Display.DisplayPipeline.DrawForeground -= self._draw_handler
            self._drawing = False

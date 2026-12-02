# pkBlockNames Implementation Plan

**Goal:** a toggle command that draws the definition name of every visible
block instance as a dot, from a cache refreshed by document events.

**Architecture:** pure colour logic in `pocketknife/blocknames.py` (pytest);
a `DisplayConduit` in `pocketknife/rhinoblocknames.py` that owns a dirty flag,
a cache and the event handlers; a sandbox command that toggles it.

**Spec:** `docs/superpowers/specs/2026-12-01-pkBlockNames-design.md`

## Global constraints

- CPython 3.9.10, `from __future__ import annotations`, no numpy, Google
  docstrings, ruff clean.
- Nothing is added to or changed in the document.

## Review focus

- Running the command twice with `Show=On`: one conduit, one set of handlers
  (the second run updates `Color` only).
- Hidden instances and instances on hidden layers: no dot.
- Instances whose definition contains only nested instances: the dot is
  still at the centre (recursive definition box).
- Empty document or no instances: no error, `0 block instances`.
- Rotated and scaled instances: the dot at the centre of the world-aligned
  box. For an affine transform, the centre of the transformed definition box
  equals the centre of the world-aligned box of the instance, so
  `xform * definition_box.Center` is exact and cheap.

## Task 1: `pocketknife.blocknames` (pure)

- [ ] Tests in `tests/test_blocknames.py`:
  - `definition_color("Door_80")` is the same on two calls and differs from
    `definition_color("Door_90")`; each channel is an `int` in 0–255.
  - For 200 names `f"B{i}"`: `max(rgb) == round(255 * 0.85)` (value) and
    `1 - min(rgb) / max(rgb)` within `0.65 ± 0.01` (saturation).
  - `text_color((0, 0, 0)) == (255, 255, 255)`,
    `text_color((255, 255, 255)) == (0, 0, 0)`,
    `text_color((255, 255, 0)) == (0, 0, 0)`,
    `text_color((0, 0, 160)) == (255, 255, 255)`.
  - `dot_colors("X", "Black") == ((0, 0, 0), (255, 255, 255))`;
    `dot_colors("X", "ByDefinition") == (definition_color("X"),
    text_color(definition_color("X")))`.
- [ ] Implement:
  - `definition_color(name: str) -> tuple[int, int, int]`: hue from the first
    8 hex digits of `hashlib.md5(name.encode("utf-8"))`, `colorsys.hsv_to_rgb`
    with `SATURATION = 0.65`, `VALUE = 0.85`, rounded.
  - `text_color(rgb) -> tuple[int, int, int]`: WCAG relative luminance
    (sRGB linearised); black above 0.179, white otherwise.
  - `dot_colors(name: str, mode: str) -> tuple[rgb, rgb]`; `COLOR_MODES =
    ("Black", "ByDefinition")`.
- [ ] Fail, implement, pass, ruff, commit.

## Task 2: conduit `pocketknife.rhinoblocknames` + prototype

**Interfaces:** consumes `dot_colors`, `COLOR_MODES`. Produces
`BlockNamesConduit(mode)` with `.mode`, `.mark_dirty()`, `.rebuild(doc) ->
int`, `.start()`, `.stop()`; `STICKY_KEY = "pkBlockNames.conduit"`.

- [ ] `rebuild(doc)`: instance objects from `doc.Objects.GetObjectList`
  (`InstanceReference`, visible only, locked and reference objects included),
  skipping objects on invisible layers; entry = `(xform * definition_center,
  name, dot rgb as System.Drawing.Color, text rgb)`. Definition centres come
  from a per-rebuild dict, recursing into nested instance definitions. Also
  stores the union box for `CalculateBoundingBox`.
- [ ] `CalculateBoundingBox` / `DrawForeground` (superseded by Task 2b): rebuild first if dirty
  (`Rhino.RhinoDoc.ActiveDoc`); `DrawForeground` skips the main viewport of
  a `RhinoPageView` and calls `e.Display.DrawDot(point, text, dot, text)`.
- [ ] `start()`: subscribe `mark_dirty` wrappers to `RhinoDoc` events
  `AddRhinoObject`, `DeleteRhinoObject`, `UndeleteRhinoObject`,
  `ReplaceRhinoObject`, `ModifyObjectAttributes`, `LayerTableEvent`,
  `InstanceDefinitionTableEvent`, `NewDocument`, `EndOpenDocument`,
  `ActiveDocumentChanged`; keep the delegates for `stop()`; enable the
  conduit. `stop()` unsubscribes and disables. Any event only marks dirty
  (events from another document cost one harmless rebuild).
- [ ] `sandbox/pkBlockNames.py`: sandbox bootstrap; `GetOption` with toggle
  `Show` (default: opposite of the current state) and list `Color` (sticky),
  Enter accepts. On: reuse the sticky conduit or create one, set mode,
  rebuild, print `pkBlockNames: on, <n> block instances.`; Off: stop, drop it
  from sticky, print `pkBlockNames: off.` Redraw.
- [ ] ruff, commit, push; the user runs the spec's Rhino test checklist.

Because `sys.modules` is purged by the sandbox bootstrap, a second run imports
a new `BlockNamesConduit` class; the sticky object is used through its methods
only (no `isinstance`), so this is harmless.

## Task 2b: drawing speed (2026-12-02, after the first Rhino test)

Measured with `_TestMaxSpeed` on 5014 instances: 170 ms per frame with every
dot in view (7.8 ms without dots), about 165 ms zoomed in on a few dots.
Causes and fixes:

- [x] A Python subclass of `DisplayConduit` overrides every virtual method
  (pythonnet), so Rhino also calls `ObjectCulling` and `PreDrawObject` into
  Python for each object: about 50 ms per frame with an empty
  `DrawForeground`. `BlockNamesConduit` becomes the plain Python class
  `BlockNamesDisplay`, hooked to the static
  `DisplayPipeline.DrawForeground` event. `CalculateBoundingBox` is dropped:
  every dot lies inside its instance's box.
- [x] `DrawDot` overload resolved once per frame
  (`e.Display.DrawDot.Overloads[...]`) and called with prebuilt `TextDot`
  objects and a black border: pixel-identical to `DrawDot(point, text, dot,
  text)` in both colour modes.
- [x] Rhino does not skip dots outside the view. `group_points` (pure, in
  `blocknames.py`, tested) splits the dots at the median of the longest axis
  into groups of at most 32; each frame tests a group's box, grown by the
  widest dot's half width at that zoom, with `Viewport.IsVisible`.
- [x] The sandbox command always replaces the display on `Show=On`, so an
  object left in `sc.sticky` by an older module never keeps drawing.

Result (same scene): 77 ms with every dot in view (a C# conduit drawing the
same dots takes 76 ms: the rest is Rhino's dot drawing), 8.8 ms zoomed in.
Rebuild 0.095 s. Dots that overlap are now stacked by group, not by object
order.

## Task 3: promotion (after the user's OK)

- [ ] Steps 1–4 of "Promoting an approved prototype" in `CLAUDE.md` (no GH
  component).

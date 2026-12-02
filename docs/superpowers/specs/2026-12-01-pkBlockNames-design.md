# pkBlockNames — design

Date: 2026-12-01. Status: approved by the user.

## Intent

Checking plans with many similar blocks: see at a glance which block
definition sits where, without opening the properties of each instance.
The names are drawn like Rhino text dots, but no object is added to the
model: nothing to select, delete or export by mistake.

## Goals

- A toggle command: when on, every visible block instance shows a dot with
  its definition name; when off, nothing is drawn.
- Dots are black by default. Option: each definition gets its own colour, so
  equal blocks share a colour and patterns read even when the text does not.
- Stays correct while the user works (move, copy, delete, hide, layer on/off,
  rename or redefine a block) and stays fluid on plans with thousands of
  instances.

## Non-goals

- No name filter (user's choice: all visible blocks, always).
- Nested blocks: only the top-level instance shows its name.
- Not restored after Rhino restarts: on until `Off` or until Rhino closes.
- No Grasshopper component, no change to the document, nothing to undo.
- Layout pages and details are not targeted (model viewports only).

## Anti-goals

- Adding any object, layer or user text to the document.
- Slowing down pan and zoom on large plans.

## Approaches

The mechanism is a display conduit (real dots were ruled out; Rhino has no
native equivalent). Two ways to feed it:

- **Chosen: cache refreshed by document events.** The conduit draws from a
  cached list of `(point, text, dot colour, text colour, layer index)`.
  Document events mark the cache dirty; the next redraw rebuilds it. Pan and
  zoom only read the cache. User's choice, because the target is plans with
  many instances.
- Rebuild on every redraw: simplest and always up to date, but iterating all
  instances from Python on every pan/zoom frame gets slow. Rejected.

My call inside the chosen approach: events only set a dirty flag and the
whole cache is rebuilt once, lazily, at the next draw. No per-object
incremental updates: a Move of 1000 instances fires 1000 events but costs one
rebuild, and there is no partial update that can go stale.

Drawing speed (revised 2026-12-02 after timing in Rhino): the dots are drawn
from the static `DisplayPipeline.DrawForeground` event, not from a Python
subclass of `DisplayConduit` (pythonnet overrides every virtual method, so
Rhino would call per-object channels into Python). The cache is split into
compact groups of dots; groups outside the view are skipped. See Task 2b of
the plan.

## Behavior

Command line (my call: Enter toggles, so the common case is one keystroke):

```
pkBlockNames  Show=On  Color=Black    (press Enter to accept)
```

- `Show=On/Off`: the default offered is the opposite of the current state, so
  running the command and pressing Enter toggles it.
- `Color=Black/ByDefinition`: remembered between runs (`sc.sticky`).
  Running the command while it is on with a different `Color` updates the
  dots.
- Prints `pkBlockNames: on, <n> block instances.` or `pkBlockNames: off.`

Drawing:

- One dot per top-level block instance of the active document whose object
  is visible (not hidden, not deleted) and whose layer is visible.
- Position: centre of the instance's world-aligned bounding box (my call:
  insertion points of similar blocks often sit off the object or on the same
  corner, so the dot would not say whose it is).
- Text: the definition name, as is.
- `Black`: black dot, white text. `ByDefinition`: dot colour derived from the
  definition name, text black or white, whichever reads better on it.
- Drawn in the foreground of model viewports (perspective, parallel), so
  dots are never hidden by geometry, like Rhino dots. Default dot font size.

Colour per definition (my call): a stable hash of the name (`hashlib`, not
Python's salted `hash`) picks the hue; saturation and value stay in a fixed
band so colours are vivid but not too dark or too pale. The colour looks
random but is the same every time, in every file, so a colour can be learnt.

## Events that mark the cache dirty

Rhino document events (static in RhinoCommon; ignore events from other
documents):

- object added, deleted, undeleted, replaced (transforms, edits);
- object attributes modified (hide/show, layer change);
- layer table changed (on/off, delete);
- instance definition table changed (rename, redefine: the bounding box
  changes);
- new document, document opened, active document changed: rebuild for the
  active document.

`Show=Off` removes the event handlers and disables the conduit. The conduit
and handlers live in `sc.sticky`, so a second run finds them and does not
register them twice.

## Parts

- `src/pocketknife/blocknames.py` (pure, tested with pytest):
  - `definition_color(name: str) -> tuple[int, int, int]`;
  - `text_color(rgb) -> tuple[int, int, int]` (black or white by relative
    luminance);
  - `group_points(points, size) -> list[list[int]]` (groups culled together).
- `src/pocketknife/rhinoblocknames.py` (Rhino only): the display class, the
  cache rebuild, the event subscription and unsubscription.
- `sandbox/pkBlockNames.py`: the prototype command (sandbox bootstrap),
  following the project workflow, then promotion.

## Left to the builder

- The exact RhinoCommon calls (`DrawDot` overload, how to read the instance
  bounding box, how to recognise a page view), checked in Rhino.
- The saturation/value band for the colours.

## Rhino test checklist

1. A plan with many instances of a few blocks: one black dot per instance,
   at its centre; `ByDefinition`: equal blocks share a colour.
2. Move, copy, delete, undo: the dots follow.
3. Hide an instance, turn a layer off: their dots disappear, and come back.
4. Rename a block in the Block Manager; redefine a block: dots update.
5. Nested blocks: only the outer name.
6. Open another file while on: dots of the new file.
7. Run, Enter: toggles off; run, Enter: on again; no duplicate dots.
8. Pan/zoom fluidity on the biggest plan available, with timing of a
   rebuild.

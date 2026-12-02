# Pocket Knife — notes for Claude

Free Rhino 8 plug-in (`pk*` commands + Grasshopper components) in pure
Python. Read `README.md` for the layout, `sandbox/README.md` for the
prototype workflow, `grasshopper/README.md` for components and
`project/README.md` for the build.

## The user

Computational designer and maker (architecture background), works in
Rhino and Grasshopper, some Python. Wants direct, concise answers.
Explanations in the chat language (Italian); code, names and docstrings in
English.

## Conventions

- **CPython 3.9.10** (the runtime embedded in Rhino 8). No `match`, use
  `from __future__ import annotations`. Google Python Style Guide, ruff clean.
- **Pure Python vs Rhino:** all decision logic lives in Rhino-free modules of
  `src/pocketknife/` and is tested with pytest in CI. Rhino-only modules
  (`rhino*.py`) only read geometry and build Rhino objects. No numpy.
- **Never lose geometry:** never delete an input unless its replacement was
  added; never move geometry beyond the tolerance.
- **Workflow for a new command:** brainstorm → design doc in
  `docs/superpowers/specs/` → plan in `docs/superpowers/plans/` → prototype
  in `sandbox/` run with `_RunPythonScript` → the user tests it in Rhino →
  promotion (below).
- Check and test:

  ```
  uvx ruff check . && uvx ruff format --check .
  uv run --no-project --python 3.9 --with pytest pytest
  ```

- The Rhino-only code has never run in CI. The first run in Rhino may show
  RhinoCommon / pythonnet API mismatches (overloads, out-parameters returned
  as tuples). Ask the user for the full error text and fix from it.

## Promoting an approved prototype

Do this only after the user approves the prototype in Rhino:

1. Move `sandbox/<name>.py` to `commands/<name>.py`. Replace the sandbox
   bootstrap with the guarded import used by the other commands (see
   `commands/pkMinBoundingRect.py`).
2. Add the command to `COMMANDS` in `tools/build_project.py`, and the
   Grasshopper component to its table (nickname, inputs and outputs as in
   `grasshopper/README.md`), following the existing entries.
3. Add the icon definition to `tools/build_icons.py`, in the same style, and
   run it (`pip install cairosvg shapely`).
4. Write `docs/commands/<name>.md` in the format of
   `docs/commands/pkMinBoundingRect.md`, then add a row to the README
   command table and an entry to `CHANGELOG.md`.
5. The user regenerates the project in Rhino (`tools/build_project.py`) and
   builds it (`tools/build_plugin.py`), as described in `project/README.md`.

## Status

### Releases

- **0.1.0** (2026-11-28): first release, all eleven commands (the six
  earlier ones plus the four curve commands and `pkInfo`). Tag `v0.1.0`,
  GitHub release with the `.yak` and a zip of `.rhp`/`.rui`/`.gha`, Yak
  package `pocketknife` on yak.rhino3d.com.
- **0.1.1** (2026-11-29): `pkRebuildCurves` adaptive-knot fit and keep-input
  rule (command and GH component). Tag `v0.1.1`, GitHub release and Yak, as
  0.1.0. The project was not regenerated (`--buildversion` sets the version;
  `pocketknife.rhproj` still says 0.1.0).
- Published as **extrdd** (`hello@extrdd.com`, https://extrdd.com); docs at
  https://extrdd.com/docs/pocketknife (`DOCS_URL` in `pocketknife/info.py`
  and `URL` in `tools/build_project.py`, keep them equal).
- Next release: bump the version in `pyproject.toml` and
  `src/pocketknife/__init__.py`, move `[Unreleased]` to a dated section in
  `CHANGELOG.md` (user-facing notes), rebuild, then `tools/release.py`
  `check` / `test` / `publish` from a clean `main` (see `docs/releasing.md`).
  A Yak version can never be pushed twice, also on the test server until its
  nightly wipe.

### Commands

| Command | Source | Design / plan | State |
|---|---|---|---|
| `pkCleanCurves` | `commands/pkCleanCurves.py`, GH `grasshopper/pkCleanCurves.py` | `specs/2026-11-25-pkCleanCurves-design.md`, `plans/2026-11-25-pkCleanCurves.md` | Released in 0.1.0 |
| `pkClipCurves` | `commands/pkClipCurves.py`, GH `grasshopper/pkClipCurves.py` | `specs/2026-11-27-pkClipCurves-design.md`, `plans/2026-11-27-pkClipCurves.md` | Released in 0.1.0 |
| `pkRebuildCurves` | `commands/pkRebuildCurves.py`, GH `grasshopper/pkRebuildCurves.py` | `specs/2026-11-27-pkRebuildCurves-design.md`, `plans/2026-11-28-pkRebuildCurves.md`; adaptive knots: `specs/2026-11-29-pkRebuildCurves-adaptive-knots-design.md`, `plans/2026-11-29-pkRebuildCurves-adaptive-knots.md` | Released in 0.1.0; adaptive-knot fit released in 0.1.1 |
| `pkFootprint` | `commands/pkFootprint.py`, GH `grasshopper/pkFootprint.py` | `specs/2026-11-28-pkFootprint-design.md`, `plans/2026-11-28-pkFootprint.md` | Released in 0.1.0 |
| `pkInfo` | `commands/pkInfo.py` (no GH) | `specs/2026-11-28-pkInfo-design.md`, `plans/2026-11-28-pkInfo.md` | Released in 0.1.0 |
| `pkBlockNames` | `commands/pkBlockNames.py` (no GH) | `specs/2026-12-01-pkBlockNames-design.md`, `plans/2026-12-01-pkBlockNames.md` (Task 2b: drawing speed) | Promoted 2026-12-02, unreleased; project not regenerated yet |
| `pkFreeze` | `commands/pkFreeze.py` (no GH) | `specs/2026-12-01-pkFreeze-design.md`, `plans/2026-12-01-pkFreeze.md` | Promoted 2026-12-02, unreleased; project not regenerated yet |
| `pkAutoLabel` | `sandbox/pkAutoLabel.py`, GH `grasshopper/pkAutoLabel.py` | `specs/2026-12-02-pkAutoLabel-design.md`, `plans/2026-12-02-pkAutoLabel.md` | Prototype, to test in Rhino |
| `pkGroupTree` | GH `grasshopper/pkGroupTree.py` (no command) | `specs/2026-12-02-pkGroupTree-design.md`, `plans/2026-12-02-pkGroupTree.md` | Prototype, to test in Rhino |
| Block groups spike | `sandbox/spikeBlockGroups.py` | — | Done: groups are lost in script-built definitions and after Explode, user text survives; native `_Block` renames groups and keeps one per object |
| Release script | `tools/release.py`, logic in `tools/releasing.py` | `specs/2026-11-28-release-script-design.md`, `plans/2026-11-28-release-script.md` | Done, used for 0.1.0; see `docs/releasing.md` |
| Read/Write CSV | — | — | Dropped (LunchBox is enough) |

### What each command does

- **pkCleanCurves**: messy planar networks such as Make2D output. Overlaps
  and duplicates are drawn once; pieces join at endpoints along the
  straightest continuation (`MaxAngle`, 15° by default); collinear lines
  and co-circular arcs merge. `Layers=PerLayer` groups by layer plus
  object-level attributes; `Layers=All` merges everything. Logic in
  `curvegraph.py`, Rhino side in `rhinocurves.py`.
- **pkClipCurves**: a clipping mask for curves. Even-odd rule over closed
  planar masks and hatches; `Keep=Inside/Outside`; stretches lying on the
  mask boundary are always dropped; touching the boundary does not split a
  curve. Logic in `intervals.py`, Rhino side in `rhinoclip.py`.
- **pkRebuildCurves**: faceted or over-dense curves from Revit, SketchUp or
  Blender become lines, true arcs and circles, and minimal NURBS. True
  corners are kept (`CornerAngle`, 45° by default: regular polygons with up
  to 8 sides stay polygons). Every vertex stays within `Tolerance`, and
  pieces that meet without a corner are tangent. Logic in `polyfit.py`,
  Rhino side in `rhinorebuild.py`.
- **pkFootprint**: the exact outline of the union of breps, meshes,
  SubDs and blocks on a plane (World by default, or CPlane), with real
  holes. `GapTolerance` (3x the model tolerance by default) joins the small
  gaps left by the Make2D engine; `MinArea` drops small islands and holes
  (a dropped hole takes its contents with it). Open curves are added too,
  selected and reported. Logic in `footprint.py`, Rhino side in
  `rhinofootprint.py`. It reuses the `pkCleanCurves` pipeline:
  `clean_curves` gained `join_tol` and `split_touches` (and `build_chains`
  `split_touches`), both off by default.
- **pkBlockNames**: a toggle (run, Enter) that draws each visible block
  instance's definition name as a dot at its centre, without adding objects;
  `Color=Black/ByDefinition` (hash of the name). Draws from the static
  `DisplayPipeline.DrawForeground` event, never a Python `DisplayConduit`
  subclass (pythonnet overrides every virtual, so Rhino calls per-object
  channels into Python); document events only mark the cache dirty; groups
  of dots (`group_points`) outside the view are skipped. Logic in
  `blocknames.py`, Rhino side in `rhinoblocknames.py`.
- **pkAutoLabel**: numbers the selected entities (a group or a block is one
  entity; `Groups=Members` splits groups) by the centre of their bounding
  box. `Order=Linear`: levels on Z, rows on Y and X along the row
  (`First=Y`: columns), each axis `Pos/Neg`, row/level `Tolerance` 10x the
  model tolerance. `Order=Polar`: levels on Z, then `CW/CCW` around the
  selection centre or a picked `Center`, from the entity nearest the origin
  or a picked `From` point. Label `Prefix + zero-padded number (Digits) +
  Suffix`, previewed as dots (`DotsDisplay`, shared with pkBlockNames) and
  written to the Name or a user text `Key` in one Undo step. Logic in
  `labeling.py`, Rhino side in `rhinolabel.py`, drawing in `rhinodots.py`.
- **pkGroupTree** (GH only): referenced Rhino objects (`Guid` input) split
  into one branch per top group (objects sharing a group, also through other
  objects); ungrouped objects alone; outputs geometry, ids and the main
  group name. Logic in `groups.py` (`group_components`, also used by
  `pkAutoLabel`).
- **pkFreeze**: writes the in-memory document to `<stem>_freeze/` next to the
  working file (`WriteFile` with `UpdateDocumentPath = False`), keeping the
  document's modified flag; `Name=Number/Date`, `SaveCurrent=No/Yes`. Logic
  in `freeze.py`.

### Rhino test checklists

- **pkCleanCurves**:
  1. Make2D of a grid of boxes: long X and Y curves, no duplicates.
  2. An outline with inner T lines: a closed outline, inner lines kept separate.
  3. Hidden lines with an object linetype on the same layer: kept apart with `PerLayer`, merged with `All`.
  4. `DeleteInput=No`, a non-planar curve (skipped), and the `MaxAngle` value.
  5. Undo; the GH component on the same curves.
- **pkClipCurves**:
  1. A rectangle with a circular hole as mask (even-odd), then `Keep=Outside`.
  2. Curves along the mask edge: dropped.
  3. A curve inside that touches the edge: left untouched.
  4. Off-plane 3D curves.
  5. A hatch as mask.
  6. Masks on two planes: an error, nothing changed.
  7. Undo.
- **pkRebuildCurves**:
  1. A circle and a rounded rectangle from SketchUp.
  2. A dense Revit curve (also with a larger `Tolerance`, such as 0.01).
  3. An octagonal column: stays an octagon.
  4. An over-dense NURBS from FitCrv.
  5. A polycurve with a small kink: the kink stays.
  6. Undo.
  7. A rebuild heavier than its input: kept, not deleted, with DeleteInput=Yes.
  8. The crescent (G1 chain): two smooth NURBS, no polyline.
- **pkFootprint**:
  1. A real masterplan: one closed curve per block, courtyards as holes,
     no inner lines.
  2. Buildings sharing walls and buildings 0.005 apart: one region each;
     2x tol apart: one region; touching at a corner: two loops sharing the
     point.
  3. A round tower: an exact circle (`ArcCurve`).
  4. `MinArea` on small courtyards and kiosks: they disappear, nothing
     else changes.
  5. Nested block instances, and `Plane=CPlane` with a rotated CPlane.
  6. An open curve (low `GapTolerance`): selected and reported.
  7. Undo; the GH component on the same objects.
  8. Timing on the biggest masterplan available.
  9. Run with a current layer that is not the first in the layer table: the
     curves go to the current layer.
- **pkBlockNames** (passed on 2026-12-02, Rhino 8.37, as a prototype; 4 via
  the API, 8 timed but not felt by hand):
  1. Many instances of a few blocks: one dot per instance at its centre;
     `ByDefinition`: equal blocks share a colour.
  2. Move, copy, delete, undo: the dots follow.
  3. Hide an instance, turn a layer off: dots disappear and come back.
  4. Rename a block in the Block Manager; redefine a block: dots update.
  5. Nested blocks: only the outer name.
  6. Open another file while on: dots of the new file.
  7. Run, Enter: off; run, Enter: on; no duplicate dots.
  8. Pan/zoom on the biggest plan available (`_TestMaxSpeed`).
- **pkFreeze** (passed on 2026-12-02, Rhino 8.37, as a prototype; 6 without
  materials):
  1. Unsaved changes: the freeze holds them, title and modified flag kept.
  2. `Number`: `_001`, `_002`, `_003`; delete `_002`: next is `_004`.
  3. `Date` twice the same day: `_yymmdd`, `_yymmdd_2`.
  4. `SaveCurrent=Yes`: freeze written and working file saved.
  5. A never saved document: error, nothing written.
  6. Open a freeze: same objects, layers, materials and blocks.

- **pkAutoLabel** (prototype):
  1. A 4x3 grid of boxes with small Y jitter: rows read left to right,
     bottom row first; `XAxis=Neg`, `YAxis=Neg`, `First=Y` change it as
     expected.
  2. Two floors (Z): lower floor first; `ZAxis=Neg` reverses.
  3. A ring of pieces: `Polar` CW/CCW from the piece nearest the origin;
     `From=Pick` and `Center=Pick`.
  4. Groups (also overlapping) and blocks: one label per group, written to
     every member; `Groups=Members`.
  5. Prefix/Suffix/Start/Digits in the preview; Esc writes nothing and the
     dots disappear.
  6. `Target=UserText`, `Key=Label`: visible in Properties > Attribute User
     Text; one Undo restores all.
  7. pkBlockNames still works after the `DotsDisplay` refactor (items 1, 2,
     7 of its checklist).
  8. GH component on a grafted list of breps, and on a tree of groups.

- **pkGroupTree** (prototype):
  1. Two groups, a nested group inside one of them, and loose objects: one
     branch per outer group, one per loose object; names in `N`.
  2. A block instance: one object; internal GH geometry: skipped with a
     warning.
  3. `G` into `pkLabel`: one label per group.

### Known minor issues (deferred)

- Release script (`tools/release.py`):
  - a resumed `publish` does not compare hashes of assets already uploaded;
  - the tag check sees local tags only (a clashing remote tag makes the push
    fail before anything is published);
  - an existing draft release is not published;
  - no stdin gives a traceback; a failure mid-`publish` prints
    "Release not ready";
  - the staleness warning ignores `tools/`; the `build_plugin.py` docstring
    still says `rh8-any`.
- Tooling on the user's PC: `uv` is not on PATH (use `py -m uv ...`), and
  `cairosvg` cannot find Cairo, so `tools/build_icons.py` cannot export PNGs
  (the SVGs, which Rhino uses, can be written by calling its icon functions).
  The curve commands and `pkInfo` have no PNG icons.
- pkClipCurves:
  - Undo not checked in Rhino (two interactive selections cannot be scripted);
  - the probe box test has no tolerance at the outer edge of a mask box;
  - an overlap split by a seam is counted twice in "on boundary";
  - the mask index scan is not sublinear.
- pkRebuildCurves:
  - timings outside Rhino (CPython 3.9, 2026-11-29): a 500-vertex free run
    takes 0.8 s at 0.001 and 1.1 s at 0.0001; the 1423-vertex crescent at
    0.0001 takes 2.9 s, 1.8 s of it in the arc detection of `partition`
    (unchanged since 0.1.0); smooth evenly spaced runs run both the adaptive
    and the averaged-knot fit (spiral 600 at 0.0001: 1.1 s, 0.5 s in 0.1.0);
  - when the tangent-constrained arc fails, the arc/line join keeps a small kink.
  - very unevenly spaced vertices (clustered, with wide gaps) can still fall
    back to a polyline when the fit loops in a gap with no vertex (32 of 300
    synthetic cases, 152 in 0.1.0).
- pkFootprint:
  - failed chains made only of segments <= GapTolerance vanish unreported, and
    a source shared by a good loop and a failed chain is output whole as open;
  - items rejected by `AddGeometry` are not counted as skipped;
  - "No supported objects." is also printed when no silhouettes come out;
  - mesh outlines come out as degree-1 NurbsCurve rather than PolylineCurve;
  - GH InstanceReferenceGeometry inputs are skipped;
  - a slit narrower than GapTolerance closes only when the facing walls share
    both end nodes (aligned buildings); staggered walls stay open and are
    reported;
  - 3840 objects take about 3.8 s (synthetic masterplan, 2026-11-28).
- pkBlockNames:
  - with every dot in view, drawing is bound by Rhino's `DrawDot` (5014
    dots: 77 ms per frame, a C# conduit takes 76 ms); zoomed in: 8.8 ms;
  - not yet checked by hand: renaming from the Block Manager UI (the API
    rename and redefine pass) and the pan/zoom feel on a real plan;
  - overlapping dots stack by group, not by object order.
- pkFreeze: materials in a freeze not checked (the test file had none).
- The Rhino MCP slot is pruned when a file is opened or `New` runs; Rhino
  keeps running and is adopted again by `list_slots`.

### Ideas not started

- None at the moment.


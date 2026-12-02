# pkAutoLabel Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a command and a GH component that number selected entities in a
linear (rows/columns/levels) or polar order, with a dot preview, and write
`Prefix + number + Suffix` to the Name or a user text key.

**Architecture:** ordering and label formatting in the pure module
`pocketknife/labeling.py` (pytest). The dot drawing of `pkBlockNames` moves
to a base class `DotsDisplay` (`pocketknife/rhinodots.py`) shared by
`BlockNamesDisplay` and the label preview. Entities, writing and preview in
`pocketknife/rhinolabel.py`; prototype `sandbox/pkAutoLabel.py`; GH
component `grasshopper/pkAutoLabel.py`.

**Tech Stack:** CPython 3.9.10 (Rhino 8), RhinoCommon via pythonnet, pytest.

**Spec:** `docs/superpowers/specs/2026-12-02-pkAutoLabel-design.md`

## Global Constraints

- CPython 3.9.10, `from __future__ import annotations`, no `match`, no
  numpy, Google docstrings, `uvx ruff check . && uvx ruff format --check .`
  clean.
- Only attributes change; no object is added, deleted or moved.
- Defaults: `Start=1`, `Digits=3`, `Tolerance` = 10x model tolerance,
  `Key=Label`, `Target=Name`, `Groups=Single`, `Order=Linear`, `First=X`,
  all axes `Pos`, `Direction=CW`, `Center=Selection`, `From=Origin`,
  Prefix/Suffix empty.
- Prompt: `Labels <first>...<last>  (press Enter to accept)`; print
  `pkAutoLabel: <n> labels, <first> to <last>.`

## Review Focus

- Rows with jitter below `Tolerance` and a slow drift (0, 0.6t, 1.2t, 1.8t
  is one row): stays one row (chained clustering) — Task 1 test.
- Polar entity exactly on the start ray but at angle ≈ 2π after rounding:
  must be first, not last — Task 1 test.
- Entity at the polar centre, and `From=Origin` where the nearest entity is
  the centre itself: no crash, start angle falls back to +X — Task 1 test.
- `Groups=Single` with an object in two overlapping groups: one entity
  — Task 3 (checked in Rhino, checklist item).
- Esc or an exception during the options loop: the preview is removed
  (`try/finally`) — Task 4.

---

### Task 1: `pocketknife.labeling` (pure)

**Files:**
- Create: `src/pocketknife/labeling.py`
- Test: `tests/test_labeling.py`

**Interfaces:**
- Produces:
  - `Point3 = tuple[float, float, float]`
  - `@dataclass(frozen=True) class OrderSpec: mode: str` (`"Linear"` /
    `"Polar"`), `signs: tuple[int, int, int]` (±1 for X, Y, Z),
    `first_axis: str` (`"X"` / `"Y"`), `clockwise: bool`
  - `cluster(values: list[float], tol: float) -> list[list[int]]`
  - `linear_order(points, signs, first_axis, tol) -> list[int]`
  - `start_angle(points, center: tuple[float, float], start_point: Point3 | None, tol) -> float | None`
  - `polar_order(points, center, start: float, clockwise: bool, z_sign: int, tol) -> list[int]`
  - `order(points, spec, tol, center=None, start_point=None) -> list[int]`
  - `bbox_center(points) -> Point3`
  - `parse_order(text: str) -> OrderSpec` (raises `ValueError`)
  - `format_label(number: int, prefix: str, suffix: str, digits: int) -> str`
  - `labels_for(order: list[int], start: int, prefix, suffix, digits) -> list[str]`
    (labels in **input** order)

All `*_order` functions return input indices in label order.

- [ ] **Step 1: Write the failing tests** in `tests/test_labeling.py`
  (`t = 0.01`):
  - `cluster([0, 0.006, 0.012, 0.018, 1.0, 0.5], t) == [[0, 1, 2, 3], [5], [4]]`
    (chained, ascending, indices ascending by value then index).
  - `cluster([], t) == []`; equal values keep input order:
    `cluster([1, 1, 1], t) == [[0, 1, 2]]`.
  - Grid 3x2 given shuffled, with Y jitter 0.004:
    `linear_order(pts, (1, 1, 1), "X", t)` reads row y≈0 left→right then
    row y≈1; with `(-1, 1, 1)` each row right→left; with `(1, -1, 1)` row
    y≈1 first.
  - Columns: same grid, `first_axis="Y"`: column x=0 bottom→top, then x=1.
  - Levels: two identical grids at z=0 and z=3: `(1,1,1)` numbers z=0
    first; `(1,1,-1)` z=3 first.
  - Ties: two identical points keep input order.
  - Polar, 4 points on a unit circle at 0°, 90°, 180°, 270°
    (input order `[90°, 0°, 270°, 180°]`), centre (0, 0), start 0:
    CCW → `[1, 0, 3, 2]`; CW → `[1, 2, 3, 0]`.
  - Point on the start ray at angle `-1e-12`: CW and CCW both put it first.
  - Same ray, radii 2 and 1 (angle differs by `t / 4`): inner first.
  - Point at the centre (r < t): first of its level.
  - `start_angle(points, (0, 0), None, t)` = angle of the point nearest
    to (0, 0, 0) in 3D; if that point is at the centre: `0.0`.
  - `start_angle(points, (0, 0), (0, 5, 0), t) == pi / 2`;
    `start_angle(points, (0, 0), (0, 0, 7), t) is None`.
  - Polar levels: z_sign −1 numbers the top level first; start angle shared.
  - `parse_order("X,Y,Z")` → Linear, `(1,1,1)`, `"X"`;
    `parse_order(" -y , x , -z ")` → Linear, `(1,-1,-1)`, `"Y"`;
    `parse_order("CCW,-Z")` → Polar, `(1,1,-1)`, `clockwise=False`;
    `ValueError` for `"X,Z,Y"`, `"X,X,Z"`, `"CW"`, `"CW,X"`, `""`.
  - `format_label(7, "A-", "", 3) == "A-007"`,
    `format_label(1234, "", "_t", 3) == "1234_t"`,
    `format_label(5, "", "", 0) == "5"`.
  - `labels_for([2, 0, 1], 1, "P", "", 2) == ["P02", "P03", "P01"]`.
  - `order(...)` with `center=None` uses `bbox_center` (XY of it).

- [ ] **Step 2: Run, expect FAIL** (module missing):
  `uv run --no-project --python 3.9 --with pytest pytest tests/test_labeling.py -q`

- [ ] **Step 3: Implement `src/pocketknife/labeling.py`.** Algorithms the
  signatures do not fix:
  - `cluster`: sort indices by `(value, index)`; start a new group when
    `value - previous_value > tol` (gap to the previous point, not to the
    group's first).
  - `linear_order`: levels = `cluster` of `signs[2] * z`; inside each level
    rows = `cluster` of `signs[row] * coord[row]` where `row` is Y for
    `first_axis="X"` and X for `"Y"`; inside each row sort by
    `(signs[along] * coord[along], index)`.
  - `polar_order`: levels as above on `z_sign * z`. Per point
    `r = hypot(dx, dy)`; `a = atan2(dy, dx)`;
    `rel = (a - start) % tau` for CCW, `(start - a) % tau` for CW;
    if `tau - rel < tol / r` then `rel = 0`. Points with `r < tol` come
    first (input order). Others: sort by `(rel, r, index)`, then chain
    rays: consecutive points with `rel` gap `< tol / max(r_prev, r)` share
    a ray; each ray is re-sorted by `(r, index)`.
  - `start_angle`: `start_point` given → angle of
    `start_point - center` in XY, `None` if its XY distance `< tol`.
    Otherwise the point nearest to the world origin (3D, ties: lowest
    index); its angle, or `0.0` if it is within `tol` of the centre.
  - `order`: Linear → `linear_order`; Polar → `center` defaults to the XY
    of `bbox_center(points)`; `start = start_angle(...)`, and when it is
    `None` use `start_angle(points, center, None, tol)`.
  - `format_label`: `f"{prefix}{str(number).zfill(digits)}{suffix}"`.

- [ ] **Step 4: Run tests, expect PASS**; run ruff check and format.

- [ ] **Step 5: Commit** `git add src/pocketknife/labeling.py tests/test_labeling.py && git commit -m "Add pkAutoLabel ordering logic"`

### Task 2: shared dot display `pocketknife.rhinodots`

**Files:**
- Create: `src/pocketknife/rhinodots.py`
- Modify: `src/pocketknife/rhinoblocknames.py` (keeps `STICKY_KEY`,
  `BlockNamesDisplay(mode)` with `.rebuild(doc) -> int`, `.start()`,
  `.stop()`, so `commands/pkBlockNames.py` is unchanged)

**Interfaces:**
- Produces `DotsDisplay` with:
  - `set_dots(dots: list[tuple[rg.Point3d, str, System.Drawing.Color, System.Drawing.Color]]) -> None`:
    builds the `TextDot` entries, the `group_points` groups (`GROUP_SIZE =
    32`) and `margin_pixels` from the longest text.
  - `start()` / `stop()`: subscribe / unsubscribe `DrawForeground` only.
  - `_before_draw() -> bool`: hook called at the top of the draw handler;
    base returns `True`; returning `False` skips the frame.
  - `_fail(label: str)`: prints `"<label>: error, switched off."` and the
    traceback, then `stop()`.
- Moves `_DRAW_DOT`, `_BORDER`, `_CHAR_PIXELS`, `_PAD_PIXELS`,
  `_inflated`, `_visible`, the page-view skip and the draw loop into
  `rhinodots.py` unchanged.

- [ ] **Step 1:** Move the drawing code to `DotsDisplay`. `BlockNamesDisplay`
  subclasses it: `rebuild` collects `(point, name, dot, text)` and calls
  `set_dots`; `_before_draw` is the old `_refresh`; `start`/`stop` call
  `super()` and (un)subscribe the document events as today; its `_fail`
  also pops `STICKY_KEY`.
- [ ] **Step 2:** `uvx ruff check . && uvx ruff format --check .` and the
  full pytest run pass (no Rhino tests exist for this; the user re-runs the
  `pkBlockNames` checklist items 1, 2, 7 in Rhino).
- [ ] **Step 3: Commit** `"Move pkBlockNames drawing to a shared DotsDisplay"`

### Task 3: `pocketknife.rhinolabel` (Rhino side)

**Files:**
- Create: `src/pocketknife/rhinolabel.py`

**Interfaces:**
- Consumes: `DotsDisplay` (Task 2), `labeling.order`, `labeling.labels_for`.
- Produces:
  - `entities(objects: list[RhinoObject], single_groups: bool) -> list[list[RhinoObject]]`:
    with `single_groups`, union-find over `Attributes.GetGroupList()`
    (None → no groups) so objects sharing any group are one entity; order
    of entities = order of each entity's first object in `objects`.
    Otherwise one entity per object.
  - `entity_point(entity) -> tuple[float, float, float]`: centre of the
    union of `Geometry.GetBoundingBox(True)` of its objects.
  - `write_labels(doc, entities, labels: list[str], target: str, key: str) -> int`:
    `attributes = obj.Attributes.Duplicate()`; `Name = label` or
    `SetUserString(key, label)`; `doc.Objects.ModifyAttributes(obj,
    attributes, True)`; inside `doc.BeginUndoRecord("pkAutoLabel")` /
    `EndUndoRecord` (only when `BeginUndoRecord` returns non-zero). Returns
    objects changed.
  - `LabelPreview(DotsDisplay)` with `show(points, labels)`: black dots
    (`dot_colors(name, "Black")`), then `doc.Views.Redraw()` is the
    caller's job.

- [ ] **Step 1:** Implement; ruff clean.
- [ ] **Step 2: Commit** `"Add pkAutoLabel Rhino helpers"`

### Task 4: prototype `sandbox/pkAutoLabel.py`

**Files:**
- Create: `sandbox/pkAutoLabel.py` (sandbox bootstrap from `sandbox/README.md`)

**Interfaces:** consumes Tasks 1 and 3; `_OPTIONS_KEY = "pkAutoLabel.options"`.

- [ ] **Step 1:** Selection: `GetObject` with `GroupSelect = True`,
  pre-selection allowed, `GetMultiple(1, 0)`; Esc → `Cancel`.
- [ ] **Step 2:** Options loop (`GetOption`, `AcceptNothing(True)`),
  options rebuilt at every pass so `Order` swaps its sub-options:
  - list options: `Order`, `First` (Linear), `XAxis`/`YAxis` (Linear),
    `ZAxis`, `Direction`, `Center`, `From` (Polar), `Target`, `Groups`;
  - `Start` (`OptionInteger`), `Digits` (`OptionInteger`, 0–10),
    `Tolerance` (`OptionDouble`, > 0); pythonnet may return
    `(index, option)` tuples, unpack as in `rhinoui.get_objects_with_options`;
  - plain options `Prefix`, `Suffix`, `Key`: `GetString` with
    `AcceptNothing(True)` (empty allowed for Prefix/Suffix, not for Key);
  - choosing `Center=Pick` or `From=Pick` asks `GetPoint` at once; Esc on
    it reverts to `Selection` / `Origin`; a `From` point on the centre
    prints `pkAutoLabel: start point on the centre, using Origin.`
  - after each change: recompute entities (only when `Groups` changes),
    order, labels; `preview.show(...)`; redraw; prompt
    `Labels A001...A042`.
- [ ] **Step 3:** Enter → `write_labels`, print the summary, store options
  in `sc.sticky` (not the picked points). The preview is stopped in a
  `finally` on every exit path.
- [ ] **Step 4:** ruff clean; commit `"Add pkAutoLabel prototype"`.

### Task 5: GH component `grasshopper/pkAutoLabel.py`

**Files:**
- Create: `grasshopper/pkAutoLabel.py` (same header and `warn` helper as
  `grasshopper/pkFootprint.py`)
- Modify: `grasshopper/README.md` (section `pkAutoLabel`, nickname
  `pkLabel`, input/output tables copied from the spec)

**Interfaces:** consumes `parse_order`, `order`, `labels_for`,
`bbox_center`; `rhinoutil.document_tolerance`.

- [ ] **Step 1:** `G` is a tree: one entity per branch (`G.Branches`,
  skipping None items; empty branches skipped with a warning). Point per
  branch: centre of the union of bounding boxes. `O` default `"X,Y,Z"`;
  `ValueError` → warn, outputs empty. `C`, `A` optional (`A` on the
  centre → warn and use the default). Outputs `L` (labels, input order),
  `I` (rank, 0-based), `P` (points); `Message` = the order text.
- [ ] **Step 2:** README section; ruff clean; commit
  `"Add pkAutoLabel Grasshopper component"`.

### Task 6: status and checklist

**Files:**
- Modify: `CLAUDE.md` (Commands table row: prototype, link spec and plan;
  "What each command does" entry; Rhino test checklist below)

- [ ] **Step 1:** Add the checklist:
  1. A 4x3 grid of boxes with small Y jitter: rows read left→right, bottom
     row first; `XAxis=Neg`, `YAxis=Neg`, `First=Y` change it as expected.
  2. Two floors (Z): lower floor first; `ZAxis=Neg` reverses.
  3. A ring of pieces: `Polar` CW/CCW from the piece nearest the origin;
     `From=Pick` and `Center=Pick`.
  4. Groups (also overlapping) and blocks: one label per group, written to
     every member; `Groups=Members`.
  5. Prefix/Suffix/Start/Digits in the preview; Esc writes nothing and the
     dots disappear.
  6. `Target=UserText`, `Key=Label`: visible in Properties > Attribute
     User Text; one Undo restores all.
  7. `pkBlockNames` still works (items 1, 2, 7 of its checklist).
  8. GH component on a list of breps grafted, and on a tree of groups.
- [ ] **Step 2:** Commit `"Track pkAutoLabel prototype in CLAUDE.md"` and push.

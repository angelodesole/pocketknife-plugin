# pkGapCurves Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Rhino command `pkGapCurves` and a Grasshopper component `pkGap` that interrupt the selected curves with a gap (the stretch inside a circle of diameter `Gap`) around each point, on every pass of a curve within `Tolerance` of the point.

**Architecture:** Pure-Python interval logic in `src/pocketknife/gaps.py`, built on `intervals.py` (`split_domain`, `merge_same_state`, seam handling) and tested with pytest. The Rhino-only `src/pocketknife/rhinogaps.py` finds sphere crossings and passes, classifies pieces by midpoint distance and trims; the sandbox command and the GH script are thin front ends.

**Tech Stack:** CPython 3.9.10 (Rhino 8), RhinoCommon, pytest, ruff.

**Spec:** `docs/superpowers/specs/2026-12-11-pkGapCurves-design.md`

## Global Constraints

- Python 3.9 syntax, `from __future__ import annotations`, Google Python Style Guide, English names and docstrings, ruff clean (`uvx ruff check .`, `uvx ruff format --check .`). On the user's PC: `py -m uv ...`.
- `gaps.py` must not import Rhino. No numpy.
- Trim only at intersection parameters; never move geometry; pieces keep the input's type where `Trim` allows it.
- Never lose geometry: an input is deleted only after all its pieces were added; a curve entirely inside a gap, or whose kept pieces are all no longer than the model tolerance, is left untouched and reported.
- `Gap` is the diameter. Initial `Gap` = 100 × model absolute tolerance, initial `Tolerance` = 10 × model absolute tolerance; both remembered per unit system.
- `DeleteCutters=Yes` by default; only point objects that made at least one gap are deleted.
- Prototype in `sandbox/`, run with `_RunPythonScript`. Promotion to `commands/`, docs, icon and build entries only after the user approves it in Rhino (out of this plan).

## Review Focus

- **Gap across the seam of a closed curve:** the closest point sits near the seam; the result is one open piece from gap end to gap start. Test in Task 1.
- **Overlapping gaps on one curve:** two close points give one merged gap, two pieces. Test in Task 1.
- **Gap reaching an open end:** one shortened piece, no zero-length stub. Test in Task 1.
- **Touch of the circle from inside:** a crossing where the curve only touches the circle must not end the gap (pieces on both sides are inside and merge). Test in Task 1.
- **Point beyond a curve end, within `Tolerance`:** the closest point is the endpoint; the gap shortens that end. Covered by the Rhino checklist (item 7) and handled in Task 2 by not treating domain ends specially.

---

### Task 1: Pure gap intervals

**Files:** Create `src/pocketknife/gaps.py`, `tests/test_gaps.py`

**Interfaces:**
- Consumes: `Piece`, `INSIDE`, `OUTSIDE`, `BOUNDARY`, `DROP`, `split_domain`, `merge_same_state`, `keep_pieces` from `pocketknife.intervals`.
- Produces:
  - `inside_runs(pieces: list[Piece], closed: bool, domain: tuple[float, float]) -> list[Piece]`: merges classified pieces (`INSIDE`/`OUTSIDE`/`DROP`) with `merge_same_state` and returns the `INSIDE` runs, in order. Used both for the passes within `Tolerance` and for the gap circle.
  - `run_containing(runs: list[Piece], t: float, domain: tuple[float, float]) -> Piece | None`: the run whose interval holds `t` (seam-wrapping runs with `t0 > t1` included), else None.
  - `kept_pieces(domain: tuple[float, float], closed: bool, gaps: Sequence[tuple[float, float]], param_tol: float) -> list[Piece]`: the parts of the curve outside every gap, as `OUTSIDE` pieces. Gaps may overlap and may wrap the seam (`lo > hi`). Empty list when the gaps cover the whole curve.

- [ ] **Step 1: Write the failing tests**

```python
D = (0.0, 10.0)

def test_touch_inside_does_not_end_run():
    pieces = [Piece(0, 3, OUTSIDE), Piece(3, 5, INSIDE), Piece(5, 7, INSIDE), Piece(7, 10, OUTSIDE)]
    assert inside_runs(pieces, False, D) == [Piece(3, 7, INSIDE)]

def test_two_runs_on_one_curve():
    pieces = [Piece(0, 2, INSIDE), Piece(2, 6, OUTSIDE), Piece(6, 8, INSIDE), Piece(8, 10, OUTSIDE)]
    assert inside_runs(pieces, False, D) == [Piece(0, 2, INSIDE), Piece(6, 8, INSIDE)]

def test_closed_run_across_seam():
    pieces = [Piece(1, 9, OUTSIDE), Piece(9, 1, INSIDE)]
    runs = inside_runs(pieces, True, D)
    assert runs == [Piece(9, 1, INSIDE)]
    assert run_containing(runs, 0.5, D) == Piece(9, 1, INSIDE)
    assert run_containing(runs, 5, D) is None

def test_one_gap_on_a_line():
    assert kept_pieces(D, False, [(4, 6)], 1e-9) == [Piece(0, 4, OUTSIDE), Piece(6, 10, OUTSIDE)]

def test_overlapping_gaps_merge():
    assert kept_pieces(D, False, [(3, 5), (4, 6)], 1e-9) == [Piece(0, 3, OUTSIDE), Piece(6, 10, OUTSIDE)]

def test_gap_at_open_end_shortens():
    assert kept_pieces(D, False, [(8, 10)], 1e-9) == [Piece(0, 8, OUTSIDE)]

def test_closed_curve_one_gap_is_one_piece():
    assert kept_pieces(D, True, [(4, 6)], 1e-9) == [Piece(6, 4, OUTSIDE)]

def test_closed_gap_across_seam():
    assert kept_pieces(D, True, [(9, 1)], 1e-9) == [Piece(1, 9, OUTSIDE)]

def test_closed_two_gaps_two_pieces():
    assert kept_pieces(D, True, [(2, 3), (6, 7)], 1e-9) == [Piece(3, 6, OUTSIDE), Piece(7, 2, OUTSIDE)]

def test_gaps_cover_whole_curve():
    assert kept_pieces(D, False, [(0, 6), (5, 10)], 1e-9) == []
```

- [ ] **Step 2: Run and see them fail.** `py -m uv run --no-project --python 3.9 --with pytest pytest tests/test_gaps.py`. Expected: ImportError.
- [ ] **Step 3: Implement in `src/pocketknife/gaps.py`.** `kept_pieces` calls `split_domain(domain, [], gaps, closed, param_tol)` (gaps act as overlaps, so their pieces come back `BOUNDARY`), sets the `""` pieces to `OUTSIDE`, merges with `merge_same_state` and returns `keep_pieces(..., keep_inside=False)`. `run_containing` reuses the seam-aware interval test of `intervals.py` (make `_in_interval` public as `in_interval` if needed, keeping `rhinoclip.py` working).
- [ ] **Step 4: Run the whole suite and ruff; see them pass.** `py -m uv run --no-project --python 3.9 --with pytest pytest` and `uvx ruff check . && uvx ruff format --check .`.
- [ ] **Step 5: Commit** `Add pure gap interval logic for pkGapCurves`.

### Task 2: Rhino gap engine

**Files:** Create `src/pocketknife/rhinogaps.py`

**Interfaces:**
- Consumes: Task 1 functions; `Piece`, `INSIDE`, `OUTSIDE`, `DROP`, `split_domain` from `intervals.py`.
- Produces:
  - `class GapResult(NamedTuple)`: `pieces: list` (new `Curve`s), `origins: list[int]` (index in `curves` of each piece), `cut: list[int]` (curves that got a gap), `inside: list[int]` (curves left untouched because a gap covers them), `failed: list[int]` (curves left untouched because trimming failed), `used: list[int]` (indices in `points` that made at least one gap), `gaps: int` (gaps made, merged gaps counted once per input gap).
  - `gap_curves(curves: Sequence, points: Sequence, gap: float, distance: float, tol: float) -> GapResult`: curves are `Rhino.Geometry.Curve`, points `Point3d`.

- [ ] **Step 1: Implement `_sphere_runs(curve, center, radius, tol) -> list[Piece]`.** Crossing parameters of the curve with the sphere (`Intersection.CurveBrep` with `rg.Sphere(center, radius).ToBrep()`, the overload returning curve parameters; a sphere is the circle in the curve's plane when the centre lies on the curve). Then `split_domain(domain, crossings, [], closed, param_tol)` with `param_tol` as in `rhinoclip.py`; classify each piece: length ≤ `tol` → `DROP`, midpoint distance ≤ `radius` → `INSIDE`, else `OUTSIDE`; return `inside_runs(...)`. A curve with no crossing is one piece classified the same way.
- [ ] **Step 2: Implement `gap_curves`.** For each curve, prefilter points by the curve's bounding box inflated by `distance`. For each point: passes = `_sphere_runs(curve, point, distance, tol)`; for each pass, `t` = `curve.ClosestPoint` restricted to the pass (`Trim` the pass, closest point on it, map back with `curve.ClosestPoint` of that 3D point); then `_sphere_runs(curve, curve.PointAt(t), gap / 2, tol)` and `run_containing(..., t, ...)` gives the gap interval. Collect all gap intervals of the curve and call `kept_pieces`. Empty result, or every kept piece ≤ `tol` long → `inside`. Otherwise `curve.Trim(p.t0, p.t1)` per kept piece longer than `tol`; any `None` or invalid → `failed`, curve untouched. A point is `used` once one of its gaps lands on a curve that ends up in `cut`.
- [ ] **Step 3: Run ruff.** `uvx ruff check . && uvx ruff format --check .` clean. (No CI for Rhino code; first run in Rhino in Task 3.)
- [ ] **Step 4: Commit** `Add Rhino gap engine for pkGapCurves`.

### Task 3: Sandbox command

**Files:** Create `sandbox/pkGapCurves.py`

**Interfaces:**
- Consumes: `gap_curves`, `GapResult` (Task 2); `get_objects_with_options` from `pocketknife.rhinoui`.

- [ ] **Step 1: Write the command.** `#! python3`, sandbox bootstrap from `sandbox/README.md`, docstring as in `commands/pkClipCurves.py`. One selection, filter `ObjectType.Curve | ObjectType.Point`, prompt `Select curves and gap points`, list option `DeleteCutters=("Yes", "No")`, number options `Gap` and `Tolerance` (defaults 100 × and 10 × `doc.ModelAbsoluteTolerance`, minimum `doc.ModelAbsoluteTolerance`), sticky key `f"pkGapCurves_{int(doc.ModelUnitSystem)}"` so values are remembered per unit system.
- [ ] **Step 2: Manual points.** If the selection has curves but no points: `GetPoint` loop, prompt `Pick gap point (Enter when done)`, object snaps on, picked points drawn as you go (`go.DrawPoints`/`AddConstructionPoint`), Enter ends, Esc cancels; nothing added to the document. No curves: cancel with `pkGapCurves: no curves selected.`
- [ ] **Step 3: Document changes.** One undo record `pkGapCurves`. Add pieces with the input's attributes (`Attributes.Duplicate()`); delete an input in `cut` only if all its pieces were added; with `DeleteCutters=Yes` delete point objects in `used`. Select pieces and untouched curves. Report:
  `pkGapCurves: {gaps} gaps in {len(cut)} curves; {k} points cut nothing; {len(inside)} curves inside a gap left untouched.` plus `{n} curve(s) could not be cut and were kept as they are.` when `failed`.
- [ ] **Step 4: Ruff clean, then commit** `Add pkGapCurves sandbox prototype`.
- [ ] **Step 5: Hand over to the user for the Rhino checklist in the spec.** Fix RhinoCommon/pythonnet mismatches from the full error text they report.

### Task 4: Grasshopper component and status

**Files:** Create `grasshopper/pkGapCurves.py`; Modify `grasshopper/README.md`, `CLAUDE.md`

**Interfaces:**
- Consumes: `gap_curves` (Task 2), `document_tolerance` from `pocketknife.rhinoutil`.

- [ ] **Step 1: Write the GH script** in the style of `grasshopper/pkClipCurves.py`: inputs `C` (Curve, list), `P` (Point3d, list), `G` (float, default `100 * document_tolerance()` when None), `T` (float, default `10 * document_tolerance()`); outputs `C` = pieces + duplicates of untouched curves, `X` = their source indices. Warnings: `{k} point(s) cut nothing.`, `{n} curve(s) inside a gap passed through.`, `{n} curve(s) could not be cut: passed through.`
- [ ] **Step 2: Add the `## pkGapCurves` section to `grasshopper/README.md`** (nickname `pkGap`, input and output tables from the spec).
- [ ] **Step 3: Update `CLAUDE.md`:** a `pkGapCurves` row in the command table (prototype, spec and plan paths), a line in "What each command does", and the Rhino test checklist from the spec.
- [ ] **Step 4: Ruff and full test suite pass; commit** `Add pkGapCurves GH component and status`.

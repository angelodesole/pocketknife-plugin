# pkRebuildCurves adaptive knots Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Free runs are fitted with adaptively placed knots, so smooth stretches with G1 joints get few control points and never fall back to a polyline; a rebuilt curve heavier than its input is not used.

**Architecture:** `polyfit._fit_adaptive` replaces `_search` inside `fit_free`, reusing `_solve_fit`, `_project` and `_well_behaved` with an explicit knot vector. A pure `keep_input(before, after)` decides the guard; `rhinorebuild.rebuild_curve` and the command use it.

**Tech Stack:** CPython 3.9, pure Python, pytest, ruff.

**Spec:** `docs/superpowers/specs/2026-11-29-pkRebuildCurves-adaptive-knots-design.md`

## Global Constraints

- CPython 3.9.10: `from __future__ import annotations`, no `match`, no numpy.
- Decision logic in Rhino-free modules, tested with pytest; `rhino*.py` only read geometry and build Rhino objects.
- Every input vertex stays within `Tolerance`; end points exact; imposed end tangents kept.
- Google style docstrings, ruff clean (`py -m uv tool run ruff check .` and `format --check .`).
- Tests: `py -m uv run --no-project --python 3.9 --with pytest pytest`.

## Review Focus

- Very short free runs (4–6 vertices) with both end tangents imposed: must still fit (cubic with 4 control points is the floor), as today.
- Closed free ring (`rebuild` seeds a ring with equal start/end tangents): adaptive fit with both tangents set must stay within tolerance — covered by existing `test_rebuild_*` ring tests.
- Runs where no spline fits (near-duplicate vertices left after dedupe): polyline fallback still returned, no infinite loop — add `test_adaptive_terminates_on_zigzag`.
- Speed on 500 dense vertices (`test_large_run_speed`) must not regress.
- A curve whose rebuild is heavier than its input must not be deleted when `DeleteInput=Yes` (the input simply stays; nothing added).

---

### Task 1: Adaptive free-run fit

**Files:**
- Modify: `src/pocketknife/polyfit.py` (`_fit_core`, `_search`, `fit_free`, around lines 686–910)
- Create: `tests/data/crescent_0001.json` (copy of the vertices dumped from the user's crescent at tol 0.001: keys `v`, `closed`, `forced`, `tol`)
- Test: `tests/test_polyfit.py`

**Interfaces:**
- Produces: `_fit_adaptive(points: list[Vec3], tol: float, t_start: Vec3 | None, t_end: Vec3 | None) -> tuple | None` returning `(degree, ctrl, knots)` within `tol` or None. `fit_free` signature and return unchanged.
- `_fit_core` gains an optional `knots: list[float] | None = None`; when given, it is used instead of `averaged_knots` and `count = len(knots) - 4`.

- [ ] **Step 1: Write the failing tests**

```python
def g1_parabola(n=201):
    xs = [-1 + 2 * i / (n - 1) for i in range(n)]
    return [(x, x * x if x < 0 else 3 * x * x, 0.0) for x in xs]

def test_g1_joint_needs_few_points():
    pts = g1_parabola()
    kind, (degree, ctrl, knots) = fit_free(pts, 0.001, None, None)
    assert kind == "nurbs" and len(ctrl) <= 10          # 16 before
    assert max_deviation(pts, degree, ctrl, knots) <= 0.001

def test_crescent_never_polyline():
    data = json.loads((Path(__file__).parent / "data" / "crescent_0001.json").read_text())
    pts = [tuple(p) for p in data["v"]]
    pieces = rebuild(pts, data["closed"], data["tol"], CORNER, data["forced"])
    assert [k for k, _ in pieces] == ["nurbs", "nurbs"]
    assert sum(len(d[1]) for _, d in pieces) < 37
    assert_within(pts, pieces, data["tol"])

def test_adaptive_terminates_on_zigzag():
    pts = [(i * 0.01, 0.003 * (-1) ** i, 0.0) for i in range(60)]
    kind, _ = fit_free(pts, 0.0001, None, None)
    assert kind in ("nurbs", "polyline")
```

- [ ] **Step 2: Run them — expect the first two to FAIL** (`pytest tests/test_polyfit.py -k "g1_joint or crescent or zigzag" -v`).

- [ ] **Step 3: Implement `_fit_adaptive`; `fit_free` calls it where it called `_search`.**

Algorithm (the parts the tests do not fix):

```
knots = [0]*4 + [1]*4                          # one cubic span
loop (cap: count <= len(points)):
    fit, params = Hoschek fit at these knots (few correction steps)
    bad spans = spans containing a vertex with distance > tol,
                plus spans where _well_behaved fails between two vertices
    if none: break
    insert a knot at the midpoint (in parameter) of each bad span
    — but only if that span still holds >= 1 vertex parameter on each side,
      otherwise mark it unsplittable; all unsplittable -> return None
removal pass: for each inner knot, from the one with the least error
    nearby, drop it if the refit stays within tol
return fit
```

Fix the "few correction steps" count and midpoint vs worst-vertex insertion by measuring the three new tests plus `test_large_run_speed`.

- [ ] **Step 4: Run the whole polyfit suite — all PASS.** If `test_fit_is_minimal` fails because an averaged-knot fit with one point fewer passes, the removal pass is not removing enough: fix the pass, don't loosen the test.

- [ ] **Step 5: ruff check/format, commit** `polyfit: adaptive knot insertion for free runs`.

### Task 2: Keep the input when the rebuild is heavier

**Files:**
- Modify: `src/pocketknife/polyfit.py` (add `keep_input`), `src/pocketknife/rhinorebuild.py` (`rebuild_curve`), `commands/pkRebuildCurves.py` (summary), `grasshopper/pkRebuildCurves.py` (output the input curve when kept)
- Test: `tests/test_polyfit.py`

**Interfaces:**
- Produces: `keep_input(before: int, after: int) -> bool` — True when `after > before`.
- `rebuild_curve(curve, tol, corner_angle_deg)` returns `(curve or None, kinds)` as today; when kept, the curve is `None` and `kinds == ["kept"]`.

- [ ] **Step 1: Test** `test_keep_input`: `keep_input(37, 38) is True`, `keep_input(37, 37) is False`, `keep_input(37, 9) is False`.
- [ ] **Step 2: Run — FAIL**, implement, run — PASS.
- [ ] **Step 3: Rhino side.** `rebuild_curve` compares `control_point_count(curve)` and of the result via `keep_input`. The command skips a kept curve (no add, no delete) and its summary adds `"; {n} kept (rebuild heavier)"`. The GH component outputs the original curve.
- [ ] **Step 4: ruff, pytest, commit** `pkRebuildCurves: keep the input when the rebuild is heavier`.

### Task 3: Sandbox prototype

**Files:**
- Create: `sandbox/pkRebuildCurves.py` — copy of `commands/pkRebuildCurves.py` with the sandbox bootstrap from `sandbox/README.md` (forces `../src`, since the installed plug-in would otherwise shadow it).

- [ ] **Step 1:** Create the file, ruff clean.
- [ ] **Step 2:** Run it on the crescent in the connected Rhino (via `run_python` importing `pocketknife` from `src`) at 0.001 and 0.01; record piece kinds and control points.
- [ ] **Step 3: Commit** `sandbox: pkRebuildCurves prototype with adaptive knots`, then the user tests it with the pkRebuildCurves checklist in `CLAUDE.md` plus the crescent.

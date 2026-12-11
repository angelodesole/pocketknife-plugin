# pkGapCurves — design

Date: 2026-12-11. Status: approach 1 chosen by the user; awaiting design
approval.

## Intent

Line breaks at crossings, as in technical drawings: where a curve passes
under another, it is interrupted by a small gap. The user picks the curves to
interrupt and a point at each crossing; each selected curve near a point
loses the stretch inside a circle of given size around that point. Doing this
by hand (circle, `Split`, delete the piece, delete the circle) is slow and
error-prone on many crossings.

## Goals, non-goals, anti-goals

- Goal: Rhino command `pkGapCurves` and Grasshopper component `pkGap`.
- Goal: one run handles many points and many curves; points need not be
  paired with curves (user's choice).
- Non-goal: finding crossings automatically (the user gives the points), or
  deciding which curve is "over" (the selection decides: user's choice).
- Non-goal: joining or cleaning the pieces afterwards (`pkCleanCurves`).
- Anti-goal: cutting more than the stretch around the point (another loop of
  the same curve inside the circle stays: user's choice).
- Anti-goal: moving geometry, approximating curves, or deleting an input
  before its pieces were added.

## Approaches

| | Approach | Trade-off | Verdict |
|---|---|---|---|
| 1 | Rhino finds where each curve enters and leaves the circle and the closest-point parameter; pure Python picks the one interval around the closest point, reusing `intervals.py`; Rhino trims | Matches the circle definition; decision logic tested in CI | **Chosen** (user) |
| 2 | Gap measured along the curve (fixed length centred on the closest point) | Simpler, constant gap length, but not the circle: on a bent curve the line above can sit too close to the gap ends | Rejected |
| 3 | Native `Split` with a circle, delete the piece with the closest point | Little code, untestable, depends on `Split` at tangencies and seams | Rejected |

## Behavior

```
Select curves and gap points  Gap=0.1  Tolerance=0.01  DeleteCutters=Yes
```

- One selection: curves and point objects together (user's request). If it
  holds no point, the command asks for points one by one (Enter to finish),
  with object snaps, so `Int` snaps place them on crossings.
- For each point and each selected curve whose closest point is within
  `Tolerance`, the gap is the stretch of that curve inside the circle of
  diameter `Gap` centred on the **closest point on the curve** (not on the
  input point; my call: a point slightly off the curve still gives a centred
  gap). Only the stretch containing the closest point is removed (user's
  choice). Every selected curve within tolerance is cut, so at a crossing
  where both curves are selected both are interrupted (user's choice A).
- A curve that passes the point more than once (it crosses itself there, or
  a hairpin with both branches within `Tolerance`) gets a gap on every pass
  within `Tolerance`, each centred on that pass's own closest point (user's
  choice). A loop that enters the circle but stays farther than `Tolerance`
  from the point is kept.
- In 3D the "circle" is a sphere of the same diameter: for a planar curve it
  is the same as the circle in the curve's plane, because its centre lies on
  the curve (my call: one rule for planar and non-planar curves).
- Several points on one curve give several gaps; gaps that overlap merge.
- A closed curve with one gap becomes one open curve; with *n* gaps, *n*
  pieces. An open curve whose gap reaches an end is shortened at that end.
- A curve lying entirely inside a gap is left untouched and reported (my
  call: never delete a whole curve silently); so is a curve whose kept
  pieces would all be no longer than the model tolerance. Otherwise pieces
  not longer than the model tolerance are dropped.
- A point "cuts" only if it made at least one gap; a point whose only
  curves were left untouched counts among the points that cut nothing (my
  call).
- Pieces keep the type of the input where trimming allows it (lines stay
  lines, arcs arcs) and the attributes of their curve. The input is deleted
  only after all its pieces were added.
- `DeleteCutters=Yes` (default, user's choice) deletes the selected point
  objects that made at least one gap; points that cut nothing are kept and
  reported, so misses stay visible (my call). Hand-picked points add nothing
  to the document.
- `Gap`: diameter, i.e. the gap width on a straight line (my call). Initial
  value 100 × model absolute tolerance (0.1 m at 0.001 m, 1 mm at 0.01 mm),
  then remembered (my call). Minimum 4 × model absolute tolerance, since a smaller
  gap cuts nothing (the command option and the GH input are both clamped). `Tolerance`: initial value 10 × model absolute
  tolerance, remembered (my call). Options remembered in `sc.sticky`
  together with the document's unit system; in a document with other units
  `Gap` and `Tolerance` go back to their initial values (my call: 0.1 from a
  metre file must not become 0.1 mm).
- One undo record. The pieces and the untouched curves are selected at the
  end. Report: `pkGapCurves: N gaps in M curves; K points cut nothing; J
  curves inside a gap left untouched.`

## Parts

- `src/pocketknife/gaps.py` (pure, pytest), building on `intervals.py`
  (`split_domain`, `merge_same_state`, seam handling):
  - given a curve's domain, closedness, the boundary-crossing parameters of
    one circle, the inside/outside state of each resulting piece (from its
    midpoint distance) and one closest-point parameter (one per pass within
    `Tolerance`), return the gap interval: the run of inside pieces
    containing that parameter (tangent touches inside the circle do not end
    it);
  - merge the gap intervals of one curve (overlaps, across the seam) and
    return the kept intervals, or "whole curve inside" / "no gap".
- `src/pocketknife/rhinogaps.py`: closest points, the circle/sphere
  crossings, midpoint distances, trimming; shared by command and component.
- `sandbox/pkGapCurves.py`: selection, manual points, options, document
  changes, report.
- `grasshopper/pkGapCurves.py`, nickname `pkGap`:

  | Input | Type hint | Access | Default | Meaning |
  |---|---|---|---|---|
  | `C` | Curve | list | – | Curves to interrupt |
  | `P` | Point3d | list | – | Gap points |
  | `G` | float | item | 100 × doc tolerance | Gap diameter |
  | `T` | float | item | 10 × doc tolerance | Max distance from point to curve |

  | Output | Meaning |
  |---|---|
  | `C` | Pieces and untouched curves |
  | `X` | Index in `C` of the curve each output comes from |

  Warnings for points that cut nothing and curves inside a gap.

## Left to the builder

- How Rhino finds every pass within `Tolerance` (local minima of the
  distance to the point, e.g. intersecting with a sphere of radius
  `Tolerance`, or `ClosestPoint` per segment).
- How Rhino finds the crossings with the circle/sphere (for example
  `Intersection.CurveBrep` with a sphere, or `CurveCurve` with the circle in
  the curve's plane for planar curves), checked in Rhino; the result must be
  exact parameters on the input curve.
- Speed: a bounding-box prefilter of curves per point, as in `rhinoclip.py`,
  if needed.

## Rhino test checklist

1. A grid of lines, points at the crossings, only the horizontal lines
   selected: the horizontals get centred gaps, the verticals are intact,
   points deleted.
2. Both families selected: every line is interrupted at each point.
3. No points in the selection: pick with `Int` snaps, Enter; same result,
   nothing added.
4. A point off the curve by less than `Tolerance`: gap centred on the curve;
   by more: point kept and reported.
5. An arc, a polycurve and a closed circle: types kept; the circle becomes
   one open arc.
6. A curve bending back into the circle: only the stretch through the point
   is removed. A curve crossing itself at the point: both passes get a gap.
7. Two close points on one line: one merged gap. A point near an end: the
   line is shortened.
8. A short curve entirely inside the gap: untouched, reported.
9. `DeleteCutters=No`; Undo; the GH component on the same curves.

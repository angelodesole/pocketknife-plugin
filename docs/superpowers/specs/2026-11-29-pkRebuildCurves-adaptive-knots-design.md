# pkRebuildCurves adaptive knots — design

Date: 2026-11-29. Status: approved (short design, small change).

## Intent

Testing 0.1.0 in Rhino, a crescent (a closed PolyCurve with two tips: 26
control points on the outer side, 12 on the inner) came out at the model
tolerance 0.001 as a 234-point polyline on the outer side and a 19-point
NURBS on the inner. The user expects each smooth stretch between true
corners to become **one smooth spline with the fewest control points** within
`Tolerance`, and the command never to return a heavier curve than its input.

## Findings

- Corners are right (only the two tips).
- The input sides are chains of cubic pieces joined with G1 continuity
  (triple knots), curvature from 0.0002 to 0.30. No 4–5 point spline is
  within 0.001 (Rhino's own `Rebuild` needs about 16 + 12); at
  `Tolerance=0.03` the current code already gives 5 + 4.
- The free-run fit (`_search` over `_fit_core`) uses averaged knots. Its
  deviation is not monotone in the control-point count (inner side: 5 → 0.0011,
  8 → 0.0108), while the exponential and binary search assume it is, and
  `_well_behaved` rejects every outer fit below about 60 points, so
  `fit_free` falls back to the polyline.

## Goals

- A free run gets a knot vector that grows where the error is, so the knots
  settle on G1 joints and tight bends and the deviation never increases from
  one round to the next (nested spline spaces).
- The fit keeps fixed end points and the imposed end tangents.
- The polyline fallback stays only as a last resort.
- `rebuild_curve` keeps the input when the rebuilt curve has more control
  points; the summary counts it as kept.

## Non-goals

- G1 polycurves split at curvature jumps (the user wants one smooth curve per
  stretch).
- Changing corner, line, arc or circle detection.

## Approaches

- **A. Adaptive knot insertion (chosen).** Start from one cubic span, refit,
  insert knots in the spans whose vertices exceed the tolerance, repeat, then
  try to remove knots that are not needed.
- **B. Keep averaged knots, fix the search** (scan instead of bisection,
  looser loop check). Smallest change, but uniform knots still waste points at
  G1 joints and every count needs a full fit.
- **C. Split at curvature jumps** into a G1 polycurve. Rejected: not what the
  user wants.

## Design

1. `polyfit.py`: `_fit_adaptive(points, tol, t_start, t_end)` replaces
   `_search`. Knots are inserted at the parameter midpoint of every span with
   a vertex beyond the tolerance (several per round). A fit that loops or
   cusps between two vertices (`_well_behaved`) gets a knot in that span
   instead of being rejected. Parameters are corrected by projection as today.
   A final pass tries to drop each inner knot and keeps the drop when the fit
   stays within tolerance.
2. Guard: a pure function decides keep-input versus rebuilt from the two
   control-point counts; `rhinorebuild.rebuild_curve` and the command use it,
   and the command summary reports kept curves.
3. Tests: deviation non-increasing as knots are added; the G1 parabola (16
   points today) comes out with clearly fewer; the crescent vertices (fixture
   taken from the user's curve) at 0.001 never fall back to a polyline and
   total under the 37 input points; all existing tests pass.
4. Prototype `sandbox/pkRebuildCurves.py` for the Rhino test.

## Left to the builder

The midpoint versus worst-vertex parameter for insertion, the number of
correction steps per round, and the removal order, chosen by measurement on
the tests above and on speed (`test_large_run_speed`).

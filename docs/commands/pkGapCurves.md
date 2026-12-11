# pkGapCurves

Interrupts curves with a gap around points, like a line passing under another in a technical drawing. Select the curves to interrupt and the gap points together; with no points in the selection, the command asks you to pick them (Enter to finish; object snaps such as `Int` work). Around each point, every selected curve passing within `Tolerance` loses the stretch inside a circle of diameter `Gap`, centred on the curve's closest point.

| Option | Effect |
|---|---|
| `Gap` | Gap diameter, the width of the gap on a straight line (100x the model tolerance at first, at least 4x). |
| `Tolerance` | Largest distance from a point to a curve (10x the model tolerance at first). |
| `DeleteCutters=Yes` | Deletes the selected points that made a gap (default). |
| `DeleteCutters=No` | Keeps the points. |

## Notes

Only the stretch through the point is removed: another loop of the same curve that enters the circle stays. A curve that passes the point more than once (it crosses itself there) gets a gap on every pass. Close points on one curve give one merged gap; a gap near an end shortens the curve; a closed curve becomes open. A curve lying entirely inside a gap is left untouched and reported, and so are points that cut nothing (they are not deleted). Pieces keep the type and attributes of their curve. `Gap` and `Tolerance` are remembered per unit system. One undo step.

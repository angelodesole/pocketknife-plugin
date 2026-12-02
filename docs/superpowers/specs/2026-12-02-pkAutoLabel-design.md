# pkAutoLabel — design

Date: 2026-12-02. Status: approved by the user (2026-12-02).

## Intent

Fabrication of many similar pieces: every piece needs a stable label to find
it again during nesting/layout and to print it on the label at export. The
command numbers the selected objects in a spatial order the user can read
(rows and levels, or around a centre) and writes the label on the object.
Prefix and suffix make it usable for any series (`A-001`, `P12_top`, ...).
A Grasshopper component does the same on GH data.

## Goals

- Number n selected entities in a chosen spatial order:
  - **Linear**: along X within a row, rows along Y, levels along Z; each
    axis ascending or descending (`-X`, `-Y`, `-Z`); or by columns (along Y
    within a column, columns along X).
  - **Polar**: clockwise or counterclockwise around a centre, from the
    entity nearest to the origin or from a picked point, levels along Z
    ascending or descending.
- Blocks and groups count as one entity by default.
- Live preview of the labels as dots (the `pkBlockNames` display), updated
  at every option change; Enter writes, Esc writes nothing.
- Label = `Prefix + zero-padded number + Suffix`, written to the object
  Name or to a user text key.
- A Grasshopper component with the same ordering.

## Non-goals

- No text objects or dots added to the model: the label is an attribute.
  Drawing it on the piece is the job of the export/layout step.
- No renumbering that keeps existing labels (every run numbers the whole
  selection again).
- No labelling of objects inside a block definition (it would change every
  instance).

## Anti-goals

- An order that jumps between rows because two pieces in the same row
  differ by a hair in Y.
- Losing or moving geometry: the command changes attributes only.

## Approaches

- **Chosen: a shared dot display.** The drawing part of `BlockNamesDisplay`
  (cache of `TextDot`s in compact groups, view culling, `DrawForeground`,
  `DrawDot`) moves to a base class `DotsDisplay` in
  `src/pocketknife/rhinodots.py` that draws a list of ready dots.
  `pkBlockNames` fills it with definition names (rebuilt on document
  events, as today); `pkAutoLabel` fills it with labels and refreshes it
  when an option changes. One drawing code path. Cost: a small refactor of
  `pkBlockNames` (promoted, unreleased), to be re-checked in Rhino.
- A separate display class for `pkAutoLabel`: leaves `pkBlockNames`
  untouched but duplicates the drawing code. Rejected.
- Temporary `TextDot` objects in the document: adds and deletes objects,
  pollutes Undo. Rejected.

User's choice: the shared display.

## Behaviour (command)

Select first (preselection allowed, `GroupSelect` on), then options:

```
pkAutoLabel  Labels A001...A042  (press Enter to accept)
  Order=Linear  First=X  XAxis=Pos  YAxis=Pos  ZAxis=Pos
  Prefix  Suffix  Start=1  Digits=3  Tolerance=0.01
  Target=Name  Key=Label  Groups=Single
```

With `Order=Polar`, the axis options are replaced by
`Direction=CW/CCW  ZAxis=Pos/Neg  Center=Selection/Pick  From=Origin/Pick`.

- `First=X/Y` (linear): `X` numbers along X within rows (rows along Y);
  `Y` numbers along Y within columns (columns along X). Levels are always
  on Z.

- `Prefix`, `Suffix`, `Key`: clicking the option asks for a string;
  `Prefix`/`Suffix` accept an empty answer (empty by default). The prompt
  shows the first and last label so the current values are visible.
- `Start` (default 1), `Digits` (minimum width, default 3: `001`; zero
  padding keeps the order when files are sorted by name; longer numbers are
  never cut).
- `Tolerance`: row/level tolerance, default 10x the model tolerance.
- `Target=Name/UserText`, `Key` (default `Label`) used with `UserText`.
  Existing values are overwritten.
- `Groups=Single/Members`: `Single` (default) makes every group one entity;
  `Members` numbers group members one by one. A block instance is always
  one entity.
- Options are remembered between runs (`sc.sticky`), except the picked
  centre and start point.
- Enter: writes the labels in one Undo step and prints
  `pkAutoLabel: 42 labels, A001 to A042.` Esc: nothing written. The preview
  is removed in both cases (and on error, via `try/finally`).

## Ordering rules (pure Python, `src/pocketknife/labeling.py`)

Every entity is reduced to one point: the centre of its world-aligned
bounding box (user's choice). For a group, the box of all its members.

**Linear.**
1. Levels: sort points by Z (ascending for `Pos`, descending for `Neg`)
   and cut a new level where the gap to the previous point exceeds
   `Tolerance` (chained clustering, so a slow drift within tolerance stays
   one level).
2. Rows: inside each level, the same on Y (`First=X`) or on X
   (`First=Y`, columns).
3. Inside each row/column, sort on the other axis.
Ties after all three keys keep the selection order (stable sort).

**Polar** (in plan, XY):
1. Levels on Z as above.
2. Centre: the centre of the bounding box of the whole selection, or a
   picked point (`Center=Pick`); only its X and Y are used.
3. Start direction (`From`): `Origin` (default) points from the centre
   to the entity nearest to the world origin (in 3D; ties: first in
   selection), so that entity gets the first label of its level. `Pick`
   points from the centre to a picked point (only X and Y used); the first
   label goes to the first entity met turning from that direction. A
   picked point on the centre falls back to `Origin` with a warning. The
   start angle is the same for every level (my call: one reference for the
   whole run).
4. Angle measured from the start direction, clockwise (`CW`) or
   counterclockwise (`CCW`), in `[0, 2π)`. Entities whose angles differ by
   less than `Tolerance / radius` are one ray, ordered by distance from the
   centre (inner first). An entity at the centre (radius below `Tolerance`)
   goes first in its level.

Functions (names indicative): `linear_order(points, signs, first_axis, tol)`,
`polar_order(points, center, start_point, clockwise, z_sign, tol)` → list of indices;
`format_label(number, prefix, suffix, digits)`;
`parse_order(text)` for the GH component.

## Entities (Rhino side, `src/pocketknife/rhinolabel.py`)

- An object that belongs to one or more groups joins every object it shares
  a group with (connected components over groups, my call: nested and
  overlapping groups become one entity, as `GroupSelect` would select
  them). Group members outside the selection are not added.
- The label is written to every object of an entity.
- Writing: `doc.Objects.ModifyAttributes` per object, inside one Undo
  record; Name or `SetUserString(key, label)`.

## Grasshopper component

`grasshopper/pkAutoLabel.py`, nickname `pkLabel`. The preview is GH's own
(a Text Tag on `P` and `L`); GH does not write to Rhino objects.

| Input | Type hint | Access | Default | Meaning |
|---|---|---|---|---|
| `G` | GeometryBase | tree | – | Geometry; every branch is one entity |
| `O` | str | item | `X,Y,Z` | Order: `X,Y,Z` (rows) or `Y,X,Z` (columns), optional `-` on each axis (`-X,Y,-Z`); or `CW,Z` / `CCW,-Z` |
| `C` | Point3d | item | bbox centre | Polar centre |
| `A` | Point3d | item | nearest to origin | Polar start point |
| `T` | float | item | 10x tol | Row/level tolerance |
| `Pr` | str | item | empty | Prefix |
| `Su` | str | item | empty | Suffix |
| `S` | int | item | 1 | First number |
| `D` | int | item | 3 | Minimum digits |

| Output | Meaning |
|---|---|
| `L` | Labels, one per branch, in input order |
| `I` | Position of each branch in the numbering (0-based) |
| `P` | Points used (bounding box centres), in input order |

An invalid `O` shows a warning and outputs nothing.

## Constraints

- CPython 3.9, no numpy; ordering logic is Rhino-free and tested with
  pytest (rows with jitter, descending axes, polar CW/CCW, ties on a ray,
  centre entity, levels, empty input, labels/padding).
- Usual promotion steps after the user approves the prototype (commands
  table, GH table, icon, docs page, README, CHANGELOG).

## Left to the builder

- Exact command-line layout of the options (Rhino option names must be
  alphanumeric, hence `Pos/Neg`).
- How the shared display is split between base class and subclasses, as
  long as `pkBlockNames` behaves exactly as before.

## Calls I made (to check)

- `Groups=Members` option, blocks always single.
- Polar: one start angle for all levels.
- Linear: levels are always on Z (columns only swap X and Y).
- `Digits` default 3, `Tolerance` default 10x model tolerance, `Key`
  default `Label`, overwrite of existing values.

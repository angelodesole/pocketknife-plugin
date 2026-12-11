# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versioning: [SemVer](https://semver.org/).

## [Unreleased]

## [0.2.0] - 2026-12-11

### Added

- `pkBlockNames`: show the definition name of every visible block instance
  as a dot, without adding objects to the model. Run it and press Enter to
  switch it on or off; `Color=ByDefinition` gives each block its own colour.
- `pkFreeze`: write a restore point of the open model to a `_freeze` folder
  next to it, unsaved changes included, while Rhino stays on the working
  file. Numbered or dated names; earlier freezes are never overwritten.
- `pkGapCurves` command and Grasshopper component (`pkGap`): interrupt
  curves with a gap around points, as where a line passes under another.
  Select curves and points, or pick the points; the gap is a circle of
  diameter `Gap` centred on each curve passing within `Tolerance`.

## [0.1.1] - 2026-11-29

### Changed

- `pkRebuildCurves` command and Grasshopper component (`pkRebuildCrv`):
  smooth stretches are fitted with adaptive knots, which gather where the
  curve bends or joins. Free curves need far fewer control points, chains of
  smoothly joined pieces (such as a crescent side) become one smooth curve
  instead of falling back to a polyline, tangents imposed by neighbouring
  lines and arcs are kept, and tight tolerances are much faster.
- `pkRebuildCurves`: a curve whose rebuild would have more control points
  than the input is left unchanged: the command keeps it, also with
  `DeleteInput=Yes`, and reports it; the component outputs it as it is.
  Lines, arcs and circles are always rebuilt.

## [0.1.0] - 2026-11-28

First release of Pocket Knife by extrdd: free, open-source commands and
Grasshopper components for Rhino 8, in pure Python. Documentation:
<https://extrdd.com/docs/pocketknife>.

Install from Rhino 8: `_PackageManager`, search **pocketknife**, Install.

### Added

Layers:
- `pkLayerColorFromMaterial`: set each layer color from the diffuse color of
  its material.
- `pkCopyToLayerCopy`: copy or cut objects into a mirrored "Copy" layer
  structure.

Points, boxes and rectangles (also as Grasshopper components):
- `pkInnerPoint`: a point always inside a shape (pole of inaccessibility).
- `pkMinBoundingBox`: minimum-volume oriented bounding box.
- `pkMinBoundingRect`: minimum-area or minimum-perimeter rectangle on XY.
- `pkOrientToMinRect`: rotate objects so their minimum rectangle aligns to X
  or Y.

Curves (also as Grasshopper components):
- `pkCleanCurves`: clean messy curve networks such as Make2D output: no
  duplicates or overlaps, straight joins, merged lines and arcs.
- `pkClipCurves`: clip curves with closed masks or hatches, keeping the inside
  or the outside.
- `pkRebuildCurves`: rebuild faceted curves from Revit, SketchUp or Blender into
  lines, true arcs and circles and minimal NURBS, keeping real corners.
- `pkFootprint`: the exact outline of many breps, meshes, SubDs and blocks on a
  plane, with real holes.

Plug-in:
- `pkInfo`: open the documentation and print the version and commands.
- A **Pocket Knife** tab in Grasshopper and light and dark icons for every
  command.

# pkGroupTree Implementation Plan

**Goal:** GH component that splits referenced Rhino objects into one branch
per top group (ungrouped objects alone).

**Spec:** `docs/superpowers/specs/2026-12-02-pkGroupTree-design.md`

## Global constraints

CPython 3.9.10, `from __future__ import annotations`, no numpy, Google
docstrings, ruff clean.

## Task 1: `pocketknife.groups` (pure)

- [ ] Tests in `tests/test_groups.py` for
  `group_components(group_lists: list[list[int]]) -> list[tuple[list[int], int | None]]`:
  - `[[], [], []]` → `[([0], None), ([1], None), ([2], None)]`;
  - nested: `[[1], [1, 2], [1, 2], []]` → `[([0, 1, 2], 1), ([3], None)]`;
  - overlapping chain `[[1], [1, 2], [2]]` → `[([0, 1, 2], 1)]`
    (tie 2 members each → lowest index);
  - main group by members: `[[5], [3, 5], [3, 5], [3, 5]]` → main 5 (4 members);
  - branch order follows first object: `[[], [7], [], [7]]` →
    `[([0], None), ([1, 3], 7), ([2], None)]`;
  - empty input → `[]`.
- [ ] Implement with union-find (moved from `rhinolabel.entities`).
- [ ] Fail, implement, pass, commit.

## Task 2: use it in `rhinolabel.entities`

- [ ] `entities` maps `Attributes.GetGroupList()` (None → `[]`) and calls
  `group_components`; behaviour unchanged. Ruff, pytest, commit.

## Task 3: GH component `grasshopper/pkGroupTree.py`

- [ ] Input `O` (Guid, list). `doc = Rhino.RhinoDoc.ActiveDoc`;
  `doc.Objects.FindId(id)`; skip None / `Guid.Empty` with a warning.
- [ ] Outputs `G`, `I`, `N` as `DataTree[object]` with paths
  `GH_Path(i)`; `N` from `doc.Groups.FindIndex(main).Name`.
- [ ] README section `pkGroupTree` (nickname `pkGroups`); CLAUDE.md row,
  description and checklist; ruff; commit; push.

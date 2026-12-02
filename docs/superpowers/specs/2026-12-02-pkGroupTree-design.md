# pkGroupTree — design

Date: 2026-12-02. Status: approved by the user. Size: small change.

## Intent

A Grasshopper "group handle": objects referenced from Rhino come out as a
tree with one branch per group, so any downstream component (`pkLabel`
included, where a branch is one entity) works per group.

## Goals

- Input: referenced Rhino objects. Output: one branch per group; every
  ungrouped object alone in its own branch. A block instance is one object.
- Nested groups: an object belongs only to its top group.

## Non-goals

- No Rhino command; no automatic update when groups change in Rhino
  (Recompute).
- No hierarchy in the paths: flat `{0}`, `{1}`, ...

## Approaches

- **Chosen:** a GH Script component reading the groups of referenced
  objects through their ids (`Guid` type hint: a `GeometryBase` input loses
  the link to the Rhino object).
- Rejected: a component that selects objects in Rhino itself — breaks the
  usual GH referencing workflow.

## Behaviour

- `O` (Guid, list): ids from a Geometry parameter that references Rhino
  objects. Items with no Rhino object (internal GH geometry, empty id,
  deleted object) are skipped with a warning.
- Objects sharing a group, directly or through other input objects, are
  one branch (connected components). A nested group thus joins its outer
  group; overlapping groups that do not nest are merged (my call: rare, and
  no object is duplicated).
- Branch order: order of each branch's first object in `O`.
- Outputs (same paths): `G` geometry, `I` ids, `N` one group name per
  branch — the group with the most members in that branch (ties: lowest
  group index, my call); null for an ungrouped object.

## Code

- Pure `pocketknife/groups.py`: `group_components(group_lists)` returning
  `(object indices, main group index or None)` per branch; pytest.
- `rhinolabel.entities` (pkAutoLabel) uses it, so both give the same groups.
- `grasshopper/pkGroupTree.py` + README section.

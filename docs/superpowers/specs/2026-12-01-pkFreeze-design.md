# pkFreeze — design

Date: 2026-12-01. Status: draft, waiting for the user's approval.

## Intent

Restore points. Before a risky change, the user freezes the model: a copy
of the current state is written next to the working file, and Rhino stays on
the working file, with its name. If the change goes wrong, the user opens or
imports the freeze and takes back what is needed by hand. Rhino's
`IncrementalSave` does not fit: it moves the open document to the new name.

## Goals, non-goals, anti-goals

- Goal: one command, one keystroke in the common case, the copy holds what is
  on screen (unsaved changes included).
- Non-goal: a restore command (user's choice: start with manual recovery;
  add it later if needed). No notes per freeze, no GH component.
- Anti-goal: changing the open document's path or name, or overwriting an
  earlier freeze.

## Approaches

- **Chosen:** write the in-memory document to a new file
  (`RhinoDoc.WriteFile` with `UpdateDocumentPath = False`). Captures unsaved
  changes and leaves the working file untouched. User's choice.
- Save then copy the `.3dm`: byte-identical copy, but every freeze also saves
  the working file. Kept as an option instead (`SaveCurrent=Yes`, user's
  request).
- Copy the file on disk without saving: freezes the last save, not what is
  on screen. Rejected.

## Behavior

```
pkFreeze  Name=Number  SaveCurrent=No    (press Enter to freeze)
```

- Working file `D:\city\vice-city-3d-model.3dm` → freezes in
  `D:\city\vice-city-3d-model_freeze\` (created when missing; my call: keeps
  the project folder clean).
- `Name=Number`: `vice-city-3d-model_001.3dm`; the next number is the
  highest existing one + 1 (gaps from deleted freezes are not reused), three
  digits, more when past 999.
- `Name=Date`: `vice-city-3d-model_yymmdd.3dm`; a second freeze the same day
  gets `_yymmdd_2`, then `_3`.
- `SaveCurrent=No` (default, my call): the working file is not saved.
  `SaveCurrent=Yes`: after the freeze is written, the working file is saved
  as with `Save` (freeze first: the copy exists before the working file is
  touched).
- Options are remembered (`sc.sticky`). Prints the path of the freeze.
- A document never saved (no path): error "Save the file first.", nothing
  written. A failed write: error, and the working file is not saved.

## Parts

- `src/pocketknife/freeze.py` (pure, pytest):
  `freeze_name(stem, existing, mode, today) -> str` (file name for the next
  freeze, given the names already in the folder) and
  `freeze_folder(work_path) -> str`.
- `sandbox/pkFreeze.py`: options, folder creation, `WriteFile`, optional
  save.

## Left to the builder

- `FileWriteOptions` so the copy matches a normal save (Rhino 8 format,
  preview image, render meshes and history as the document has them),
  checked in Rhino.

## Rhino test checklist

1. Unsaved changes, `pkFreeze`: the freeze holds them, the title bar still
   shows the working name, the document is still marked modified.
2. Three freezes `Number`: `_001`, `_002`, `_003`; delete `_002`, freeze:
   `_004`.
3. Two freezes `Date` the same day: `_yymmdd`, `_yymmdd_2`.
4. `SaveCurrent=Yes`: freeze written and working file saved.
5. A new, never saved document: error, nothing written.
6. Open a freeze: same content, same layers, materials and blocks.

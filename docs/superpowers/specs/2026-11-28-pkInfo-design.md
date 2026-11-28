# pkInfo — design

Date: 2026-11-28. Status: approved by the user (proposal in chat; doc URL
given).

## Intent

A command that sends the user to the plug-in documentation on the author's
site, and says which Pocket Knife is installed. Ships in 0.1.0.

## Behavior

- Opens `https://extrdd.com/docs/pocketknife` in the default browser.
- Prints on the command line:

  ```
  Pocket Knife 0.1.0 by extrdd
  Docs: https://extrdd.com/docs/pocketknife
  Commands: pkCleanCurves, pkClipCurves, ...
  ```

  The commands are the loaded commands whose name starts with `pk` and an
  upper-case letter, sorted. No prompts, no options, no Grasshopper component.

## Approaches

- **Chosen:** browser + command line text. Smallest thing that does the job,
  works on Windows and Mac.
- A dialog (Eto) with the same text and a link: more code to test in Rhino for
  no gain. Rejected.

## Parts

- `src/pocketknife/info.py` (pure): `DOCS_URL`, `AUTHOR`,
  `info_lines(version, command_names) -> list[str]`. Tested.
- `commands/pkInfo.py`: reads `pocketknife.__version__` and
  `Rhino.Commands.Command.GetCommandNames(True, True)` (English names of loaded
  commands), prints the lines, opens the page with `webbrowser.open`.
- `tools/build_project.py` `URL` stays equal to `DOCS_URL` (my call: a comment
  ties them, no import across the Rhino build script).

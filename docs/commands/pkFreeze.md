# pkFreeze

Writes a restore point of the open model and stays on the working file: the copy holds what is on screen, unsaved changes included, and Rhino keeps the working file's name and path. Freezes go to a `<name>_freeze` folder next to the working file. To go back, open or import a freeze and take what you need.

| Option | Effect |
|---|---|
| `Name=Number` | `<name>_001.3dm`, `_002`… The next number is the highest one plus one: numbers of deleted freezes are not reused (default). |
| `Name=Date` | `<name>_yymmdd.3dm`; a second freeze the same day gets `_2`, then `_3`. |
| `SaveCurrent=No` | The working file is not saved (default). |
| `SaveCurrent=Yes` | After the freeze is written, the working file is saved too. |

## Notes

Press Enter to freeze with the current options; they are remembered. An earlier freeze is never overwritten. A file that was never saved has no folder for its freezes: save it first. If the freeze cannot be written, the working file is not saved.

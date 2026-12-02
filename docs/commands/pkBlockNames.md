# pkBlockNames

Shows the definition name of every visible block instance as a dot, at the centre of the instance, so a plan full of similar blocks reads at a glance. Nothing is added to the model: there is nothing to select, delete or export by mistake. Run it and press Enter to switch it on; run it and press Enter again to switch it off.

| Option | Effect |
|---|---|
| `Show=On` | Shows the names (offered when they are off). |
| `Show=Off` | Hides the names (offered when they are on). |
| `Color=Black` | Black dots with white text (default). |
| `Color=ByDefinition` | Each block definition gets its own colour, the same in every file and session; the text is black or white, whichever reads better. |

## Notes

The dots follow the model while you work: move, copy, delete, undo, hide, layer on/off, rename or redefine a block. Hidden instances and instances on hidden layers show no dot. Nested blocks show only the outer name. Dots are drawn in model viewports, not in layouts. The names stay on until switched off or until Rhino closes, also when another file is opened. On very large plans, dots outside the view cost nothing; with thousands of dots on screen at once, drawing them takes most of the frame time.

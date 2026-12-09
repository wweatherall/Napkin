### H405 — A board's history: see its steps and roll through them (T312), design first

Author: Claude (integrator) | Date: 2026-12-09 | Status: open | For: medium

Item: T312
Kind: design (proposal + mock-up; no build)
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: William's feedback `2026-12-08 204745` ("It would be cool if the board history in properties allowed you
to move through the history. It should be fairly possible in FreeCAD"). William, 2026-12-09: "it's not exactly like
FreeCAD's to my knowledge but in FreeCAD you can usually see the history and roll through it"; design job first. A
per-object undo tree is a later item (T323). Today viewport/property_panel.gd shows a board's properties; each board is a
PartDesign Body whose features (Pad, Pocket, Fillet...) have a Tip.

Touches: docs/proposals/T312-board-history.md (new), probes/H405-board-history.py (new)

Request: probe FreeCAD (`tools/freecad_probe.py`): list a board's features in order, move the Tip back and forward,
what the shape is at each step, what saving does with the Tip moved, how Napkin's journal (ops) maps to features.
Then write `docs/proposals/T312-board-history.md`: where the history shows (Properties), what each step is called (in
William's terms, not FreeCAD's), how you roll through it (a slider, arrows, clicking a step), what you see (the board
at that step, later steps ghosted), what happens if you edit at an earlier step (and how that leads to T323), what is
saved; a mock-up (ASCII or an image) for William; questions for him. Don't build it. Checks: none (G15).

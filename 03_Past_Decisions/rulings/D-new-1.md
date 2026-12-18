# D-new-1 — Shop drawing on Letter by default; Tabloid, A4 or A3 picked under Export, remembered.

Status: Active | Subject: Output | Principles: G02 | Date: 2026-12-18
Replaces / replaced by: Replaces D01's A3 and fixed 1:10
Where in the code: worker/drawing.py; viewport/menus.gd (DRAWING_PAPERS), ui.gd, main.gd

Shop drawing on Letter by default; Tabloid, A4 or A3 picked under Export, remembered. The views take the largest standard scale (1:1 to 1:1000) that keeps them, their dimensions and the part cards on the sheet; part cards wrap to a second row rather than go below 26 mm wide, with part names cut to the card; a cut list too long for the sheet shows the rows that fit and points at the CSV. Third-angle and the cut list grouping stay as D01.

Why: William, 2026-12-18: no A3 printer, and a fixed 1:10 put a tall model's part cards off the sheet (T278).

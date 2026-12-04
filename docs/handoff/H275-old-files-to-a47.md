### H275 — A47 step 3: the one-time updater brings old files to the new layout

Author: Claude (integrator) | Date: 2026-12-02 | Status: queued (after H274) | For: medium

Covers: T183 (step 3 of 3, completes it)

References: A47 (William, 2026-12-02: question 4 of H270's report, yes); A43 (the one-time updater), A38 (the floor
copy), A36 (FreeCAD edits kept beside the journal). docs/proposals/T183-placements.md "Can the one-time updater (A43)
convert old files?" (both ways, and what can't be converted safely). probes/H270-placement-inventory/old_file.py
(rebuilds William's file from its journal and compares).

Reading path: worker/update_old_files.py and worker/test_update_old_files.py (their fixtures); worker/journal_file.py;
worker/replay.py; the A38 floor copy (`NapkinFloor.FCStd`).

Touches: worker/update_old_files.py, worker/test_update_old_files.py, tests/ (a fixture of an old-layout file with a
floor copy and one with a placement-reading expression), probes/H270-placement-inventory/.

Request:
1. A file whose journal is the whole model is rebuilt from its journal with the A47 worker (every op refers to world
   geometry, so the boards come out the same).
2. A file with a floor copy or kept FreeCAD edits is converted in place, as the report's second way says (each board's
   drawing to zero under its Placement, definitions at zero, fit corners and target points into the new frames, each
   array's start onto its position, assemblies onto their zero member).
3. Any expression that reads a placement value as a number (e.g. `Board.Placement.Base.z + 300 mm`) is listed for
   William and left as it is: never guessed.
4. Before and after, every board's world box is the same; the updater says which way it took and lists the
   expressions.

Checks: the updater's tests with new fixtures for both ways and for a listed expression; `old_file.py` on William's
`04_Napkin_Drawings/Array example.FCStd` (on a copy) gives the same boxes; full feature suite passes.

Result line: which way each fixture took; the boxes compared; what the list shows.

Brief effort: files_read=5 questions=1 revisions=0 full=false
Kind: feature

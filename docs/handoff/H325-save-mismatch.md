### H325 — Why a save's self-check saw a board move: "Extrude001's bounding box moved"

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: medium

Item: T257

References: G09 (never lose work), H281 (self-checking saves: worker/save_check.py), H322's digest.

Today: one report, in the app's user://mismatches.jsonl (~/Library/Application Support/Godot/app_userdata/Napkin/):
{"kind":"save","differences":["Extrude001's bounding box moved"],"model":".../04_Napkin_Drawings/morror array
holes.FCStd","rev":15,"app_commit":"72e3ab68-dirty"}. The save check reopens the saved file and compares each
shaped object's volume and box with what the live document had at the save; a moved box means the saved file
rebuilds differently from what William saw.

Reading path: worker/CLAUDE.md "Sync, undo, saving" and save_check.py; worker/save_check.py; worker/serve.py (when
the snapshot is taken); the model's journal (doc.Meta NapkinJournal) in a COPY of William's file.

Touches: worker/save_check.py, worker/test_save_check.py, probes/H325-save-mismatch/ (new), and the
worker file holding the cause if you find one (name it in your response; P73).

Request:
1. Work on a copy of 04_Napkin_Drawings/'morror array holes.FCStd' in scratch/ (never the original). Replay its
   journal to rev 15, save, reopen, and find Extrude001: which board, which feature, and how its box differs.
2. Say whether it is a real difference (the reopened file rebuilds the board elsewhere: a bug that could lose or move
   work) or a false alarm (an unplaced shape, a link's local frame, a tolerance). Fix the cause; if it's the check,
   make the check compare placed world boxes.
3. A test that reproduces it before the fix and passes after.

Checks: the new test; the save-check feature tests; gate passes.

Result line: real or false alarm, and the one-sentence cause.

Kind: bug

### Response (Gemini)

- Branch: `gemini/h325-save-mismatch`
- Commit: `e86ed7c0` (fix, test, probe) + handoff response
- Board & feature: `b9_0f8bbe5c7582b302b2d29cf10c1fcb1c` (`Board001` / `Instance007` "Board 9", `r = 130 mm`, `h = 310 mm`, created by `nb2_48dc933cf4d5feecfe73b22626eee201` on `r2_d1c5bb582d0ad4474eac9f9353d868d4`). At `72e3ab68` the feature was `Extrude001` (`Part::Extrusion`); on current `main` (post-H316) it is `Board001` (`PartDesign::Body`) / `Pad001` (`PartDesign::Pad`).
- How its box differed: exact BRep / reopened box is `[-130.0, -130.0, 0.0, 130.0, 130.0, 310.0]`; after `Session.export()` (`worker/export.py` calling `.tessellate(0.1)` on `model.world_shape(obj)` without copying when the parent placement is identity), the live shape's `BoundBox` read the cached `0.1 mm`-deflection triangulation `[-130.0, -129.95959366010618, 0.0, 130.0, 129.95959366010612, 310.0]` (`0.0404 mm` Y shrinkage, `> BOX_TOLERANCE_MM = 1e-3`).
- Fix: `worker/save_check.py` `summarize(doc)` now clears cached triangulation on a copy (`clean = sh.copy(); clean.cleaned()`) before reading `BoundBox` so live and reopened summaries both measure exact BRep bounds. Added `probes/H325-save-mismatch/repro.py` and a curved-board test in `worker/test_save_check.py`.
- Checks: `tools/RUN_ONE_TEST.sh worker/test_save_check.py` (`17 passed, 0 failed`), `tools/TEST_BEFORE_MERGING.sh` (`GATE PASS`, `QUICK 650 passed, 0 failed in 39.4 s`, all 33 feature suites in `704 s`, `723 s` total).

Result: false alarm — `export.py`'s `.tessellate(0.1)` left a `0.1 mm`-deflection triangulation cached on the live shape, shrinking its `BoundBox` by `0.0404 mm` relative to the reopened untessellated BRep; probe `probes/H325-save-mismatch/`.


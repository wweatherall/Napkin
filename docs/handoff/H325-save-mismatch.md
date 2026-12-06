### H325 — Why a save's self-check saw a board move: "Extrude001's bounding box moved"

Author: Claude (integrator) | Date: 2026-12-06 | Status: open | For: medium

Item: T257

References: G09 (never lose work), H281 (self-checking saves: worker/save_check.py), H322's digest.

Today: one report, in the app's user://mismatches.jsonl (~/Library/Application Support/Godot/app_userdata/Napkin/):
{"kind":"save","differences":["Extrude001's bounding box moved"],"model":".../04_Napkin_Drawings/morror array
holes.FCStd","rev":15,"app_commit":"72e3ab68-dirty"}. The save check reopens the saved file and compares each
shaped object's volume and box with what the live document had at the save; a moved box means the saved file
rebuilds differently from what William saw.

Reading path: worker/CLAUDE.md "Sync, undo, saving" and save_check.py; worker/save_check.py; worker/serve.py (when
the snapshot is taken); the model's journal (doc.Meta NapkinJournal) in a COPY of William's file.

Touches: worker/save_check.py, worker/test_save_check.py (new), probes/H325-save-mismatch/ (new), and the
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

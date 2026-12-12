### H503 — Polar rows: Delete and Make Unique work on every board of the row

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: medium

Kind: bug
Bake-off (William, 2026-12-12: "let's compare some models on that job"): run at once as `job.py bakeoff H503 claude:opus codex:gpt-6.2-astra`, ahead of H507 (William). No longer waits for H497: both touch board_kinds.py (different tables); whichever merges second takes the other's rows.
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: T343; H494 and H495 follow-ups (both found it, before and after their jobs); `docs/proposals/worker-kinds.md`
(`DELETE_PLANS`, `UNIQUE_PLANS`); probes/H495-compare-commits/delete_cases.py; G04, G09, G10.

Reading path: `worker/board_kinds.py` (`ROW_ANSWERS` polar and polar_link, `DELETE_PLANS`, `UNIQUE_PLANS`) →
`worker/rows.py` `delete_draft_member` → `worker/deletion.py` `_delete_station` and `worker/move.py` `_unique_draft_station` /
`_unique_linear_station` → probes/H495-compare-commits/delete_cases.py (how to build the failing cases).

Touches: worker/rows.py, worker/board_kinds.py, worker/deletion.py, worker/move.py, worker/test_board_kinds.py, worker/scenario

Request:
1. Deleting, or making unique, the first board of either polar kind (PartDesign::PolarPattern and Draft Polar Link
   Array) while copies remain works, instead of raising a raw AttributeError (no attribute 'PointObject').
   `delete_draft_member` treats every row that isn't linear or ortho as a point row; let it ask the row's kind
   (`ROW_ANSWERS`), so a kind added later can't fall into the wrong branch silently.
2. In a PartDesign::PolarPattern row (Rotate, copy, count 3 or 4, divide, 90 degrees), deleting a later copy leaves
   the other boards where they were and no extra board; Make Unique on a later copy leaves the new board exactly
   where the copy was, the rest in their slots, and no board added. Give `polar_station` its own plans in
   `DELETE_PLANS` and `UNIQUE_PLANS` if it needs them, like the linear one (G04: what stays a copy keeps following).
3. Add scenario steps for both kinds: delete and make unique on the first, a middle and the last copy. No scenario
   covers a polar copy today, which is how this went unseen.

FreeCAD first: a PolarPattern's Occurrences and Angle, and Draft's own polar array properties, say where the copies go;
reduce the count and move the rest the way FreeCAD would, rather than rebuilding the row.

What can fail:
- Undo after each delete and make-unique gives back the row as it was (the history test that checks undo against a
  freshly built model, for these new steps).
- Save, reopen: the boards are where they were before reopening (scenario's reopen check).
- The other kinds are unchanged: run probes/H495-compare-commits against the claiming commit for linear, ortho,
  point and linked rows; only the polar cases may differ.

Result line: the polar cases in delete_cases.py, failing before and passing after; scenario steps added.

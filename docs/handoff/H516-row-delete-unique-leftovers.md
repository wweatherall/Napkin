### H516 — Rows: the Delete, Make Unique and fit bugs the worker-kinds comparisons found

Author: opus-integrator | Date: 2026-12-12 | Status: open | For: medium

Kind: bug
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: H503 (polar rows, its follow-ups and `probes/H503-polar-rows/`), H496 (fit follow-up), H495
(`probes/H495-compare-commits/`); `docs/proposals/worker-kinds.md` (`DELETE_PLANS`, `UNIQUE_PLANS`, `RowAnswers.drop`
and `vacate`); G04, G09, G10. All were there before the migration; its before/after comparisons exposed them.

Reading path: `probes/H503-polar-rows/README.md` (how to rerun with `ROWS=linear,ortho,two-board`) →
`worker/board_kinds.py` (`ROW_ANSWERS`, `DELETE_PLANS`, `UNIQUE_PLANS`) → `worker/rows.py` (`_drop_linear_member`,
`_drop_draft_member`, `_remove_linear_slot`) → `worker/move.py` (unique paths) → `worker/plane_fit.py`.

Touches: worker/rows.py, worker/board_kinds.py, worker/move.py, worker/deletion.py, worker/plane_fit.py, worker/push.py,
worker/test_board_kinds.py, worker/test_undo_untouched.py, worker/test_scenario.py, worker/scenario, probes/H503-polar-rows/

Request (each with a case in `probes/H503-polar-rows/row_positions.py` or `after_edits.py`, wrong before, right after):
1. Deleting a middle copy of a linear /N row leaves the others where they were. FreeCAD ignores `Spacings` in
   `Extent` mode, so the row spreads out again; H503 fixed the same thing for PolarPattern by switching to `Spacing`.
2. Deleting the first board of a linear or ortho row leaves an outside cut on another copy where it was.
3. Make Unique on every board of a linear or ortho row at once works (today: "unknown body 'b2'").
4. In a two-board ortho row, deleting one board of the first station leaves the other board of that station (H503 did
   this for the component's polar row; G09).
5. Detaching a PolarPattern copy reduces `Occurrences` and leaves no extra board (H503 expected the extra board from
   reading the code; confirm first).
6. Fitting a board of a linear or polar row to another board works, or is refused in plain words (G10); today it is
   "ValueError: Could not make a solid for this fit" (`feature_cases.py`, "it fitted").
7. A cut or pull on one copy of a PolarPattern lands on that copy, and its reported shape shows it (push.py treats only
   the LinearPattern as a pattern).
Any of these that turns out to be large: say so and leave it as a follow-up rather than stretch the job.

FreeCAD first: change the pattern's own properties (Occurrences, Mode, Spacings, Offset) as H503 did, rather than
rebuilding the row.

What can fail:
- Undo after each edit gives back the row as it was; save and reopen keeps every board in place (row_positions.py
  checks all three).
- Other kinds unchanged: rerun `probes/H495-compare-commits` against the claiming commit; only these cases may differ.
- Scenario steps for each fixed case, so they stay fixed.

Result line: each case, wrong before and right after (or why left), and the comparison for the other kinds.

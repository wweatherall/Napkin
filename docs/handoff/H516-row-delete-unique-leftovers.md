### H516 — Rows: the Delete, Make Unique and fit bugs the worker-kinds comparisons found

Author: opus-integrator | Date: 2026-12-12 | Status: answered | For: medium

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

Response — codex-coder, 2026-12-12:

Branch `codex/h516-row-delete-unique-leftovers`, tested commit `5c9bdf80` against claim `878814f1`.

1. A middle delete in a linear /3 row moved survivors in Extent mode. The same delete now leaves the three native
   solids at X = 200, 300 and 350 mm. The pattern uses Spacing with a 100 mm gap over the deleted copy.
2. After deleting the source of a linear or ortho row, the edited copy used to return to its original 9,600 mm³.
   Rebasing the outside edit with the host keeps the cut at 9,420 mm³ and the pull at 9,780 mm³ in their original positions.
3. Whole-row Make Unique used to stop at “unknown body 'b2'”. All four boards now become independent in place,
   in either selection order, for both linear and ortho rows.
4. Deleting the source in a two-board ortho row used to drop its partner. The partner and every later board now stay
   in place. Napkin records the individual removal in the station data of the shared Draft array, as H503 did.
5. Detach from a PolarPattern is reproduced and deferred. Four pattern occurrences remain, the detached link has
   four native solids, an extra `b_4` appears, and two later boards move.
6. Fitting from either native pattern used to fail with “Could not make a solid for this fit”. It now asks the user
   to make the row copy unique first. Fitting a separate board to a pattern copy still works in the comparison cases.
7. A PolarPattern outside cut or pull now uses a native feature after the pattern. The picked solid alone changes,
   and its reported shape keeps the edit after the source is deleted and the file is reopened.

The clean quick gate passed 1,286 viewport checks and all selected feature suites, including 2,809 scenario checks.
The placement probe passed all 160 cases, and eight H516 outside-edit and fit probes passed. In a separate check,
undoing just the source deletion retained the pre-existing cut or pull in all six combinations.

H495 compared 234 delete and 500 feature cases plus the draft array suite. Native differences were confined to 33
source/partner deletion cases in linear or ortho rows and 26 cases covering outside PolarPattern edits or the fit refusal.
The draft array suite matched in all 29 recorded calls. The existing mirror placement failures in the H503 probe
reproduced on both commits.

Changed from the brief: `worker/model.py` now reads linear gaps according to the native pattern mode; the shared reader
must agree with FreeCAD when a saved pattern carries stale Spacings in Extent mode.

Changed from the brief: `worker/CLAUDE.md` records native outside pushes on PolarPattern and the feature-target method name;
the guide described the worker path this job changed.

Behaviour choices: refuse a fit from a LinearPattern or PolarPattern copy with a Make Unique instruction; G10 and I34.

Follow-up: make PolarPattern detach link to a live single-board definition. Reducing Occurrences alone still leaves
the detached link pointing at a multi-solid Body. Preserve the copy's angle, outside edits and live stock relationship
when handing a slot over to that link (G04).

Result: 5c9bdf80; clean quick gate, placement/undo/reopen probes and H495 comparison; six row cases fixed and PolarPattern detach reproduced for follow-up

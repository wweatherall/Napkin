### H496 — Worker kinds, column 6: push, fillet and plane fit ask where a feature goes

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: large

Kind: refactor
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); H481 (`docs/proposals/worker-kinds.md`: the column table, "Order of jobs", the
pilot); architecture review 2026-12-11 Part 1 item 3; T267 (`BoardRef`); G04, G14.

Reading path: `docs/proposals/worker-kinds.md` (this column's row and the pilot section) → `worker/board_kinds.py` (`ROW_ANSWERS`, `BoardRef`) →
`worker/test_board_kinds.py` → the call sites (`grep -n "SSRole\|SSArrayKind\|row_kind(\|TypeId ==" <files>`).

Touches: worker/board_kinds.py, worker/push.py, worker/fillet.py, worker/plane_fit.py, worker/test_board_kinds.py

Request:
1. The kind tests left in push.py, fillet.py and plane_fit.py ask `BoardRef.inside_target` / `outside_*` instead.
2. Behaviour stays the same; the count of kind tests in each file changed goes down, and the response gives it.

What can fail:
- Every scenario in the files changed and the six recorded suites match the claiming commit (run the affected
  scenarios under `--deep`).
- A kind without an answer to this column fails in `test_board_kinds.py`, not silently in a model.

Result line: kind tests in the files changed, before and after.

## Response (claude, claude/h496-kinds-col6-feature-target, 1ff9e991), 2026-12-11
1. `FEATURE_ANSWERS` in `board_kinds.py` has one entry per board kind, read through `BoardRef.features`: whether an inside feature goes before the row's pattern, where an outside feature goes, and whether the board's own Placement can drive an expression. `inside_target`, `outside_mode` and push.py use it. `ROW_ANSWERS` gains `piece_stacks` (a separate piece outside a linear row stays its own Body; elsewhere it joins the stack).
2. plane_fit.py's own copies of "which Body and where" and "world to its frame" are gone: they ask `BoardRef.placed_definition` and `definition_frame`, and `edit_frame` is built on the same one.
3. Small shared questions replace repeated role tests: `is_board`, `is_kept_source`, `is_component`, `outside_pieces`.

Verified, with every object property read after each push, new board, resize, fillet, chamfer, fit and move:
- `feature_cases.py` (new): cuts, pulls, separate pieces, fillets, chamfers and fits on all eight board kinds, inside and outside. 1,038 calls, the same as 9dd99218, refusals included. With `piece_stacks` planted wrong for the linear row it reports DIFFERENT.
- `test_native`, `test_partdesign_bodies`, `test_update_old_files`, `test_draft_arrays` and `test_combos`: same.
- Full scenario `--deep`: 2,645 passed, 0 failed on both, 9,027 calls each. The dumps differ in random IDs and some sketch geometry, and 9dd99218 compared with itself differs in those same properties, so I count it as run-to-run variation. I did not trace the sketch geometry part.
- Six recorded suites: a run on 9dd99218's worker files and a run on this branch give the same boards and statuses. Mirror and Move still differ from the checked-in references on both, as H493 to H495 found.
- `test_board_kinds.py`: 151 checks, up from 129. A kind missing from the table raises, and an entry missing an answer can't be made.
- Quick test passed on 1ff9e991.

Changed from the brief: fillet.py is unchanged, its count stays 14; all 14 ask for a feature's or a surface's type (Fillet, Chamfer, plane), none asks a board's kind, and it already uses `edit_frame`.
Changed from the brief: the tests left in push.py (17) and plane_fit.py (13) are feature, sketch and geometry types, apart from lines that write a role; board_kinds.py rises by 1 because the answers live there.
Changed from the brief: Touches; also worker/CLAUDE.md and docs/proposals/worker-kinds.md (they describe `BoardRef` and each column's state), and probes/H495-compare-commits with its row in probes/README.md (feature cases, and a separate TESTDIR per side: test_combos.py writes to a fixed folder, so two runs side by side broke each other).
Behaviour choices: an outside frame counts as a component by its role (`is_component`), where push.py tested for App::Part; no case or scenario differs; C06.
Follow-up: fitting a board of a linear or polar row to another board is refused with "ValueError: Could not make a solid for this fit", before and after this job. G10 wants a plain reason, or the fit should work. `feature_cases.py` has the cases ("it fitted").
Result: 1ff9e991; quick test passed, 1,038 feature calls on eight board kinds same as 9dd99218, 2,645 deep checks and six recorded suites match it; kind tests before → after: push.py 29 → 17, plane_fit.py 19 → 13, fillet.py 14 → 14 (none about boards), board_kinds.py 33 → 34

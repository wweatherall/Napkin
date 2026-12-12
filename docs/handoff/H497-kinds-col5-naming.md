### H497 — Worker kinds, column 5: naming, Properties, export and visibility ask how a board is shown

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: large

Kind: refactor
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); H481 (`docs/proposals/worker-kinds.md`: the column table, "Order of jobs", the
pilot); architecture review 2026-12-11 Part 1 item 3; T267 (`BoardRef`); G04, G14.

Reading path: `docs/proposals/worker-kinds.md` (this column's row and the pilot section) → `worker/board_kinds.py` (`ROW_ANSWERS`, `BoardRef`) →
`worker/test_board_kinds.py` → the call sites (`grep -n "SSRole\|SSArrayKind\|row_kind(\|TypeId ==" <files>`).

Touches: worker/board_kinds.py, worker/naming.py, worker/object_properties.py, worker/export.py, worker/visibility.py, worker/test_board_kinds.py

Request:
1. Labels, the Properties panel, bodies.json and visibility ask the kind. Many files: split by file if another job holds
   one of them (P63).
2. Behaviour stays the same; the count of kind tests in each file changed goes down, and the response gives it.

What can fail:
- Every scenario in the files changed and the six recorded suites match the claiming commit (run the affected
  scenarios under `--deep`).
- A kind without an answer to this column fails in `test_board_kinds.py`, not silently in a model.

Result line: kind tests in the files changed, before and after.

## Response (claude, claude/h497-kinds-col5-naming, b5f7f0c8), 2026-12-12
1. `SHOWN_ANSWERS` in `board_kinds.py` has one entry per board kind, read through `BoardRef.shown`: whether Properties turns the board by its own angles, and whether it can be shown at an earlier step. `ROW_ANSWERS` gains four answers: what a row's default label is made from (`named_after`), which `PanelValues` method lists it (`panel`), which typed properties re-space it (`typed`), and which the panel edits while FreeCAD locks them (`unlocked`). `RowAnswers.is_link_array` follows from two older answers.
2. `PanelValues.array`, one method with a branch per row kind, is now four methods and two shared helpers.
3. Role tests became shared questions: `is_assembly`, `is_definition`, `is_row_host`, `is_outside_feature`, beside H496's.

Verified against the claiming commit, f33ab73d:
- `shown_cases.py` (new): 65 models covering all eight board kinds and all six row kinds, the legacy row included. Each gives its panels, breadcrumbs, drawing page sources, Visibility and ghosts, as made and after hiding, renaming, stepping back, turning and typing into each panel field. 1,761 answers and 1,696 edits with every object property: the same. f33ab73d compared with itself is also the same, after I masked memory addresses and random IDs and sorted the panel's object list, whose order varies between runs. A commit with two polar answers planted wrong reports DIFFERENT.
- `test_properties`, `test_draft_arrays` and `test_partdesign_bodies`: same test totals, and the same objects after each property edit, rename, hide and step-back they make.
- Full scenario `--deep` on this branch: 2,770 passed, 0 failed. I did not compare its objects with the old code's.
- Six recorded suites: a run on f33ab73d and a run on this branch give the same boards and statuses. Mirror and Move differ from the checked-in references on both, as H493 to H496 found.
- `test_board_kinds.py`: 204 checks, up from 151 at H496. A kind missing from the new table raises, and an entry missing an answer can't be made.
- Quick test passed on b5f7f0c8.

Changed from the brief: the kind tests left in the four files ask for a feature's, sketch's, drawing's or container's type, not which kind of board or row it is; board_kinds.py rises by 3 because the answers live there.
Changed from the brief: Touches; also worker/model.py and worker/board_steps.py (one line each: they asked the same "can it step back?" question), worker/rows.py (`respace_linear_row`, so both typed-value methods are called alike), worker/CLAUDE.md and docs/proposals/worker-kinds.md (they describe the table), and probes/H495-compare-commits with its row in probes/README.md (the cases, and compare.py now compares printed CASE lines).
Behaviour choices: a typed polar Angle no longer checks that the row has `SSStepAngle`; every place that makes a polar row has set it since H371, and no case differs; C03.
Follow-up: rows of one kind are named differently from another in Properties, before and after this job: a linear row is "Array of 4 Rectangular board", a polar row "b polar row" and a component's row "b row", because `row_name` doesn't recognise those default labels. `named_after` is where to fix it.
For the integrator: worker/export.py is also in H507's Touches; my change there is the import line, one line in `ghost_mesh_file` and the loop in `drawing_sources`.
Result: b5f7f0c8; quick test passed, 1,761 panel/name/visibility answers on every board and row kind same as f33ab73d, 2,770 deep checks pass, six recorded suites match it; kind tests before → after: naming.py 19 → 6, object_properties.py 35 → 24, export.py 11 → 8, visibility.py 8 → 1, board_kinds.py 37 → 40

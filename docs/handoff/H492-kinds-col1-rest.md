### H492 — Worker kinds, column 1 elsewhere: rows, assemblies and the model ask how a board moves

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: large

Kind: refactor
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); H481 (`docs/proposals/worker-kinds.md`: the column table, "Order of jobs", the
pilot); architecture review 2026-12-11 Part 1 item 3; T267 (`BoardRef`); G04, G14.

Reading path: `docs/proposals/worker-kinds.md` (this column's row and the pilot section) → `worker/board_kinds.py` (`ROW_ANSWERS`, `BoardRef`) →
`worker/test_board_kinds.py` → the call sites (`grep -n "SSRole\|SSArrayKind\|row_kind(\|TypeId ==" <files>`).

Touches: worker/board_kinds.py, worker/rows.py, worker/assembly.py, worker/model.py, worker/test_board_kinds.py

Request:
1. Do what the pilot did in move.py in rows.py, assembly.py and model.py: the rest of the "moves" sites. Extend the
   answers in `board_kinds.py` where a site needs one the pilot didn't give.
2. Behaviour stays the same; the count of kind tests in each file changed goes down, and the response gives it.

What can fail:
- Every scenario in the files changed and the six recorded suites match the claiming commit (run the affected
  scenarios under `--deep`).
- A kind without an answer to this column fails in `test_board_kinds.py`, not silently in a model.

Result line: kind tests in the files changed, before and after.

Response — claude (opus-coder, claude-ash-1211-172239), 2026-12-11:
Branch claude/h492-kinds-col1-rest, code at 745f60bd.

- `board_kinds.ROW_ANSWERS` now answers all of column 1. Beside the pilot's `native` and `point_stations`: `station`
  (its stations' board kind; `board_kind` reads it), `on_host` (a PartDesign row whose host Body carries its placement:
  `row_host`, `linear_row_of`, `ArrayMember`), `position_on_host` (`row_position`/`set_row_position`/`row_term`),
  `count_property` (Occurrences / NumberX / NumberPolar / Count; None = the station points), `step` (pattern /
  interval / spacing / turn / holder), `ghosts` (deleted / empty_slots / moved_or_deleted / holder),
  `off_axis` (the Model method that turns it into a point row first), `nudges_along`, `recount` (the Model method
  that changes its count). Every answer is a required keyword argument of `RowAnswers`, so an entry can't leave one
  out. Also new: `is_row(obj)`, and `is_native_row` now reads the table.
- rows.py: row position/term, `_bind_external_to_draft_row`, the off-axis move, the point-drop on detach (the pilot's
  answer), ghost slots and `arrays_of`-style row tests ask. `_draft_array_number` was one 185-line if/else by kind:
  it is now `_recount_linear/_ortho/_polar/_polar_link/_point`, picked by `recount` (bodies moved unchanged).
- model.py: `draft_active_slots`, `draft_slot_local_placement`, `row_total_count`, `row_spacing_obj`, `row_step`,
  `row_span`, `bodies`, `assemblies`, `row_sources`, `row_of`, `is_draft_row` ask.
- assembly.py: `arrays_of`, `assembly_members`, `assembly_leaf_members` ask; the `TypeId == "App::Placement"` test
  before `motion_path` is gone (BoardRef already answers "Placement.Base" for a holder).
- test_board_kinds.py 28 -> 83 checks: every row kind has a valid value in every column (station kind known, step
  and ghosts in their lists, count property a name unless stations are points, off_axis/recount real `Model`
  methods, recount iff native), each column's values, a missing column can't be constructed, an unknown kind raises.
  Planted `recount="_recount_orth"`: exactly that check went red.

Verified: quick test (gate pass on 745f60b); every scenario under `--deep` (test_scenario.py --deep: 2639 passed,
0 failed, reload and fresh build equal live at every step); tools/TEST_YOUR_CODE_THOROUGHLY.sh exit 0 (six
recorded suites compared with tests/reference, targeted suites, all feature tests incl. DRAFT ARRAYS 37/0,
PARTDESIGN BODIES 36/0).

Kind tests (the proposal's grep: SSRole ==/getattr, .TypeId, row_kind(, is_native_row(, SSArrayKind, SSKind, comments
excluded): rows.py 32 -> 21, assembly.py 32 -> 26, model.py 30 -> 18; board_kinds.py's own 33 -> 28. (The proposal
counted assembly.py as 30 with a slightly different grep; these before/after use one grep on both commits.) What's left
is other columns: detach (rows.py `detach_draft_member` converting a linear row), delete (`delete_draft_member`),
where a feature goes (model.py `pd_pad`/`pd_pocket` `row_kind(Tip) == "linear"`), group/assembly roles (`SSKind ==
"mirror"`, `SSRole == "assembly"`), feature `TypeId`s, and `add_props(... SSArrayKind=...)` creation lines.

Behaviour choices: a PolarPattern row's `row_position` still reads its own Placement, not its host Body's (it did
before; `row_host` reads the host). Kept as is, and made visible as `position_on_host` (linear only) beside `on_host`
(linear and polar); G03/G18: same behaviour was the brief.
Follow-up: `_recount_point` (was the point branch of `_draft_array_number`) calls `Draft.make_point(p.x, p.y, p.z)`
with `p` undefined, before and after this job: growing a Draft Point row's Number by `array_number` most likely
raises NameError. Left as found (behaviour unchanged); a small fix with a scenario step.
Follow-up: whether a polar row's position should read the host (see Behaviour choices) is a question for whoever
next touches polar rows.
Follow-up: docs/proposals/worker-kinds.md (not in Touches) can mark column 1 done and list the new answers.
Result: 745f60bd; quick gate pass, scenario --deep 2639/0, full check (six recorded suites) pass, test_board_kinds 83/0; kind tests rows 32->21, assembly 32->26, model 30->18 (board_kinds 33->28)

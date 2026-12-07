### H337 — Split the row machinery out of move.py

Author: Claude (integrator) | Date: 2026-12-07 | Status: open | For: claude

Completes: T265

References: A54, A55, A56, A57 (rows), G02. William, 2026-12-07: "do all three" (architecture survey).

Today: worker/move.py is 2,273 lines, the largest worker file. About half is row machinery added by H317, H308 and
H318: `new_array`, `_make_linear_pattern_row`, `_rebuild_linear_spacings`, `nudge_linear_row_member`,
`_remove_linear_slot`, `rebind_outside_through`, `rebind_outside_row`, `convert_linear_to_point`,
`_make_draft_ortho_row`, `_make_draft_component_row`, `_bind_external_to_draft_row`, `_bind_station_to_spacing`,
`convert_ortho_to_point`, `move_draft_station`, `_draft_array_number`, `detach_draft_member`, `delete_draft_member`,
`row_members`, `promote_row_sources`, `empty_row_slots`, `row_slot`, and the row helpers (`row_position`,
`set_row_position`, `row_term`, `row_motion`, `array_follow`).

Reading path: worker/move.py top to bottom; how Model mixes in action classes (worker/model.py, the class list, and
"Auto-discovered" in worker/CLAUDE.md); `python3 tools/dependency_map.py callers worker/move.py:<fn>` for each moved
function.

Touches: worker/move.py, worker/rows.py (new), worker/model.py (registration), worker/CLAUDE.md (module list),
docs/dependency-map.md (the hook regenerates it), tools/test_scope.py or tests/test_coverage.json if the coverage map
names worker/move.py for row tests.

Request: move the row machinery into worker/rows.py as a mixin (`RowActions`) beside `MoveActions`, unchanged in
behaviour: same names, same op handlers (`op_array_number` and the like stay wherever the op table expects them; if
one moves, its contract entry moves with it). Move, copy, detach and Make Unique stay in move.py and call into rows.
No logic edits: a reviewer should see moved blocks, imports and registration only. Regenerate the coverage map
(`python3 tools/test_inventory.py --coverage`) so the row scenario tests map to rows.py.

Checks: the full gate (`GATE_FULL=1`) passes with no change to any recorded reference; `git diff --stat` shows
move.py shrinking by about what rows.py gains.

Result line: move.py and rows.py line counts.

Kind: refactor

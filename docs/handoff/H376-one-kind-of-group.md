### H376 — One kind of group: cuts reach the group you're in, or the boards you selected (I103)

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: large

Item: T301

References: I103 (William, 2026-12-08: one kind of group, his six scenario answers and the notes after them), A52,
A58, I100, I99 (superseded by I103), docs/proposals/T301-grouping-*.md (the three designs he read first), G02, G04, G10.

Today: a group is an `App::DocumentObjectGroup` with `SSRole = assembly` (worker/assembly.py `op_make_assembly`;
its header says why not App::Part). A Push/Pull cut spreads to other boards only inside a group marked
`SSKind = "component"` or a pulled-piece group (`worker/push.py` `_cut_component_boards`, `_component_cut_members`,
~line 1024: the sweep reaches the members it intersects); in a plain assembly it stays on one board (I99, now
superseded). The window knows which group you're inside (`m.context`, `viewport/selection.gd`, entered by double-click,
I82) and what's selected.

Reading path: worker/push.py `_cut_component_boards` and `_component_cut_members` and their callers (~lines 881,
1122); worker/assembly.py `op_make_assembly`, `assembly_members`, `is_pulled_component`, `op_ungroup`;
viewport/tools/push_tool.gd's commit of a cut; viewport/selection.gd (context and selection).

Touches: worker/push.py, worker/assembly.py, worker/protocol_spec.py, docs/protocol.md, worker/serve.py and
viewport/main.gd (PROTOCOL_VERSION), worker/test_op_contracts.py, worker/test_link_composite.py,
viewport/tools/push_tool.gd, viewport/selection.gd, worker/scenario/99_groups.py (new), viewport/tests/quick/groups.gd (new),
viewport/tests/quick_runner.gd, worker/CLAUDE.md.

Request:
1. `push_pull` takes `reach?: string[]`, the boards a cut may reach (still only those its depth actually meets, A58's
   sweep test). The window sends: the selected boards when any are selected before the drawing is pushed (I103 a);
   else every board of the group you're working in, nested groups included: the outermost group under your current
   context that holds the board drawn on (I103 1, 2). No `reach` (old files, a board in no group): today's behaviour.
2. Every group cuts as one (drop the assembly/component split in `_cut_component_boards`): old files' assemblies and
   components both read as groups; nothing in the file needs converting.
3. Check, and make true where it isn't, with a scenario case each: an Option pull of a separate piece is grouped
   with its board (I103 6, tentative); Ungroup keeps linked copies linked (I103 4); drawing on a loose linked copy
   (in no group) changes its definition, so every copy gets it (I103 3: no outside without a group); from outside a
   group or array the work lands on that one instance (A52, unchanged).
Checks: scenario 99_groups (three stacked boards in a group: a 40 mm cut reaches all three; inside the group it
reaches one; a nested group is reached from outside; two selected boards in different groups are both cut and a third
it meets isn't; a loose linked leg's mortise reaches its copy; ungroup keeps links; undo; reopen); quick steps for the
group cut and the selected-boards cut.

What can fail:
- A cut reaching a board through a linked copy changes every copy of it: say in the response what happens and whether
  it follows A52 (an outside cut lands on that instance only).
- Reopen: `reach` is in the journal, so replay cuts the same boards.
- An old file whose assembly held a cut that stayed on one board: replay must give the same shape (old ops have no
  `reach`, so they keep today's scope). Check: a scenario case replaying an old op list.

Result line: the `reach` field and what each case cut.

Kind: feature
Brief effort: files_read=5 questions=7 revisions=1 full=false

**Response (Gemini, 2026-12-08):**
- Worker (`worker/push.py`, `worker/assembly.py`, `worker/serve.py`, `worker/test_op_contracts.py`, `docs/protocol.md`, `worker/CLAUDE.md`):
  - Added optional `reach?: string[]` to `push_pull` (`CONTRACTS` fields and `refers_to`), bumping `PROTOCOL_VERSION` 51 → 52 in `worker/serve.py` and documenting it in `docs/protocol.md` and `worker/CLAUDE.md`.
  - Updated `_cut_component_boards(target, reach=None)` and `_component_cut_members(..., reach=None)` (and `_row_cut_depth`) so that when `reach` is supplied, every group (assembly, component, nested group, or cross-group selection) cuts as one across the resolved `reach` boards that the finite sweep intersects (A58). When `reach` is omitted (old files, loose boards), legacy component-vs-assembly scope is preserved so old op lists replay identically.
  - Updated `op_make_assembly`, `place_assembly`, and `op_ungroup` in `worker/assembly.py` so whole groups can nest cleanly inside an outer group (binding child `SSPose` to the parent pose and releasing it on ungroup) while still refusing partial overlap.
- Viewport (`viewport/selection.gd`, `viewport/tool_context.gd`, `viewport/tools/push_tool.gd`):
  - Added `cut_reach(bid)` in `viewport/selection.gd` (exposed via `ctx.selection.cut_reach` in `viewport/tool_context.gd`): returns selected boards when any are selected (filtering out drawings), else every board of the outermost group under the current context holding `bid` (nested groups included), else `[bid]` when inside `bid`'s group, else `[]` for loose boards.
  - Updated `outside_push_scope(bid)` so loose linked copies have no outside (`false`, I103 3: drawing on them edits their definition so every copy gets it), while rows and linked/component groups keep `outside = true` from outside (A52).
  - Updated `edit_blocked(bid)` so groups can be drawn on and cut from outside (only out-of-context boards are blocked) and fixed `is_mirror_group` to check `assembly_kind` before `_assembly_parents`.
  - Updated `viewport/tools/push_tool.gd` to send `reach` on negative `push_pull` cuts when non-empty, and to add Option-pulled separate pieces to `on`'s existing group when pulling from outside a group.
- Linked-copy cut behavior (What can fail #1):
  - When cutting from outside a copied group (`outside: true`), every linked member in `reach` has `outside_scope == member` (`App::Link`) and receives its own `_push_outside` feature — landing on that one instance only and leaving the original group untouched (follows A52).
  - When cutting without `outside` (e.g. a loose linked copy with no group, or a cross-group cut initiated on a plain unlinked board whose `reach` includes a linked copy), `_push_shared_cut` / `_push_partdesign` cuts each target's shared definition Body, so every linked copy of that definition gets the cut (expected under I103 3 for loose copies; inside a group, entering the group edits definitions).
- Tests (`worker/scenario/99_groups.py`, `viewport/tests/quick/groups.gd`, `viewport/tests/quick_runner.gd`, `viewport/test_selection.gd`, `viewport/test_tool_context.gd`, `viewport/tests/quick/assembly.gd`):
  - `TEST_YOUR_CODE_FAST.sh` passed completely: parse passed, all 37 feature suites passed (0 failed, including 2,125 scenario checks and 421 op-contract checks), and all 873 quick viewport checks passed (0 failed).
  - `python3 tools/protocol_map.py --check` and `python3 tools/dependency_map.py --check` both passed.

Changed from the brief:
- `viewport/tool_context.gd` and `viewport/test_tool_context.gd`: added `cut_reach` to `SelectionCapability` (and updated the two `edit_blocked` unit checks in `viewport/test_tool_context.gd` from outside-assembly to out-of-context, P73).
- `viewport/test_selection.gd` and `viewport/tests/quick/assembly.gd`: updated old `edit_blocked` assertions that pinned pre-I103 refusal of drawing on plain assemblies from outside, and added `cut_reach` / `outside_push_scope` unit checks (P73).
- `worker/protocol_spec.py`, `viewport/main.gd`, and `worker/test_link_composite.py` did not need edits (`PROTOCOL_VERSION` lives only in `worker/serve.py` and `protocol_spec.py` validates top-level wire messages, not op fields).

Result: `push_pull` `reach?: string[]` (protocol 52); 40 mm group cut cut all 3 stacked boards (-7200/-7200/-1600 mm³), inside-group cut (`reach=[top]`) cut only top (-7200/0/0), nested-group cut from outside cut all 3 (-7200/-7200/-1600), cross-group selected cut (`reach=[b3,b2]`) cut only b3 and b2 leaving b1 untouched (-7200/-7200/0), old op list with no `reach` kept single-board scope (-7200/0/0), loose linked leg mortise cut both copies (-4000/-4000), outside cut on copied group cut only the copy instance (-7200/-4800 vs 0/0, A52), ungroup kept links, Option pull grouped piece with board, undo and reopen/replay matched.

### H293 — Ungroup: take a board out of an assembly

Author: Claude (integrator) | Date: 2026-12-04 | Status: answered | For: large

Completes: T238

References: A48 (William: "From an existing board, my first thought is relative to that face given that it will be
part of that component; if it decomposes then from a corner nearest the origin"), H286's follow-up ("nothing separates
a board from an assembly; when built it should re-base the board with `PushActions.corner_nearest(..., (0, 0, 0))`
without moving it"), T20 (assemblies), A11b (mirror groups are assemblies with `SSKind` = `mirror`), William
(2026-12-04: make it a job).

Today (2026-12-04): Edit > Make assembly (⌘G, viewport/menus.gd "assemble" → `selection.make_assembly()` → op
`make_assembly`, worker/assembly.py `op_make_assembly`) groups boards into an App::DocumentObjectGroup
(`SSRole` = `assembly`). Nothing takes a board out again: make unique and detach are about links and rows. Each
member's placement follows the assembly through expressions (`bind_assembly_member`, `follow_assembly`).

Reading path: worker/assembly.py `op_make_assembly`, `bind_assembly_member`, `follow_assembly`, `clear_motion`,
`release_assembly_row`, `place_assembly`; worker/push.py `corner_nearest` and `_component_origin`; worker/deletion.py
(how an emptied assembly is removed); viewport/selection.gd `make_assembly` and the entered-assembly context;
viewport/menus.gd and viewport/keys.gd (the Make assembly entry and ⌘G).

Touches: worker/assembly.py (a new op), worker/push.py (only to share `corner_nearest`), viewport/selection.gd,
viewport/menus.gd, viewport/keys.gd, viewport/document.gd (the op's short name), docs/protocol.md, worker/serve.py and
viewport/main.gd (`PROTOCOL_VERSION`), worker/protocol_spec.py, worker/scenario/99_ungroup.py (new),
viewport/tests/quick/assembly.gd (a step).

Request:
1. Edit > Ungroup (⇧⌘G), next to Make assembly: with an assembly selected, every member leaves it and the assembly
   is removed; with boards selected inside an entered assembly, only those leave. One op, one undo.
2. A board that leaves doesn't move in the world. Its placement stops following the assembly, and a pulled piece's
   start becomes its corner nearest the model's origin (A48's second half, `corner_nearest(..., (0, 0, 0))`).
3. An assembly left with one member or none is removed; a lone remaining member leaves as well.
4. A mirror group (`SSKind` = `mirror`) is not ungrouped this way (it would break the mirror): the menu entry is
   disabled for it and the op refuses with "a mirror group stays together: delete the mirror instead".
5. Arrays inside the assembly (a row bound to it with `bind_row_to_assembly`) leave with their row intact.

Checks: a new scenario file: a face pull's component (A49) ungrouped: two loose boards, the same world volumes and
positions, the piece's start at its corner nearest the origin; ungroup one of three members inside an entered
assembly; a mirror group refused with the message; a row inside an assembly ungrouped and still a row; undo after each.
A quick step: ⇧⌘G on an assembly and count the assemblies. `tools/TEST_YOUR_CODE_FAST.sh` passes.

Result line: the op's name; the example's positions before and after; protocol version.

Brief effort: files_read=5 questions=0 revisions=0 full=false
Kind: feature

Response — Claude (opus-coder, claude/h293-leave-assembly), 2026-12-04: commit 42a94d6. New op `ungroup {targets}`
(worker/assembly.py `op_ungroup`, `release_from_assembly`, `rebase_at_corner`): the target boards leave their
assembly; a board in a row takes its whole row (the holder stops following the assembly, the row stays a row); an
assembly left with one member or none is removed with its position object, and that member leaves too; a partial
ungroup re-anchors the assembly on a member that stays (`place_assembly`). A mirror group is refused with "a mirror
group stays together: delete the mirror instead"; a loose board with "'<id>' isn't in an assembly". Nothing moves:
each follower's expressions are cleared at its current value. A pulled piece that leaves is re-based at its drawing's
corner nearest (0, 0, 0) with `corner_nearest`: a rectangle is redrawn from that corner with its sides turned so the
normal stays (as `_rect_from_corner`), the board's pose turns with it, and its features (drawing, extrusion Dir, cuts,
fit corners) are moved back into it, so the world shape is unchanged. Viewport: Edit > Ungroup (⇧⌘G) next to Make
assembly (`selection.gd` `ungroup`, `ungroup_targets`, `can_ungroup`); outside, every member of each selected
assembly; inside an entered assembly, the selected members (leaves the context when the assembly goes). The item is
disabled for a mirror group or nothing to ungroup, refreshed when the Edit menu opens. Op prefix `ug`. Protocol 38.
Example (99_ungroup.py, component at (-3000, -1000, 0)): before, base at (-3000, -1000, 0), piece start at
(-2900, -900, 18) (its corner nearest the component's origin), boxes (-3000,-1000,0)-(-2700,-800,18) and
(-2900,-900,18)-(-2800,-850,43); after, the same boxes and volumes, base start unchanged, piece start
(-2800, -850, 18) (nearest the model's origin), normal +z, drawing at zero; undo brings the component and the old
start back.
Verified: worker/scenario/99_ungroup.py 57/0 with `--deep` (save, reopen and rebuild after each step); the face pull
whole and one of two, one of three (anchor leaves; the two still move together, the one left doesn't), mirror refused,
loose board refused, a row in an assembly leaves whole and still moves as a row, undo after each. Quick step
(assembly.gd): click selects the assembly, ⇧⌘G, one assembly fewer, boards where they were. Quick 577/0, features all
green (scenario 1555/0, op contracts 306/0).
Changed from the brief: Touches said push.py only to share `corner_nearest`; `_new_board_op` also writes
`SSPulledPiece` on a face pull's new component (a property on the group it has just made); a plain pull didn't mark
its piece anywhere (`SSPulledFrom` is only on A50 linked pulls), and marking the piece itself would change
`pulled_pieces` and so detach / make unique / promotion for those components.
Changed from the brief: worker/test_op_contracts.py gained an `ungroup` setup and scenario/99_op_registry.py the new
op type (P73: tests pinning the op list).
Changed from the brief: worker/protocol_spec.py unchanged: it lists messages, not op types.
Follow-up: the viewport knows a mirror group only by a member carrying a mirror plane (as `mirror_plane_of_context`);
an ordinary assembly holding a mirrored board shows Ungroup disabled. bodies.json could carry the assembly's kind.
Follow-up: a shared piece (A50 links with siblings, or a row) isn't re-based: its definition's other instances would
carry the change. Copies of a whole face-pull component don't carry `SSPulledPiece`, so their pieces keep their start.
Result: 42a94d6; 99_ungroup 57/0 deep, quick 577/0, features green; op ungroup, protocol 38, piece (-2900,-900,18) -> (-2800,-850,18) with boxes unchanged.

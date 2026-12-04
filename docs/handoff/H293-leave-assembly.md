### H293 — Ungroup: take a board out of an assembly

Author: Claude (integrator) | Date: 2026-12-04 | Status: open | For: large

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

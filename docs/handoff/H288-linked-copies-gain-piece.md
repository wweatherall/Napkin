### H288 — A piece pulled off a linked board's face reaches every copy (A50)

Author: Claude (integrator) | Date: 2026-12-04 | Status: open | For: large

Completes: T233

References: A50 (William, 2026-12-04, on H286's question whether copies of a linked board gain a pulled piece: "Yes,
they should. That will make it consistent with the array behavior."), A49 (a face pull makes a component of the board
and the piece), A48 (the piece starts at the face's corner nearest the component's origin), H286 (its Copies note),
A22c and T12 (copies are App::Links to one shared definition; rows are array holders).

Today (2026-12-04, after H286): pulling a shape off a linked board's face calls `_new_board_op` with `group`: it makes
an assembly (`op_make_assembly`) of the board it came off and the new piece. The copies stay App::Links to the board's
old definition, so they keep their shape: "a component of boards (an assembly) shares no definition with the copies
of one of its boards" (H286's response). A cut on the same board reaches every copy, because the cut changes the
shared definition; that is the behaviour A50 asks the pull to match.

Reading path: worker/push.py `_new_board_op`, `_component_origin`, `corner_nearest`; worker/assembly.py
`op_make_assembly`, `copy_into_assembly`, `place_assembly_in_row`; worker/move.py `as_component`, `array_follow`,
`op_make_unique`, `op_detach`; worker/scenario/ (H286's face-pull file) for the fixture.

Touches: worker/push.py (`_new_board_op` and what it calls), worker/assembly.py, worker/move.py (only what copies of a
component need), docs/protocol.md and worker/serve.py, viewport/main.gd (`PROTOCOL_VERSION`) only if a message
changes, worker/scenario/99_linked_piece.py (new), viewport/tests/quick/linked.gd (one step).

Request:
1. Design first, and say the plan with `job.py wait --scope` before building: how each copy of a linked board (a
   loose linked copy, and each member of a row, Nx and /N) gains the piece, so that the copy and its piece move,
   mirror, delete and undo together as the original and its piece do. One way is for the piece to join the shared
   definition, so the copies are links to "board + piece"; another is a piece per copy following the copy's
   placement. Pick the one that keeps a later cut, a later make-unique and a later detach working as they do today,
   and say why.
2. Build it. One op, one undo, as today (A22). The piece starts where A48 puts it on each copy, in that copy's frame.
3. A copy made unique (`make_unique`) afterwards keeps its own piece; a copy detached from its row keeps its piece.

Checks: a new scenario file: a board with one linked copy and a row of 3; pull a 50 × 50 shape 20 off the original's
face; every copy has the piece at the same place on its own board, world volumes add up, undo returns every copy to
one board; then make one copy unique and detach one row member, and each keeps its piece; a cut on the original
afterwards still reaches every copy. A quick step: pull off a linked board's face and count the pieces.
`tools/TEST_YOUR_CODE_FAST.sh` passes.

Result line: the design chosen and why; the piece count before and after for the example; what make-unique and detach
do to a copy's piece.

Brief effort: files_read=4 questions=0 revisions=0 full=false
Kind: feature

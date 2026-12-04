### H292 — An array's Number is editable in the Properties panel

Author: Claude (integrator) | Date: 2026-12-04 | Status: answered | For: large

Completes: T237

References: T180 (an array's three values: Number, Offset, Span), I87 (Number counts the boards in the row), H285's
follow-up ("an editable Number (T180's third value) needs an op that adds or removes a row's copies"; Move's ×N does
it today), A22 (one action, one undo transaction), P42.

Today (2026-12-04): worker/object_properties.py (~line 460) shows an array's Number (`count + 1`), Offset and Span;
Offset and Span are editable through `property_edit`, Number is shown read-only, because changing it means adding or
removing linked copies, which no `property_edit` can do in one op. The row's holder (worker/move.py, `SSRole` =
`array`) has `Count`, `Step`, `Span` and `Distributed`; each copy follows it through `array_follow` (`SSArrayIndex`).
Deleting a member shrinks `Count` (move.py ~line 228).

Reading path: worker/object_properties.py (the array section and `property_edit`); worker/move.py `array_follow`, the
holder's creation (~line 170), and how ×N in `op_move` makes a row's copies; worker/deletion.py (how a member's
removal shrinks the row); viewport/property_panel.gd (where Number is drawn read-only); viewport/document.gd (op
names, `_ids_made` lists).

Touches: worker/move.py (a new op, or `property_edit` routed to it), worker/object_properties.py,
viewport/property_panel.gd, viewport/document.gd (the new op's short name and the IDs it makes), docs/protocol.md,
worker/serve.py and viewport/main.gd (`PROTOCOL_VERSION`), worker/protocol_spec.py, worker/scenario/99_array_number.py
(new), viewport/tests/quick/properties.gd.

Request:
1. Editing Number in the panel adds copies at the end of the row or removes the last ones, in one op and one undo.
   Number stays at least 1 (the original). For a row made with /N (`Distributed`), Span stays and Offset is worked out
   again; for Nx, Offset stays and Span grows or shrinks. Say both in the response.
2. Removing a copy that has its own changes (made unique, or something cut only on it) removes it all the same, as
   deleting it would: Undo brings it back.
3. New copies get IDs the way ×N's copies do, so a reopened file and a rebuild give the same IDs.

Checks: a new scenario file: a row of 4 made with ×4 and one made with /4; set Number to 6, then 2, then back to 4;
each time the count of boards, their positions (Offset or Span as above) and one undo per edit; a reopen gives the same
IDs. A quick step: change Number in the panel and count the boards. `tools/TEST_YOUR_CODE_FAST.sh` passes.

Result line: the op's name; the positions for the example after Number 6; protocol version.

Brief effort: files_read=4 questions=0 revisions=0 full=false
Kind: feature

#### Response (Claude, opus-coder, 2026-12-04)

Branch `claude/h292-editable-array-number`, commit 77956ae.

- New op `array_number` (short name `an`): `{body: the row's first board, row: the id of the move that made the row,
  number, new_ids?}`, `MoveActions.op_array_number` in worker/move.py. One op, so one FreeCAD transaction and one undo (A22).
  Raising Number adds copies with `copy_body` at slots Count+1..N, exactly as ×N makes them (linked, following
  the holder through `array_follow`). Lowering it deletes members whose `SSArrayIndex` > N-1 through `op_delete`.
  A made-unique copy (or one cut on its own) is deleted all the same, and undo brings it back as it was.
- A row made with **/N** keeps its **Span** and works its Offset out again (Step = Span / Count). A row made with **Nx**
  keeps its **Offset** and its Span grows or shrinks (the holder's `Span` property is kept equal to Step × Count).
- Number 1 is allowed (Count 0). A /N row then freezes its Step (Span/0 has no value) and keeps its Span. Raising
  it again puts `Span / Count` back, so the row spreads over the same Span. Number 0 and below are refused: "an
  array keeps at least its first board: Number is 1 or more". Nothing is left behind.
- Refused, and Number stays read-only in the panel (`edit: null`): a row of assemblies (copying a whole assembly
  needs `groups`, so use Move ×N) and a holder whose Count follows an expression.
- IDs: the window gives each added copy a `next_id("b")` board ID in `new_ids`, as Move's ×N does. The worker's
  fallback is ×N's `<body>_<i+1>`. The journal keeps the IDs, so a reopen and a rebuild give the same ones
  (scenario checks both).
- Panel: the `array/number` field's `edit` is `{type: "array_number", body, row, number}`.
  `property_panel.submit_value` takes a whole number ≥ 1, and `main._edit_property` adds the board IDs.
- Verified: worker/scenario/99_array_number.py, 34/0 with `--deep`. It covers a ×3 row and a /3 row (4 boards
  each) set to Number 6, then 2 (with a made-unique copy), then back to 4, then 1, then 3 on the /N row, then 0
  (refused). Each step checks the board count, positions and holder values, and that one undo takes back one
  edit; then a reopen and a rebuild. Quick step in viewport/tests/quick/properties.gd: Number 6 typed in the
  panel makes 6 boards in one op, and undo goes back to 4. `job.py test` passed on 77956ae: features all green
  (scenario 1509/0, op contracts 299/0), quick 573/0.
- No new IDs in the decision log.

Changed from the brief: Touches listed only the panel, document and worker files; viewport/selection.gd `set_boards` now keeps a whole selected row whole when its membership changes (new copies join the selection); the quick step showed that after Number 6 the 4-board selection no longer matched the 6-board row, so the panel went blank ("Select a piece…").
Changed from the brief: worker/test_op_contracts.py gains a sample setup for `array_number` and worker/scenario/99_op_registry.py lists the new op type (twenty-three); both pin the op list (P73).
Changed from the brief: worker/protocol_spec.py unchanged; ops travel as a list there, so a new op type needs no spec change.
Follow-up: no draft appears for a Number edit until FreeCAD answers (same as other panel edits today); G01 would want the new copies drawn at once.
Follow-up: empty slots left by an earlier Delete inside the row stay empty; Number only adds or removes at the end (the brief's words). Number shows Count + 1, so it overstates the boards in a row with a gap (I87).
Result: 77956ae; 99_array_number 34/0 deep, job.py test green (quick 573/0); op `array_number` (protocol 37): Number 6 on the ×3 row puts boards at 0, 100, 200, 300, 400, 500 mm (Offset 100, Span 500), on the /3 row at 0, 60, 120, 180, 240, 300 mm (Span 300, Offset 60).

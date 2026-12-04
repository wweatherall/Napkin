### H292 — An array's Number is editable in the Properties panel

Author: Claude (integrator) | Date: 2026-12-04 | Status: open | For: large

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

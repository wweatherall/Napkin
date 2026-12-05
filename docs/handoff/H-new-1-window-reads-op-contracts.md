### H-new-1 — The window reads op contracts instead of keeping its own copy

Author: Claude (integrator) | Date: 2026-12-04 | Status: open | For: medium

Completes: T241

References: the architecture review William went through 2026-12-04 (point 1: one definition of what an op creates
and refers to); H189 (the `CONTRACT` dicts with `creates` / `refers_to` and the test that the window's copy agrees);
H182 (`tests/op_creations.json`); T16 and Q7 (a rejection takes what built on it).

Today: each worker op module declares a `CONTRACT` with `creates` and `refers_to` as dotted field paths
(`"plane.on.body"`, `"groups.*"`), collected by `worker/op_contracts.py` `collect_contracts()`. The window keeps a
hand-written copy of the same knowledge in `viewport/document.gd`: `_op_refs` (~line 611) and `_op_makes` (~line 631),
used only by `reject()` to decide which later actions built on a rejected one. `viewport/test_document.gd` (H189,
~line 830) checks the copy against the contracts, so a new op today needs three edits that must agree: its contract,
`_op_refs`/`_op_makes`, and nothing tells you about the second until that test fails. The test's
`_read_dotted_path` (~line 895) already reads the paths.

Reading path: worker/op_contracts.py `collect_contracts`; worker/serve.py the `hello` reply (~line 339);
viewport/main.gd where hello's reply is read (~line 761); viewport/document.gd `_op_refs`, `_op_makes`, `reject`;
viewport/test_document.gd H182 and H189 sections; docs/protocol.md hello.

Touches: worker/serve.py, viewport/main.gd, viewport/document.gd, viewport/test_document.gd, docs/protocol.md,
worker/test_protocol_spec.py, worker/test_link_composite.py (pins PROTOCOL_VERSION), worker/test_op_contracts.py,
worker/scenario/99_op_registry.py, viewport/worker_process.gd (if it reads hello).

Request:
1. `hello` carries `op_contracts`: for each op type, its `creates` and `refers_to` paths only (not the field kinds).
   Bump the protocol (both constants, docs/protocol.md).
2. The window keeps them (one place, handed to Document the way main.gd `_make_presenter` hands it the mismatch log) and
   `_op_makes` / `_op_refs` become one reader of those paths: the `_read_dotted_path` logic moves from the test into
   document.gd; a `*` step gathers every value; empty strings and missing fields are skipped. Delete the hand-written
   rules. An op type with no contract makes its own `id` and refers to nothing.
3. The H189 test checks the reader against the contracts on its examples, and the H182 cases still pass. Add one
   check that a rejection still takes its dependents (a board, a line drawn on it) using contracts from a real
   hello.
4. `_op_touches` stays as it is (it is about boards changed in place, which the contracts don't say); the worker's
   `session.creations` stays (it labels owners).

Checks: tools/TEST_BEFORE_MERGING.sh; the rejection quick step (rejected board takes what was drawn on it) still passes.

Result line: lines removed from document.gd; how the contracts reach Document; protocol number.

Brief effort: files_read=5 questions=0 revisions=0 full=false
Kind: refactor

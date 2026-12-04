### H282 — Message checks: every message is checked against the protocol table as it is sent and received

Author: Claude (integrator) | Date: 2026-12-03 | Status: answered | For: large

Completes: T229

References: William, 2026-12-03: "if you believe in message checks; do it." G18 (design first, tests second), G10 (a
rejected action says why), H279 (the worker sends what the viewport must know in `hello`, in memory, no file),
H280 (the mismatch log, `user://mismatches.jsonl`).

Today (2026-12-03): docs/protocol.md's message table is built from worker/serve.py by tools/protocol_map.py (AST:
field names and `?` for optional, no types) and `--check` catches the table drifting from the code at commit.
Nothing checks a message while the app runs: a renamed or missing field shows up only if a test reads that field,
or as odd behaviour later. Python and GDScript are interpreted, so nothing catches it earlier.

Reading path: tools/protocol_map.py (`MessageSpec`, how fields are found); worker/serve.py `send` (line ~90) and
`serve.handle`; viewport/worker_process.gd (the socket read and write); viewport/document.gd `_send`;
viewport/main.gd `_send_open`, `_on_worker`; worker/test_link_composite.py (its protocol-field checks).

Touches: a new worker/protocol_spec.py, worker/serve.py (`send` and the `hello` reply only), tools/protocol_map.py,
viewport/worker_process.gd, a new viewport/message_check.gd, viewport/main.gd (`_on_worker` only),
docs/protocol.md, worker/test_link_composite.py (only to drop checks the message check now makes),
worker/CLAUDE.md, viewport/CLAUDE.md.

Request:
1. One spec, in the worker's code: worker/protocol_spec.py holds each message's request and reply fields, which are
   optional, and each field's type (number, text, bool, list, object, or null-able). tools/protocol_map.py builds
   the docs table from it (and `--check` compares the spec with what serve.py actually sends, as today).
2. The worker checks every reply and event it sends, and every request it receives, against the spec in memory.
3. The worker sends the spec in the `hello` reply beside H279's `facts`; the viewport keeps it in memory and checks
   every request it sends and every reply it receives. No spec file on disk.
4. A message that doesn't match: under tests (`--quicktest`, `--fxtest`, worker test mode) it fails at once with the
   message, the field and what was expected; in the app it is logged to the mismatch log (kind `message`) with the
   same words and the message is still handled, so a mistake in the table never breaks William's session.
5. The cost stays invisible: checking is a key and type lookup per field; measure a typical sync round trip before
   and after and say both.
6. Drop the checks in worker/test_link_composite.py (and any viewport test) that only assert a message's fields are
   present; keep checks of values and behaviour.

Checks: one worker check and one viewport check that a message with a missing field and one with a wrong type are
reported with the field's name; the existing quick test then exercises every message it sends.
`tools/TEST_YOUR_CODE_FAST.sh` passes. Bump the protocol version (the spec in hello changes it).

Result line: messages covered; round-trip time before and after; field-presence checks dropped.

Brief effort: files_read=6 questions=0 revisions=0 full=false
Kind: feature

Response — Codex, 2026-12-04 (`codex/h282-message-checks`, implementation `a333d5a`):

Protocol 35 advertises the worker's in-memory spec beside `facts` in `hello`. Its top-level checks cover
11 commands, five events, and their failure envelopes. The build check compares field names against the
worker AST. I verified that removing `sync.wall_ms` from the spec makes that check identify the missing field.

The worker and viewport checks name the missing or wrong-typed field. The viewport startup keeps the
hello/open pipeline and validates those first requests when hello arrives. App-mode warnings use kind
`message` and dispatch continues. The real worker test and a disposable viewport socket-framing check each
logged request and reply mismatches and left them on the normal dispatch path.

The median sync round trip for a move and undo on 12 boards was 6.70 ms before and 6.88 ms after, across
five runs of 100 timed round trips per version. The median p95 was 7.67 ms before and 7.87 ms after.
I removed three redundant shape assertions and kept the values, persistence checks, and unknown-command
check. The unknown-command check now runs on the app-mode worker.

The recorded viewport suites ran with strict checks and passed the field audit. The checked-in references for
`facetest` and `mirrortest` still differ. I reran the six suites from the H286 parent in scratch and compared
its results with H282; all six match. The first quick run on the merged branch timed out once in the background
save checker before the clean retry.

Changed from the brief: Worker validation also runs at the receive site in `worker/serve.py`. The socket read
and write sites are in `viewport/worker_client.gd`, wired from `main.gd:_ready`. Both version constants changed.
Changed from the brief: `viewport/tests/quick/protocol.gd` and `worker/test_protocol_spec.py` hold the requested
negative checks. The existing rejection check for the unknown `replay` command moved to the app-mode worker.
`viewport/test_reconcile.gd` adapts its socket-free worker stub to the new checker setup.
Changed from the brief: `worker/test_link.py` and `tools/fulltest.sh` enable strict checking for worker tests
and externally started suite workers. `.githooks/pre-commit` also checks spec-only commits.
Changed from the brief: `viewport/mismatch_log.gd` exposes message recording through H280's existing locked
log writer after bringing `main` into the H282 branch.
Changed from the brief: `docs/dependency-map.md` was regenerated for the added modules.
Changed from the brief: the benchmark is committed in `probes/H282-message-checks/` so the timing can be repeated.
For the integrator: the job stacks after H286. The `facetest` and `mirrortest` references need H286's expected
results when that job is integrated. H282 and H286 agree on both runs.
Result: a333d5a; clean quick pass (568 viewport checks, 1,422 scenario checks, all feature suites), field audit passed, six recorded suites matched H286; protocol 35 checks 11 commands and five events; median sync 6.70 to 6.88 ms in probes/H282-message-checks/; three redundant shape assertions removed

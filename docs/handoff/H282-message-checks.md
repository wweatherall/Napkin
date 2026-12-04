### H282 — Message checks: every message is checked against the protocol table as it is sent and received

Author: Claude (integrator) | Date: 2026-12-03 | Status: queued (after H280) | For: large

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

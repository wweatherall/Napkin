### H279 — Shared facts live only in memory: the worker sends them in hello

Author: Claude (integrator) | Date: 2026-12-03 | Status: queued (after H276) | For: large

Completes: T226

References: William, 2026-12-03: "not on disk at all ... For right now we'll accept the delay at the start and see if
anyone feels it." G18 (correct code from design first: one copy of a fact can't drift, so the check that two copies
match goes). G01 (input never waits on FreeCAD: see request 4).

Today (2026-12-03): `shared_facts.json` (1.2 KB, repo root) holds the length units, symbols, functions, constants,
display formats and polygon sides. worker/shared_facts.py `read_shared_facts` reads it (cached once per process);
worker/serve.py hashes its bytes into the worker identity (line 55); viewport/units.gd reads its own copy at class
load (`_read_shared_facts`, static vars on lines 13-18) via `ModelFiles._beside_project`; tools/build_app.sh copies it
into the app bundle; viewport/test_units.gd checks the two sides read the same bytes; main.gd line 230 shows
`Units.shared_facts_error()`. tests/op_contracts.json is a written copy of what worker/op_contracts.py already collects
in memory (`collect_contracts`), kept for `--check` and the tests.

Reading path: worker/shared_facts.py; worker/serve.py `worker_identity`, the `hello` handler (line ~242);
viewport/units.gd (all of it: the static vars and every reader); viewport/worker_process.gd `hello`, `probe_worker`;
viewport/main.gd where the hello reply lands; docs/protocol.md (the hello row, the version rule).

Touches: worker/shared_facts.py, worker/serve.py (`hello` and `worker_identity` only), viewport/units.gd,
viewport/worker_process.gd, viewport/main.gd (the hello reply and the facts error only), viewport/test_units.gd,
worker/test_length_input.py, worker/op_contracts.py, worker/test_op_contracts.py, tools/build_app.sh,
tools/job_metrics.py (only if it reads the file), docs/protocol.md, worker/CLAUDE.md, viewport/CLAUDE.md,
shared_facts.json (deleted), tests/op_contracts.json (deleted).

Request:
1. The facts become Python data in worker/shared_facts.py (same names and values; keep its validation, so a bad
   edit fails when the worker starts). Delete shared_facts.json. The worker identity already hashes the worker's .py
   files, so a changed fact means a new worker: drop the separate hash of the JSON bytes.
2. The `hello` reply carries them as `facts`. Bump the protocol to 28 on both sides and update docs/protocol.md
   (its rule: a changed message bumps the version).
3. viewport/units.gd keeps the facts it received in memory (`Units.set_facts(facts)` from the hello reply) instead of
   reading a file; nothing in the viewport opens a facts file. Remove the bundle copy in tools/build_app.sh.
4. Before hello arrives, the viewport has no facts. Anything that needs them (a typed length, the units menu) waits
   for them without dropping input: keep what was typed and act on it when the facts land. Say in the result how long
   hello takes after launch on this Mac (William accepted the delay; we want to know its size).
5. op_contracts: if nothing but tests reads tests/op_contracts.json, delete it and its `--check`; the tests read
   `collect_contracts()` directly.
6. Remove viewport/test_units.gd's byte-match check (there is one copy now) and any staleness check of the two files.

Checks: the viewport's existing unit and length checks pass with the facts from hello; one check that a typed length
entered before hello is applied once the facts arrive. `tools/TEST_YOUR_CODE_FAST.sh` passes; build the app once
(`tools/BUILD_THE_APP.sh`) and open it.

What can fail:
- A window talking to an older worker (protocol 27) gets no facts: the version mismatch already starts a private
  worker; check the window then gets facts from that one.
- The app bundle without the JSON: build and open the app (request 3).

Result line: hello's time after launch; files and checks removed; protocol 28.

Brief effort: files_read=7 questions=1 revisions=0 full=false
Kind: feature

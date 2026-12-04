### H279 — Shared facts live only in memory: the worker sends them in hello

Author: Claude (integrator) | Date: 2026-12-03 | Status: answered | For: large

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

Response — Codex, 2026-12-03: `codex/h279-facts-in-memory`, implementation `2dd1ce2`.

Both sides speak protocol 28. The worker validates its Python facts at import, then sends them in hello. The window keeps them in memory, fills the Units menu, and applies a submitted startup length once it has the opened model's units. The original format names, values, and polygon limits are preserved. The op contract, moved-model, and metrics checks use the worker's collector.

The committed quick gate passed with 526 viewport checks and the full feature suite, including 181 unit checks and 1,265 FreeCAD scenario checks. The unit suite checked that Return before hello preserves a bare number and applies it in the opened model's centimetres. The native app opened through macOS and passed 52 packaged checks. The app signature verified again after repeated launches.

The five packaged launches with fresh workers measured 1,862, 1,552, 1,467, 1,374 and 1,380 ms to hello. A source window beside the protocol 27 worker started a private protocol 28 worker on a different port and received its facts at 1,685 ms. That run logged one transient socket warning while the private worker was starting and then opened the model. Probe and reproduction steps are in `probes/H279-hello-startup/`.

From FreeCAD: `freecadcmd` executes the packaged launcher as a macro, which keeps its import bytecode out of the signed bundle. The source launcher is still `replay.py`.

Changed from the brief: `viewport/measure_box.gd` keeps startup entries and resumes them once open supplies the model's units so a bare number cannot use a temporary default.
Changed from the brief: `viewport/menus.gd` waits for the format table before populating the Units menu.
Changed from the brief: `viewport/tools/tool.gd` reads the geometry tolerance from current facts so script load cannot cache an empty value.
Changed from the brief: `viewport/tools/polygon_tool.gd` reads its limits when used and retains a side count entered on the centre click until hello.
Changed from the brief: `viewport/test_document.gd` uses the contract collector in place of the deleted fixture.
Changed from the brief: `viewport/test_selection.gd` uses the collector and loads facts before exercising geometry.
Changed from the brief: `viewport/test_tool_context.gd` uses the collector and loads facts before exercising geometry.
Changed from the brief: `viewport/test_preferences.gd` loads facts before validating unit settings.
Changed from the brief: `viewport/tests/worker_data.gd` and its generated `.uid` share the worker setup and contract lookup for headless viewport tests.
Changed from the brief: `worker/scenario/moved.py` uses the collector for the geometry kinds in the deleted fixture.
Changed from the brief: `docs/op-contracts.md` points the current workflow at the collector.
Changed from the brief: `viewport/tools/CLAUDE.md` points the geometry tolerance reference at hello.
Changed from the brief: `probes/H261-frame-probe/README.md` removes the symlink instruction for the deleted facts file.
Changed from the brief: `docs/dependency-map.md` was regenerated by the commit hook for the file and dependency changes.
Changed from the brief: `probes/H279-hello-startup/` records the launch timing and real older-worker check as required for a probe.
Changed from the brief: `tools/build_app.sh` packages a macro entry point and `viewport/worker_process.gd` uses it in the bundle to preserve its code signature after launch.

First result: 2dd1ce2; quick gate 526 viewport checks plus full features, packaged app 52 checks, protocol 27 fallback and signature verification passed; protocol 28 sends facts in hello, median 1,467 ms after launch (1,374–1,862 ms on this Mac, five starts with fresh workers, probes/H279-hello-startup/); removed shared_facts.json, tests/op_contracts.json, the shared-facts byte-match and duplicate identity hashing, the contract staleness check and --check.

Response — Claude, 2026-12-04 (return): same branch, head `2c3d001`.

Merged `origin/main` (H277, H274, H283, H284). Both sides and `docs/protocol.md` are protocol **31**, with every wire change from both sides kept; the hello line no longer names a current number. `tests/op_contracts.json` stays deleted. No contract needed moving: H274's and H284's additions (`rename`, the new `box` field) are declared in the worker handlers, so the collector already has them, and no code reads the file.

The merge joined H279's `client.replied.connect(_on_worker)` with H284's `client.replied.connect(history._on_worker)`. Both together would have handed every reply to history twice, so only the first stays; `_on_worker` forwards to history once the facts are in.

The gate passed on the merge (`fb14fd0`): 541 quick viewport checks and the full feature suite, no known failures. The app built, and five packaged launches with fresh workers reached hello in 1,503, 1,607, 1,338, 1,471 and 1,370 ms. The probe's fallback half first failed only on its hardcoded 28; with that read from `worker/serve.py`, it passed alone: beside a protocol 27 worker the window started a private one and had its facts at 1,461 ms. The commit after the gate changes only that probe and adds two `.uid` files.

For the integrator: two `codex resume` processes for the earlier Codex session were still open in this worktree at 00:31 (PIDs 73812 and 75537, started 00:06 and 00:17, idle). I left them alone; close them before Codex's limit resets at 02:37, so neither resumes work on this branch.

Changed from the brief: `probes/H279-hello-startup/run.py` takes the expected protocol from `worker/serve.py`.
Changed from the brief: `viewport/level_trail.gd.uid` and `viewport/tests/quick/level_trail.gd.uid` are committed; H284 left them out and every run regenerated them.

Result: 2c3d001; gate passed on merge fb14fd0 (541 quick viewport checks, full features), packaged app hello median 1,471 ms (1,338–1,607, five launches), protocol 27 fallback passed; protocol 31 sends facts in hello; removed shared_facts.json and tests/op_contracts.json with their byte-match, staleness check and --check.

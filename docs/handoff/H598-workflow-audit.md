### H598 — Finish workflow audit and fix obsolete dependency and lifecycle assumptions (T279)

Author: cedar | Date: 2026-12-15 | Status: answered | For: large
Kind: investigation
Item: T279
Completes: T279
References: T279, P16, P24, G15
Brief effort: files_read=7 questions=0 revisions=0 full=true

Today (2026-12-15): The protocol map no longer mentions replay. lifecycle_test is set in main.gd and declared on worker_process.gd. brief_touches already pins op_creations.json for worker/op_contracts.py.
Reading path: Read T279 and H596/H597 results. Inspect tools/dependency_map.py, tools/brief_touches.py, tools/protocol_map.py, viewport/main.gd and worker_process.gd. Check legacy file readers, existing gate checks and attribution evidence.
Touches: tools/dependency_map.py, tools/brief_touches.py, tools/protocol_map.py, tools/gate.sh, viewport/main.gd, viewport/worker_process.gd, viewport/test_reconcile.gd

Request:
- Verify bare-name false dependencies with a concrete counterexample and fix if present. Check contract pin behavior on _op_makes/_op_refs edits and add the missing narrow path if needed. Verify obsolete replay and lifecycle flags before removing dead wiring. Check for regressions to legacy .napkin.json outside legitimate migration, compatibility and fixture code. Add a narrow guard if missing.
- Account for each remaining T279 item with evidence, including .unmatched retention and token attribution. Never delete recovery data, modify the parent repo or reopen solved issues. List unresolved work explicitly for integrator review. Follow G15 and keep startup length unchanged.

Checks: Exercise dependency and touches commands on known true/false cases, check lifecycle suite and gate syntax. Reconcile all T279 bullets with prior results. Run python3 tools/job.py test. Report before/after evidence and remaining limits in the response.

### Response — Codex (codex-spruce-1216-090037), 2026-12-16

Branch `codex/h598-workflow-audit`, code `d757d9d4`. No new IDs or open questions.

- Before, `dependency_map.py callers viewport/tools/tool.gd:reset` attributed 19 calls to the empty base method. For example, Circle's bare call at line 150 goes to its override at 21. Now the base has no resolved callers, Circle gets line 150, inherited `press_reset` still gets line 23 and `super.setup_context` resolves to the parent at line 17. Python already distinguished `plane_fit.apply` in model.py and push.py from other definitions. The GDScript scan follows top-level declarations and inheritance. Dynamic receivers such as `tilt.reset()` still need review, and nested class scopes are approximate.
- Before, naming either document helper in BUILD_THE_TOUCHES returned only document.gd and test_document.gd. Both `_op_makes` and `_op_refs` now add worker/op_contracts.py and tests/op_creations.json. `--contract` alone gives exactly those two. The collector already pinned the fixture. Whole-document and next_id requests gain neither. Since H279 removed tests/op_contracts.json, name the specific handler owning a CONTRACT alongside the flag when editing a declaration.
- H176 already removed the replay command. The protocol map was clean. Even the old alias replied with sync (protocol-archive item 6). Removed the window's leftover reply binding. The new reconciliation check injects replay with the pending seq and verifies that sync stays in flight. The worker entry point is unchanged.
- `lifecycle_test` had two declarations including the fake, one assignment and no readers. The ordinary test switch still picks a private worker and tests.gd selects lifecycle. With `--lifecycletest`, worker 87940 opened b1, the suite killed it, 88029 confirmed b1 and b2 after 1,534 ms and exited on quit. Godot logged a closed socket and exited process during the kill, plus native menu and resource warnings at shutdown.
- No live model path reverted to .napkin.json. The updater handles migration, journal_file accepts explicit legacy input and session refuses old layouts. The gate had no guard. In a disposable checkout the exceptions passed, then tracked worker Python and untracked viewport GDScript and tools shell examples failed with all three locations and a failure verdict. This checks literal suffixes, including comments, in those source trees. It cannot detect constructed suffixes.
- Retain .unmatched files. H173 explicitly preserves recovery bytes that may be the user's only copy (G09). The only current code reference is test_link_composite.py checking that an outside save creates none. No recovery data touched.
- MEASURE_TOKEN_USE resolves the same common Git job state for main and this worktree. For H598's first minute, overlapping_workers found H599 and H598. That is time overlap, without exact per-job token counts. Napkin startup already passes an explicit --repo. From comitatus the default selected Napkin today by newest usage ledger. No changes to startup or parent tooling.

Prior T279 results retained:

- H596 (40ff9e78, 237 integration and 37 lock checks) isolated Codex session/thread IDs, refused returns from worktrees and active owners, preserved pending questions once in return notes and local jobs.jsonl, required one ancestry chain for stacking and closed unclaimed windows on replacement. This worktree reports .githooks. Unidentified generic sessions remain uncounted, old rows lack backfill and window closure used simulated window hooks.
- H597 (9f94e28a, 56 feature runner checks) tied verdict.txt to each completed gate and HEAD, surfaced crash, timeout and retry details and printed load and time remaining. Long mutate --score runs still need `job.py run --limit SECONDS -- …` when they exceed 600 seconds. The limit includes lane waits.

Checks: dependency and protocol map --check, bash -n tools/gate.sh, git diff --check, lifecycle, quick and clean full-scope job.py test passed. Workflow examples were disposable per G15.

Changed from the brief: Updated the routing sentence in docs/protocol.md to match the removed binding (P73). The generator already omitted replay.
Behaviour choices: Keep migration, explicit compatibility input and fixtures exempt from the literal sidecar check (A44). Require callers to name the affected handler to keep contract scope narrow (G12).
Follow-up: For cross-project reporting, use explicit --repo. Automatic selection from another checkout and exact token attribution remain outside Napkin. Review in comitatus if needed.
For the integrator: Stacked on H595. Merge that first.
Result: d757d9d4; clean job.py test passed including 1,398 viewport, 3,050 scenario and 32 reconciliation checks, lifecycle recovered and exited; corrected override resolution and contract pins, guarded against legacy sidecars and removed unused replay and lifecycle wiring.

### H598 — Finish workflow audit and fix obsolete dependency and lifecycle assumptions (T279)

Author: cedar | Date: 2026-12-15 | Status: queued (after H597) | For: large, gemini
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

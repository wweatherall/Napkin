### H595 — Consolidate duplicate test setup and isolate Godot startup (T277)

Author: cedar | Date: 2026-12-15 | Status: queued (after H593, H594) | For: large, gemini
Kind: investigation
Item: T277
Completes: T277
References: T277, P98, P07
Brief effort: files_read=5 questions=0 revisions=0 full=true

Today (2026-12-15): Six viewport test files define FakeClient. tools/test_log.py is absent on main. T277 also lists duplicate legacy tests and macOS restored-window hangs.
Reading path: Compare the six FakeClient definitions, tools/featuretest.sh and tools/quicktest.sh Godot launch sites, older checks against worker/test_*.py and the current log test inventory.
Touches: viewport/test_document.gd, viewport/test_reconcile.gd, viewport/test_render_export.gd, viewport/test_selection.gd, viewport/test_tool_context.gd, viewport/test_units.gd, viewport/tests/fake_client.gd (new), tools/featuretest.sh, tools/quicktest.sh, tools/fulltest.sh

Request:
- Share compatible fake client behaviour with per-test state and explicit differences. Keep deliberately distinct doubles separate. Verify the macOS window restoration issue and use a launch-scoped ApplePersistenceIgnoreState setting where needed, without changing user defaults or normal app launches.
- Check duplicate tests and placeholder-log assumption against current files. Consolidate proven duplicates in scope only with equivalent assertions. Give exact locations for any unresolved duplicates and account for each T277 concern across all three jobs before claiming completion.

Checks: Run affected viewport suites independently and together, plus a windowed smoke test with disposable settings. Verify no cross-test state leaks or coverage loss. Run python3 tools/job.py test. Report before/after evidence and remaining limits in the response.

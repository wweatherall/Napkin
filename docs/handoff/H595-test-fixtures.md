### H595 — Consolidate duplicate test setup and isolate Godot startup (T277)

Author: cedar | Date: 2026-12-15 | Status: answered | For: large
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

Response — Codex (codex-juniper-1216-083612), 2026-12-16

Branch codex/h595-test-fixtures, tested abbc1ca7. No new IDs or open questions.

Five clients now share a per-instance outbox, drain cursor and send-time deep copy. Reconcile adds connection state, Render Export adds reply handlers, and Selection keeps its separate discard-only client. The only shared check label in the six baseline runs was the worker facts precondition (Selection and Tool Context each start their own process).

The first quick run caught a real fixture error. The history test sent a Move, then appended a rectangle without syncing. The old fake let that edit change the earlier request. The test now explicitly batches both edits, checks the actual request and answers it with the refusal. The history comparison replays the same captured requests. All 868 original checks still passed, counting repeated labels. Independent and combined counts were Document 335 to 338, Reconcile 31, Render Export 19, Selection 68, Tool Context 229 and Units 186. The three new checks cover nested payloads, independent drains and batching.

The Dec 1/3 hidden restore prompt after killed windows is recorded in 4a360bbf. This Mac already had the Godot preference set. With a fresh signed bundle ID and disposable settings, registry passed 11/11 both ways. Only the flagged launch logged “Existing state will not be touched.” The preference remained absent for that bundle. I did not recreate a crash or modal prompt. All 6 quick and 12 thorough windows logged the AppKit confirmation. The runners pass the argument after --. Feature tests are headless (tools/featuretest.sh:30). Normal launches and defaults are unchanged.

T277 across the three jobs
- H593 (6168143) made input delivery observable and waited for preview and commit readiness. Rectangle and Circle passed 10/10 normal, delayed and combined repetitions.
- H594 (4394211) confined export cache reuse to the live model and tested a forced shape-key collision (worker/test_export.py:70–114,218). The named journal-ahead checks cover branch refusal, reload and the next save (worker/test_link_composite.py:999–1011). H266's unchanged mesh-name check is there at line 1241.
- H595 covers clients and window restoration above. H059's copied-log assumption disappeared with tools/test_log.py in 1375e66d. It is absent from the current inventory. tools/test_number_ids.py:92–150 uses explicit fixtures with and without placeholders. H276 and H277 already retired all eleven files listed in worker/CLAUDE.md:179–184, including H246's plane fit, drawing moves and floor copy. Full-run worker PASS labels identify two remaining overlaps outside Touches. I compared live PASS output and source because the inventory misses dynamically generated names. Matching labels alone do not establish equivalent coverage.

Changed from the brief: Added probes/H595-window-restore/ per BOARD.md to reproduce the disposable launch comparison.
Follow-up: Compare worker/test_native.py:51–373,433–649 with worker/scenario/99_fit_native.py:39–570 (87 of 92 checks, 84 of 89 distinct labels overlap). Preserve the five standalone camera checks and helper at worker/test_native.py:374–431.
Follow-up: Compare worker/test_combos.py:43–168 with worker/scenario/99_edit_composite.py:79–119,593–835 (all 61 checks, 59 distinct labels overlap). Verify persistence, interleaving and both rejection paths before retiring the standalone runner.
Result: abbc1ca7; clean job.py test passed 6,358 checks in 48 feature suites and 1,398 viewport checks, thorough --gate-ui-only matched six references and passed six targeted suites and field audit; shared five recording clients, corrected the history refusal fixture and isolated macOS restore handling for windowed tests. See probes/H595-window-restore/.

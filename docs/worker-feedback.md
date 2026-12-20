# Worker feedback

<!-- Recorded by tools/SUBMIT_JOB.py (job.py done). Kept here in full; unread entries appear in the integrator brief. -->

### 2026-11-27 23:23 — H207 (gemini, d07712e4-62f9-467d-a903-9ede5a75b5cc, first submit)
- **How was working on this job in our code base?** Very smooth: the tools/ code is clean, well-factored, and easy to test in isolation with temp git repos and mocked osascript.
- **Any improvements you can think of?** Having tools/handoff.py default to list (or printing a brief one-line usage hint) would save a small round-trip, and letting gate.sh (scope tools) record a tools-scope pass for tools-only jobs would avoid re-running the 36s quick test in SUBMIT_JOB.py.

### 2026-11-27 23:34 — H200 (gemini, 236ebfeb-ace3-4c5e-9c5b-95edf4074893, first submit)
- **How was working on this job in our code base?** The H200 brief was clear and well-scoped, with helpful references to H198/H199 and T159-push-pull.md.
- **Any improvements you can think of?** Listing viewport/document.gd counters and _op_touches or viewport/tests/quick/press.gd in Touches (or noting that new op prefixes require a counters entry in document.gd) would make future op splits even smoother.

### 2026-11-28 00:03 — H201 (gemini, 49f09db2-dcaa-41ac-bfb2-1f0d654f6f45, first submit)
- **How was working on this job in our code base?** Reading docs/proposals/T161-fit-faces.md and I75-I77 upfront made the geometry-only fit model and pause/detach rules crystal clear. Note that tests/op_contracts.json needed no changes since fit has no CONTRACT yet, while viewport/property_panel.gd, viewport/tests/quick/properties.gd, and scenario 97/98/99 needed mechanical P73 updates.
- **Any improvements you can think of?** RECORD_A_DECISION.py could forward 'add tunable' arguments directly to tools/log.py instead of printing usage.

### 2026-11-28 02:15 — H201 (codex, 01a2210d-f942-7420-9648-4a5151725b4e, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** The return notes were clear and their exact FreeCAD reproduction made verification easy. A resize-after-pocket case in the original matrix would have caught the detach. The review also exposed the first resize after reopen and a cut after rotation as useful regressions.
- **Any improvements you can think of?** Keep GATE_FULL out of the nested tools-scope fixture so an explicitly forced full gate can pass the same checks as an automatically selected full gate.

### 2026-11-28 07:56 — H211 (codex, 01a22258-3cfc-7fa2-8c49-9f4489f9d04a, first submit)
- **How was working on this job in our code base?** The saved model and explicit checks made the bug easy to reproduce. GET_A_JOB claimed H211 on top of H201 before the H211 brief existed on that branch, then failed trying to print it. Merging main into the H211 worktree restored the brief.
- **Any improvements you can think of?** When taking a stacked job, ensure its current brief is present before printing it. In the hopper redraw test, use an isolated queue fixture so another worker writing to the live queue cannot make the merge gate fail.
### 2026-11-28 08:12 — H210 (codex, 01a22279-cf6b-7661-aa86-11c57842643c, first submit)
- **How was working on this job in our code base?** A shifted punctuation key needed both its character and its modifier events to reproduce the app failure.
- **Any improvements you can think of?** For keyboard bugs, include physical modifier events in the baseline and check active and post-click paths separately.
### 2026-11-28 08:05 — H209 (codex, 01a22273-35ee-79f0-ac09-adb534271f8e, first submit)
- **How was working on this job in our code base?** The existing registry check exercised the actual toolbar. Adding a width check made the first layout failure as easy to measure as it was to see in the capture.
- **Any improvements you can think of?** The merge gate already records a clean quick-test pass. The worker checklist could accept that pass in place of asking for a second quick run on the same commit.
### 2026-11-28 08:34 — H202 (codex, 01a22280-8112-77d1-825e-f1ba4a0a07de, first submit)
- **How was working on this job in our code base?** The existing stock and line helpers gave the standalone demo the same visual language as the viewport. The design brief made the comparison easy to verify.
- **Any improvements you can think of?** Consider a gate scope for standalone demos that combines the tools gate with headless scene loads. Adding demo source currently triggers app checks in the ordinary scope resolver.
### 2026-11-28 07:58 — H208 (codex, 01a22259-fffe-7730-ae03-79149a9938c1, first submit)
- **How was working on this job in our code base?** The shared worker test helper covered several direct FreeCAD launches. The floor-copy check exposed an implicit dependency on the desktop backup preference once the suite ran with clean configs.
- **Any improvements you can think of?** Keep test subprocesses behind their shared launch helpers and set any preferences a fixture depends on explicitly.

### 2026-11-28 10:11 — H214 (gemini, fba6d597-0497-4fd3-8e05-be47be972671, first submit)
- **How was working on this job in our code base?** H214 brief was clear and well-scoped; noting that tools/test_inventory.py starts with test_ despite Touches saying it has no test_ prefix, so # runner: none was needed in its header to keep featuretest.sh from running it recursively.
- **Any improvements you can think of?** When a new tools/ script starts with test_ and is not a test file, mention # runner: none in the brief or name it without the test_ prefix.

### 2026-11-28 10:20 — H214 (gemini, ?, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** The return note was crystal clear and caught two real blind spots (-v for tools/*.py tests and QUICK timing (s): step parsing); resubmission was fast and clean.
- **Any improvements you can think of?** Record quicktest.sh passes automatically for job.py done reuse (just like gate.sh does), so workers don't have to wait for a second quicktest run on submit.

### 2026-11-28 10:31 — H215 (gemini, 6af2a9f7-b0af-486e-b5d4-546a2f71b0a5, first submit)
- **How was working on this job in our code base?** Smooth, well-scoped brief: building on H214's test_inventory.py and featuretest.sh runner discovery made wiring --coverage straightforward, and the 5x slowdown threshold gave a clear target.
- **Any improvements you can think of?** Note in docs/tools README that freecadcmd puts -u/-s flags before the script in sys.argv and runs top-level scripts with __name__ == <stem> rather than __main__, which is useful for any future freecadcmd wrapper.

### 2026-11-28 10:39 — H215 (gemini, ?, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** Sharp return review: catching the untraced child-process blind spot immediately turned 9 false candidate probes into real coverage (serve.py 6%->89.8%, drawing.py 0%->94.5%, total 80.9%->90.0%).
- **Any improvements you can think of?** Document in tools/README.md that freecadcmd ignores sitecustomize.py on PYTHONPATH, so child FreeCAD tracing works via the FREECAD wrapper that worker/test_link.py already honors.

### 2026-11-28 12:36 — H216 (codex, 01a22319-c293-7210-bf4f-84e0f9b270c9, first submit)
- **How was working on this job in our code base?** The brief gave me three concrete transcript formats and clear checks. Live logs exposed an extra Codex representation and a few ledger matches to integrator sessions. Checking claims, worktree activity, and merge history made those discrepancies traceable.
- **Any improvements you can think of?** Record the confirmed transcript ID and start and end timestamps per job attempt. That would make returned and reassigned jobs easier to measure after queue pruning.
### 2026-11-28 14:10 — H217 (codex, 01a22371-a885-7001-9acc-b13de31ed500, first submit)
- **How was working on this job in our code base?** The Touches and failure modes gave a clear scope. The existing traces and timing inventory were directly usable.
- **Any improvements you can think of?** Record the worker tracer's untraced children and FreeCAD's exit-zero assertion message format in future mutation-testing briefs.
### 2026-11-28 14:14 — H220 (gemini, 69a492da-37aa-47b7-bf52-76afb2a599ec, first submit)
- **How was working on this job in our code base?** GET_A_JOB.py, TEST_BEFORE_MERGING.sh, and the targeted unit tests were smooth and fast.
- **Any improvements you can think of?** none

### 2026-11-28 14:23 — H218 (codex, 01a223cc-8300-7022-9756-6dcd6d954567, first submit)
- **How was working on this job in our code base?** The committed worker matrix was enough to derive and independently verify the report and tree. The normal claim crashed on archived jobs whose queue state still said done, so I verified their branches were in main and used an in-memory workaround for the claim.
- **Any improvements you can think of?** Use an empty Touches mapping for archived completed jobs and test claiming with a done queue entry whose handoff has moved to the archive. Check timeout-only kills before using this sample to narrow a test lane.

### 2026-11-28 15:23 — H221 (claude, 3206fe1f-c63c-4e1e-9a1f-c543dbb01d35, first submit)
- **How was working on this job in our code base?** The brief was clear and complete; naming what can fail was the most useful part. The one snag: the first gate run failed two test_log checks only because main and comitatus had gained P84 since the branch was cut.
- **Any improvements you can think of?** Have the gate (or test_log) say 'merge main' when the log check fails only because comitatus has rulings newer than the branch's index.

### 2026-11-28 17:50 — H219 (codex, 01a223d3-688a-7663-934d-48ba2ec1d058, first submit)
- **How was working on this job in our code base?** The scope answers kept the two opt-in test paths explicit, and comparing both parses on the same mutants made the timing change easy to check.
- **Any improvements you can think of?** Keep the worker waiting state through job.py run heartbeats so a test finishing cannot drop a pending scope question. The integrator has recorded this in docs/follow-ups.md.
### 2026-11-28 17:56 — H223 (gemini, 211a1781-b12e-47ae-b73f-b787473631bc, first submit)
- **How was working on this job in our code base?** The H223 brief was crisp and self-contained: every requirement mapped cleanly to job.py, SEND_A_JOB.py, and startup.py without ambiguity.
- **Any improvements you can think of?** None needed for this brief; having GET_A_JOB.py and the startup brief pre-loaded saved an extra round trip.
### 2026-11-28 18:01 — H224 (gemini, a0f9cdea-ee17-475c-9c5a-22a48fe780e3, first submit)
- **How was working on this job in our code base?** The H224 brief was clear and well-structured; one small note is that --demo lives on tools/hopper_workshop.py rather than tools/SHOW_THE_HOPPER.py, though the workshop checks and pty preview were easy to verify.
- **Any improvements you can think of?** Supporting --demo in tools/SHOW_THE_HOPPER.py (or forwarding it to hopper_workshop) would make python3 tools/SHOW_THE_HOPPER.py --demo --watch work directly as written in the brief.

### 2026-11-28 18:22 — H222 (gemini, e8f99478-a014-4bf7-9564-658727ff770a, first submit)
- **How was working on this job in our code base?** The H222 brief was crystal clear—each of the four noise and safety issues had an exact root cause, clear Touches, and concrete verification checks.
- **Any improvements you can think of?** None for this job; unifying job.py dispatch and help into COMMANDS and keeping tests isolated with GIT_CEILING_DIRECTORIES already makes the tools workflow cleaner.
### 2026-11-28 09:34 — H212 (codex, 01a222bd-ffb5-71d3-9509-e1f9176887a7, first submit)
- **How was working on this job in our code base?** The six-board fixture and William's scratch model exposed different gaps. The scope answer kept the draft change small, and the native spacing edit proved the moved copy stayed detached.
- **Any improvements you can think of?** For a job on William's saved model, identify one known-good pick point and include the model's display units in the scratch replay. That would make the baseline faster and isolate independent picking issues.

### 2026-11-28 19:19 — H225 (gemini, 19759897-bd01-42ab-8b77-f310f8c47fbe, first submit)
- **How was working on this job in our code base?** Yes, the brief was clear and well-scoped; checking the existing test_job.py H205 fixture showed that gate.sh also needs to call record-test alongside quicktest.sh so stubbed quicktest fixtures still record passes.
- **Any improvements you can think of?** Nothing blocked the job; having a small .gitignore helper in test_job.py temp repos would avoid __pycache__/ and scratch/ making minimal fixture trees dirty.
### 2026-11-28 19:26 — H226 (codex, 01a224e3-43a6-73b0-a11e-3469a8ec7994, first submit)
- **How was working on this job in our code base?** The exact diagnostic, reproduction, and four-file scope made all three requests straightforward to verify.
- **Any improvements you can think of?** Specify whether a test diagnostic needs to appear in the aggregate runner output as well as in the individual test log. The feature runner currently forwards only FAIL lines.

### 2026-11-28 19:37 — H227 (codex, 01a224ea-99da-7b80-a214-79975869f66f, first submit)
- **How was working on this job in our code base?** The brief named the queue transitions and the prior wrong-match case. The existing queue fixtures let me test the change through submit and reassignment.
- **Any improvements you can think of?** Include one sanitized successful claim for each transcript format next time we change transcript discovery. It would make cross-agent timestamp checks easier.

### 2026-11-28 20:46 — H227 (codex, ?, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** The return notes gave real Gemini claim intervals and queue timestamps, which made the mismatch quick to reproduce. The follow-up submission example also exposed the direct resume path from a return.
- **Any improvements you can think of?** Keep a sanitized pair of claim timestamps and queue times per agent as fixtures. Exercise submit after a follow-up commit when changing submission state.

### 2026-11-28 21:08 — H228 (codex, 01a2253b-f696-7381-839a-306957869eae, first submit)
- **How was working on this job in our code base?** The scratch-profile boundary and success, failure, and interruption checks were clear. The exact stack made it possible to verify the same bug on this Mac.
- **Any improvements you can think of?** When counting crash reports, match instruction offsets and binary UUIDs as well as symbol names. Include the packaged smoke test when listing the Godot launches in a build.

### 2026-11-29 10:41 — H229 (codex, 01a2281b-0c73-78a1-8667-6d9771857748, first submit)
- **How was working on this job in our code base?** Using Model to build the present form made it easy to compare real worker actions with Draft. Saved files exposed differences between the link child, evaluated solids and STEP that a placement-only probe would have missed.
- **Any improvements you can think of?** Keep the native STEP reader and fixed-camera GUI pick as shared checks for future FreeCAD representation trials. Run GUI selection probes with camera animation out of the loop.
### 2026-11-29 10:50 — H230 (codex, 01a2282e-a699-7753-8f12-8d4c63d4c748, first submit)
- **How was working on this job in our code base?** Both UI reports reproduced in the app independently of the null shape error.
- **Any improvements you can think of?** For scroll regressions, assert that a newly revealed row lies inside the scroll viewport after a real click.

### 2026-11-29 11:06 — H231 (codex, 01a22837-942d-7743-a211-7a40cf36cc61, first submit)
- **How was working on this job in our code base?** The brief identified the no-motion and immediate-typing cases clearly, and I84 settled what M should do with the selection.
- **Any improvements you can think of?** When a shortcut and an existing click gesture diverge, call out the shared test fixtures that should keep using the click path.

### 2026-11-29 11:20 — H233 (codex, 01a22846-2c6d-7580-8246-597232ccb77b, first submit)
- **How was working on this job in our code base?** The region tests already distinguished a drawable edge from a bounded face. Rebuilding a replaced edge was the quickest way to see where the viewport could still refer to a native outline FreeCAD had deleted.
- **Any improvements you can think of?** Include a rebuild and a pending-action rollback when a brief changes a derived draft. Both paths can recreate geometry after the live edit path has correctly removed it.

### 2026-11-29 11:33 — H232 (codex, 01a22852-8a24-7560-afd4-a0eda98bb637, first submit)
- **How was working on this job in our code base?** The explicit edge and Push/Pull checks made the requested behavior testable. Reopen exposed that the journal by itself could not reconstruct the native ownership after later board edits.
- **Any improvements you can think of?** For behavior that must survive reopen, name the saved native value and how the viewport receives it in the brief.

### 2026-11-29 22:28 — H234 (codex, 01a22aa0-ec4f-7422-9e77-61cb5406e188, first submit)
- **How was working on this job in our code base?** The brief gave clear sync and undo cases. Moving ID ownership exposed two details worth preserving: typed amendments reuse an ID, and Push/Pull draws from the original geometry even when its test payload is forced to fail.
- **Any improvements you can think of?** List the tool-context callers and test doubles when a brief changes a capability. The architecture guard previously printed refusals without propagating their exit status, so test commit hooks at their real entry point.
### 2026-11-29 22:44 — H235 (codex, 01a22ab6-5319-7dd0-b185-835fb4111f7d, first submit)
- **How was working on this job in our code base?** The scenario and wire captures showed which geometry shapes the worker already receives. The scenario runner exposed a Python tuple that JSON normalized. The named checks made it straightforward to verify precise refusals and preserve existing forms.
- **Any improvements you can think of?** For contract-tightening jobs, capture in-memory Python inputs alongside viewport wire payloads so the measurement preserves their original types.

### 2026-11-29 23:01 — H236 (codex, 01a22ac4-d7cc-71f2-80d0-74187f8406c0, first submit)
- **How was working on this job in our code base?** The isolated Git fixtures made it possible to verify a failed recorder, a deleted job branch, and a rolled-back batch through the actual merge paths. The archive also exposed where old data could only support a blank.
- **Any improvements you can think of?** Integration fixtures that inspect a merge should resolve the merge explicitly. That keeps them valid when the merge workflow adds a bookkeeping commit.

### 2026-11-30 00:39 — H237 (codex, 01a22b24-74ed-7390-bcf3-86be3cb99f81, first submit)
- **How was working on this job in our code base?** The brief's timestamped incident made a good regression test. The historical fixture needed an explicit worker branch so the current main commit would not count as a worker beat.
- **Any improvements you can think of?** Give wait-loop fixtures a failing sleep callback so a missing wake shows the setup error immediately.

### 2026-11-30 06:51 — H238 (codex, 01a22c71-4b43-7ca3-ac9e-accaffee652b, first submit)
- **How was working on this job in our code base?** The model timing prototype and mutation results made the expected dense coverage concrete. The failure cases named in the brief made it straightforward to verify fallback and crash reporting.
- **Any improvements you can think of?** Name both test_inventory.json and test_coverage.json in coverage-scoping briefs. A scratch benchmark that needs the organizational checks should preserve the adjacent organization checkout.
### 2026-11-30 07:05 — H239 (codex, 01a22c82-4299-7923-8085-f6515787d163, first submit)
- **How was working on this job in our code base?** The draft gave clear named comparisons and both predicted frame findings reproduced quickly in FreeCAD. The generated contract and missing handler contracts needed a scope decision. The queued H242 brief gave the expansion a home.
- **Any improvements you can think of?** List the contract source declarations beside the generated JSON on Touches. State which fixture steps need the next contract job and who enrolls the scenario in the dense manifest.
### 2026-11-30 07:01 — H241 (codex, 01a22c83-8621-78c3-aa84-7488245461ab, first submit)
- **How was working on this job in our code base?** The request gave a clear oracle. Comparing the finished files with the live FreeCAD solids caught two small display defects immediately.
- **Any improvements you can think of?** List the composer test with its actual filename, and document which live-worker event guarantees that views.json is ready for drawing composition.

### 2026-11-30 09:22 — H243 (gemini, c594e2b7-40bf-4de6-b041-4e59a203dffb, first submit)
- **How was working on this job in our code base?** The brief and T193 draft were clear; job.py wait --scope answered the test_scenario.py --models question right away.
- **Any improvements you can think of?** Mention in T193 or the brief that worker/test_scenario.py does not yet have --models, and note that job.py run's 10-minute watchdog will kill a 45-minute first-use mutate.py --score run.
### 2026-11-30 08:11 — H240 (claude, 450db7df-6d9b-4f45-a8a7-fe04a3c104dd, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** The inherited work and the integrator's note made a clean start; Codex's unanswered scope question was only visible in the BOARD row, so returned jobs could carry open questions in their notes.
- **Any improvements you can think of?** RUN_ONE_TEST.sh could print its log path; finding it needed sourcing gate.sh, which also redirects TMPDIR.
### 2026-11-30 08:14 — H242 (claude, 1d0ebcd1-82ee-4df4-a84d-5d8b790ec5f1, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** The return note was clear: it named the commit and the unfinished gate, so picking up took only reading the diff. Codex's work was careful. The gate's last logs did not end in a one-line verdict I could find, so I reran it (104 s).
- **Any improvements you can think of?** Have gate.sh write its final GATE PASS/FAIL line and the commit it ran on into its log folder, so a resumed job can trust the previous run instead of repeating it.

### 2026-11-30 10:12 — H244 (gemini, 30709876-8972-48a3-84b0-70dfe6ae78a0, first submit)
- **How was working on this job in our code base?** The T194/T193 drafts and mutate.py --targets-from/--score worked smoothly; adding resume support to mutate.py --score (skipping IDs already in score-<name>.jsonl) would avoid needing manual batch splits when scoring >300 slow-test targets under the 10-minute job.py run limit.
- **Any improvements you can think of?** worker/test_link_composite.py distills test_serve, test_model_units, test_outside_save, and test_length_protocol into 112 named checks in 8.01 s (vs ~40 s) with 666/666 active targets kept (0 lost, 714 stale skipped) and SERVE_IDLE_SAVE_S/SERVE_WATCH_S overrides in worker/serve.py.

### 2026-11-30 14:19 — H245 (claude, 20e6cfea-bbbe-4d2f-bb35-35c0df137c84, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** Brief was clear. The surprise was the score tool: a candidate that crashes on clean code counts as a kill, and the all-dense-models command does, which gave a false 353 of 353. Saved results had gone stale for 1372 of 2321 targets; I mapped them by line diff.
- **Any improvements you can think of?** mutate.py --score should run each candidate on clean code first and refuse one that fails; and remap stale targets by line diff instead of skipping them.

### 2026-11-30 15:06 — H246 (claude, 7cdcafe8-d5d1-400f-b64d-3f94113fc734, first submit)
- **How was working on this job in our code base?** Good: the brief's lessons from H243/H244 and H245's response saved me real time. The awkward part: saved mutation results go stale as modules change (1,266 of 2,958 entries here), so each composite job writes its own line-diff remap script, and the dense-lane rescore took 32 minutes.
- **Any improvements you can think of?** Give mutate.py --score two things: remap stale targets by line diff (H245 and H246 each wrote this), and run the candidate once on clean code before scoring, refusing if it fails (H245 got a false 353 of 353 without it). A fresh full mutation run before more composite jobs would remove the stale entries.
### 2026-11-30 15:00 — H247 (claude, e3673a7d-62f1-4ce4-b991-a644fb294974, first submit)
- **How was working on this job in our code base?** Brief was clear and sized right; the suspects list saved time (move/push turned out to share nothing). Nothing blocked me.
- **Any improvements you can think of?** job.py run -- job.py test is the obvious chain but BOARD.md only shows each half; one line with the combined command would help. The helper-search in a probe like this wants a ready list of app files, which find_duplicates.app_files() now gives.
### 2026-11-30 15:03 — H248 (claude, 14952716-3ea1-47c0-a2ed-961743850521, first submit)
- **How was working on this job in our code base?** The brief was clear and probe 1 was a good lead: following it found two more breaks in the same chain. The mutation results were easy to slice by function.
- **Any improvements you can think of?** A brief for a read-only review could name the mutation file's fields (id, function, status) so the reader doesn't have to look at a sample first; and a tools/ check that flags .napkin.json outside the updater would have caught finding 2 earlier.

### 2026-11-30 15:51 — H249 (claude, ab697350-f0ef-497b-a701-eff3054752a0, first submit)
- **How was working on this job in our code base?** The brief was exact about the three breakages and where they were; the fourth (no CairoSVG on any python here, so no PDF ever) only showed when I ran the real chain, which is a good argument for briefs that ask for that. Small catch: the brief's status.json grep would have found tools/fulltest.sh; worth keeping that line in briefs.
- **Any improvements you can think of?** Several tests repeat the same checks (test_serve vs test_link_composite, test_generations vs scenario/99_edit_composite, test_native vs 99_fit_native): one change meant updating each twice. A note in worker/CLAUDE.md saying which files are composites of which would have saved a quick-test round.

### 2026-11-30 16:19 — H250 (claude, 1bd7b22e-c344-4322-8e88-40bb8378d5af, first submit)
- **How was working on this job in our code base?** The brief was clear and the mutation results pointed straight at untested behaviour; writing the checks as behaviours turned up a real crash. The recorded run was on an older serve.py than my branch, so I had to map line numbers by hand, and job.py run's 10 minute limit cut the first score off.
- **Any improvements you can think of?** Let mutate.py map saved survivors onto the current source and score just those; make --score resumable instead of truncating; and let the gate honour known_failures.txt for feature tests, so a job that finds a bug does not have to invent its own exemption.
### 2026-11-30 17:02 — H251 (claude, 87c4adb9-ca44-4d69-931c-80f59a063cb2, first submit)
- **How was working on this job in our code base?** Clear brief; the finding-15 line numbers and reading path made the legacy branch quick to find. The fixture-in-DEFAULT_PATHS trap wasn't mentioned and would have eaten the test fixture.
- **Any improvements you can think of?** mutate.py could take --function NAME to score one function's mutants directly; I wrote a 15-line targets builder in scratch to do it.

### 2026-11-30 17:30 — H254 (claude, 2cfc2550-6db2-4d7f-8085-b3c42e97cc90, first submit)
- **How was working on this job in our code base?** Clear brief; the reading path was exactly enough. The one gap: no saved --heavytest model, so the 200-board size had to be built.
- **Any improvements you can think of?** A committed builder for N-board test models (the fixture unit repeated) would make size-dependent probes and perf checks repeatable without each worker writing one.

### 2026-11-30 17:45 — H252 (claude, 753918c2-f5ce-4059-903b-3c31d7272695, first submit)
- **How was working on this job in our code base?** Easy: the review finding and brief named the files and checks exactly. The brief's counts (8-flag or, 2 outside readers) were close but the or had 11 flags. CLAUDE.md's hooks flag on commit is easy to miss: a plain git commit skipped the dependency-map rewrite and I had to redo it.
- **Any improvements you can think of?** Set core.hooksPath in each job worktree when job.py creates it, so a plain git commit runs the hooks; delete the now-unread worker.lifecycle_test.
### 2026-11-30 17:54 — H253 (codex, 01a22ed9-c428-7dc0-a96f-14ae94b19a8f, first submit)
- **How was working on this job in our code base?** The reading path and fixture exception made the scope clear. The tracked floor snapshot does have a standalone legacy list.
- **Any improvements you can think of?** The paired save of one live FreeCAD document isolates the format change from variation between independent saves.

### 2026-11-30 18:04 — H255 (codex, 01a22ee1-a9e5-76c1-9e7d-36dbc7be7ab7, first submit)
- **How was working on this job in our code base?** The snapshot probe gave me a reproducible model and a clear way to check source selection. Reading the release path in serve.py showed why Session alone could not clear old copies when a window switched models.
- **Any improvements you can think of?** A shared benchmark runner could record the selected revision, replay length, retained bytes and repeat timings for future undo changes.

### 2026-11-30 18:14 — H256 (codex, 01a22eea-7fe5-7e71-857c-8a6cbaa5c937, first submit)
- **How was working on this job in our code base?** The brief identified the four exact sets of facts and the packaging and hash checks. The contract reading path caught the plain-Python consumer early.
- **Any improvements you can think of?** Name worker/serve.py, viewport/worker_process.gd and viewport/model_files.gd explicitly in Touches, and list the existing length test files as destinations for the requested checks.

### 2026-11-30 18:24 — H257 (codex, 01a22ef4-015f-77b1-84a4-04c8c045466e, first submit)
- **How was working on this job in our code base?** The reading path made the normal confirmation easy to trace. The file-reader inventory surfaced two important paths early: outside-save recovery and drawing export.
- **Any improvements you can think of?** For future moves off a shared file, name each production reader and preserve a compact before-and-after probe beside the worktree logs.
### 2026-11-30 18:29 — H258 (claude, be4003fb-6a9d-4051-a102-4fd1ad6462b8, first submit)
- **How was working on this job in our code base?** Clear brief with a good reading path, and listing what was already decided saved real time. One mismatch: it asked for a second family but the board routed it to Claude; the report says so up front.
- **Any improvements you can think of?** If a job's value depends on which family does it, make its For: line binding rather than a preference, so the hopper can't give it to the wrong family.

### 2026-11-30 18:53 — H259 (codex, 01a22f14-47ff-7fe0-8638-9ae7460d9ddb, first submit)
- **How was working on this job in our code base?** Following sync and reload after H257 made the main disagreement clear. The current cache already stores each board list along with its display data.
- **Any improvements you can think of?** Pin reply ordering and cached undo versus external reload with focused checks before splitting the subscribers. Measure frame time while a large reply is applied.

### 2026-11-30 19:48 — H260 (claude, 157233f0-d455-4315-a581-951abed73e5c, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** A clear exploratory brief; Codex's unrun probe was a real head start. The notes said it ran nothing, but its scratch/ held 13 KB of probe worth naming there.
- **Any improvements you can think of?** When a job is returned for lack of usage, list what is in its worktree's scratch/ in the notes. The report's headline bug (a Move undone before the answer hides its board) wants its own Work list item soon.
### 2026-11-30 20:10 — H261 (claude, 95e7a307-6ee5-4aa3-9812-53dc2241ce36, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** Codex's model script and timing points were a good start and the integrator's note on what existed was accurate; the missing driver was most of the work. The brief's --heavytest suggestion can't run on a 200-board model.
- **Any improvements you can think of?** A shared frame-timing hook in test mode (longest frame per stage) would save the next performance probe from patching a copy of viewport/.
### 2026-11-30 20:24 — H262 (claude, 2414be48-2afa-4676-a814-a511f159ee73, first submit)
- **How was working on this job in our code base?** Clear brief with a sharp question (22 vs 480 ms) and pointers to an existing fixture; that made it a 1-hour probe. Timing through the real serve loop with wrappers, plus a board-list hash to prove the fixes change nothing, worked well.
- **Any improvements you can think of?** I made my scratch folder inside H261's worktree by running cd in the wrong directory; GET_A_JOB could print 'cd <worktree>' as the first line so the shell starts there. The load average stayed 5-6 from other open sessions; a 'quiet machine' check in job.py run for timing jobs would help.
### 2026-11-30 19:55 — H263 (claude, 1e3a45bb-2eb4-4c4c-ad1b-fbfd3d2983b5, first submit)
- **How was working on this job in our code base?** Clear brief with named sources; the sources are in four different shapes, and gate verdicts and return notes are not recorded, so I dug them out of transcripts.
- **Any improvements you can think of?** Record gate verdicts and keep return notes in the ledger; note in the brief that tests/reading_cost.json is stale past H215.

### 2026-11-30 20:56 — H264 (claude, 0b2892df-4266-4302-805c-05d05074f0a2, first submit)
- **How was working on this job in our code base?** The brief and H260's report were exact: the cause, the order of _on_synced and the two-queued-moves case all held up; the only gap was that H260's probe wasn't committed, so building Main headless had to be worked out again (stand-in worker, stubbing test mode's suites node via child_entered_tree).
- **Any improvements you can think of?** Commit probe scripts like H260's into the job branch's scratch-free tests or Code_Experiments so the next job can start from them; and a FakeClient that deep-copies what it sends belongs in one shared test helper (the live op list by reference hid a bug in my first run).
### 2026-11-30 21:14 — H265 (claude, 51f6bb7a-bebc-4f54-a5ce-b55a4a2c99a8, first submit)
- **How was working on this job in our code base?** Clear brief; the one gap was the 200-board model, which H261's worktree took with it, so I rebuilt it from H254's recipe. Touches named 99_moved.py but the check belonged in context.py and 99_fit_composite.py.
- **Any improvements you can think of?** Keep probe models in the personal-space folder beside the scripts (I did for this one: h265-export-probe/source200.FCStd), so the next before/after timing doesn't need a rebuild.

### 2026-12-01 00:03 — H270 (claude, 5bd05954-6908-4176-ad22-c30628de7c3b, first submit)
- **How was working on this job in our code base?** The brief put probe scripts under scratch/ while probes/README.md (P96) says probes/; I followed P96. The featuretest summary line hid one scenario FAIL that printed after a progress bar on the same line, so grep ^FAIL undercounted; worth a newline before FAIL in the scenario runner.
- **Any improvements you can think of?** Scenario/test helpers that set a board's Placement outright (test_plane_fit, 99_fit_composite, test_properties) assume boards sit at zero; once A46 lands they should turn boards from where they are. A crash in one scenario model stops every later one: running each model in a try would let a trial see all its breakage in one run.
### 2026-11-30 23:49 — H267 (claude, 0a5212ce-eddb-49ee-b035-1a091e710b78, first submit)
- **How was working on this job in our code base?** Good: the brief named the four-way merge friction concretely and the existing integrate tests made the batch change quick to check. Hard: a job that changes the merge tool is merged by the old tool; only a throwaway-clone simulation showed the new check would have failed that merge. Touches missed five files that called the removed functions (friction 1 again).
- **Any improvements you can think of?** BOARD.md or the brief could say: when a job changes integrate.py, handoff.py or gate.sh, replay its own merge with main's present tools in a clone before submitting. H268 (Touches from the tools) would have listed number_ids.py, job.py and the commit hook here.
### 2026-11-30 23:37 — H266 (claude, 9bb86f0c-c300-412b-ab44-72777dfb788e, first submit)
- **How was working on this job in our code base?** Went well: the H261 probe made before/after numbers cheap. Friction: its timing patch no longer applied (one hunk, history.gd), and job.py run's 10 min default stops a multi-run probe set unless you remember --limit.
- **Any improvements you can think of?** Have the probe README say to pass job.py run --limit for repeated runs, and keep probe timing patches small (or timing hooks behind a flag in main) so they rebase less.
### 2026-11-30 23:52 — H269 (claude, 74796540-d957-415a-9c2b-a615b442fb52, first submit)
- **How was working on this job in our code base?** Easy: the brief named the exact functions and the P88 precedent for committing on main. The one design gap was how the first, hand-written digest is known at merge; reading the keys from the brief itself covers both kinds.
- **Any improvements you can think of?** When a job changes code the long-running hopper holds in memory, the brief or the merge could say to restart the hopper. Also, deleting a scratch folder the shell is still inside loses the next command.

### 2026-12-01 00:35 — H268 (gemini, bc25b22f-7afd-48e6-8bd4-c0aa44df19ef, first submit)
- **How was working on this job in our code base?** Yes, the brief was clear and the replay result was honest and instructive: without :function specs in touches_predicted, code recall stays 0.721 while test misses drop 44->35.
- **Any improvements you can think of?** Recording :function specs in touches_predicted (or storing them in jobs.jsonl) would let future replays measure dependency_map caller recall too.

### 2026-12-01 01:27 — H272 (gemini, 061c59a1-e4ff-43e3-98b9-ff7843d615cf, first submit)
- **How was working on this job in our code base?** Clear digest brief with exact entry keys and reading path; checking recent main commits showed 6 entries already wholly fixed and 9 partially fixed, and the P22 small-fix allowance let me land RUN_ONE_TEST.sh and BOARD.md fixes directly.
- **Any improvements you can think of?** Consider adding line-diff remapping and --score resume to tools/mutate.py (flagged in 5 of the 42 entries) and setting core.hooksPath in new job worktrees (H252).

### 2026-12-03 19:46 — H276 (gemini, 95dac4fe-a588-4d9a-9727-29e096675b01, first submit)
- **How was working on this job in our code base?** Brief was clear and well-structured; step 1's name diff caught that test_generations.py's two write_views checks had been folded into one failing-save check in 99_edit_composite.py.
- **Any improvements you can think of?** Note in mutate.py --targets-from / --score docs or error message that scratch/mutation/results.jsonl lives in the main checkout when running from a linked worktree.
### 2026-12-03 20:03 — H278 (gemini, e57829d0-86e1-4a92-99c0-950d40f4ea9c, first submit)
- **How was working on this job in our code base?** Clean, crisp job; test_scope.py and featuretest.sh --dense already had the worktree merge-base and coverage-mapping pieces ready.
- **Any improvements you can think of?** None — the reading path and existing dense_plan() made the gate change straightforward.

### 2026-12-03 20:16 — H273 (claude, 3dc37fbf-62d4-44bd-8cbb-ecc5465841fd, first submit)
- **How was working on this job in our code base?** The brief was clear and the report's tables made the test fixes one-liners; the trial branch was a great starting point. Touches missed 99_regions.py (19 checks read a drawing's local bounds).
- **Any improvements you can think of?** A helper that gives an object's world shape through its parents (Part.getShape doesn't add a parent App::Part's Placement) would save every test that reads a feature inside a board from making the same mistake I did twice.
### 2026-12-03 21:36 — H277 (gemini, 94c8bf05-5635-43f8-85f9-17276dc873af, first submit)
- **How was working on this job in our code base?** Yes, clear brief and targets; mutate.py --targets-from and --score made it easy to verify every unique kill.
- **Any improvements you can think of?** Allow mutate.py --targets-from / --score to read main's scratch/mutation/results.jsonl or take --results so worktrees don't need a manual symlink.

### 2026-12-03 23:05 — H279 (codex, 01a23f42-71a1-7002-8293-fb9fc9b7b93a, first submit)
- **How was working on this job in our code base?** The reading path located the handshake quickly. Requiring a real older worker and a packaged launch exposed issues that headless unit checks could miss.
- **Any improvements you can think of?** When a shared file will be deleted, build Touches from every current reader, including headless fixtures, scenario helpers, and metrics.
### 2026-12-03 22:13 — H274 (codex, 01a23f21-2fdd-7171-aecb-46726aea3ba8, first submit)
- **How was working on this job in our code base?** The placement inventory and named FreeCAD checks made it possible to trace a row move through native expressions and see which mirror moved twice or stood still.
- **Any improvements you can think of?** For future placement briefs, include the dependency direction between a holder and its members, with one nested row example. The native group reference cycle was easier to catch in a small probe than in the full scenario.
### 2026-12-03 21:36 — H277 (gemini, 94c8bf05-5635-43f8-85f9-17276dc873af, first submit)
- **How was working on this job in our code base?** Yes, clear brief and targets; mutate.py --targets-from and --score made it easy to verify every unique kill.
- **Any improvements you can think of?** Allow mutate.py --targets-from / --score to read main's scratch/mutation/results.jsonl or take --results so worktrees don't need a manual symlink.

### 2026-12-03 23:33 — H283 (codex, 01a23f71-a7c9-7810-bb3f-ee97d074397a, first submit)
- **How was working on this job in our code base?** The scenario runner and freecad_save made it possible to exercise real saves while isolating each model. The mutation run showed where GLB invalidation and the previous-board comparison needed stronger fixtures.
- **Any improvements you can think of?** Let mutate.py select survivors and uncovered rows from an archived matrix by module and function. The target selector currently takes test files and selects earlier catches, so a gap-filling job needs a separate target assembly step.

### 2026-12-03 23:53 — H284 (codex, 01a23f8b-2ccf-70d2-836f-2b431a559357, first submit)
- **How was working on this job in our code base?** The brief supplied the exact nesting and hexagon examples, so the scenario could use both directly. FreeCAD omits a native undo slot when the Label has the same value.
- **Any improvements you can think of?** For new ops, name viewport/document.gd and worker/serve.py in Touches so the ID registry and protocol bump are visible up front. Keep the existing exact example and nested fixture in the brief.

### 2026-12-04 00:34 — H279 (claude, 858a0417-4a7c-4394-a17f-1b2131222947, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** Pleasant: the return notes were exact, and no contracts had to move because the collector reads them from the handlers. Catches: the merge left two client.replied hookups (H279's and H284's) that would have handled every reply twice; the branch's probe hardcoded protocol 28; two idle codex resume sessions in the worktree blocked submit until the integrator said to kill them.
- **Any improvements you can think of?** A reassigned job should close the earlier agent's sessions in its worktree. Probes should read version numbers from source. H284 left out two .uid files: a gate check for untracked .uid files after a run would catch that.
### 2026-12-04 00:06 — H275 (gemini, 76adafa6-c41c-4cda-9380-aff02d84e3a5, first submit)
- **How was working on this job in our code base?** The H275 brief was clear and well-scoped; probes/H270-placement-inventory/old_file.py and T183-placements.md gave exact invariants. Generating pre-A47 fixtures from 57c3c3d caught a subtle double-transform bug on Part::Extrusion.Placement during in-place conversion.
- **Any improvements you can think of?** Note: GET_A_JOB.py branched h275 from unmerged codex/h279-facts-in-memory instead of main (which had H274); resetting to main before starting avoided conflicts.

### 2026-12-04 03:01 — H280 (codex, 01a24036-b6c2-77e0-8a76-1eeaa12e7ac9, first submit)
- **How was working on this job in our code base?** The separation between accepted sync replies and presentation made the board comparison easy to place. The standalone tool checks caught a mistaken assumption about which callers provide the live window.
- **Any improvements you can think of?** Point briefs at the callback that currently owns the handover and say whether FreeCAD already returns the value being compared. The existing file and method names in this brief pointed one layer above where the drafts are replaced.
### 2026-12-04 03:11 — H285 (claude, claude-teak-1204-024218, first submit)
- **How was working on this job in our code base?** The brief was clear and both designs were easy to read side by side; the A47 note saved me from drawing the row panel under A46. The one gap: step 5 (everything through property_edit) and an editable Number can't both hold, and rotation lives per copy, so I made Number read-only and rotation the shape's own turn.
- **Any improvements you can think of?** A brief whose design shows a long panel could name the window size the quick test runs at: the overflow only showed in the screenshot. And CHECK_THE_SCRIPTS_PARSE.sh printed nothing on a type-inference error that the quick test's parse caught; worth checking why.

### 2026-12-04 03:23 — H281 (claude, claude-teak-1204-031217, first submit)
- **How was working on this job in our code base?** The brief was clear and its measured numbers saved me a probe; the one surprise was that H280's mismatch log wasn't merged yet, so I wrote a minimal row myself.
- **Any improvements you can think of?** A brief that names another job's file (user://mismatches.jsonl via H280) could say whether that job is merged, or queue after it.

### 2026-12-04 03:48 — H286 (claude, 04a389ec-50ba-4b24-a327-3d678a9cff45, first submit)
- **How was working on this job in our code base?** Clear brief; asking for the before-check first was worth it (it found the join draft issue). 'Component' was ambiguous between a linked definition and an assembly; the integrator's quick answer settled the separating question.
- **Any improvements you can think of?** A brief changing a default could list the quick sections that test the old default (grep for the op type), so the churn is expected up front.

### 2026-12-04 04:09 — H282 (codex, 01a24074-c291-7842-8f55-93b15442b3af, first submit)
- **How was working on this job in our code base?** The worker and viewport now name bad message fields at the socket. The quick suite passed with fewer parallel feature workers after the background save checker timed out once. The recorded suites match the H286 parent.
- **Any improvements you can think of?** When a job is stacked on a pending branch, bring main into the worker branch before implementing so merged dependencies such as H280 are visible from the start. Compare any changed recordings with the stacked baseline before attributing them to the current job.

### 2026-12-04 06:55 — H287 (gemini, b6152e1d-813a-4a8b-903a-13d8a85b92e2, first submit)
- **How was working on this job in our code base?** Clear digest brief with exact entry keys and reading path; having P22 small-fix scope for obvious 1-line fixes (like the scenario FAIL newline and probes/README.md --limit note) kept the loop tight.
- **Any improvements you can think of?** Note that H277 appeared twice with the same heading in docs/worker-feedback.md (harmless, just worth deduplicating on write or read).
### 2026-12-04 07:22 — H288 (codex, 01a2411f-f038-7930-a50f-876cc92bfed0, first submit)
- **How was working on this job in our code base?** The design review caught the ambiguity between default and B pulls inside assemblies. The follow-on scope approval gave a clear path to keep saved journals compatible.
- **Any improvements you can think of?** Run the recorded comparisons against fresh main when the stored references disagree, so a worker can separate a baseline mismatch from the job’s changes.
### 2026-12-04 07:02 — H289 (codex, 01a24120-e18e-7111-976a-6798b0ac8a0f, first submit)
- **How was working on this job in our code base?** The brief pointed directly to the two guards, and the floor composite already had useful fixtures for older journals and outside reloads. The focused FreeCAD run reproduced the empty result before the fix.
- **Any improvements you can think of?** Include the one-model scenario command using --models in the worker test guide alongside the lane flags.
### 2026-12-04 07:09 — H290 (gemini, 7f28ca68-9ac5-4b82-a2c0-3a4f1640f044, first submit)
- **How was working on this job in our code base?** Nothing blocked the job; the only small friction was Godot's RotatedFileLogger segfaulting when --log-file is given a relative path while taking the standalone 800x500 screenshot.
- **Any improvements you can think of?** A --resolution flag or helper note for taking 800x500 quick-lane screenshots would make layout-fit checks even faster.
### 2026-12-04 08:47 — H291 (gemini, ac76dd7c-f649-4c60-a27f-8c250a4dbfb5, first submit)
- **How was working on this job in our code base?** H291's brief pointed straight at the symptom and H286's screenshot made the visual bug immediately clear. The integrator's --scope reply was quick and caught that the opaque wave shader affects every confirmed-board wave and asked for TEST_YOUR_CODE_THOROUGHLY.sh. One snag: my first Godot probe used a relative --out path (resolved under viewport/ where the directory didn't exist) and wasn't wrapped in job.py run --, so it hung until killed.
- **Any improvements you can think of?** 1) Remind probes/README.md (and probe READMEs) that --out and --shots passed to Godot --path viewport must be absolute paths and should be run via python3 tools/job.py run -- ...; 2) Refresh tests/reference/facetest and tests/reference/mirrortest (and viewport/tests/suites/join.gd) for A49/H286 so TEST_YOUR_CODE_THOROUGHLY.sh passes cleanly.

### 2026-12-04 07:35 — H292 (claude, c1e33680-e26c-4233-b84c-2af4a9c2d93c, first submit)
- **How was working on this job in our code base?** The brief's reading path was right and enough; the quick-step check was what found the real bug (selection not following the row).
- **Any improvements you can think of?** A brief adding an op type could list the two tests that pin the op list (test_op_contracts sample, 99_op_registry) in Touches up front.

### 2026-12-04 07:50 — H293 (claude, 3710ae5b-9bea-413d-8b52-20776dcbc312, first submit)
- **How was working on this job in our code base?** The brief's reading path was right and enough; the one surprise was that a plain face pull never marks its piece, so A48's second half had nothing to key on.
- **Any improvements you can think of?** A brief that relies on a mark (like SSPulledFrom) could say which ops set it; a grep would have saved me a failed run.
### 2026-12-04 08:24 — H294 (codex, 01a24152-9496-73f3-a4f3-c26181e46145, first submit)
- **How was working on this job in our code base?** The reading path and the existing timeout values made the intent clear. The archived midpoint result gave me a concrete place to check input delivery.
- **Any improvements you can think of?** Give each loaded trial its own job.py run limit. Pair the viewport-only quick lanes with the full feature suite to avoid launching two copies of that suite per trial.

### 2026-12-04 08:52 — H295 (gemini, b1b85733-1f9f-4247-998a-cd8c47ae5967, first submit)
- **How was working on this job in our code base?** Clear digest brief; fdbb9fcd and 595cf24a had already landed 10 of the earlier items on main, and P22 small-fix scope let me land 3 doc/pin fixes directly.
- **Any improvements you can think of?** Note that H277 was listed twice in the brief's Entries list (same as in docs/worker-feedback.md), so deduplicating on read in job.py will keep future digest lists exact.

### 2026-12-04 09:21 — H296 (gemini, 151f3e7d-a56a-43f5-ae36-9e0693fe1072, first submit)
- **How was working on this job in our code base?** Clean digest brief with exact entry keys and reading path; H295 was already merged on main so its 3 P22 fixes were easy to verify.
- **Any improvements you can think of?** Deduplicated unread_feedback keys on read in tools/job.py as a P22 fix; remaining live items are in the handoff recommendations.

### 2026-12-04 10:00 — H297 (codex, 01a241b9-1d93-7ad0-b0d6-82a8f4d45233, first submit)
- **How was working on this job in our code base?** The reading path exposed the target-selection bug quickly. The move of the already-flipped component was the hardest part to verify, because the other mirrors still read its hidden inputs. The full recording made that regression visible.
- **Any improvements you can think of?** For recorded suites that split or fuse solids, provide a way to compare fused geometry by component before a reference is refreshed. It would make the exact FreeCAD comparison repeatable without a one-off scratch script.

### 2026-12-04 19:28 — H298 (gemini, f194ce62-1f57-4fb2-922c-5f7923bddfeb, first submit)
- **How was working on this job in our code base?** Brief was accurate and clear; protocol_spec.py also needed op_contracts added to the hello reply schema (handled via protocol_map.py).
- **Any improvements you can think of?** Add tests/op_creations.json to Touches when changing _op_makes/_op_refs contracts, or align tests/op_creations.json[5] with mirror so op_creations.json matches CONTRACT.

### 2026-12-05 12:09 — H299 (codex, 01a2471d-271c-7ca2-b898-695530313e1d, first submit)
- **How was working on this job in our code base?** The scenario wrapper made it possible to check an operation before a later operation could change its result. The fit decision gave me a precise answer for Fully reach on a slope.
- **Any improvements you can think of?** Let --modules restrict ordinary mutation runs, let scoring resume a journal, and keep timed-out trials separate from killed mutations in its summary.

### 2026-12-06 00:08 — H300 (gemini, 968d7e10-6905-4c4d-ae95-8aa165b50214, first submit)
- **How was working on this job in our code base?** Yes, the H300 brief was clear and accurate; the reading path pointed straight to every piece needed, and noting that model_files.gd _reset_model_state clears tool state on model switch helped land that cleanly.
- **Any improvements you can think of?** Nothing blocked me; in the brief, listing viewport/model_files.gd in Touches when a tool needs model-switch reset would match move_tool.gd's existing pattern there.
### 2026-12-06 00:08 — H303 (codex, 01a249e8-ebaa-7261-83a5-e6f981d2811e, first submit)
- **How was working on this job in our code base?** The Session API made it possible to measure real Napkin boards and exercise the existing drawing and export paths in the same native FreeCAD run.
- **Any improvements you can think of?** A reusable FreeCAD probe launcher that isolates configuration and surfaces the first Python traceback would save setup and debugging time on research jobs.

### 2026-12-06 00:24 — H301 (gemini, 181a19b8-e1a6-4e5b-b8b5-981084d28de5, first submit)
- **How was working on this job in our code base?** Brief was accurate and complete; H300 was already merged on main, and the reading path and checks in quick/arc.gd lined up cleanly.
- **Any improvements you can think of?** Nothing blocked; note that test_tool_context.gd checks pres.get_children().filter(MeshInstance3D).size() == 1 before guides, so lazy-initializing dashed_lines in presenter.gd keeps that check green.

### 2026-12-06 01:33 — H302 (codex, codex-alder-1206-002906, first submit)
- **How was working on this job in our code base?** The tool context made the new gesture straightforward. The focused viewport run caught the separate typed-length dispatcher and the existing 1280 px toolbar check. The deep FreeCAD test confirmed that journal-only undo preserves an earlier cut.
- **Any improvements you can think of?** Include the typed-length dispatcher and toolbar fit in the reading path for a tool that takes typed dimensions. Give quicktest.sh a lane selector so workers can rerun one viewport lane through the standard runner under heavy load.

### 2026-12-06 12:55 — H306 (claude, cc5a7597-519d-460d-8687-bfc2f03e0a4c, first submit)
- **How was working on this job in our code base?** H306 done; see handoff Result. Visual check in FreeCAD window not possible from this session (blank screenshots).
- **Any improvements you can think of?** Screenshots of app windows come back blank from a worker session; a way to see FreeCAD's window would let jobs like this verify themselves.

### 2026-12-06 13:45 — H306 (claude, ?, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** H306 return fixed: our camera is marked napkin=1 and refitted each save; FreeCAD's kept. Check added (move 50 m, save again). Still not seen in FreeCAD's window.
- **Any improvements you can think of?** none new
### 2026-12-06 12:47 — H304 (gemini, fc64cb33-da82-431e-86ea-a527b3d671f8, first submit)
- **How was working on this job in our code base?** Brief was clear and well-scoped; note that saved straight lines (pres.loose_lines) already populated edges and edge_direction in inference.gd:point() when on the picked plane, while the model axes and origin were missing.
- **Any improvements you can think of?** None for this job; running quicktest and gate via job.py run worked smoothly.

### 2026-12-06 13:18 — H305 (gemini, c77e2df5-1be5-4756-a34d-0f8e5f8c5407, first submit)
- **How was working on this job in our code base?** The brief noted presenter.gd around line 435-448, though that block actually lived in viewport/main.gd; moving the builder into presenter.gd and calling it from main.gd kept the implementation clean.
- **Any improvements you can think of?** Unlisted quick sections join the lane with fewest sections alphabetically, which is helpful to remember when running a single --quick-lane.
### 2026-12-06 13:18 — H314 (codex, 01a24cb6-1632-7c10-ab6c-135007ad168f, first submit)
- **How was working on this job in our code base?** William’s two original files and H229’s helpers made the trial concrete. Testing STEP solid bounds exposed a placement error that the solid count alone missed.
- **Any improvements you can think of?** Read the saved occurrence and copy counts into the brief, and include a translated row in the STEP check. Use separate fixtures for eight- and forty-station timings.

### 2026-12-06 13:45 — H306 (claude, ?, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** H306 return fixed: our camera is marked napkin=1 and refitted each save; FreeCAD's kept. Check added (move 50 m, save again). Still not seen in FreeCAD's window.
- **Any improvements you can think of?** none new

### 2026-12-06 14:08 — H315 (gemini, a1ead002-e827-4fe3-b389-59ae809a35be, first submit)
- **How was working on this job in our code base?** Clean digest brief; the 11 entries were easy to extract by heading and verify against main.
- **Any improvements you can think of?** Added --lane N to tools/quicktest.sh as a P22 small fix from H302; remaining 7 live recommendations are in the handoff response.
### 2026-12-06 15:21 — H316 (gemini, 2fe3bb03-481d-4d91-afa4-b11590c78da1, first submit)
- **How was working on this job in our code base?** Brief and H314 spike docs were clear and directly usable; switching new_board to PartDesign::Body mechanically required updating call sites in move.py, plane_fit.py, export.py, naming.py, assembly.py, and property_panel.gd.
- **Any improvements you can think of?** Note in H316-style briefs when switching a core container type that sibling worker modules checking obj.TypeId == 'App::Part' will need mechanical updates, and keep test_link.py / test_link_composite.py helpers feature-type agnostic.

### 2026-12-06 15:46 — H319 (gemini, d5541ccb-94a7-4cd6-a104-104893cfa6dc, first submit)
- **How was working on this job in our code base?** Clear brief and references. Reproducing H306's Part.getShape undo bug required a rejected op right before save() without a prior world_shape call; tools/gate.sh was updated as a P73 call-site consequence of tools/test_scope.py.
- **Any improvements you can think of?** List tools/gate.sh in Touches when a brief changes how tools/test_scope.py drives resolve_gate_plan.
### 2026-12-06 14:12 — H309 (codex, 01a24ce4-0c8d-7881-8a1c-8fe76ac8b7a1, first submit)
- **How was working on this job in our code base?** The reference formats and plank checks were clear. The old whole-board clicks in the Move and Properties fixtures exposed exactly which callers needed the new three-click setup.
- **Any improvements you can think of?** Call out the existing entered-board fixtures in the reading path when a brief changes what a click selects. The dedicated ToolContext run separated interface verification from time spent waiting for shared test lanes.
### 2026-12-06 15:00 — H306 (codex, 01a24d19-6285-70a1-8c98-c1ec31c531f6, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** The return notes gave me a failing command, a named undo case and a likely cause. Making the deep scenario run on camera and save changes up front would have caught the regression before review.
- **Any improvements you can think of?** For FreeCAD GUI review on macOS, capture the opened viewport through activeView().saveImage from an isolated macro. It verifies the opening camera directly and does not depend on a desktop screenshot.
### 2026-12-06 15:15 — H320 (claude, 5d62abc4-8193-4063-be5a-a92b5b065534, first submit)
- **How was working on this job in our code base?** Brief was clear; forcing the lock via env var made the check easy. The by-hand run took 8 minutes because the budget check only happens after the gate.
- **Any improvements you can think of?** A NIGHT_SKIP_MUTATION / dry-run knob and a way to point the record at a scratch file would avoid touching the real napkin-night.jsonl when testing.
### 2026-12-06 15:23 — H321 (claude, 83bb0f27-2fa9-4615-b0c5-50aae1fa314e, first submit)
- **How was working on this job in our code base?** The brief was clear. The untaken worker has no transcript to watch, so I used the tty's CPU time; say if you would rather have a transcript check.
- **Any improvements you can think of?** A gate verdict that names the test file would make triage exact; today it matches check names against test_inventory.json.

### 2026-12-06 15:55 — H307 (gemini, fe7a9e16-cab7-4666-bb6f-8a1d3fc98f8c, first submit)
- **How was working on this job in our code base?** Very clear, enjoyable design brief with crisp constraints (U05, G20, 24x24 SVG under 4 KB, offline index.html).
- **Any improvements you can think of?** Could note explicitly whether the 4 non-tool toolbar buttons (Undo, Redo, Drawing, Properties) should also get icons — I included them so the full toolbar strip can be compared cleanly.
### 2026-12-06 15:59 — H312 (claude, f430dace-6cc9-4665-8c59-0c78be1ab109, first submit)
- **How was working on this job in our code base?** Clear brief; the colour list from G20 made choosing the palette quick.
- **Any improvements you can think of?** A design job could say up front that a builder script for index.html is welcome, since file:// pages can't load the SVGs and an <img> can't take the page's ink colour.
### 2026-12-06 16:00 — H313 (codex, 01a24d59-f4b1-7863-a2f7-387beea31906, first submit)
- **How was working on this job in our code base?** The registry constants and toolbar builder provided enough information to render an independent mock and verify its order and shortcuts offline. The docs-only quick gate kept the check focused.
- **Any improvements you can think of?** The claim printed an older brief even though main had corrected its Touches line. Fast-forwarding fixed it here. Prefer showing the brief from the actual selected worktree base and flagging a newer version on main when they differ.
### 2026-12-06 16:05 — H322 (gemini, 344d9c56-bc1c-4c73-97e8-f4a3ef454f9b, first submit)
- **How was working on this job in our code base?** Clean digest brief; GET_A_JOB.py branched h322 from origin/main before local main had H322-feedback-digest.md so merging local main into the worktree restored the brief.
- **Any improvements you can think of?** Have GET_A_JOB.py branch from local main (or fall back to main when main is ahead of origin/main) so newly generated digest briefs exist immediately on checkout.

### 2026-12-06 16:25 — H324 (gemini, 97660490-af9a-4840-b909-5428fd0e5358, first submit)
- **How was working on this job in our code base?** Clean digest brief; merging local main into the h324 worktree restored H324-feedback-digest.md after GET_A_JOB branched from origin/main.
- **Any improvements you can think of?** Same as H322/H313: have GET_A_JOB.py fall back to or flag local main when main has a newly generated or amended brief.
### 2026-12-06 17:18 — H310 (claude, 6f90468e-62f4-49e2-92a3-058a22ef875c, first submit)
- **How was working on this job in our code base?** The brief's reading path was right and enough; H302's response told me the three mechanical edits (op prefix, measure box, segment padding) that a new tool needs but no guide listed, so I added them to tools/CLAUDE.md step 3. Two quiet failures cost the most: document.add_op refusing an unknown op type with only push_error, and quick-test _shot needing an await.
- **Any improvements you can think of?** 1) Let measure_box ask the tool (a takes_length() method) instead of a hardcoded list of tool ids, and derive OP_PREFIXES from hello's op_contracts, so a new op or tool touches one file. 2) Probe Godot's concave ray picking the bottom face through the top on some views (details in H310's response): Select's face pick shares it.
### 2026-12-06 16:58 — H325 (gemini, 0764af92-e2e4-4db6-8a23-36ac17fa8157, first submit)
- **How was working on this job in our code base?** None: repro and fix were straightforward once export() was included in the replay.
- **Any improvements you can think of?** worker/save_check.py and worker/test_save_check.py were unmapped in tests/test_coverage.json, so quicktest/gate fell back to scope full (12 min under load); running test_inventory.py --coverage would map them to save_check only.

### 2026-12-06 19:13 — H317 (gemini, 89fae8a6-71dd-411f-af0a-ea74c0824b81, first submit)
- **How was working on this job in our code base?** The H314 and H229 spike docs gave exact FreeCAD 1.1.4 evidence (setElementVisible, AlwaysSyncPlacement, ExpandArray=False, world-shape STEP fallback) that prevented hours of trial and error; the ArrayMember/ArrayAssembly adapter cleanly unified single-Body and App::Part component rows while keeping a row of 40 to 13 objects.
- **Any improvements you can think of?** List worker/deletion.py, worker/visibility.py, worker/object_properties.py, worker/naming.py, worker/plane_fit.py, worker/session.py, worker/update_old_files.py, and viewport/tests/quick/{linked,properties}.gd in Touches when a job changes core row representation or detach-on-move semantics.
### 2026-12-06 17:37 — H326 (gemini, d4d951a2-4e52-4773-87ea-237bc6e8c598, first submit)
- **How was working on this job in our code base?** No surprises; H322's recommendations and reading path matched main cleanly, and H324 had already landed item 2.
- **Any improvements you can think of?** Running RUN_THE_NIGHT_TESTS.sh with NIGHT_FORCE_LOCKED=1 still runs NAPKIN_SCENARIO_DEEP=1 across all 33 feature suites (~11m25s), which exceeds job.py run's 10m default unless --limit 1200 is passed; a --fast-dry-run or --limit note in RUN_THE_NIGHT_TESTS.sh would help.
### 2026-12-06 18:07 — H323 (claude, 1bf711a6-e5f9-4f18-855d-b63ec1cfcd4a, first submit)
- **How was working on this job in our code base?** Brief was clear. ImageMagick's SVG renderer drops strokes; Godot's rasteriser is the one to use. No picked Fillet icon, so it keeps its text label.
- **Any improvements you can think of?** Say in the brief which renderer the contrast check may use, and that Fillet has no pick.

### 2026-12-06 19:43 — H327 (claude, b0970a0f-fd16-4bf2-bc8f-23b7dc295d75, first submit)
- **How was working on this job in our code base?** Marked done by the integrator: the work and response were committed before William's Mac shut down; the resumed session sat idle (resume bug).
- **Any improvements you can think of?** none

### 2026-12-06 21:25 — H328 (claude, eb73d8f4-13cd-44a3-94df-a15597e50985, first submit)
- **How was working on this job in our code base?** The brief was clear; the Result line is only the vertex-to-rounded-box excess, which is 0 by construction for a draft inside it.
- **Any improvements you can think of?** A quick-test helper to fetch a section's screenshots path would save digging through scratch folders.

### 2026-12-06 22:11 — H329 (gemini, bc2cadb7-20c4-4c47-b67d-d1c81df6ce75, first submit)
- **How was working on this job in our code base?** Clean digest brief; tools/freecad_probe.py made checking Untitled.FCStd's Fillet BoundBox before vs after tessellate(0.1) take seconds.
- **Any improvements you can think of?** none
### 2026-12-06 21:14 — H317 (gemini, gemini-birch-1206-1950-89fae8a6, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** William's three reference FreeCAD files (Standard array, nudged array, dislocated array) made A56's exact FreeCAD 1.1.4 representation unambiguous; PartDesign::LinearPattern with Spacings + upstream VarSet IntervalX for PointArray stations worked cleanly with 1-step undo and 13 objects for a row of 40.
- **Any improvements you can think of?** Document in worker/CLAUDE.md that Draft.make_point_array(use_link=True) requires a Shape-bearing container (Part::Compound, not App::DocumentObjectGroup) and that putting IntervalX on an upstream App::VarSet avoids a cyclic DAG with station point expressions.

### 2026-12-06 21:55 — H308 (codex, 01a24e89-acf7-73a2-85c8-547d58b96dcd, first submit)
- **How was working on this job in our code base?** The native structure and acceptance sequence were clear. The supplied seven-station journal and the pre-existing Move recording mismatch needed separate verification.
- **Any improvements you can think of?** Count the stations from the saved journal when citing a fixture. Run recorded suites on the parent when a change follows a native representation migration.

### 2026-12-06 22:07 — H308 (codex, ?, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** A57 gave a precise native feature-tree target. The H317 worker test was a useful reference for insertion after the pattern.
- **Any improvements you can think of?** Check Make Unique and off-axis conversion whenever a job adds native features after a LinearPattern. Capture a main recording before changing any recorded fixtures.

### 2026-12-06 22:39 — H332 (claude, 95fe4bd1-ea34-49e4-9cd9-6f52bbf62e93, first submit)
- **How was working on this job in our code base?** The resume cause was findable only by noticing the prompt appears in no transcript; the brief's reading path pointed elsewhere but was a fair start.
- **Any improvements you can think of?** A test that builds each agent's launch/resume command and checks the prompt is positional (not after a list option) would catch this class; workflow tools get no tests, so a probe stands in.

### 2026-12-06 22:43 — H333 (claude, a2790821-204f-4f48-9fdf-584daf706b20, first submit)
- **How was working on this job in our code base?** Brief was clear. Codex/Gemini real checks had no safe live target.
- **Any improvements you can think of?** A dummy agent window per kind would allow safe real typing checks.

### 2026-12-06 22:48 — H334 (claude, e326df6c-41d7-4d48-9b49-b7245162e925, first submit)
- **How was working on this job in our code base?** Brief was clear; main staying dirty after the abort was found by a debug print.
- **Any improvements you can think of?** Say whether handoff/BOARD clashes count as unsettled (I included them).
### 2026-12-06 22:27 — H330 (gemini, b8fd8816-3f74-4bd2-ba6b-9390d4c7ddc9, first submit)
- **How was working on this job in our code base?** The brief's diagnosis pointed at ArrayMember, while inspecting movetest's saved model.FCStd with freecad_probe.py showed b8-b10 were App::Link instances under App::Placement pointing at the pattern-host Body; everything else in the brief was accurate and clear.
- **Any improvements you can think of?** Nothing needed: freecad_probe.py made inspecting model.FCStd immediate, and TEST_YOUR_CODE_THOROUGHLY.sh --gate-ui-only reproduced movetest in 16s.

### 2026-12-06 22:37 — H331 (gemini, 7021302a-6230-4073-9ad0-9219e7c1901a, first submit)
- **How was working on this job in our code base?** Clean, well-scoped brief; freecad_probe.py made comparing BoundBox, optimalBoundingBox(), and tessellate(0.1) on both 200 boards and the scenario fixture fast and direct.
- **Any improvements you can think of?** None — optimalBoundingBox() with 6-decimal rounding and void-shape fallback solved it cleanly.

### 2026-12-06 23:22 — H335 (gemini, 62a31391-b4ad-47f7-9816-60f6b8b0509b, first submit)
- **How was working on this job in our code base?** Clean digest brief; H332 and H333 were clearly flagged as unmerged, and all 6 move mismatches matched H331's already-merged fix.
- **Any improvements you can think of?** none

### 2026-12-06 23:49 — H318 (codex, 01a24eb7-17e0-76e1-a082-4448d3b7a2ba, first submit)
- **How was working on this job in our code base?** A58 resolved the cut scope. H314's native fixtures and H330's per-station shape helpers made the implementation and its checks concrete.
- **Any improvements you can think of?** Put the one-copy, Draft-row, and vertically stacked LinearPattern cases beside the component fixture early. They exposed outside-scope issues that horizontal copies could not show.

### 2026-12-07 00:22 — H311 (codex, 01a24f10-8a3b-7bf0-ad47-c2083fe56d8e, first submit)
- **How was working on this job in our code base?** The brief pinned the operation semantics and cube volumes. The scope answer let the Solid Tools drafts use the same confirmation and replacement lifecycle as the other tools.
- **Any improvements you can think of?** Include overlapping receivers, a single linked copy, and a Draft component row in future Boolean briefs so the native storage and scope cases are exercised together.

### 2026-12-07 08:19 — H339 (claude, 8504997e-82f9-471b-9f95-c66795f9e090, first submit)
- **How was working on this job in our code base?** Clear brief. The real cause (api-request-blob rows blanking the claim's finish time) was not the several-jobs-in-one-session case the brief assumed; H332-H334 each had their own session. A print of the claim's finish time found it.
- **Any improvements you can think of?** Say in the brief that a merge-time measuring step should be quick; a stray cat waiting on stdin cost me a 12-minute hang of my own making.

### 2026-12-07 08:35 — H341 (claude, f86f2bb4-e0f5-4a9f-8fb8-4b263ad3ddd5, first submit)
- **How was working on this job in our code base?** Brief was clear; its check 'lists today's twelve files' can't hold with a 20-job window that also drops entries (3 now).
- **Any improvements you can think of?** Briefs could say which window defines the list when also asking for self-dropping entries.
### 2026-12-07 08:38 — H336 (gemini, 146cbcb3-0fcd-45ab-b170-67e09c1a24f1, first submit)
- **How was working on this job in our code base?** The brief's reading path, explicit Keep list, and verify-first conversion step made retiring the old layout surgical and safe.
- **Any improvements you can think of?** Note in future briefs when a listed model file (like models/model.FCStd) is gitignored and only in the main checkout, and fix tools/freecad_probe.py's bytes/str endswith bug on timeout.

### 2026-12-07 09:34 — H337 (claude, cd368b71-39b0-49b6-b376-ab686e703b46, first submit)
- **How was working on this job in our code base?** Brief clear. The --coverage run hung >10 min, so I renamed the coverage entries by script.
- **Any improvements you can think of?** BSD sed -i swallows the next arg; test_inventory --coverage needs a faster path.
### 2026-12-07 08:56 — H347 (gemini, 7f977520-ff04-4fd5-94ba-f328f69d885c, first submit)
- **How was working on this job in our code base?** The brief was clear and focused; Presenter.AXIS_EXTENT was already shared with axes.gd.
- **Any improvements you can think of?** None — the Touches, Checks, and Result line matched the codebase cleanly.

### 2026-12-07 09:11 — H345 (gemini, bc6d2538-900a-4e94-92fc-88bbf30da1a6, first submit)
- **How was working on this job in our code base?** Smooth job; note that freecadcmd sets sys.executable to freecadcmd itself, so spawning Python CLI tools from a freecadcmd test needs shutil.which('python3').
- **Any improvements you can think of?** None; RUN_ONE_TEST.sh and TEST_YOUR_CODE_FAST.sh gave fast, clear feedback.

### 2026-12-07 09:44 — H338 (claude, 9a101d55-0b1a-4039-8f25-10dba4a1bf98, first submit)
- **How was working on this job in our code base?** The brief fit; reading path was accurate. Slow part was the 5 min quick run.
- **Any improvements you can think of?** Brief could say sharing already needs an equal script hash, which makes the op-coverage option moot.

### 2026-12-07 09:55 — H342 (claude, a2595dca-b653-4551-a47b-d1c41cc23edf, first submit)
- **How was working on this job in our code base?** Brief was clear; the palette-by-preload (no class_name) wasn't stated and cost one parse-error round.
- **Any improvements you can think of?** A probe helper to run one extra section in a lane without editing QUICK_LANES, and a shots dir that is created for you.

### 2026-12-07 10:08 — H344 (claude, 5dc865ca-d74a-4173-a05f-37b304cae803, first submit)
- **How was working on this job in our code base?** Brief was clear; reading path pointed at the right files. Quick mode skips the physics tick, so my first test passed without the bug until I awaited physics frames.
- **Any improvements you can think of?** A note in viewport/CLAUDE.md that physics-based picking in quick sections needs physics_frame awaits would save the first false pass.
### 2026-12-07 10:11 — H348 (claude, 7283c344-cf5a-4e77-8335-f6609efd0a1c, first submit)
- **How was working on this job in our code base?** Brief was clear; the monitor's history was stale so the live path was checked with a fake history file.
- **Any improvements you can think of?** A CODEX_USAGE_DIR-style fixture in a test would keep the live path covered; workflow tools get no tests so none added.
### 2026-12-07 10:19 — H349 (claude, b2e0a018-208e-4016-b5bf-c1ad186fe52a, first submit)
- **How was working on this job in our code base?** Brief was clear. Gap: it didn't say FreeCAD's AI_POLICY.md bars AI-written PR text, so 'PR text ready for William' became facts-to-write-from. Build needed Homebrew LLVM (AppleClang 17 can't do main's C++23); cmake errors were quick to follow.
- **Any improvements you can think of?** Briefs for outside-project contributions could name the project's AI/contribution policy up front, and list build prerequisites already known on this Mac.

### 2026-12-07 11:19 — H350 (claude, d49472e4-762d-4ece-985f-b936e17f9ed6, first submit)
- **How was working on this job in our code base?** Brief was clear; the Touches guess (push.py, circle_tool.gd) was wrong, the bug was in the grid snap and face match. Quick lane numbering (circle is lane 6) cost me two runs.
- **Any improvements you can think of?** quicktest.sh --lane=N could print which lane holds a named section; a --section=name option would save lane lookups.

### 2026-12-07 12:07 — H352 (claude, 1a607ade-67d5-42e3-841f-cc2949a8c18e, first submit)
- **How was working on this job in our code base?** Clear digest brief; reading only the listed entries kept it cheap. Checking against main was quick with grep.
- **Any improvements you can think of?** none
### 2026-12-07 14:03 — H340 (gemini, aaf8f734-5ae8-415c-be54-b3af29946463, first submit)
- **How was working on this job in our code base?** The G18 design-first gate with the integrator's five concise conditions kept BoardRef genuinely lean and prevented speculative properties from accumulating, and the per-module quick-test loop caught a latent rows.py deletion bug immediately.
- **Any improvements you can think of?** Adding a coverage entry (or fallback scope) for new worker modules like board_kinds.py would let per-module commits run the dense ~30s test instead of full ~2m features on every step; also a tiny 200-board micro-benchmark script in tools/ or probes/ would make checking big-model overhead (condition 3) effortless.

### 2026-12-07 14:53 — H343 (gemini, 838bf931-02fc-4b98-bfb4-c9cdbb4f8749, first submit)
- **How was working on this job in our code base?** The brief and integrator scope answer were crisp and clear; the only small surprise was that Request 3 (preference tunables) and the protocol bump weren't in the initial Touches list, which the integrator resolved in 20 seconds.
- **Any improvements you can think of?** Briefs that add bodies.json fields or preference tunables could auto-include worker/serve.py, viewport/preferences.gd, and viewport/live_preferences.gd in BUILD_THE_TOUCHES.py.

### 2026-12-07 15:19 — H346 (claude, cf3909af-a5ed-4a35-937d-11f359d66244, first submit)
- **How was working on this job in our code base?** The brief's failure did not reproduce: update() already rewrites the stored plane every refit; I spent several runs on cut shapes (rects can't be drawn past a face, so use a face push_pull).
- **Any improvements you can think of?** Briefs for 'could pick the wrong face' bugs should say whether it was seen failing; a scenario run takes ~2 min so a one-test runner for a single scenario file would help.
### 2026-12-07 15:21 — H351 (gemini, 5fc75e0c-fe26-43f8-aac9-160770bdd2ea, first submit)
- **How was working on this job in our code base?** Measuring all 5 items upfront on the 200-board fixture was super clear and immediately caught that 3 of 5 (H255 autosaves, H266 content-named meshes, H266 wave warm-up) were already done on main; benchmarking candidate shape fingerprints before coding caught that Face.Area/CenterOfMass took 1.8 s while exportBrepToString()+sha1 took 69 ms and is exact.
- **Any improvements you can think of?** Note in H351-style backlog briefs which prior jobs (H255, H266) already landed parts of the work, or keep the measure-first instruction (which worked great here). Also a helper flag on freecad_probe.py to suppress FreeCAD's Recompute percentage spam would make timing logs much cleaner to read.

### 2026-12-07 19:00 — H354 (claude, claude-ash-1207-180709, first submit)
- **How was working on this job in our code base?** The brief was clear; the design-first step with William's answer worked well. Sticky variants collided with existing per-gesture behaviour (Push/Pull Option, Move Copy), which only the quick test showed; the brief could name which modes are one-shot.
- **Any improvements you can think of?** A way to run one quick section with --shots and light/dark choice would have saved a full quick run for the screenshots.

### 2026-12-07 19:40 — H355 (claude, 4fac0466-6196-4045-83c9-a335e72e8145, first submit)
- **How was working on this job in our code base?** Brief was clear; H354's arrow made this quick. The registry quick test's fixed-button list needed the two new buttons (not in Touches).
- **Any improvements you can think of?** A quick-test option to run one section in light or dark would save the --quick-lane=2 --appearance=light workaround for theme shots.
### 2026-12-07 20:33 — H353 (gemini, 4b5c1488-c787-4145-bcc4-ab8650085e2a, first submit)
- **How was working on this job in our code base?** Crystal-clear brief with exact acceptance checks and budget caps; the integrator's mid-job catch on the hung monolithic GUI test saved time and led cleanly to the per-module comparison.
- **Any improvements you can think of?** For future FreeCAD pixi worktrees, building baseline and patched from the same source path or setting ccache path-rewriting per-worktree avoids ccache misses across src vs src-baseline, and running GUI tests per-module with a timeout from the start avoids FreeCAD's upstream macOS BIM dialog hang.

### 2026-12-07 20:41 — H356 (claude, claude-larch-1207-201605, first submit)
- **How was working on this job in our code base?** Brief was clear. The one hidden trap: FreeCAD's Chamfer measures Size from a face order that differs per edge, so the brief's 'first distance on the reference face' needed a geometric rule plus a per-edge probe; a note about that in the brief would have saved a probe round. The op-contract sample test needs special-casing for any op with a mode string.
- **Any improvements you can think of?** Quick test prints nothing for passing steps, so confirming that my new steps ran meant running Godot by hand; a --section flag or a printed per-section pass count would help. The 'full' feature run on every new-file change (no coverage mapping) added ~2 minutes.

### 2026-12-07 20:53 — H357 (gemini, 05841558-21df-46df-8d49-4f629d9114b7, first submit)
- **How was working on this job in our code base?** The brief was crystal clear and well-scoped: listing cases (a)-(e) plus the exact design questions made probing fast and productive, and freecad_probe.py + job.py wait worked smoothly with zero friction.
- **Any improvements you can think of?** Minor note: the brief's footer still said H356 wasn't merged yet even though H356 was already on main; a tiny freshness check when printing the brief on GET_A_JOB.py could omit stale unmerged notes.

### 2026-12-07 21:28 — H360 (claude, claude-birch-1207-210656, first submit)
- **How was working on this job in our code base?** The brief was clear and the probe-first order worked; the contract tests wanted literal CONTRACTS (ast), so two dict copies were needed and the sample builder needed an inside edge for profile_add. A way to run one scenario file alone would save a minute per iteration.
- **Any improvements you can think of?** Let test_scenario.py take --only <file> so a new scenario runs alone; document in the brief template that CONTRACTS must be a literal list.
### 2026-12-07 20:59 — H359 (gemini, 5393648b-5f03-4e5d-9156-789006103448, first submit)
- **How was working on this job in our code base?** Digest brief was clear and fast; reading only the 10 listed entries in docs/worker-feedback.md and checking main's exact lines took just a couple of targeted reads, and tools-scope quicktest ran in 34 s.
- **Any improvements you can think of?** none
### 2026-12-07 21:06 — H358 (claude, 4c295c8e-7ad6-43bf-986e-c0eaf242598e, first submit)
- **How was working on this job in our code base?** Brief was clear; the reading path was enough. Probing needed no app code. The wait gave an answer to all five questions.
- **Any improvements you can think of?** A probes/ common helper for placed sketches in a Body would save the next probe writing one; the Group[-1] trap is worth a line in worker/CLAUDE.md.

### 2026-12-07 22:36 — H364 (claude, 3d4131a1-9c72-4e7f-ba3e-3164317c8fa9, first submit)
- **How was working on this job in our code base?** Brief was clear; design-only job needed no tests. Unsure: dashed/solid outline is untested in the real viewport.
- **Any improvements you can think of?** Brief could name ui.gd's Solid group helper as the pattern to copy.
### 2026-12-07 21:51 — H365 (gemini, fedc3dc8-2ef3-45c7-86b0-82d034323a10, first submit)
- **How was working on this job in our code base?** The H365 brief clearly laid out the exact reading path (ui.gd, menus.gd, select_tool.gd, assembly.py, move.py) and rulings (A53, A58, I85, I97, I99, I100), making it fast to design without touching code.
- **Any improvements you can think of?** Note in the brief that select_tool.gd lives under viewport/tools/select_tool.gd rather than viewport/select_tool.gd.

### 2026-12-07 22:07 — H363 (claude, b5fefc75-8ef4-4a6b-821a-efc33aa2885c, first submit)
- **How was working on this job in our code base?** Clear brief and the probe note on Part.BSplineCurve saved time. Surprise: native_region worked for curves but model._add_face_wires_to_sketch quietly discretized any non-circle edge, so the pushed solid was faceted; not in Touches. inference.gd assumed every faceted drawing has an arc midpoint (script error, not a QUICK FAIL line). L toggling the variant broke six older quick tests that press L.
- **Any improvements you can think of?** Touches could list worker/model.py and viewport/inference.gd for any new drawing kind; the quick summary prints 0 failed when a lane only had SCRIPT ERRORs, so it could say so.

### 2026-12-07 22:34 — H366 (gemini, c071ed91-d397-4ff2-9757-4d300e2e9686, first submit)
- **How was working on this job in our code base?** The brief and tools worked smoothly; registry.gd's icon and fixed-label checks plus models.gd's menu check caught our new toolbar button and Help menu right away.
- **Any improvements you can think of?** Ensure GET_A_JOB.py prints the exact same numbered items as docs/handoff/H0NN-*.md (item 5 about bundle read-marking and queue_feedback_digest was in docs/handoff/H366-feedback-box.md on main but omitted from GET_A_JOB.py's stdout).
### 2026-12-07 20:59 — H359 (gemini, 5393648b-5f03-4e5d-9156-789006103448, first submit)
- **How was working on this job in our code base?** Digest brief was clear and fast; reading only the 10 listed entries in docs/worker-feedback.md and checking main's exact lines took just a couple of targeted reads, and tools-scope quicktest ran in 34 s.
- **Any improvements you can think of?** none

### 2026-12-07 22:40 — H367 (gemini, 3017b236-1670-4d79-9653-835c642c8f70, first submit)
- **How was working on this job in our code base?** The brief's line numbers and references to H359's digest made all six items straightforward to locate and implement; the one subtle detail was RUN_ONE_TEST.sh needing '--' before extra args for freecadcmd/godot.
- **Any improvements you can think of?** None — all six fixes are now in place for future workers.

### 2026-12-07 23:01 — H368 (gemini, dcc9423b-1029-404f-b983-1de11fe0f058, first submit)
- **How was working on this job in our code base?** Digest brief was clear and well-scoped; checking Document.xml in the local model quickly explained all 4 move prediction mismatches, and turning H363's SCRIPT ERROR report into a P22 small fix in tools/quicktest.sh was smooth.
- **Any improvements you can think of?** none
### 2026-12-07 23:11 — H361 (claude, 22fb5b86-709e-4f32-9c0e-b918d21bad6e, first submit)
- **How was working on this job in our code base?** The quick summary printed 0 failed while a SCRIPT ERROR (nonexistent ctx.ui method) had aborted a section; grepping the log for SCRIPT ERROR caught it.
- **Any improvements you can think of?** Make quicktest.sh count SCRIPT ERROR lines as failures in its summary; add a check that fails when a tool calls a method its ctx capability lacks.

### 2026-12-07 23:27 — H361 (claude, h361-resume-1207-232248, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** The fillet tool's variant is kept between tools, so my new quick section left Profile cut selected and broke the next section (variants); a section should restore the variant it changed.
- **Any improvements you can think of?** Make the quick harness reset every tool's kept variant between sections so a section can't leak state into the next.

### 2026-12-08 00:00 — H362 (claude, c96838c1-70f2-454d-b5fa-435e720c6c58, first submit)
- **How was working on this job in our code base?** The brief fit well; the 'Today' recheck from the integrator saved me writing library helpers twice. Unclear: whether Add should draw the reflected curve.
- **Any improvements you can think of?** A quick-test SCRIPT ERROR still hides behind '0 failed' (a bad method name Library.duplicate only showed in the log); the summary line should count them.

### 2026-12-08 07:17 — H369 (gemini, 69fa80ff-fb7d-4f3c-b767-efeb710b10bc, first submit)
- **How was working on this job in our code base?** No surprises in the brief; the integrator's mid-job message narrowing Touches to viewport/tests/quick/move.gd and worker/scenario/97_plane_fit_refit.py was clear and prevented any overlap with H370.
- **Any improvements you can think of?** Note that exposing a new method on ctx.model requires updating ALLOW in viewport/test_tool_context.gd, and that unconfirmed fit ops in push_tool.gd leave body_tris at pre-fit length until confirmed.
### 2026-12-08 07:30 — H370 (claude, a874b54e-e0f2-4030-a59c-ca0c85e50925, first submit)
- **How was working on this job in our code base?** The brief's reading path was exactly right: the probe and move.py's op_move told me almost everything. What I'd have liked: a line saying the contract test's sample maker only knows some field kinds (finite number and Direction crashed it silently with no traceback in the log).
- **Any improvements you can think of?** Make test_op_contracts print a traceback when _prepare_op raises instead of dying with no summary; and give tools a ctx.view method for a solid in-front ring (I borrowed see_through) so a protractor or gauge doesn't fight Fillet's overlay.

### 2026-12-08 07:45 — H371 (gemini, 1a5f1aec-2d6e-437a-b02d-2339f1caa0db, first submit)
- **How was working on this job in our code base?** The H371 brief was clear and well-scoped; probing PolarPattern and Draft.make_polar_array in FreeCAD 1.1.4 confirmed 360-degree spacing and overlapping-solid detection right away.
- **Any improvements you can think of?** Note in H371-style follow-up briefs when local main is ahead of origin/main so workers know to fast-forward merge main after GET_A_JOB.py.

### 2026-12-08 08:09 — H372 (gemini, b4846b6d-235c-4387-bc9a-04509381d4e3, first submit)
- **How was working on this job in our code base?** The brief was clear and well-scoped; TiltPlane fit cleanly into the four tools, and the only gap found was profiles.gd register_rect not yet reading plane.xdir.
- **Any improvements you can think of?** Adding plane.xdir support in profiles.gd register_rect and noting in the brief that Tab must be routed in keys.gd before_gui would make future plane-based tools even smoother.

### 2026-12-08 08:28 — H376 (gemini, 93b85200-f2d4-4337-9009-276e93862a1b, first submit)
- **How was working on this job in our code base?** The brief was super clear and well-scoped; pointing straight to _cut_component_boards, selection.gd, and the exact I103/A52/A58 rulings made tracing the interactions between reach, outside_push_scope, and edit_blocked straightforward.
- **Any improvements you can think of?** Updating Touches to mention viewport/tool_context.gd (for SelectionCapability) and noting that PROTOCOL_VERSION now lives only in worker/serve.py (not viewport/main.gd) would make the brief's file list even tighter.
### 2026-12-08 07:59 — H377 (claude, c4a4ff1b-d5cf-4681-b860-6e742f5e3645, first submit)
- **How was working on this job in our code base?** Brief clear; the Draft-row half was already bound, and array_number deleting unique pieces beyond the count contradicts the brief's 'stays' line (kept existing).
- **Any improvements you can think of?** Brief could name which row kinds need change; RUN_ONE_TEST --models wants the .py suffix, undocumented.

### 2026-12-08 08:32 — H379 (claude, 70c5ca68-0c22-4108-91a2-d4339e2325e9, first submit)
- **How was working on this job in our code base?** Brief clear. take crashed with a missing brief file because the worktree was cut from an older main; git merge --ff-only main fixed it.
- **Any improvements you can think of?** Make take create the worktree from main's tip, or check the brief exists and merge main itself.

### 2026-12-08 11:00 — H373 (gemini, cb57e214-a66d-4ffb-8bea-cef13b760ae3, first submit)
- **How was working on this job in our code base?** The H373 brief and probe t295_connect.py were crystal clear, and the exact probe volumes made verifying zero-twist lofts and smooth-vs-ruled bounds fast and unambiguous.
- **Any improvements you can think of?** When adding a new op with an optional created body or section face refs, listing worker/session.py (creations) and worker/scenario/context.py (named_boards) in Touches (or BUILD_THE_TOUCHES --new-op) would save two P73 touches.

### 2026-12-08 11:12 — H378 (gemini, d60dc6ea-cf38-423a-b038-f2ca285c8015, first submit)
- **How was working on this job in our code base?** Brief was clear and complete: reading path (menus.gd, selection.gd, ui.gd, level_trail.gd, selection_view.gd) pointed straight to the Solid button pattern and existing outline/trail helpers; only surprise was viewport/test_tool_context.gd pinning 'Assembly 1' (resolved under P73) and viewport lanes being skipped due to .git/napkin-no-windows until 17:00.
- **Any improvements you can think of?** Consider noting in the brief when viewport/tools/select_tool.gd hint text is outside Touches if window-wide hint wording is requested; also consider whether quicktest.sh skipping viewport lanes due to .git/napkin-no-windows should be surfaced as a reminder for post-17:00 review.
### 2026-12-08 11:07 — H380 (claude, b7701ef5-7e51-482f-850f-1be58142f378, first submit)
- **How was working on this job in our code base?** Brief was clear; take already merged main on clean stacks, only the conflict path needed changing. Viewport lanes skipped by the no-windows file, so the harness change is untested in a window.
- **Any improvements you can think of?** A GDScript variable-name clash only showed in the single-test log, not as a QUICK FAIL; a way to queue a windowed run for later when lanes are skipped.

### 2026-12-08 11:24 — H374 (gemini, 1345c7f1-815f-4666-b109-4305f95e45bb, first submit)
- **How was working on this job in our code base?** The brief's warning about 0.001 mm snapping gaps and testing with freecad_probe.py immediately showed that SubShapeBinder splits into multiple wires at 0.001 mm, so bridging with JoinedPathProxy only when needed kept exact paths native while handling snapping tolerances cleanly.
- **Any improvements you can think of?** Nothing blocked; .git/napkin-no-windows was active until 17:00 so live Godot viewport quick lanes and screenshots were skipped.

### 2026-12-08 11:39 — H375 (gemini, 3d7cca54-2252-4ed6-8390-2ec1d4d9502b, first submit)
- **How was working on this job in our code base?** The H375 brief was clear and accurate; probes/H358-four-features/t294_point.py and worker/loft.py made the FreeCAD SubtractiveLoft and point-only sketch placement straightforward. Note that .git/napkin-no-windows is active until 17:00 so live viewport quick tests and screenshots were skipped during this run.
- **Any improvements you can think of?** Mention in scenario test helpers or brief tips that Session.save(outdir) writes to self.path while Session(tmp, fresh=True) is the right pattern for save-and-reopen tests.

### 2026-12-08 11:52 — H375 (gemini, h375-resume-1208-114923, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** Return note was clear and pointed straight at the un-restored direct apex_sk.Placement edit in 99_loft.py; NAPKIN_SCENARIO_DEEP=1 reproduced and verified the fix (45/45).
- **Any improvements you can think of?** None beyond the previous note.

### 2026-12-08 17:48 — H381 (gemini, cf8b5b93-7605-4786-b694-7cfaffc8590c, first submit)
- **How was working on this job in our code base?** Smooth and clean: inference.gd, presenter.gd, and main.gd are well-structured and the integrator answered the scope question in 20s.
- **Any improvements you can think of?** When napkin-no-windows is active, quicktest.sh --section snap still runs all 37 feature suites first because viewport/inference.gd has no coverage mapping; adding a fast GDScript unit test runner or mapping would make viewport-only jobs much faster to iterate on.
### 2026-12-08 17:49 — H382 (claude, claude-spruce-1208-174155, first submit)
- **How was working on this job in our code base?** Brief was clear; the 'one Undo takes all' check couldn't hold since Document has no grouped undo (the brief anticipated it). Viewport lanes skipped by the no-windows rule, so the new step is unrun.
- **Any improvements you can think of?** Briefs could say up front when Undo grouping is impossible; a headless way to run one quick viewport step off-hours would let new steps be checked.

### 2026-12-08 19:02 — H383 (gemini, 22b00993-0e73-48af-818b-7abf1abf0b4d, first submit)
- **How was working on this job in our code base?** The exact failure messages and reading path in the brief pinpointed all four issues quickly, and the fast integrator scope answers for viewport/selection.gd and viewport/tools/push_tool.gd:1204 (r.direction) kept momentum high. One hiccup: waiting on the second scope question timed out/stalled before relaunch, which was cleanly recovered via the Messages line in the brief.
- **Any improvements you can think of?** When tests are written while .git/napkin-no-windows is active, a static check for unknown harness._* helper calls (like _move_to / _type_text) or a quick grep against harness.gd would catch typos before merge.

### 2026-12-08 19:42 — H384 (gemini, d0f89ca2-8e51-4703-b322-e4cfb2e8291d, first submit)
- **How was working on this job in our code base?** The H384 digest brief and READ_WILLIAMS_FEEDBACK.py bundles made grouping the 10 worker entries and diagnosing the huge snap dot in 182954/183325 straightforward; the integrator's queue ruling on SNAP_MARKER_PX let us ship the fix cleanly in the same job.
- **Any improvements you can think of?** Ensure tools/job.py take copies main's brief when start=='origin/main' during an integrate pause, and add a static harness._* helper check for viewport tests written under napkin-no-windows.

### 2026-12-08 21:39 — H385 (gemini, 004adefb-25e6-420e-8acc-7aef21db67c3, first submit)
- **How was working on this job in our code base?** The brief was super clear and the reading path pointed straight to op_contracts.py, model.py, and plane_fit.py. One tiny surprise: freecad_probe.py did not forward --models to worker/test_scenario.py without --, so it ran all 64 scenario files (still fast at 1m13s and caught everything).
- **Any improvements you can think of?** Documenting the exact command to run a single scenario model (or adding --models passthrough to RUN_ONE_TEST.sh) would save a minute when iterating on a new worker/scenario/ file.
### 2026-12-08 21:51 — H386 (gemini, d81a169b-56f5-4010-80cc-d98d5384f6df, first submit)
- **How was working on this job in our code base?** The brief was super clear and the integrator notes (grouping 210807+211323 and 211033+211055, and flagging 205545/204957/210132/211704/211818) saved a lot of guesswork. Reading all 15 bundles and screenshots in one pass worked well.
- **Any improvements you can think of?** Nothing needed for the brief itself; having assembly_row catch the axis-lock on-edge/self-unit snap collision in quicktest.sh was a great safety net.
### 2026-12-08 22:01 — H387 (gemini, 969ef288-e65b-4f04-bc85-0e64749bc6a6, first submit)
- **How was working on this job in our code base?** Smooth, well-scoped tooling job; tools/test_featuretest.py and tools/test_godot_logging.py immediately caught that synthetic test repos don't have viewport/tests/harness.gd so parsecheck.sh needed a guard.
- **Any improvements you can think of?** None — the brief's 5 items and checks were clear and self-contained.

### 2026-12-08 22:31 — H388 (gemini, 82b9cf20-c942-4653-9cf6-77bf32c84bbe, first submit)
- **How was working on this job in our code base?** Nothing got in the way — the brief and Touches were clear, parsecheck caught two quick GDScript type/API issues immediately, and both light and dark quicktest --shots runs passed cleanly.
- **Any improvements you can think of?** None for this job.
### 2026-12-08 22:46 — H389 (gemini, ceebbf81-0be1-4b1a-ad38-2a1ee3303d49, first submit)
- **How was working on this job in our code base?** Clear brief and feedback bundle; replaying the 23 ops from 2026-12-08 205545 reproduced the exact coplanar_region miss on the first try.
- **Any improvements you can think of?** line_tool.gd:94 and arc_tool.gd:150 have similar absf((p - pt).dot(n)) < GEOMETRY_TOLERANCE_MM checks against PhysicsDirectSpaceState3D raycast hits, which can miss when float32 raycast quantization exceeds 0.001 mm.

### 2026-12-08 22:53 — H390 (gemini, b139bb97-b084-4cac-a3ee-d056ef3e597f, first submit)
- **How was working on this job in our code base?** The brief was clear and well-scoped; only viewport/tool_context.gd and viewport/test_tool_context.gd needed a mechanical P73 addition to expose leave() on ctx.selection.
- **Any improvements you can think of?** Including viewport/tool_context.gd in Touches when a tool needs a new method from selection.gd or presenter.gd would save a P73 note.

### 2026-12-08 22:58 — H391 (gemini, 54ad689f-1016-4697-82a1-d86ea1d0714d, first submit)
- **How was working on this job in our code base?** Clear, well-scoped transcription brief; rendering all 113 pages with PDFKit via osascript worked in one fast command and every handwritten mark was legible.
- **Any improvements you can think of?** None needed — G15 docs-only skip kept turnaround brisk.

### 2026-12-08 23:06 — H392 (gemini, e7282aa5-ec68-478f-bbfd-bb80c77c5224, first submit)
- **How was working on this job in our code base?** The H392 brief and references (GPT markup, H391 page-by-page transcript, and reading_cost.py H215) made auditing all 37 items against main and H215's Gemini transcript straightforward.
- **Any improvements you can think of?** Note in the brief when a referenced file (docs/briefs/coder-round-full.md) is not in the repo, and note that 01_Principles/ranking.md can lag behind 03_Past_Decisions/rulings/ (G07->G20, G11->G17-G19) when checking active principles.

### 2026-12-09 08:30 — H393 (gemini, c07fb23d-2a25-4852-a9c0-dd470daaf7d1, first submit)
- **How was working on this job in our code base?** Probing FreeCAD first paid off immediately: discovering App::PropertyQuantityConstraint wasn't in object_properties.SCALARS and that Part::Fillet is refused inside PartDesign::Body made the whole design crystal clear before writing code. The integrator's scope reply was fast and specific about keeping presenter.gd minimal to avoid H398 conflicts.
- **Any improvements you can think of?** Briefs that say 'check whether Properties already works and make it work if not' could include worker/object_properties.py in Touches up front, saving a scope round-trip.
### 2026-12-09 09:04 — H395 (gemini, 7c80bcf7-620c-48f9-9cc1-5286135da371, first submit)
- **How was working on this job in our code base?** Yes, the brief was clear and well-scoped; tracking committed values in measure_box.gd via doc.seq meant no tool files needed changes.
- **Any improvements you can think of?** undo() and redo() in main.gd didn't call _update_vcb(), which surfaced as an Esc context bug in component_row until cleared there.
### 2026-12-09 09:31 — H396 (gemini, 1f4e4899-93f1-4d3f-9eb9-e9864a014e2d, first submit)
- **How was working on this job in our code base?** Clear brief; pointing directly to the Move and Push/Pull line numbers and noting the shared lock goal made the refactor straightforward.
- **Any improvements you can think of?** Nothing needed for this job; TEST_YOUR_CODE_FAST.sh caught the Nil dest typing issue immediately.
### 2026-12-09 10:19 — H398 (gemini, 5421ae80-fed9-48e6-9c97-20133763c4b5, first submit)
- **How was working on this job in our code base?** Implementing the grid as a single shader-driven PlaneMesh with C0-continuous major/minor alpha blending and a 3-level screen-space fractal dash shader worked cleanly with zero mesh rebuilds per zoom. One small note: I added camera_rig.grid_mat/pres wiring and current_units() in viewport/main.gd (outside Touches) to remove the m.grid_mat reach-through in camera_rig.gd and feed unit changes to presenter.gd.
- **Any improvements you can think of?** A dedicated Grid.gdshader or allowing quicktest.sh to pass --no-features when iterating on shader-only visual checks would speed up screenshot iteration.
### 2026-12-09 10:23 — H399 (gemini, dc567b67-b958-4366-814f-c982be5c3c1c, first submit)
- **How was working on this job in our code base?** Clean research pilot brief; probing PartDesign::Hole directly in freecad_probe.py made every design trade-off clear.
### 2026-12-09 10:27 — H402 (gemini, b68c49f0-8f31-47c4-973e-f96f9480bc9d, first submit)
- **How was working on this job in our code base?** Smooth and clear brief: all four workflow updates had exact file/line pointers and test_integrate.py/test_number_ids.py caught everything fast.
### 2026-12-09 10:31 — H405 (gemini, 2f5e47f1-29ac-47c8-975b-092f48510a82, first submit)
- **How was working on this job in our code base?** Probed FreeCAD PartDesign::Body Tip rollback/forward, saving with Tip moved, editing/inserting at earlier steps, and journal-to-feature mapping in probes/H405-board-history.py; wrote docs/proposals/T312-board-history.md with UI placement, plain-language step names, controls, ghosted preview, T323 handoff, save behaviour, ASCII mock-up, and 4 questions for William.
- **Any improvements you can think of?** none

### 2026-12-09 11:41 — H397 (gemini, 1a22d0a8-ac9c-4b59-8cda-40c723522308, first submit)
- **How was working on this job in our code base?** The H397 brief was crisp and directly pointed to the root cause (edge_direction missing on curved faces), and running quicktest.sh --section guides --viewport-only gave a 2-second loop.
- **Any improvements you can think of?** Nothing needed for H397; everything worked smoothly.
### 2026-12-09 11:32 — H394 (gemini, 5598edf5-b8d5-40cc-aaab-3c28c5578846, first submit)
- **How was working on this job in our code base?** The brief was clear and well-scoped; probing first immediately revealed both FreeCAD's automatic Base[0] rewiring and the need to resolve pushed faces on the pre-dressup solid. Asking --scope for worker/session.py and viewport/history.gd got a fast, decisive answer that made the dropped-edge status note feel complete.
- **Any improvements you can think of?** worker/test_scenario.py's --models flag worked great for 1-second iteration, though tools/RUN_ONE_TEST.sh didn't accept scenario files directly; a brief note or forwarding in RUN_ONE_TEST.sh for worker/scenario/*.py would save a small detour.

### 2026-12-09 13:02 — H400 (gemini, d2d96917-9600-4fd8-82e1-fbaf4c1da27b, first submit)
- **How was working on this job in our code base?** The first --scope answer came back in 20 s and let me fix the real 100 ms/frame Move drag bottleneck in move_tool.gd; the second --scope wait timed out at 20 min before relaunch, after which using ctx.model.edges() turned out to be an even cleaner fix within approved scope.
- **Any improvements you can think of?** Consider letting --heavytest (or a --probetest flag) accept a custom script path or adding a tiny built-in frame-stage profiler hook so performance jobs do not have to copy and patch viewport/ into scratch/.
### 2026-12-09 13:37 — H401 (gemini, 4d3cff07-742e-4a88-87f1-4114e0d90f05, first submit)
- **How was working on this job in our code base?** The brief pointed directly to 2026-12-08 210807/ops.json and 211323, which made reproducing the exact seam in freecadcmd immediate. Note that line.gdshader needed a one-line call-site update alongside line.gdshaderinc (covered by P73).
- **Any improvements you can think of?** No friction; having READ_WILLIAMS_FEEDBACK.py and freecad_probe.py available made root-causing the float32 ULP tilt fast.
### 2026-12-09 13:59 — H403 (gemini, 5bee621f-b7bb-4d05-9eb9-ee244cd6de81, first submit)
- **How was working on this job in our code base?** The scope clarification via job.py wait --scope resolved the G12 vs comitatus P* rulings question in 20 seconds, and pre-commit + test_sort_principles.py + job.py test verified everything cleanly.
- **Any improvements you can think of?** SORT_PRINCIPLES.py could check for G02-style wording drift between ruling files and principle_ratings.json, or warn when ranking.md is out of sync with Active rulings.

### 2026-12-09 14:01 — H406 (gemini, 5eb197fa-d0aa-49e5-a295-54a0cf98f39e, first submit)
- **How was working on this job in our code base?** Clean, quick digest of 16 worker-feedback entries; checking main directly showed several points (H384, H385, H390, H395, quicktest --viewport-only) were already fixed or documented.
- **Any improvements you can think of?** None for this digest brief.

### 2026-12-09 14:05 — H404 (gemini, 98f6b80c-a56e-4432-853d-fa9ad8b7b64e, first submit)
- **How was working on this job in our code base?** The H404 brief was clear and concise, with exact page references to coder-round-full-markup.md and DOC-03..06 / PER-03 in T176-coder-round-review.md.
- **Any improvements you can think of?** Adding a small unit test in tools/ for startup.py --role worker (e.g. checking Checkout wording, timestamped Recent main, and coder-only tools filtering) would help catch regressions automatically.
### 2026-12-09 14:18 — H407 (gemini, 6d63d1cf-cce9-4ab0-b511-2087b692537e, first submit)
- **How was working on this job in our code base?** Shared Push/Pull's 0.5 mm aligned-plane fallback in viewport/tools/tool.gd (snap_to_face_plane + point_in_tri) across push_tool.gd, line_tool.gd, and arc_tool.gd, documented in viewport/tools/CLAUDE.md, and added z = 1234.567 mm Line/Arc + 0.05 mm offset quick checks in viewport/tests/quick/line.gd. Brief was clear; asking --scope early resolved putting the helper in tool.gd.
- **Any improvements you can think of?** Brief Touches could include tool.gd/push_tool.gd/tools/CLAUDE.md when requesting a shared helper from tool.gd or push_tool.gd.

### 2026-12-10 06:49 — H409 (claude, claude-walnut-1210-063716, first submit)
- **How was working on this job in our code base?** Clear brief; Touches named a single probe file although the brief also asked for Godot build and frame times, which need their own files.
- **Any improvements you can think of?** Brief writers: when a spike asks for Godot measurements, put a probes/<ID>-<what>/ folder in Touches; and note in probes/README.md that a freecadcmd crash loses buffered prints (use flush=True).
### 2026-12-10 06:56 — H408 (claude, 54ce113e-1817-4c93-b672-be9fddce3f10, first submit)
- **How was working on this job in our code base?** Good. The H405 probe and proposal meant the FreeCAD side was mostly decided before I began, and the brief's line numbers were right. The one surprise FreeCAD sprang (a failing feature past Tip stops its Body recomputing, so the board kept its old shape) showed up in the first scenario run, because the scenario checked volumes, not just statuses. The viewport's existing seams (doc signals, the panel's edit_requested, the presenter's remembered states) took the new pieces without strain.
- **Any improvements you can think of?** worker/test_op_contracts.py and scenario/99_op_registry.py both pin the op list, so every new op touches them outside Touches; brief_touches.py could add them for any brief with a new op. The scenario context could offer a tmp(name) helper (I guessed ctx.tmp and it isn't there). The quick runner's --shots made checking the ghost and the panel font easy; worth naming in BOARD.md's checklist for UI jobs.

### 2026-12-10 07:10 — H410 (claude, b24b00a9-264c-4dfb-8b0f-c2b6eb2515c0, first submit)
- **How was working on this job in our code base?** Quick reading job; the brief's 'don't read other entries' kept it lean. RUN_ONE_TEST's failure on a scenario file was an obscure 'No module named model', so I fixed it rather than only recommending.
- **Any improvements you can think of?** A digest brief could list each entry's text inline (it already lists keys), saving the extraction step.

### 2026-12-10 08:06 — H411 (claude, claude-spruce-1210-080120, first submit)
- **How was working on this job in our code base?** The brief's per-mark quotes made it easy; checking which rules BOARD.md already states took most of the reading, since AGENTS.md, CLAUDE.md and BOARD.md overlapped three ways.
- **Any improvements you can think of?** BOARD.md step 3 (ask first, P45) now contradicts step 5 (P104); a guide-overlap check (a sentence appearing in two guides) could be a small script.

### 2026-12-10 09:03 — H412 (claude, claude-ash-1210-090052, first submit)
- **How was working on this job in our code base?** The brief was clear and the reading path was exactly right; the What can fail checks told me what to test first. The one thing I hit: the flag heuristic in touches_gaps fired on H412's own brief (it quotes `new op` and `new tool`), harmless when only printed, wrong once written in, so I tightened it.
- **Any improvements you can think of?** A scratch-repo helper shared by the tools tests (test_integrate and now test_handoff each build their own git repo with hooks) would make hook tests a few lines each. tools/README.md's handoff line could name fill --staged.

### 2026-12-10 09:08 — H413 (claude, claude-maple-1210-090518, first submit)
- **How was working on this job in our code base?** Brief was clear; the one surprise was job.py's --help coming from COMMANDS, not the docstring.
- **Any improvements you can think of?** IM_THE_INTEGRATOR.py still points at tools/README.md as the full tool description; a check that every README '(--help)' tool's --help exits 0 would keep the marks honest.

### 2026-12-10 12:29 — H416 (claude, 6bb185ab-239c-4c08-b56b-3a70b22ce818, first submit)
- **How was working on this job in our code base?** Clear brief; the reading path was exactly right. The probe overturned my expectation (FreeCAD 1.1.4 kept fillet edges through its own rebuild), and the merge experiment exposed a property-conflict blind spot in volume-only judging.
- **Any improvements you can think of?** freecad_probe.py output is buried in FreeCAD's Recompute progress lines; a flag to filter them (or route probe prints to a file) would save tokens.
### 2026-12-10 12:21 — H415 (claude, claude-spruce-1210-121136, first submit)
- **How was working on this job in our code base?** Clear brief; the reading path was exactly right. The one surprise was a pre-existing H408 visibility bug that only the brief's own undo-under-deep check exposed.
- **Any improvements you can think of?** worker/CLAUDE.md could say in its FreeCAD rules that FreeCAD 1.1's element map marks a lost dress-up edge as '?EdgeN' in Base (strip the '?' before getElement); I lost a probe run to it.
### 2026-12-10 12:11 — H414 (claude, claude-larch-1210-113728, first submit)
- **How was working on this job in our code base?** The brief was right-sized and its reading path was exactly the files I needed; the probe from H399 meant FreeCAD's side was mostly decided. The one gap: Fillet's profile_strip is shaped for profile glyphs, so 'a strip in Fillet's pattern' needed a new generic strip (ui.gd, outside Touches).
- **Any improvements you can think of?** A generic ctx.ui.option_strip now exists (rows of labelled toggles): future tools with settings can use it instead of a new strip. A note in viewport/CLAUDE.md that a 'cut' preview lying on a face z-fights (mat_cut is not the overlay shader; use cut_highlight) would have saved me a screenshot round.
### 2026-12-10 12:31 — H417 (claude, 60907f4e-b43b-467b-a862-8157cc3b50d8, first submit)
- **How was working on this job in our code base?** Small, clear brief with the failing line quoted; planting the fault was easy because the tests already exercise add_to_touches directly.
- **Any improvements you can think of?** The fill line could carry BUILD_THE_TOUCHES's function names if missing_touches returned them; not needed today.

### 2026-12-10 12:50 — H418 (claude, claude-cedar-1210-124414, first submit)
- **How was working on this job in our code base?** The brief was clear and its check (plant the fault first) shaped the test well; the fallback to origin/main copies was exactly what was needed.
- **Any improvements you can think of?** A brief that says 'every line' of a multi-file patch could note that files differ in endings (Document.pyi is LF); a small tool that re-saves a patch by its target's endings would make this one step.
### 2026-12-10 12:57 — H419 (claude, claude-cedar-1210-125103, first submit)
- **How was working on this job in our code base?** Clear brief; the probe made the repro one command. The guess that something in Model.apply nested a transaction pointed slightly away from the cause (FreeCAD's app-level active transaction), but the reading path still got there fast.
- **Any improvements you can think of?** worker/CLAUDE.md's FreeCAD rules could carry this trap: doc.commit/abortTransaction leave App's active transaction open when nothing changed; Session._close_transaction closes both. A checker in test_undo_untouched-style that asserts App.getActiveTransaction() is None after every scenario sync would catch the next leak anywhere.

### 2026-12-10 13:00 — H420 (claude, claude-larch-1210-125804, first submit)
- **How was working on this job in our code base?** Clear brief; but the worktree started behind main, so H418/H419's entries were missing until I fast-forwarded (the handoff file, untracked, blocked it until removed).
- **Any improvements you can think of?** GET_A_JOB could branch a digest job from current main (or check every listed key is present in the worktree's worker-feedback.md) so the entries are there on arrival.

### 2026-12-10 13:11 — H421 (claude, claude-juniper-1210-130528, first submit)
- **How was working on this job in our code base?** Small and clear brief; the planted fault made the count easy to read off the log.
- **Any improvements you can think of?** record_invariant already names model and step, so the brief's 'named so a failure says which step' needed nothing new; a brief could note that.
### 2026-12-10 13:15 — H422 (claude, claude-spruce-1210-131203, first submit)
- **How was working on this job in our code base?** Clear, well-scoped brief with line numbers that were right; the new --help check paid for itself on its first run by finding four tools that print help but exit non-zero.
- **Any improvements you can think of?** When a brief adds a check over existing tools, say up front that fixes the check turns up in those tools are in scope (P73), so the worker needn't weigh whether to ask.
### 2026-12-10 13:17 — H423 (claude, claude-birch-1210-131529, first submit)
- **How was working on this job in our code base?** Brief was clear and small; the H422 digest line and AGENTS.md's 'Rules for one part live in its guide' told me where duplicates would hurt. Nothing missing.
- **Any improvements you can think of?** Fix the two real copies (sync(ops) and Units in AGENTS.md: point to the folder guides) and make the two folder-guide headers agree on AGENTS.md; then this could become a gate at --ratio 0.8 with an allow-list for pointer lines.

### 2026-12-10 19:39 — H424 (claude, claude-walnut-1210-193027, first submit)
- **How was working on this job in our code base?** The brief's reading path and line numbers were exact, and 'plant the fault first' made the merge check honest. One trap: two same-depth square cuts on one face became one pocket (3 steps, not 4), and harness._plank(2) reuses r2/pp2, which clashed with my scene's r2 and was only visible as a rejection in a screenshot.
- **Any improvements you can think of?** harness._fresh could fail a section when any of its scene ops is rejected (the r2 clash passed 46 checks silently). And a tiny tools/check_text_contrast.py (or a --colour flag on check_icon_contrast.py) so 'pass the 3:1 bar for text on it' is one command rather than hand arithmetic.

### 2026-12-10 20:01 — H425 (claude, claude-maple-1210-194240, first submit)
- **How was working on this job in our code base?** Brief was clear; the two mid-job changes from the integrator arrived cleanly by message and were easy to merge. The scenario's broken-step recipe (a thin board under a fillet) made the viewport test easy to build.
- **Any improvements you can think of?** quicktest.sh --section with --appearance light/dark could take both in one run, writing shots to light/ and dark/ folders: looking at both is in most UI briefs and the light run caught a real problem here.

### 2026-12-10 20:11 — H426 (claude, claude-elm-1210-200556, first submit)
- **How was working on this job in our code base?** The brief's reading path was exact and short; Touches named two files that turned out to need no change, which was fine since the brief allowed that.
- **Any improvements you can think of?** A scenario helper that builds a board with N named steps and returns its Pad's name for a fresh Session would save each history check from looking up feature names by hand.

### 2026-12-10 21:53 — H427 (claude, claude-elm-1210-214253, first submit)
- **How was working on this job in our code base?** The mid-job brief change (resting state) arrived just before I started drawing, so it cost nothing; it would have hurt an hour later. Reading property_panel.gd's History block first made the green 'Now' choice obvious.
- **Any improvements you can think of?** Headless Chrome screenshots of one section were fiddly (no scroll-to-anchor before capture): a tools/shot_page.py that screenshots a page or an element by selector, and checks for console errors, would help every design job.
### 2026-12-10 21:55 — H428 (codex, 01a26332-b204-73e0-a4c1-8d4e2aecb177, first submit)
- **How was working on this job in our code base?** The brief named the exact history and palette sections I needed. William’s update arrived before the interaction was wired, so the collapsed tab could drive the design.
- **Any improvements you can think of?** For another offline design job, keep a small browser-check recipe with the job workflow. Testing from file and capturing both states caught layout issues without involving Godot.

### 2026-12-10 22:34 — H429 (codex, 01a2634b-daac-71f0-b1e3-c372e3cc571b, first submit)
- **How was working on this job in our code base?** The branch and rail acceptance checks gave an effective path from the mock-up to a working viewport feature. The stock-frame export already supplied the name the rail needed.
- **Any improvements you can think of?** Include old journals with repeated op IDs in the reading path for history work. The existing Push/Pull fixture exposed this compatibility case during the six-lane run.

### 2026-12-10 23:02 — H430 (codex, 01a26363-d483-7062-bb93-b408b787f8df, first submit)
- **How was working on this job in our code base?** The live screenshots caught the Model trail covering the History controls, and the quick gate caught existing tool tests that relied on silent redo at a fork.
- **Any improvements you can think of?** A worker-side command to withdraw a scope question after finding a route within the original Touches would keep the queue current.

### 2026-12-10 23:17 — H431 (claude, 8a291108-3912-458a-8b5f-1a6e16e3f209, first submit)
- **How was working on this job in our code base?** The brief was clear and its reading path was exactly right; the 'plant the fault first' line made the check honest on both sides. One surprise: the last sync on FakeClient isn't the one carrying the newest state while an earlier one is in flight, so a test should read d.oplog() instead; worth a line in test_document's header.
- **Any improvements you can think of?** A tiny helper in scenario/context.py for 'make a model, save, reopen' around a raw Session (several 99_ files hand-roll it), and a note in worker/CLAUDE.md that a sync after a FreeCAD edit needs ctx.not_checking() under deep checks (I hit it once more here).
### 2026-12-10 23:02 — H432 (claude, claude-ash-1210-223716, first submit)
- **How was working on this job in our code base?** Clear brief; William's five bundles were one grid session, and the bundle's ops.json (rects at 10 mm steps, one crossing x=0) located both 'missing line' causes faster than the screenshots did.
- **Any improvements you can think of?** READ_WILLIAMS_FEEDBACK.py could print the camera (target, yaw, pitch, dist) in State and fold repeated replay lines ('scrolled up x40'), so a view can be reproduced and the note isn't buried under 200 scroll lines.

### 2026-12-10 23:30 — H431 (claude, h431-resume-1210-231810, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** The return notes were precise, and the rewritten brief made the one-writer design easy to follow; finding that derive_tree was already the right seed was satisfying. The surprise: my first window-side plant passed because I compared only the final tree; comparing at every sync caught it. Also, Document.oplog() hands out the live ops array, so FakeClient's stored requests mutate after sending; worth a line in test_document's FakeClient comment.
- **Any improvements you can think of?** A shared 'run journal_file / plain-python worker code from a Godot test' helper in tests/worker_data.gd (temp-file argument passing, since argv JSON gets mangled), so the next P21 check between a .gd and a pure-python worker module is one call.

### 2026-12-11 00:17 — H433 (claude, claude-juniper-1211-001011, first submit)
- **How was working on this job in our code base?** Clear brief with a good reading path; it missed that tools/protocol_map.py parses serve.py's ladder, which the commit hook enforces, and that the worker has no seq checks to move (T70 puts them in the window).
- **Any improvements you can think of?** brief_touches.py could add tools/protocol_map.py whenever a brief touches the structure of worker/serve.py, since it reads serve.py's source.
### 2026-12-11 00:24 — H438 (claude, claude-cherry-1211-001803, first submit)
- **How was working on this job in our code base?** Clear and small, as billed. The brief named board_kinds, but the window never sees those kinds; summary.rename.kind (board/row/component/assembly) was the honest hook. One wrinkle: renaming files the brief's own Touches lists trips the commit hook, so I had to edit Touches by hand.
- **Any improvements you can think of?** A rename brief could list its Touches by the new paths (or the hook could accept a git rename of a Touches path). A tiny tools/rename_identifier.py that does the word-boundary perl across .gd/.py/.md and reports leftovers would make the next rename a one-liner.
### 2026-12-11 00:32 — H439 (claude, 24cc6c70-71d1-492d-b919-72979738b09d, first submit)
- **How was working on this job in our code base?** Brief was clear and the reading path exact; it didn't foresee that every older quick section assumes a 10 mm snap at its zoom (98 checks), which forced a harness pin outside Touches.
- **Any improvements you can think of?** A brief that changes a global default (snap, units, tunables) could list the test harness in Touches, or say up front how existing suites should cope.

### 2026-12-11 00:44 — H440 (claude, claude-walnut-1211-003307, first submit)
- **How was working on this job in our code base?** Clear brief; the integrator's gaps-on-the-marks idea was exactly right and made the nesting fall out of the ladder for free.
- **Any improvements you can think of?** quicktest.sh --section runs the whole feature suite too (~2.5 min); a flag for 'just this viewport section' (--viewport-only works, but isn't in the brief checklist) would speed the plant-the-fault loop.

### 2026-12-11 00:51 — H441 (claude, claude-walnut-1211-004431, first submit)
- **How was working on this job in our code base?** Brief was clear and its reading path was exactly right; turn_boards made the fix small. The plants were well chosen.
- **Any improvements you can think of?** The commit hook's check of the hello example's protocol could be a one-line auto-fix in the bump instead of a refusal; a quick section for property_panel's inline grid would let a worker check panel rows without stepping outside Touches.

### 2026-12-11 00:58 — H442 (claude, claude-larch-1211-005129, first submit)
- **How was working on this job in our code base?** Clear brief with exact line numbers; the one missing fact was that Godot keeps a LineEdit focused when you click the 3D view, so 'click out' needed its own focus release.
- **Any improvements you can think of?** A harness helper to type into a panel field with real key events (focus, characters, Esc) would make panel tests read like what a person does.
### 2026-12-11 01:05 — H444 (claude, a8e4d7fc-1647-4f75-8c4a-0ada68495254, first submit)
- **How was working on this job in our code base?** Clear brief: naming the two candidate causes up front made the replay a yes/no question. The bundle's 12-inch hole with a 24-inch countersink made the replay confusing at first (FreeCAD's loose BoundBox looked like the hole added material).
- **Any improvements you can think of?** READ_WILLIAMS_FEEDBACK.py could print the step list (Board history labels) after replaying ops.json, so a coder sees which step is which without a probe.
### 2026-12-11 01:08 — H445 (claude, 8925a230-1fef-41ad-bff9-4b950964a435, first submit)
- **How was working on this job in our code base?** Small and clear: the brief's reading path went straight to wait() and the status labels; the existing wait loop already ends when the question is cleared, so withdraw only had to clear it.
- **Any improvements you can think of?** BOARD.md step 5 could mention job.py wait --withdraw beside wait --scope; job.py wait has no tests of its own (G15), so I exercised it against a scratch state file by patching state_path.

### 2026-12-11 01:26 — H446 (claude, be6d5cf2-f0a3-4718-b9a6-0cff8319c6e4, first submit)
- **How was working on this job in our code base?** The brief's reading path was exactly right, and the probe numbers in T323 section 2 made the design a short step. The one thing it left open (U06 merge with an Apply among the clicks) needed a small op change (at) that the brief couldn't have known about.
- **Any improvements you can think of?** Scenario snapshot volumes are rounded to 0.01 mm3; a note in scenario/context.py's snap (or a vol() helper) would have saved me a run. The quick test's _ok prints no PASS lines, so confirming a new check ran means reading the section count.

### 2026-12-11 02:55 — H435 (codex, 01a26445-bd15-7130-ba67-e86e25689e93, first submit)
- **How was working on this job in our code base?** The reading path and H260 and H264 references made the old rejection-order failure easy to reproduce. The brief gave enough detail to preserve reload behavior and the cached undo path.
- **Any improvements you can think of?** Include the current reload presenter in Touches when unifying reply paths. Follow signal consumers through the quick tests before finalizing the file list.

### 2026-12-11 03:09 — H436 (codex, 01a26452-b6e3-7783-b062-9c94036a6714, first submit)
- **How was working on this job in our code base?** The baseline-first brief worked well. Sampling the label at the confirmation signal made the closing-save race reproducible, and the real worker restart covered the text that a protocol stub would miss.
- **Any improvements you can think of?** Surface Godot SCRIPT ERROR lines in headless feature-test summaries. The Push/Pull context test calls a removed presenter method while the feature runner still reports success.

### 2026-12-11 03:19 — H437 (codex, 01a2645d-8c1d-7752-88eb-0a5c952bc46b, first submit)
- **How was working on this job in our code base?** The four new checks failed at the intended cache-miss points on the baseline. The existing tool-context test gave a green total while silently skipping most of its Push/Pull checks after a script error.
- **Any improvements you can think of?** Have the headless feature runner fail when it sees an unexpected SCRIPT ERROR in the engine log, even if Godot exits zero.
### 2026-12-11 03:04 — H447 (claude, claude-juniper-1211-025811, first submit)
- **How was working on this job in our code base?** Clear and well shaped: the entries carried enough to check each point quickly. Checking against main turned up a live break the entries didn't name (H435 left protocol.md references stale, so protocol_map --check failed on main).
- **Any improvements you can think of?** The hook could run protocol_map --check when viewport .gd files are staged, since protocol.md names viewport functions; a digest brief could suggest running each named tool's --check as part of 'check against main'.

### 2026-12-11 03:39 — H448 (claude, claude-maple-1211-032611, first submit)
- **How was working on this job in our code base?** The brief's reading path was exactly right and the plant-the-fault check worked first time. The one snag: a planted fault made an undo take the board itself, which turned a clean FAIL into a script error; worth knowing when writing undo steps.
- **Any improvements you can think of?** quick sections named by file run every section in that file (properties runs 12); a --section that names one function inside a file would cut the loop further. A reader flag that prints only the board history would help when replay is long.

### 2026-12-11 07:50 — H452 (claude, claude-walnut-1211-072021, first submit)
- **How was working on this job in our code base?** The brief's reading path was exactly right and the probes' READMEs got me running quickly. The timing patch had 15 of 20 hunks rejected, which was expected; naming the new answer path in the brief (document.answered, apply_answer) saved real time. The hopper wasn't idle (H449's tests had load at 158), so 'hopper idle if you can' meant waiting it out.
- **Any improvements you can think of?** A probe that patches viewport/ breaks with every refactor; a probe hook point in the app (an autoload FrameProbe that does nothing unless --frametest) would let the frame probe rerun without porting. Recording take-time overlap refusals (passed over) in the ledger would make the queue measure complete. Touches misses are 61%: the Touches tool from the plan is due.

### 2026-12-11 08:51 — H461 (claude, claude-elm-1211-084529, first submit)
- **How was working on this job in our code base?** Clear brief with a good reading path; the stacked-job case (queue base vs main's merge-base being unrelated after a main merge) was the only real puzzle, found only by running --done across the batch.
- **Any improvements you can think of?** docs/dependency-map.md shows up outside Touches on most jobs; if it's regenerated by habit, IGNORED could take it. A tiny scratch-repo test for review() (merged, stacked, missing) would make it safe to change later.
### 2026-12-11 07:24 — H449 (codex, 01a26536-1726-7233-b5a0-e709953fd8d8, first submit)
- **How was working on this job in our code base?** The brief gave concrete placement, replay and delayed-preview failure cases. I also verified the red wave with a real refused live fit.
- **Any improvements you can think of?** Give each Properties field one submission handler that records the submitted text before a synchronous layout change can fire focus loss. The angle fields now do this through the existing apply-on-leave binding.

### 2026-12-11 07:58 — H450 (claude, claude-teak-1211-075017, first submit)
- **How was working on this job in our code base?** Clear, small brief; the reading path was exactly right. The reach-through note steered me to a static setter instead of m.pres.
- **Any improvements you can think of?** The prefs poll compares mtime+size, so same-length writes in one second are silently missed; a test helper _write that pads or bumps mtime would stop the next writer losing a run to it.
### 2026-12-11 08:16 — H451 (claude, claude-teak-1211-075911, first submit)
- **How was working on this job in our code base?** Clear brief; the 'say if green reads well' invitation was nice. The quick section with --appearance and --shots made light/dark shots one command each.
- **Any improvements you can think of?** A harness helper to crop a shot to a node's rect (the panel's Board history) would save the magick step; quick OK lines aren't printed, so confirming a new check ran means counting passes.
### 2026-12-11 07:50 — H452 (claude, claude-walnut-1211-072021, first submit)
- **How was working on this job in our code base?** The brief's reading path was exactly right and the probes' READMEs got me running quickly. The timing patch had 15 of 20 hunks rejected, which was expected; naming the new answer path in the brief (document.answered, apply_answer) saved real time. The hopper wasn't idle (H449's tests had load at 158), so 'hopper idle if you can' meant waiting it out.
- **Any improvements you can think of?** A probe that patches viewport/ breaks with every refactor; a probe hook point in the app (an autoload FrameProbe that does nothing unless --frametest) would let the frame probe rerun without porting. Recording take-time overlap refusals (passed over) in the ledger would make the queue measure complete. Touches misses are 61%: the Touches tool from the plan is due.

### 2026-12-11 08:16 — H453 (codex, 01a26568-4bad-7790-b03c-d03526801385, first submit)
- **How was working on this job in our code base?** Following H437 and planting the missing prediction exposed the journal redraw masking the replay failure.
- **Any improvements you can think of?** Include the Main wiring and ToolContext in Touches when migrating drafts that need an injected renderer dependency or retire a view capability.

### 2026-12-11 08:26 — H455 (codex, 01a26576-8996-7ee1-819d-cf81451c1436, first submit)
- **How was working on this job in our code base?** The existing prediction signal let both tools reuse their mesh builders. The quick harness made it straightforward to prove the missing prediction with a live Hole click.
- **Any improvements you can think of?** Point drill-tool briefs at hole_tool.gd and verify cleanup targets against the claiming commit. Use a fresh fixture when a redo regression needs a single future.

### 2026-12-11 08:20 — H460 (claude, claude-teak-1211-081613, first submit)
- **How was working on this job in our code base?** Brief was exact and small: the reading path went straight to takeable/ACTIVE, which made the whole thing one new state. Exercising against a scratch state needed monkeypatching four functions (state_path, main_root, main_view, branch_claims) plus the lock check.
- **Any improvements you can think of?** A job.py helper for a scratch queue (fake jobs + state file in one call) would make 'exercise against a scratch state' checks a few lines instead of a hand-built harness; my probes/H460-take-by-hand/exercise.py could seed it.

### 2026-12-11 08:26 — H462 (claude, claude-maple-1211-082053, first submit)
- **How was working on this job in our code base?** Clear and small; the reading path was exactly right. The one thing I had to work out was what 'say why not' means mechanically: missing_touches already counts any path named in the Touches paragraph, so a (not <path>: why) aside works with no new code.
- **Any improvements you can think of?** fill_staged could print its suggestions in the same 'add or say why not' wording, so the commit-time and pre-commit notes read alike; and test_handoff has no hook test for the check's new notes (left out per G15).

### 2026-12-11 08:44 — H464 (claude, claude-maple-1211-082618, first submit)
- **How was working on this job in our code base?** Brief was clear and the reading path was exactly right; the probe's source200.FCStd isn't kept anywhere, so I rebuilt it from H261's build_fixture (README could say that's needed).
- **Any improvements you can think of?** The existing grain checks all use fresh sessions, so a module-level cache can't go stale in them; same-session export/sync/export checks catch it. Worth a habit: cache tests sync twice in one session.

### 2026-12-11 08:38 — H465 (codex, 01a26580-1f26-7f71-93ac-50a2ce50adaa, first submit)
- **How was working on this job in our code base?** H261's fixture and one-push sequence made the historical comparison direct. The third run used CPU timing after machine load skewed the second.
- **Any improvements you can think of?** Capture process CPU time alongside wall time on the first pass when a performance probe shares the Mac with other jobs.

### 2026-12-11 09:12 — H456 (codex, 01a2659b-f1a2-73c3-b473-a9d56f730fcc, first submit)
- **How was working on this job in our code base?** The presenter signal made it possible to check the drawing before the journal redraw. The old fixture seeded the journal without making the rectangle visible to the gesture.
- **Any improvements you can think of?** Create visible drawings through their tool when a gesture test relies on the viewport geometry.
### 2026-12-11 08:57 — H454 (codex, 01a26590-8f80-7fa3-8a27-f456df4ea30d, first submit)
- **How was working on this job in our code base?** The H453 precedent gave me a clear path for strokes and closed fills. The Guide path was different because the sync signal used to reconstruct guides, which made the real outside-save test important.
- **Any improvements you can think of?** For replay refactors, include the journal redraw owner and every variant of the tool in Touches. Name the pre-change recorded baseline when the checked-in references already differ.
### 2026-12-11 09:01 — H466 (claude, 0f1c0ac5-5277-4dcf-a401-26f4c322c07f, first submit)
- **How was working on this job in our code base?** Brief was clear and the reading path was right. The measure's honest answer (3/75 caught) was a surprise worth having: the misses are mostly things no import graph sees. Running each brief on its merge's parent tree made the numbers trustworthy.
- **Any improvements you can think of?** Rename briefs list the new file names in Touches, so a suggester can't find the old ones; a 'renames: old -> new' line in the brief would let tools follow it. Next source to try for misses: co-change history from jobs.jsonl, measured with friction.py --suggest.
### 2026-12-11 09:15 — H467 (claude, claude-walnut-1211-090120, first submit)
- **How was working on this job in our code base?** Clear and well grouped; checking each point against main was quick. The best find came from the logs rather than the code: scanning recent temp feature logs showed which tests had ever passed with a SCRIPT ERROR, which made the runner fix safe to make.
- **Any improvements you can think of?** The mismatch step would go faster with a one-line diff per record (max abs difference per bound vs the tolerance) printed by job.py mismatches, rather than raw JSON to compare by eye.

### 2026-12-11 13:19 — H457 (codex, 01a2667b-940f-7d73-9a65-8bf22e857fd8, first submit)
- **How was working on this job in our code base?** The document and reconciliation tests gave me a clear way to check the move. The recorded Move and Mirror fixtures were already different from the checked-in references, and a before-and-after run distinguished those differences from this refactor.
- **Any improvements you can think of?** When a job asks for a forwarder count, distinguish single-statement delegates from handlers whose first statement delegates. The dependency scanner catches both.
### 2026-12-11 12:58 — H463 (claude, claude-cherry-1211-125550, first submit)
- **How was working on this job in our code base?** Brief was clear; no hopper_wait tests exist, so I checked by use with a monkeypatched scratch queue.
- **Any improvements you can think of?** A real test file for hopper_wait would help; I stubbed six job.py functions by hand.
### 2026-12-11 12:55 — H468 (claude, claude-maple-1211-091527, first submit)
- **How was working on this job in our code base?** The brief was clear and the probe made before/after easy. Friction: a change to a save/undo file widens the quick test to the full feature suite, which outruns job.py run's 10-minute stop, and a test whose helper process dies silently hangs its parent with no sign for hours; I only noticed after about 3 hours. An all-17-scenarios --models run said 'did not finish' with no error while each passed alone.
- **Any improvements you can think of?** job.py run / quick test should print which test is running with its age and flag a 0%-CPU child after a few minutes; test_link_composite's helper should surface a dead helper instead of waiting; a note in BOARD.md that a deep-file change needs the quick test run outside job.py run or with --limit raised; the --models runner should say why it did not finish.
### 2026-12-11 13:14 — H469 (claude, claude-cherry-1211-125856, first submit)
- **How was working on this job in our code base?** Brief was clear. Quick runner is quicktest.sh --section rotate; RUN_ONE_TEST.sh times out on quick files.
- **Any improvements you can think of?** Name quicktest.sh --section <name> in the reading path for viewport/tests/quick files.
### 2026-12-11 13:21 — H471 (claude, f6df8405-0336-437c-8b63-626e146def99, first submit)
- **How was working on this job in our code base?** Waiting on a loaded machine: the clock barely moves between polls, so check date before assuming a hang.
- **Any improvements you can think of?** none

### 2026-12-11 13:38 — H458 (codex, 01a2668e-36ff-7ea1-8d1e-6e61fe16c7a5, first submit)
- **How was working on this job in our code base?** The reconciliation fixtures could exercise the production reply table directly. A clean pre-change run made the existing Move and Mirror reference differences easy to distinguish from the refactor.
- **Any improvements you can think of?** Start dependent-job worktrees from a commit that contains the merged prerequisite. H458 was created at a commit from before H457's merge and needed a fast-forward to reach the brief's starting point.
### 2026-12-11 13:38 — H470 (claude, c89d182c-728d-4c8c-9658-e65de63f2e92, first submit)
- **How was working on this job in our code base?** The brief was clear; 'functions of a section' was ambiguous since most helpers take arguments, so I limited it to argument-free ones.
- **Any improvements you can think of?** A tools test for job.take's passed_over events and a test for --section name:func would help.
### 2026-12-11 13:41 — H472 (claude, f53f7eac-e81d-4472-b801-415d02e74a92, first submit)
- **How was working on this job in our code base?** Clear brief; entries came with answers cut sensibly. Checking each against main was quick via grep; the G15 rule settled the two 'add a test' asks at once.
- **Any improvements you can think of?** The brief could say where Response goes (end of the job file worked) and that Status is set by hand to answered.
### 2026-12-11 14:16 — H473 (claude, fcca3159-48f2-43c3-a556-f33dfd34cd3b, first submit)
- **How was working on this job in our code base?** Quick-mode mouse gestures missed a tilted face (rect/polygon/push); I drove commit functions directly instead. The polygon-on-tilted-face FreeCAD rejection ('no face ... through') is unexplained.
- **Any improvements you can think of?** A harness helper that finds a face centre FreeCAD accepts (not a mesh centroid) would let tilted-face checks use real gestures and compare draft to FreeCAD.
### 2026-12-11 14:34 — H474 (claude, 1cb72d3f-dd80-4ec7-a34c-d426b6964212, first submit)
- **How was working on this job in our code base?** Smooth: the brief named the exact hang and the checks. Cost me two quick runs because test_freecad_user_cfg.py pattern-matches in_lane lines, so a changed argument list failed it; env vars avoided that.
- **Any improvements you can think of?** featuretest.sh and gate.sh each define a fallback in_lane; one shared definition would stop edits needing three places. A real stale-job test of running_note would be worth adding.

### 2026-12-11 14:51 — H459 (codex, 01a266d1-b999-7c02-96e8-93394f76b2e0, first submit)
- **How was working on this job in our code base?** The Properties quick section and reconciliation tests made it straightforward to check the extraction. The claimed worktree was behind the H458 merge, so I fast-forwarded before changing the reply route.
- **Any improvements you can think of?** When a job becomes Ready, include the commit that satisfies its final dependency in the claim output. That would make it easier to spot a worktree forked before the dependency landed.
### 2026-12-11 14:55 — H475 (claude, 48607bcd-f09a-4b02-ad39-e776fccc388c, first submit)
- **How was working on this job in our code base?** Brief was clear. I could not reproduce the failure; the brief's claim 'fails on main' did not hold, which cost a few probes. Section --section=name:func made iterating fast.
- **Any improvements you can think of?** Quick checks that commit an op should wait for FreeCAD's answer before returning (a helper like harness.commit_and_wait would stop stale answers landing in the next section).
### 2026-12-11 15:00 — H476 (claude, e28f3a75-19ba-4710-a71a-f24cf4741647, first submit)
- **How was working on this job in our code base?** The brief was clear. The mismatch record has no tolerance field, so I copied the 0.01 mm constant from mismatch_log.gd; storing it in the record would remove that copy.
- **Any improvements you can think of?** A tool to print one tests-only quick lane (skipping feature runs) would speed tooling jobs further.

### 2026-12-11 15:36 — H477 (claude, 9dd86ae6-499f-469b-abee-1f9e684d7fcc, first submit)
- **How was working on this job in our code base?** The H261 timing patch rots every phase: it needed re-pointing by hand again and silently lost the undo mark when history.gd was deleted (run just timed out). A probe that fails loud on a missing mark would have saved a 10-minute rerun.
- **Any improvements you can think of?** Make the frame probe's marks live in the app behind a FrameProbe autoload that main/presenter call at fixed named points, instead of a patch; then phases move code without breaking the probe (H467's suggestion).

### 2026-12-11 17:20 — H484 (claude, 169d0503-4c32-4d77-a5a7-4a0efef96fd7, first submit)
- **How was working on this job in our code base?** Clear brief; entries with answers cut to 300 chars were enough, and grep against main settled most. coupling.json being empty was quick to spot.
- **Any improvements you can think of?** Let the brief's entry list say whether a probe named in an entry is on main yet (H482's was still on its branch).
### 2026-12-11 16:14 — H478 (claude, 5e90b569-a86b-49b8-8f56-90cadefa5a21, first submit)
- **How was working on this job in our code base?** The brief fit: the memo, the facts-per-op idea and 'say what makes it fall back' were enough. The H262 probe needs source200.FCStd and the README sends you through H261's fixture builder, which took a few minutes to find; a one-line rebuild command in its README would help.
- **Any improvements you can think of?** Wall times in the sync probe move with load (16-25 here); a CPU-time column in table.py would save writing cpu_paths.py each time. Ties stay 7 ms because the document passes dominate; a lazy ModelNames constructor (naming.py) is the next 9 ms.
### 2026-12-11 16:18 — H480 (claude, c439615d-c550-41c2-834f-e84d5f2cc699, first submit)
- **How was working on this job in our code base?** Brief was clear. coupling.json is empty ({}), so I used jobs.jsonl counts (55 and 51 changes) and phase-3-measure.md for the queue evidence.
- **Any improvements you can think of?** Regenerate docs/metrics/coupling.json so split plans can cite files-changed-together; dependency_map.py takes no file argument, only callers/touches.
### 2026-12-11 16:36 — H481 (claude, 267871f9-962f-4700-823a-4a30f06d84ca, first submit)
- **How was working on this job in our code base?** The brief's 'ask a board's kind' fits rows better than boards: row_kind/is_native_row tests are the bulk, and board_kind already covers boards. A pre-made grep for the kind-test count would save the 'what counts' decision.
- **Any improvements you can think of?** A tools script that counts kind tests per file (the pattern I used) would let later column jobs show before/after the same way; I kept it only in /tmp.
### 2026-12-11 16:47 — H482 (claude, claude-spruce-1211-163918, first submit)
- **How was working on this job in our code base?** The brief was clear. One gap: it didn't say rollouts hold a hidden guardian session beside each worker; I found it by listing files.
- **Any improvements you can think of?** A tools/ script that prints a Codex job's steps and cost split (probes/H482-codex-onboarding/codex_tokens.py) would let the integrator check a job's token use without a measure job.
### 2026-12-11 17:06 — H483 (claude, claude-ash-1211-165501, first submit)
- **How was working on this job in our code base?** The brief was clear and the reading path pointed at the right files; the hard part was seeing that the hopper's existing one-launch override could carry each contender, so launch.py and integrate.py needed no change. The branch-claim rule (any branch named after a job blocks a take) was a trap I only found by reading takeable.
- **Any improvements you can think of?** A tiny scratch-queue fixture helper (repo with a brief, take, commit, mark done) in scratch_repo.py would make queue-flow tests like this one much cheaper to write; the job.py docstring and COMMANDS help repeat each command's text, which is easy to let drift.
### 2026-12-11 18:01 — H479 (claude, 7d2c2c08-17e5-4beb-8664-df57b18114bd, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** Brief's reader table was easy to rebuild with a small script; the untyped m.pres/m.sel cost me two parse rounds (:= inference), worth a typed var pres/sel in main.gd.
- **Any improvements you can think of?** A tools/retire_forwarder.py (rename m.X to m.owner.X across files, skip main.gd) would make 3c a one-line job; headless fake windows (TestWindow) hide doc-name breaks until the full quick.

### 2026-12-11 17:44 — H492 (claude, claude-ash-1211-172239, first submit)
- **How was working on this job in our code base?** The brief was clear and the pilot gave a pattern to follow. The one thing I had to decide myself was how wide 'moves' is: I took row count change and ghost slots in, and left detach and delete for their columns.
- **Any improvements you can think of?** A tools/count_kind_tests.py that runs the proposal's grep on HEAD and a base commit would make the Result line one command, and keep later column jobs counting the same way (my assembly.py count differs from the proposal's by 2 because of the regex).

### 2026-12-11 18:15 — H485 (claude, 027277cd-8fd1-45b5-bee3-d4e4aa6236d6, first submit)
- **How was working on this job in our code base?** Brief was clear; a bare Presenter in fit_detach_demo leaked the new child node, which the parse check caught: a note that presenters are made outside main would help.
- **Any improvements you can think of?** parsecheck's failure line only names the scene; printing the leaked resource (--verbose) would save a step.

### 2026-12-11 18:30 — H486 (claude, 3fe703fa-a185-46b7-96a0-b1aa6679b5b3, first submit)
- **How was working on this job in our code base?** Brief was clear. Getters made the forwarder rule easy for vars. A static helper using a presenter constant was the only surprise.
- **Any improvements you can think of?** Brief could say whether moved vars get property getters or reader edits; Touches could list the test files that read moved vars.
### 2026-12-11 18:40 — H498 (claude, 44dcfb05-6713-4f21-985f-418324ada037, first submit)
- **How was working on this job in our code base?** Brief clear. Step failed on main (p undefined), passes after: grow to 5, undo, shrink to 2. Quick green. Reopen/rebuild of point row not added.
- **Any improvements you can think of?** A scenario helper to make a point row would save copying the recipe from 99_board_kinds.
### 2026-12-11 18:50 — H499 (claude, f4b65a1c-46db-4c0c-b47b-2219f467b6f4, first submit)
- **How was working on this job in our code base?** The brief was clear and the five items were independent. The one decision was how to find a dependency's merge commit: I used the branch name in the merge subject (/h485-). A note on where Waits survives after resolving would help.
- **Any improvements you can think of?** A tools test for the claim path (a fork predating a dependency) would catch stale-fork regressions; I only smoke-tested sync_to_dependencies by hand.
### 2026-12-11 18:55 — H500 (claude, ca2c8248-8fda-414f-a296-d6b1f2cc5128, first submit)
- **How was working on this job in our code base?** Clear brief; grep against main settled each point. The William bundle step (reproduce, fix or To-do) is the heavy part: one line saying feature wishes go straight to a To-do would save thought.
- **Any improvements you can think of?** List which bundles are praise or questions in the brief, and give the replay a readable scroll/zoom summary so bundles can be reproduced without guessing.

### 2026-12-11 19:23 — H487 (claude, 7245e608-1ef0-49e1-8791-9d68a0470d84, first submit)
- **How was working on this job in our code base?** Parse gate counts Godot's 'resources still in use at exit' as a parse failure; it fired when presenter.gd lost its only use of a static (took long to bisect). Worker half of quick ran past the 10 min cap once under load.
- **Any improvements you can think of?** Have parsecheck.sh print which static or const went unused, or ignore the exit-leak warning; the leak message gave no hint.

### 2026-12-11 19:23 — H493 (codex, 01a267c0-c212-70f0-abad-32d3268f61ae, first submit)
- **How was working on this job in our code base?** The made-unique board still following a native row gave the detach table a concrete regression case.
- **Any improvements you can think of?** Have job.py run report time waiting for a shared test lane separately from active test time. The initial timeout interrupted a progressing baseline.
### 2026-12-11 19:31 — H501 (claude, dc6a1e70-7d80-4f80-8e79-8cff4ab5a37b, first submit)
- **How was working on this job in our code base?** The brief asked for a before/after gate time with two coders testing; that takes a loaded machine and tens of minutes, so I tested the wait by unit test instead and said so.
- **Any improvements you can think of?** A tools-test runner that plants a hang and reports leftover processes would make H501-style claims measurable; the sweep could also run from the hopper, not only the tick.
### 2026-12-11 19:38 — H488 (claude, 5465a7c4-4fe7-4454-a83f-8fb2075a304a, first submit)
- **How was working on this job in our code base?** Brief was clear; the grid.gd pattern from H487 made this quick. Recorded suites not run.
- **Any improvements you can think of?** Handoff doc location and Response format are only discoverable by reading a past branch; a template in BOARD.md would save a few steps.

### 2026-12-11 19:54 — H494 (claude, bad6f233-a861-4117-876f-a15f18536537, first submit)
- **How was working on this job in our code base?** The brief was clear, and H493's response showed how to count and what to compare. Comparing old and new took most of the effort.
- **Any improvements you can think of?** A tool that runs a scenario list on two commits and compares every object property afterwards would serve H495-H497: matching pass counts can hide a changed model. The scenarios have no make_unique on a polar row.
### 2026-12-11 20:37 — H489 (claude, claude-teak-1211-202547, first submit)
- **How was working on this job in our code base?** The brief was clear. The reach-through note conflicted with test_tool_context.gd's fake presenter, which lacks bodies_root, so I kept m.bodies_root. A one-line mention of tests that build their own presenter would help.
- **Any improvements you can think of?** A tool that lists every outside reader of a presenter private name (like _draft_bodies in rotate.gd) before the move would have saved a failed quick run.

### 2026-12-11 21:02 — H495 (claude, 015e7c5f-2aeb-4fe3-b0e0-1c43b29fa874, first submit)
- **How was working on this job in our code base?** The brief was clear, and H494's response said what to compare. The edit was small; proving the same behaviour took most of the time. Comparing the old commit with itself was what showed that 7 differences were noise.
- **Any improvements you can think of?** Use probes/H495-compare-commits/compare.py for H496 and H497, and always run old against old as a control. Polar rows need a job of their own: delete and make_unique are both wrong there, and no scenario covers either.
### 2026-12-11 21:21 — H490 (claude, 9b183589-cc35-45ce-b455-9c116cf38ca9, first submit)
- **How was working on this job in our code base?** The brief named the one real risk (the answer order) and asked for the check before the move, which was the right order of work. The split plan's 'What to keep together' list turned straight into the check's expected sequence.
- **Any improvements you can think of?** compare_suites.py only compares a run with tests/reference, and mirrortest and movetest have differed there for a while, so every refactor job has to compare two runs by hand (I pointed its REF at the baseline run through symlinks). A --against <runs dir> option would do it. Refreshing those two references would help too, once someone confirms the differences are intended.

### 2026-12-11 21:45 — H496 (claude, 69bb332c-22f2-405d-bd9b-c4a93b533610, first submit)
- **How was working on this job in our code base?** The column table in worker-kinds.md and H495's compare probe made this quick to start. The brief listed fillet.py from the proposal's grep count, but none of its 14 matches is about a board, so 'the count goes down in each file' couldn't honestly hold there.
- **Any improvements you can think of?** count_kind_tests.py could count board and row kinds apart from feature and geometry types (Pad, Pocket, GeomPlane), so a column's number shows what is really left. compare.py could compare the old commit with itself as well and print only what goes beyond that noise.

### 2026-12-11 22:28 — H491 (codex, 01a26869-a0d1-7773-bda1-c15eb22de4aa, first submit)
- **How was working on this job in our code base?** Moving callers one owner at a time made the changes reviewable. The ordered reconciliation checks protected the drawing sequence, and the standalone parser caught a Godot resource leak before the UI tests.
- **Any improvements you can think of?** For facade retirements, include dynamic receiver names such as _presenter in the caller inventory and list the resulting production and test files in Touches. Keep the claiming-commit recordings as a comparison target when the checked-in references already differ.

### 2026-12-11 22:41 — H502 (claude, acbc0ac4-87b2-4272-a3c2-7092c519c241, first submit)
- **How was working on this job in our code base?** Brief was clear; checking each point against main was quick with grep. The Request said 'Status: open' sits in the header, easy to miss with sed.
- **Any improvements you can think of?** A tool that greps a feedback entry's named file/tool against main would speed the already-fixed check.
### 2026-12-11 22:50 — H505 (codex, 01a2688f-0abc-7173-ae8a-eae7368b2064, first submit)
- **How was working on this job in our code base?** The brief named the exact feedback bundle and the grid code. The raw wheel factors let me compare the same distance path on both revisions, and the axes and snap sections already covered the surrounding behaviour.
- **Any improvements you can think of?** Save the camera distance at the start of the feedback replay window so a zoom replay can recover the exact distance path from the raw factors.
### 2026-12-11 23:14 — H503 (claude, 83e4a2e8-91c6-4df0-aa52-0ebdab65b0fb, first submit)
- **How was working on this job in our code base?** The reading path and the named cases got me to the failure quickly. delete_cases.py prints which boards are left but not where they stand, so a moved board passes it; I wrote row_positions.py for that. Listing Touches from the symptom missed model.py, object_properties.py and paint.py, which all read where a polar slot stands.
- **Any improvements you can think of?** compare.py could create its --out folder and print differences per case. A standing check that Delete and Make Unique leave every other board in place, for every row kind, would have caught this and the linear /N fault; row_positions.py could become it once the linear and ortho follow-ups are fixed.

### 2026-12-12 08:50 — H504 (claude, claude-birch-1212-084030, first submit)
- **How was working on this job in our code base?** Brief said bisect between H308 and H493 with COMPARE_TEST_SUITES; that tool compares a finished run dir, so I wrote a one-suite-per-commit script in scratch. A tools/bisect_suite.py would save the next person that.
- **Any improvements you can think of?** Add a one-suite runner (fulltest.sh <suite>) so bisecting a recorded suite takes ~15 s per commit; also a note in docs/testing.md that compare_suites prints 'op statuses same: False' (easy to grep wrongly).

### 2026-12-12 08:58 — H511 (claude, dd442957-0550-49dc-ade2-b010bfb8df7d, first submit)
- **How was working on this job in our code base?** The brief was clear and the touches were right. Nothing missing.
- **Any improvements you can think of?** A quicktest summary line naming which lane covered the changed file would save me guessing.

### 2026-12-12 09:10 — H512 (claude, 958aa126-5a93-4abc-afca-5fad054587a6, first submit)
- **How was working on this job in our code base?** Brief said seven missing inventory files; it was 14 (plus 3 helpers marked runner: none that are exempt). Gate 'full:' label was really all feature tests, now worded so.
- **Any improvements you can think of?** mutate.py now refreshes the inventory itself; a next step could regenerate coverage the same way.

### 2026-12-12 09:36 — H506 (claude, 10fc089f-8c95-4b43-aa68-3286d38ced2e, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** Brief was clear; Codex's uncommitted work was nearly complete, so the job was verify, commit, submit. Its response had unfilled {commit}/{viewport} placeholders.
- **Any improvements you can think of?** A resumed job could say whether the last scratch quick log matches the working tree. A stale codex process blocked submit; the handoff could mention it. board_history flaked once under load 90.
### 2026-12-12 10:03 — H497 (claude, 54ca9e7f-3a76-4a77-b806-bdbd59572b32, first submit)
- **How was working on this job in our code base?** The brief was clear and its reading path was enough. The order of the columns helped: H496's shared questions covered half of this one.
- **Any improvements you can think of?** The brief's grep misses 'ref.kind in (...)' tests; five of those asked one question in four files. Add 'kind in (' to it for any later job.

### 2026-12-12 10:55 — H507 (claude, 2334cb1b-716e-4d6a-8b56-41996d0285ba, first submit)
- **How was working on this job in our code base?** Brief was clear and the reading path led straight to the right places. The slicer list as a preferences tunable needed preferences.gd, which wasn't in Touches, and the toolbar label list in registry.gd and the inventory json needed edits too.
- **Any improvements you can think of?** BUILD_THE_TOUCHES could add tests/quick/registry.gd and tests/test_inventory.json when a toolbar button or a new worker test is in the brief; a 'new test file' in Touches could say it needs the inventory entry (test_inventory.py --missing).

### 2026-12-12 11:14 — H510 (claude, f94cff44-efc7-4722-af7e-4ea71498a796, first submit)
- **How was working on this job in our code base?** The replay-from-bundle probe found bug 3 fast; a ready tool to replay ops.json and print per-board volumes would save the next worker an hour. BSD sed '-i' needs an empty suffix and GDScript has no [:n] slicing, which cost runs.
- **Any improvements you can think of?** Add tools/REPLAY_A_BUNDLE.py wrapping probes/H510-fit-vanish/replay.py; quicktest --section reports 'section file exists' failures for names that are functions, not files, which is confusing.

### 2026-12-12 11:44 — H508 (claude, 447677fd-9013-42a3-9a6c-ad2bdd69f5db, first submit)
- **How was working on this job in our code base?** The brief was clear and the draft-free scope fit. Chrome's file:// limits (no module scripts, no fetch) weren't in the brief; I found them by thinking it through, so inlining was my call.
- **Any improvements you can think of?** Touches could list worker/serve.py, protocol_spec.py and docs/protocol.md for any new worker request; a standing note on file:// limits for offline pages would help.

### 2026-12-12 12:08 — H509 (claude, 94d503c6-e251-40ba-9029-bf86b707e848, first submit)
- **How was working on this job in our code base?** A pleasure: write_glb had carried the grain and texture sizes for Blender since T15, so the render had everything it needed. Touches missed the worker request files again (H508 said the same), and the app build turned out to be broken on main with nothing saying so.
- **Any improvements you can think of?** Run tools/BUILD_THE_APP.sh in the night tests: H507 and H508 broke its tool check and H508's viewer never reached the app, and no test noticed. A shared probe helper that opens the real window with ops and no default suite would save each probe finding out that --test quits by itself.

### 2026-12-12 13:03 — H513 (claude, b15807d2-10bc-4d42-b7e4-03d64c586344, first submit)
- **How was working on this job in our code base?** Brief was clear; the Touches list missed the many tests that wait on m.doc.opened after a switch, which cost three quick runs.
- **Any improvements you can think of?** A harness helper for 'wait until this model is open' used by every test, so a change to switching doesn't need edits in ten files.

### 2026-12-12 14:53 — H518 (claude, dfed2e3d-2c5c-4c2d-91be-a2bb83356f6a, first submit)
- **How was working on this job in our code base?** The brief and reading path were enough; the 22 bundles had no triage, and most are feature asks that need William's call, not a reproduction.
- **Any improvements you can think of?** The digest brief could list which bundle notes are already on the board, so the worker doesn't re-check each against the To-dos by hand.
### 2026-12-12 13:35 — H514 (codex, 01a26bba-00c6-7042-9860-23c20d0c888e, first submit)
- **How was working on this job in our code base?** The inline entries gave me the job IDs and context. The named files made it straightforward to verify current main, and an existing FreeCAD probe exercised the reporting change.
- **Any improvements you can think of?** Show the recorded quick-test status in return notes, and let a single recorded-suite run return the comparator status to git bisect.
### 2026-12-12 14:42 — H515 (claude, claude-maple-1212-134940, first submit)
- **How was working on this job in our code base?** The old frame probe needed three reworks (patch, suite forwarders, a status wait that still fails); a per-job probe that rots like this wants a smoke check in the quick test or a note in probes/README of which marks live where. The load from other sessions (60-300) threw away two runs; job.py run could print load and refuse to start above a threshold.
- **Any improvements you can think of?** friction.py now counts hand-settled merges from the combined diff, and takes a PHASE4_FROM span; the next measure adds a span with one line. A control run of the older commit the same hour was the only way to read a sync that moved 10%; worth doing every time.
### 2026-12-12 13:53 — H516 (codex, 01a26bc1-01a1-7fb1-99dc-fb31bd5babcf, first submit)
- **How was working on this job in our code base?** The H503 probes made the failures reproducible. H495 caught a tied-cut regression and verified that limiting the new PolarPattern path to outside pushes kept inside cuts intact.
- **Any improvements you can think of?** Include the operation ID and case name in each H495 dump record so native differences can be attributed to cases without correlating the separate logs.
### 2026-12-12 14:18 — H517 (codex, 01a26bd1-e71a-7e21-bea6-5af5fa5f9d0a, first submit)
- **How was working on this job in our code base?** The audit gave me a good baseline for the table diff, and the merge check made the required concurrent behavior clear.
- **Any improvements you can think of?** For commit-hook jobs, include a check that runs the real hook against a path-limited commit and verifies preservation of unrelated staged and unstaged edits.

### 2026-12-12 19:16 — H519 (codex, 01a26c18-fd24-7720-93a1-be3a4f7e08b6, first submit)
- **How was working on this job in our code base?** The two feedback bundles carried the same operations. The screenshot identified the whole mirror pair as the selected object, which made it possible to reproduce the failure through the actual panel.
- **Any improvements you can think of?** For future Properties feedback, capturing the selection's member IDs and whether the group was entered alongside ops.json would let a regression test replay the exact selection directly.

### 2026-12-12 19:38 — H522 (codex, 01a26cf9-42b5-71f1-b339-64be972f7e59, first submit)
- **How was working on this job in our code base?** The brief gave me both feedback bundles and named an editable native fallback, which kept the replay and the implementation focused.
- **Any improvements you can think of?** Include the selected edge coordinates and the full journal in geometry feedback. Here the failed op had been rolled back, so I recovered it from the old 5.38 mm estimate and reconstructed the first 17 steps from the drawing.
### 2026-12-12 16:00 — H520 (claude, claude-walnut-1212-155425, first submit)
- **How was working on this job in our code base?** The brief was clear; Touches missed worker/serve.py, where the file name is built.
- **Any improvements you can think of?** Touches pins could list the handler file for each export command.

### 2026-12-12 17:03 — H521 (claude, 7ad92649-2f43-445e-8f3a-d08d4a9216eb, first submit)
- **How was working on this job in our code base?** Brief was clear and the Touches list was right; the protocol_map hook only finds events sent from Worker methods or handlers, which cost one failed commit (a note in worker/CLAUDE.md would help). Blender may buffer its log, so the sample bar is unverified in the real app.
- **Any improvements you can think of?** Let render.py flush its log or print progress itself so the sample bar is reliable; a test helper for a fake Status would save each test file redefining it.

### 2026-12-12 18:05 — H527 (claude, 86e28f72-26de-4296-80b7-8c5c6bf16334, first submit)
- **How was working on this job in our code base?** The brief's Touches (serve, drawing, render, menus) pointed away from the real source, tools/freecad_probe.py; a crash report's stack (GUI main window vs freecadcmd) tells the process at once and could go in briefs.
- **Any improvements you can think of?** Mention in worker/CLAUDE.md that FreeCAD children must exit with their parent and leave with os._exit; the quick test's inventory check fails on any new test file until test_inventory.py --missing is run.
### 2026-12-12 18:53 — H529 (claude, 28b887c7-9493-4c51-b381-690e4be5c15f, first submit)
- **How was working on this job in our code base?** Brief was clear; item 4 left 'the job it would take' open, so I matched by agent.
- **Any improvements you can think of?** A hand launch could name its job so the double-launch check could be exact.

### 2026-12-12 20:12 — H523 (claude, 5ed4f7bf-0f12-4d3d-8f77-beef6b44fa2b, first submit)
- **How was working on this job in our code base?** Brief was clear; Touches fit. The quick test is slow when the machine is loaded.
- **Any improvements you can think of?** A harness helper for the cursor's pixel distance to a point would save guessing snap radii in tests.

### 2026-12-12 20:53 — H524 (claude, bb1d03ca-91bb-421a-aa5f-59aa5b78e2f5, first submit)
- **How was working on this job in our code base?** Bundles' rejections list in session_notes.json named the cause at once; a probe printing each op's result would be a handy tool.
- **Any improvements you can think of?** tools/job.py run wrapping the quick test worked well; a one-command bundle replay with extra ops appended would have saved my scratch scripts.

### 2026-12-12 21:58 — H525 (claude, 7e8697d3-d212-488e-b794-2143d53ff6c9, first submit)
- **How was working on this job in our code base?** The brief was clear; the 140507 rule was ambiguous (along vs across the drag) so I picked across and said so in the Response. The existing H440 axis-gap path made the fixed dashes cheap.
- **Any improvements you can think of?** A quick-test helper that restores the camera after a section moves it would have saved a confusing 9-failure detour (my zoom test left later steps in the wrong view).

### 2026-12-12 22:52 — H526 (claude, 6735edaa-f32a-4cda-9cc7-c5a95dec8396, first submit)
- **How was working on this job in our code base?** The brief was clear; the marker pick already carried body and normal, so one hook in show_marker covered every tool. Touches listed overlay.gdshader/inference.gd, which I didn't need.
- **Any improvements you can think of?** Tests could use a helper for the cursor's snapped hit; I rebuilt pick.snap(pick.hit(...)) by hand.

### 2026-12-13 00:07 — H528 (gemini, 38a33b0e-d37a-4e72-a615-6dcccaf2eee6, first submit)
- **How was working on this job in our code base?** The 140720 bundle (with screenshot.png and state.json) made the root cause immediately clear and easy to reproduce in a quick test.
- **Any improvements you can think of?** None needed; tools/quicktest.sh --section guides made iterating on the new test cases fast.

### 2026-12-13 05:55 — H530 (codex, 01a26e03-d26c-7ba0-af23-478c80af2a86, first submit)
- **How was working on this job in our code base?** Opening the bookcase in the real GUI revealed that FreeCAD normalizes some model properties on open. The native probe and rail test made it possible to check a hand-edited page and both restored versions.
- **Any improvements you can think of?** Use a clock that measures awake time for the job watchdog on macOS. Two full-suite attempts hit the ten-minute wall limit around a large clock jump, though the same suite finished in a little over three minutes uninterrupted.
### 2026-12-13 00:07 — H532 (claude, b0b781ef-0d54-4e44-9007-6552f3d88cdb, first submit)
- **How was working on this job in our code base?** Brief was clear; Touches covered it. Wanted to say where the wait shows (tick, not BOARD.md).
- **Any improvements you can think of?** job.py run killed a test_integrate run at 10 min that takes 86 s directly: worth a look.
### 2026-12-13 00:13 — H534 (gemini, 85384216-2737-4395-b193-0f4e9f22b986, first submit)
- **How was working on this job in our code base?** The H534 brief was crisp and well-scoped; viewport/inference.gd, viewport/tools/CLAUDE.md, and log.py show Snapping gave everything needed to ground the 3 Napkin candidates.
- **Any improvements you can think of?** None for this research job — search_web plus resolving redirect headers made verifying official CAD doc links fast and reliable.
### 2026-12-13 00:15 — H535 (gemini, 7f88433d-5481-4102-ab54-3b08ec5603e8, first submit)
- **How was working on this job in our code base?** The brief carried all 10 entries inline with their answers, and checking each against main was fast and unambiguous.
- **Any improvements you can think of?** Digest briefs could link or note the commit that closed any already-fixed item when pre-checking, though all 10 here were still live or only partially covered.

### 2026-12-13 14:00 — H538 (gemini, aa1d8ab0-c0b5-4f8b-9e05-35552bc0a302, first submit)
- **How was working on this job in our code base?** The H538 brief was clear and self-contained: every source to parse in tools/key_audit.py was named explicitly, and docs/proposals/snap-alignment-research.md gave full context for the H534 snap-cycling decision.
- **Any improvements you can think of?** Nothing blocked me; the commit hook updating docs/dependency-map.md and job.py test reusing the tools-only pass worked smoothly.

### 2026-12-13 15:24 — H540 (gemini, a0742fd6-d312-4304-af9f-82f949d48dd6, first submit)
- **How was working on this job in our code base?** The H540 digest brief carried all 13 entries inline and checking each against main (a7888782) was fast and unambiguous.
- **Any improvements you can think of?** Note that the worktree branched from origin/main (9418bfc8) rather than local main (a7888782), so checking local main explicitly was important to see H530/H531/H537/H539 already landed.
### 2026-12-13 05:55 — H530 (codex, 01a26e03-d26c-7ba0-af23-478c80af2a86, first submit)
- **How was working on this job in our code base?** Opening the bookcase in the real GUI revealed that FreeCAD normalizes some model properties on open. The native probe and rail test made it possible to check a hand-edited page and both restored versions.
- **Any improvements you can think of?** Use a clock that measures awake time for the job watchdog on macOS. Two full-suite attempts hit the ten-minute wall limit around a large clock jump, though the same suite finished in a little over three minutes uninterrupted.

### 2026-12-13 14:16 — H530 (gemini, 27df226e-c7a2-4f8b-925b-2de7acf3d3ff, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** The return note pinpointed the exact failure (reopened_snapshot -> saving.save() tripping Session._write's FreeCAD-save guard) and the exact reproducer command (cd worker && freecadcmd test_scenario.py -- --deep --lane 1/3), which made diagnosis and verification straightforward.
- **Any improvements you can think of?** Nothing blocked this handoff; having a Session helper or copy-for-new-path pattern that clears file_sig/file_sha automatically would prevent shallow-copy callers from inheriting stale disk signatures.
### 2026-12-13 14:20 — H531 (gemini, 8d7131de-736f-4b99-8991-855f3b73a340, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** Resumed Codex's H531 branch (93d755db), verified all requirements against the brief, ran the full quick-test suite (1347 QUICK + all 47 feature suites passed), inspected the probe screenshots and refused-step output, and recorded the handoff response in docs/handoff/H531-apply-a-branch.md.
- **Any improvements you can think of?** No tooling issues encountered. Note that H531's branch was built on H530 prior to H530's e02d1776 fix and H530 has not yet landed on main.
### 2026-12-13 14:00 — H538 (gemini, aa1d8ab0-c0b5-4f8b-9e05-35552bc0a302, first submit)
- **How was working on this job in our code base?** The H538 brief was clear and self-contained: every source to parse in tools/key_audit.py was named explicitly, and docs/proposals/snap-alignment-research.md gave full context for the H534 snap-cycling decision.
- **Any improvements you can think of?** Nothing blocked me; the commit hook updating docs/dependency-map.md and job.py test reusing the tools-only pass worked smoothly.

### 2026-12-13 14:43 — H533 (gemini, 103a117b-98fc-49a7-b69b-194e54793ce8, first submit)
- **How was working on this job in our code base?** Yes, the H533 brief was clear and H523's diff made the starting point obvious. Note that tests/reference/mirrortest and movetest were already out of date on main (pre-ties/fillets bodies.json), though the dashed outline did not change mirrortest.
- **Any improvements you can think of?** Nothing blocked this job; everything in ToolContext (unit_triangles, view.dashed, pick.ray) was already ready.

### 2026-12-13 15:03 — H536 (gemini, a8acb5d3-b336-4ef1-86c4-fdbdcbc9dc48, first submit)
- **How was working on this job in our code base?** No blockers; main.gd init order bug was a good catch by the new quick test.
- **Any improvements you can think of?** Keep checking initialization order in main.gd when adding cross-module dependencies.
### 2026-12-13 06:05 — H537 (gemini, de8a86cc-70ab-4d0b-9ed9-54e7b70d970e, first submit)
- **How was working on this job in our code base?** Smooth and well-scoped; having all six fixes clearly itemized in the brief with exact Touches made one-commit-per-fix straightforward, and TEST_YOUR_CODE_FAST.sh verified everything cleanly.
- **Any improvements you can think of?** None noticed—test_inventory.refresh_missing() was already wired into mutate.py, so removing the stale-inventory failure on ROOT in test_test_inventory.py was the only missing piece.

### 2026-12-13 15:20 — H539 (gemini, 9176bd6e-e08c-4bdc-bb96-1c51100360eb, first submit)
- **How was working on this job in our code base?** Implemented H539 cleanly: Tab/Shift+Tab snap cycling in Move/Copy/Mirror, board jumps to keep held point under cursor, snap dot and Holding tooltip, macOS hand cursors via UiCapability.set_cursor, and quick tests + screenshot.
- **Any improvements you can think of?** harness._key_shift(KEY_TAB) is needed for Shift+Tab in quick tests (harness._key_state(KEY_SHIFT, true) + harness._key(KEY_TAB) doesn't set shift_pressed on the key event).

### 2026-12-13 15:41 — H541 (gemini, 53cb9df2-bd05-4e86-88ce-de953b55238a, first submit)
- **How was working on this job in our code base?** Clean, well-scoped digest fixes job; having one commit per item made it easy to verify each piece independently (test_integrate under job.py run, test_scenario for Session.save_to, fulltest --update-reference for mirrortest/movetest, and TEST_YOUR_CODE_FAST.sh at the end).
- **Any improvements you can think of?** None noticed—fulltest.sh --update-reference worked smoothly and caught that mirrortest/movetest had not been refreshed since H297/H199.
### 2026-12-13 15:56 — H542 (gemini, 83d17ab9-88b4-4df8-a2f7-4b841e7aca05, first submit)
- **How was working on this job in our code base?** Clear, well-scoped research brief with all data paths named up front; running git blame --first-parent across all 418 code-touching commits since H200 ran in ~30s and gave clean per-merge attribution. The only minor friction was that jobs.jsonl doesn't yet copy model/quota/app_lines_added from napkin-usage.jsonl, and H203-H207 were merged slightly before H200's timestamp.
- **Any improvements you can think of?** 1) Copy model, thinking, brief_integrator, merge_integrator, complexity_score (0-5 from Touches:), app_lines_added, and quota_5h/weekly into jobs.jsonl at merge so routing audits need no cross-file join; 2) add an optional Fixes: H### (a|b|c) tag on bug briefs (5s for the integrator) for ground-truth attribution without blame noise; 3) run the 3 proposed bake-offs (Astra vs Sol vs Neon on 4-5pt features; Sonnet vs Sol vs Hydrogen on 2-3pt jobs; non-Opus integrator + Opus coder).

### 2026-12-13 16:08 — H543 (gemini, 1adb6e00-4763-4074-8218-63253defeab0, first submit)
- **How was working on this job in our code base?** none
- **Any improvements you can think of?** none

### 2026-12-13 16:20 — H544 (gemini, 76c53a18-d4b0-4243-9087-dc61f574b3b6, first submit)
- **How was working on this job in our code base?** Brief was crystal clear and accurate: the three exact spots in mirror.gd (after M2, M3, and M5d) and the exact expected board positions made verification immediate.
- **Any improvements you can think of?** Nothing blocked me; quicktest touched probes/H539-snap-cycling/tab-middle-plane.png as a dirty side effect during the run, so isolating probe screenshot outputs during quicktest would keep git status clean.
### 2026-12-13 16:29 — H545 (gemini, 8cf828c2-67a0-4163-8dfa-46751c0f345a, first submit)
- **How was working on this job in our code base?** The brief was clear and well-scoped: pointing directly to RowAnswers.named_after and naming.py row_name made the table-driven fix immediate, and noting the mechanical test_board_kinds.py update for the new RowAnswers field was straightforward.
- **Any improvements you can think of?** Including the expected member name for a component row (when _row_member returns the source body vs an assembly with SSParentArray) in the brief would have saved one test iteration.
### 2026-12-13 16:34 — H546 (claude, cdeebd57-8089-4b10-915a-e929fee221f4, first submit)
- **How was working on this job in our code base?** Brief was clear; the only snag was my quick step applying DEFAULTS and resetting trackpad/zoom for the next step.
- **Any improvements you can think of?** A note in viewport/CLAUDE.md that quick steps should apply partial dicts to _apply_preferences, not DEFAULTS, would save the detour.
### 2026-12-13 16:38 — H547 (gemini, cf8e0c3b-74bf-4236-aeab-bf1add89f237, first submit)
- **How was working on this job in our code base?** The brief's note on avoiding m.x.y reach-throughs was super helpful and pointed straight to handing render.stop to SavePrompts from main.gd; Touches listed viewport/test_tools.gd instead of viewport/test_render_export.gd, though the request wording ('where the render tests live today') made the right file unambiguous.
- **Any improvements you can think of?** In tools/brief_touches.py or brief generation, render-export briefs could include viewport/test_render_export.gd and viewport/main.gd when wiring a new callback between two main-owned modules.
### 2026-12-13 16:44 — H548 (gemini, 26fad7fd-8816-4b94-ae39-bfbde7bea7d6, first submit)
- **How was working on this job in our code base?** Clear, well-scoped brief: the exact wording for closing vs switching vs new model, the note to check main.gd setup order for prompts before files, and the list of reach-throughs made every change unambiguous.
- **Any improvements you can think of?** Nothing to improve on this brief.
### 2026-12-13 16:46 — H550 (claude, cd6df11f-d2e5-4e01-a7d1-93efe2be88ca, first submit)
- **How was working on this job in our code base?** The brief was clear and the dossier-per-pair approach worked: 150 pairs read in 10 batches. What cost most was that briefs and diffs are long; a ready 'later diff on the blamed lines only' tool (extract_jobs already blames them) would have halved the reading. H542's classified_pairs.json etc. are untracked, so the probe needs a 50 s rerun first, and SUBMIT_JOB refuses while they sit there: I deleted them.
- **Any improvements you can think of?** Have extract_jobs.py record, per pair, the blamed line ranges so a later reader gets the diff hunk on exactly those lines. Add a 'Fixes: H### (cause)' tag on bug briefs (H542's own idea) so causes need no reading next time. Have the probe write its generated JSON under scratch/ or gitignore it, so a rerun doesn't block SUBMIT_JOB.

### 2026-12-13 17:05 — H549 (gemini, e842cb32-f1bc-4f69-932d-72ec46c67235, first submit)
- **How was working on this job in our code base?** Clean brief and smooth rerun; catching two token-accounting bugs in existing logs (Claude napkin-usage.jsonl recording only last-turn context, and tools/reading_cost.py ~50x Codex overcount from interleaving token_usage_record and token_count) was the main surprise.
- **Any improvements you can think of?** Fix tools/reading_cost.py read_codex to track only event_msg/token_count (not interleaved with token_usage_record) and fix Claude session_metrics in MEASURE_TOKEN_USE.py to sum all API requests instead of taking only the last turn, so future token analyses can trust the ledgers directly.
### 2026-12-13 17:07 — H551 (gemini, a73acc88-afba-4a4f-b49b-9209468d2753, first submit)
- **How was working on this job in our code base?** Clean, fast digest job: all 10 entries (H540-H548, H550) were inline in the brief with exact keys in docs/worker-feedback.md, making verification against main straightforward.
- **Any improvements you can think of?** Nothing blocked this job.
### 2026-12-13 17:13 — H552 (gemini, f23c1787-9f9d-40ff-b76f-1f41781ea671, first submit)
- **How was working on this job in our code base?** The brief was clear and well-scoped; probes/H542-job-quality/jobs_enriched.json and classified_pairs.json are gitignored so build_tables.py needs extract_jobs.py + classify_corrections.py run first, which worked cleanly.
- **Any improvements you can think of?** Listing pairs.csv and results.md in Touches alongside build_tables.py when build_tables.py regenerates them would avoid needing a Changed from the brief note.

### 2026-12-13 17:28 — H554 (gemini, a9d1610a-73bb-44c9-ad90-60755662b2ae, first submit)
- **How was working on this job in our code base?** The brief was crisp and well-scoped, with exact monitor history paths and clear reuse instructions for H549's extract_tokens.py and analyze.py. Two real-data surprises worth noting: (1) both claude-usage and agy-usage-monitor history.jsonl have stale-cache upward echoes within an epoch that need a running-minimum envelope before differencing, and (2) 14 multi-provider jobs (notably H530/H531 starting on Codex Astra and finishing on Gemini Hydrogen) must split quota by provider so Astra's ~15-22% burn isn't billed to Hydrogen.
- **Any improvements you can think of?** napkin-usage.jsonl currently tags Gemini and Codex jobs as shared-int whenever the Claude integrator is running, even though they are on completely separate provider quotas; recording provider-scoped concurrency (same-provider overlap only) would make raw monitor deltas directly usable on ~55 solo jobs without needing a full-disk transcript scan.

### 2026-12-13 17:50 — H553 (gemini, a4f31586-ecfd-450f-b6bc-0545f82030f8, first submit)
- **How was working on this job in our code base?** Very smooth investigation: READ_WILLIAMS_FEEDBACK.py --no-mark, H550 dossier.py, and docs/handoff-archive.md made attributing all 80 bundles and 28 pairs fast and verifiable.
- **Any improvements you can think of?** Note that probes/H542-job-quality/jobs_enriched.json is untracked and gitignored/regenerated by extract_jobs.py+classify_corrections.py; build_tables.py depends on it, so mention running those two scripts in Checks when a probe builds on H550.

### 2026-12-13 17:41 — H555 (gemini, 917df275-e8d5-42bf-a8a9-ad9cb0203cea, first submit)
- **How was working on this job in our code base?** Clean brief with exact references to H549 and reading_cost.py; checking all 180 Codex rollouts confirmed event_msg/token_count is complete across old and new rollouts.
- **Any improvements you can think of?** None — scope, tests, and snapshot regeneration all fit together cleanly.

### 2026-12-13 18:43 — H557 (gemini, d09efb28-7ed3-491f-9ab9-c5cdc05e930f, first submit)
- **How was working on this job in our code base?** Smooth and clear: the brief pointed straight to extract_features.py and job.py, and test_integrate.py caught the two BOARD.md format assertions immediately.
- **Any improvements you can think of?** None for this job; having touches_score live in tools/job.py alongside route_for and may_take keeps routing and the board table in one place.
### 2026-12-13 18:38 — H556 (gemini, 42c0c191-a262-4032-afa7-87000f342f61, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** The brief was clear and well-scoped; pointing to _detach_linear_station and convert_linear_to_point made the architecture obvious. Note that the resumed worktree had partial uncommitted edits from the prior false start, which caused a brief collision until cleaned up.
- **Any improvements you can think of?** When handing back a worktree from an interrupted session, resetting or noting uncommitted changes in the handoff message would prevent duplicate-method collisions.

### 2026-12-13 19:17 — H558 (gemini, bc012719-864c-4abf-8c83-7fdfdf1c8263, first submit)
- **How was working on this job in our code base?** The brief and existing helpers in tools/job.py (touches_score, _is_app_code) and tools/integrator.py (agent_process) made the design straightforward, and the transcript directories were consistent enough to place all 356 merges since H200.
- **Any improvements you can think of?** Record the brief author's model explicitly (or in a brief metadata field) at queue/commit time too, so brief_integrator_model does not have to rely on matching uncommitted write_file calls when one session drafts a brief and another commits it (as happened with H408/H409).

### 2026-12-13 19:25 — H560 (gemini, e9d8f860-c705-40a1-90d2-091f3d77187e, first submit)
- **How was working on this job in our code base?** The brief was clear and well-scoped; noting that merge_row in tools/job_metrics.py still hardcoded routed='rule' made it easy to wire end-to-end.
- **Any improvements you can think of?** none

### 2026-12-13 19:33 — H559 (gemini, 8acd3b0e-5730-4c16-85a4-87ce762b34c6, first submit)
- **How was working on this job in our code base?** Brief was clear and exact; all five requirements mapped directly to existing hooks in job.py, integrate.py, job_metrics.py, and BOARD.md.
- **Any improvements you can think of?** None — scope and Touches matched cleanly.
### 2026-12-13 19:42 — H561 (gemini, 63a84065-a3f0-4f2b-85fb-65c646930903, first submit)
- **How was working on this job in our code base?** Smooth, crisp research job: having H550 pairs.csv, H554 jobs_quota.csv, and H558's backfilled jobs.jsonl already in the repo made the lasting-cost join and Gemini-integrator forensic check fast and airtight.
- **Any improvements you can think of?** H558's brief_integrator_model backfill left 14 multi-brief Opus commits (e.g. H449-H459, H560) as 'unknown' because it didn't match multi-job commit subjects; matching Co-Authored-By on git log --diff-filter=A -- docs/handoff/<job>-*.md recovers all of them cleanly.

### 2026-12-13 19:54 — H562 (gemini, 5f72eb36-8bf6-4fb3-83d3-435ac7b36f03, first submit)
- **How was working on this job in our code base?** Brief was super clear and well-scoped; pointing directly to H561, H550/H553 feedback_items.csv, and READ_WILLIAMS_FEEDBACK.py --no-mark made the data lineage unambiguous.
- **Any improvements you can think of?** Recording prev_bundle_gap_s and active_input_s at bundle save and carrying William-minutes into briefs and merge_row (beside origins) will eliminate future probes.

### 2026-12-13 20:32 — H563 (gemini, f560d97d-6027-4525-9fb4-b866eae9073d, first submit)
- **How was working on this job in our code base?** Clear, well-scoped brief: T368/T369 probes and org_todos.py's METRICS_REVIEW split on '. ' made the data sources and to-do formatting fit together cleanly.
- **Any improvements you can think of?** Nothing blocked this job; note that the brief's Touches line said 'two settings under [metrics]' while item 1 listed three (william_minutes_per_bug, william_dollars_per_hour, plan_dollars_per_month).

### 2026-12-13 23:19 — H564 (gemini, a71a5ccd-84c9-42d9-b046-da0fc346e863, first submit)
- **How was working on this job in our code base?** Clean, thorough digest job: having all 15 entries inline, READ_WILLIAMS_FEEDBACK.py, and freecadcmd made reproducing both the mv6 fit mismatch and the 221022 trim AttributeError fast and concrete.
- **Any improvements you can think of?** None — all 15 entries and 24 William bundles processed cleanly.

### 2026-12-13 23:33 — H565 (gemini, e510a383-9e24-496f-a1d6-3310fd0d33f6, first submit)
- **How was working on this job in our code base?** The brief was clear and the 222036/ops.json reproduction pointed directly at the chained Pad + PlaneFit bug.
- **Any improvements you can think of?** Nothing blocked me; running freecadcmd tests via tools/job.py run worked cleanly.

### 2026-12-13 23:50 — H566 (gemini, a669a3ef-9913-4288-8937-510814fcdaaf, first submit)
- **How was working on this job in our code base?** Reproducing 221022 required calling session.export() after session.sync() since the crash happens in plane_fit.snapshot() rather than solid_tools.py itself.
- **Any improvements you can think of?** Briefs for worker crashes in sync could mention that worker sync includes session.export() so the coder checks snapshot/export paths right away.

### 2026-12-14 01:06 — H575 (gemini, 562d36a6-6a09-4b60-bc95-606fc3b3b9a7, first submit)
- **How was working on this job in our code base?** Smooth, well-scoped tooling job; only minor snag was a typo in my test cleanup (job.worktrees_dir instead of job.worktree_for).
- **Any improvements you can think of?** None — the brief was crisp and exact.
### 2026-12-14 00:07 — H567 (gemini, 24c23df1-d6cb-40cd-896e-27091b4b3500, first submit)
- **How was working on this job in our code base?** The bundle references (221417, 223441) and markup.png made the root cause immediately obvious, and the integrator's scope reply on worker/object_properties.py kept the design clean.
- **Any improvements you can think of?** Briefs that touch property_panel.gd for new group/compound fields should include worker/object_properties.py in Touches by default, since property_panel.gd is a pure view over inspect()'s snapshot.

### 2026-12-14 00:14 — H568 (gemini, 64ab609b-0160-419e-b442-7685559d104c, first submit)
- **How was working on this job in our code base?** The brief was clear and well-scoped; noting that apply_branch already replayed the full branch range made adding the single-step option straightforward.
- **Any improvements you can think of?** Nothing blocked me; keeping existing menu item IDs and labels for the full branch preserved all existing rail and panel tests cleanly.

### 2026-12-14 00:24 — H570 (gemini, 7c33d5c7-cfc6-4ce8-b9b4-e5b82e65c843, first submit)
- **How was working on this job in our code base?** Implemented KEY_DOWN perpendicular locking in tool.gd, inference.gd, line_tool.gd, guide_tool.gd, push_tool.gd (to_point), and move_tool.gd, plus Right/Left/Up rotation plane locking in rotate_tool.gd (and keys.gd KEY_UP guard). All 1372 viewport QUICK checks and 22 feature suites passed.
- **Any improvements you can think of?** Putting dir_dest and perp_lock_key in tool.gd avoided adding new PickContext allowlist entries while removing guide_tool.gd's private _dir_dest duplicate. Nothing blocked.

### 2026-12-14 00:37 — H571 (gemini, f5ba4d48-cea0-412c-b4bf-7d6ddb0976b6, first submit)
- **How was working on this job in our code base?** The H571 brief was clear and the bundle note pinned down the exact symptom.
- **Any improvements you can think of?** No friction; quicktest.sh --section feedback made iterating on the PopupMenu window_input fix fast.

### 2026-12-14 00:40 — H573 (claude, 57598437-6bd0-4949-9392-aa802610864f, first submit)
- **How was working on this job in our code base?** Brief pointed at bundles I could only read (screenshot is a rotated copy with a loft), so the fix is from reading the geometry, not seeing it; a note saying which face was pulled would have helped.
- **Any improvements you can think of?** A tool that renders the draft tris of a pull into an image headlessly would let a preview bug be checked by eye.

### 2026-12-14 01:00 — H572 (gemini, a1001db3-c0ac-499b-8289-44e6af21a4f2, first submit)
- **How was working on this job in our code base?** Nothing slowed down or felt awkward; checking the feedback bundle directly made both parts of the brief clear right away.
- **Any improvements you can think of?** No changes needed; the brief, Touches list, and Origin note were all accurate.

### 2026-12-14 00:52 — H574 (gemini, 9976cf45-1eaa-4bec-8285-ac4067e501e2, first submit)
- **How was working on this job in our code base?** The brief clearly stated all three user pain points from bundle 2026-12-13 223945; noting worker/serve.py and worker/session.py in Touches alongside worker/export.py would have made the TechDraw-embedding and part_views.json scope explicit up front.
- **Any improvements you can think of?** Changed from the brief (P73/P104): also touched worker/serve.py (call session.prepare_plans() on drawing=True sync), worker/session.py (write part_views.json in write_views so views.json keeps its 4-key contract for 99_bookcase.py), and worker/test_link_composite.py (update the drawing=True TechDraw assertion after flush).

### 2026-12-14 08:32 — H576 (gemini, ed96b3f6-9774-4866-bdf4-ab7928b5e48c, first submit)
- **How was working on this job in our code base?** Clean digest job: all 11 worker-feedback entries and bundle 2026-12-14 075800 reproduced cleanly in freecadcmd against Untitled 4.FCStd.
- **Any improvements you can think of?** None — READ_WILLIAMS_FEEDBACK.py and brief_touches.py made reproducing the fit failure and writing the follow-up brief straightforward.

### 2026-12-14 20:31 — H577 (gemini, 4b98b66d-f391-480b-af51-8879ccbfd328, first submit)
- **How was working on this job in our code base?** Clean brief and reading path; having Untitled 4.FCStd and ops.json in the bundle made reproducing the chained Pad003/PlaneFit001 geometry immediate.
- **Any improvements you can think of?** None.

### 2026-12-14 21:58 — H578 (gemini, 5ef37182-8e97-4f69-bca0-ae2eb7dedaba, first submit)
- **How was working on this job in our code base?** Built parametric FreeCAD 1.1.4 reference model for Coffee Desk with Lee Valley Legs (App::VarSet Parameters, MasterSkeleton, PartDesign::Body Tabletop with UseAllEdges Chamfer, PartDesign::AdditivePipe + Pocket-trimmed Leg_FL, and 3 Part::Mirroring corner legs); verified zero recompute errors, solid validity, DeskLength parametricity (+400 mm), rendered preview.png, and passed TEST_YOUR_CODE_FAST.sh (all 16 tools suites).
- **Any improvements you can think of?** Setting freecad_probe.py --gui default camera to Orthographic + processEvents() before saveImage would avoid near/far clipping surprises on large 2m+ furniture models.
### 2026-12-14 22:03 — H579 (gemini, f61d73fc-6f0e-4104-8120-cea359008622, first submit)
- **How was working on this job in our code base?** Yes: dump_source.py gave exact SketchUp dimensions and freecad_probe.py --gui rendered preview.png cleanly in one shot.
- **Any improvements you can think of?** Nothing needed: the source dumper and GUI probe wrapper worked smoothly.
### 2026-12-14 22:08 — H580 (gemini, 6f886756-78b1-405e-88ea-66da291c2a1f, first submit)
- **How was working on this job in our code base?** Smooth workflow: dump_source.py + a quick SketchUp C API edge/transform check gave exact coordinates for the eye profile, tilted headrest, and ceiling posts, and tools/freecad_probe.py made headless verification and GUI rendering straightforward.
- **Any improvements you can think of?** none
### 2026-12-14 22:13 — H581 (gemini, ffa8bd1e-64f2-4059-acfd-a3701fd7e14f, first submit)
- **How was working on this job in our code base?** Clean brief: dump_source.py and SketchUp C API inspection gave every exact dimension and joinery detail; tools/freecad_probe.py --gui rendered preview.png on the first try.
- **Any improvements you can think of?** Note in build scripts that freecadcmd executes a positional script with __name__ == '<module_stem>' rather than '__main__', or document preferring tools/freecad_probe.py.
### 2026-12-14 22:20 — H582 (gemini, 4d9f01d1-e549-4c7a-b52a-d8139213c131, first submit)
- **How was working on this job in our code base?** Built and verified the parametric garage FreeCAD 1.1.4 reference model (build.py, garage-parametric.FCStd, preview.png, notes.md) matching garagepara.blend / garage.blend at 1 BU = 10 mm scale (4200x5400 mm), with all 227 objects valid, parametric sweep passing across BuildingWidth, PeakHeight, PurlinPos, and Overhang, reopen recompute clean, and TEST_YOUR_CODE_FAST.sh passing all 16 tools feature suites.
- **Any improvements you can think of?** dump_source.py could print scene.unit_settings.scale_length alongside world bounds so Blender models with non-1.0 unit scale (like 0.001 here) are flagged immediately.
### 2026-12-14 22:28 — H583 (gemini, 43f7deae-0673-4264-b05a-bfee4538ec93, first submit)
- **How was working on this job in our code base?** Built and verified the parametric FreeCAD 1.1.4 reference model of the Moravian Workbench (build.py, moravian-workbench.FCStd with 212 objects / 13 valid PartDesign solids, preview.png, notes.md) and passed TEST_YOUR_CODE_FAST.sh (all 16 tools feature suites).
- **Any improvements you can think of?** No friction; freecad_probe.py --gui and SketchUpAPI vertex inspection made verifying the 15-deg splay and tusk-wedge seating fast and reliable.
### 2026-12-14 22:34 — H584 (gemini, 4f7707e6-f9c8-422c-92c8-6696ce7c45df, first submit)
- **How was working on this job in our code base?** Built and verified the parametric FreeCAD 1.1.4 reference model for Garage Japanese Insulation Under Rafters (probes/freecad-models/garage-japanese-insulation/build.py, garage-japanese-insulation.FCStd, preview.png, notes.md) on gemini/h584-freecad-ref-garage-japanese-insulation; 321 objects, 118 checked shapes, 0 invalid/errors, 76.6 ms recompute, parametricity + reopen verified, and TEST_YOUR_CODE_FAST.sh passed all 16 tools feature suites.
- **Any improvements you can think of?** Note in freecad_probe.py or build scripts that Draft.make_ortho_array names objects Array/Array001 while setting Label, and FreeCAD saves .FCBak files next to .FCStd on re-save—cleaning .FCBak before git add keeps worktrees tidy.

### 2026-12-15 08:56 — H585 (gemini, f87af06f-ff4c-4986-b0df-a393b5682f8b, first submit)
- **How was working on this job in our code base?** Crystal-clear defect list with exact SketchUp targets and clean reading path; dumping the SKP faces via SketchUpAPI revealed every woodworking joint down to 0.001 mm.
- **Any improvements you can think of?** Adding a --faces flag to probes/freecad-models/dump_source.py (or dump_skp.c) to dump component face loops directly in bench-origin mm would save every future FreeCAD reference-model job from writing a one-off C inspector; also FreeCAD GUI --gui previews on complex B-Rep helices can clip the orthographic near plane unless setup_gui_view pulls the camera position back and disables view animation.

### 2026-12-15 19:20 — H586 (gemini, 7cb5c8af-b5ea-4006-8099-6438ba556e84, first submit)
- **How was working on this job in our code base?** The brief was clear and accurate on all four touch points (personal_space.py, integrator.py, startup.py, launch.py) and the test scope.
- **Any improvements you can think of?** Nothing blocked this job; everything needed was in the brief and referenced files.

### 2026-12-15 19:27 — H587 (gemini, a78ce03e-7946-4b2a-beb8-6ebf00085d90, first submit)
- **How was working on this job in our code base?** Clear, well-scoped brief with exact reading paths and checks.
- **Any improvements you can think of?** none
### 2026-12-15 19:30 — H588 (gemini, 8cabf259-1a27-4a81-a7f6-46a90a75de80, first submit)
- **How was working on this job in our code base?** The brief was clear and well-scoped; pointing directly to T371, T271, T176, and startup.waiting_rows made the body-vs-result edge cases obvious right away.
- **Any improvements you can think of?** Nothing needed in the workflow; keeping priority_lines in org_todos.py alongside integrator_items and checking real repo items before writing the filter worked smoothly.
### 2026-12-15 19:34 — H589 (gemini, 8e57f394-bd56-4cfa-9501-d0c2aed69401, first submit)
- **How was working on this job in our code base?** Brief was clear and well-scoped; reading path pointed straight to lock_path, _lock_update, and startup.collect_live_jobs.
- **Any improvements you can think of?** None — keeping handover_lines and the explicit handover note in tools/integrator.py separate from personal Logs and the lock worked cleanly.

### 2026-12-15 23:22 — H592 (gemini, 104f39f9-4718-4a3f-868e-3999a6c35d25, first submit)
- **How was working on this job in our code base?** The brief was clear, well-scoped, and gave an exact reading path that let me reproduce the bookcase CairoSVG skip and verify the live sync path immediately. Naming both stale-output and edit-re-export failure modes in What can fail made the edge-case checks straightforward.
- **Any improvements you can think of?** Note that passing --models=99_bookcase.py (with =) or running via tools/RUN_ONE_TEST.sh avoids freecadcmd treating a space-separated filename after --models as a second script path.
### 2026-12-15 20:20 — H590 (gemini, e294cedb-f896-4b75-bcbd-276d770c9ca9, first submit)
- **How was working on this job in our code base?** Clear, thorough bug brief with exact reproduction steps and clear What can fail cases.
- **Any improvements you can think of?** Note in test_link_composite.py that calling freecad_save (_fc_proc) repeatedly after multiple worker kills can hang intermittently, whereas reusing a real FreeCAD-saved .FCStd via put() is fast and deterministic.

### 2026-12-15 23:11 — H590 (gemini, h590-resume-1215-230213, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** Sharp, concrete review catch: rev > base_rev was indeed insufficient proof against a swapped valid Napkin document, and same-rev reopen needed session_id proof.
- **Any improvements you can think of?** None — the return note gave the exact failure scenarios and expectations clearly.
### 2026-12-15 23:02 — H591 (gemini, 117b6bbf-6c0a-459e-bcf2-b823c647dd40, first submit)
- **How was working on this job in our code base?** The brief was crisp and well-scoped: separating production controls from scenario.moved first made the exact root cause obvious in minutes, and naming the expected bounds made verification unambiguous.
- **Any improvements you can think of?** Note in worker/CLAUDE.md or moved.py docstring that scenario.moved.transform_ops only covers rigid orthogonal transforms and does not yet map EdgeRef/board_apply_step if future moved-model scenarios add dress-ups.
### 2026-12-16 00:34 — H593 (gemini, ef7dfbdb-306e-42f2-9bf9-18e65ac6be7d, first submit)
- **How was working on this job in our code base?** Smooth and genuinely illuminating investigation: tools/quicktest.sh --viewport-only --section <name>:<func> made iterating on individual quick checks (like move_tab_snap) take 3 seconds instead of 45 seconds, and separating the harness races from the RectTool/CircleTool click-without-motion app boundary was super crisp.
- **Any improvements you can think of?** Adding a tiny opt-in frame-delay hook (TEST_FRAME_DELAY_MS) directly in harness.gd made controlled frame-stall testing trivial without patching; a follow-up to make rect_tool/circle_tool/polygon_tool click(screen) update from screen like release(screen) and line_tool/arc_tool do, plus filtering stray host pan/magnify gestures in main.gd fx_test mode, would close the remaining two boundaries.
### 2026-12-16 00:51 — H596 (gemini, e8568e29-0dae-4ad5-a18d-55fd1f33b5a9, first submit)
- **How was working on this job in our code base?** Smooth, well-scoped investigation: the reading path pointed straight at every subtle gap (return_job clearing questions before notes, multi-branch stacking picking one done branch, cross-agent session env suffixing, and abandoned launch windows skipped after same-agent replacement takes), and disposable repos + fakes made verifying all six areas fast and completely isolated.
- **Any improvements you can think of?** Note in tools/job.py's locked() docstring that returning early inside the context manager still writes back the queue file, so refusal checks that must avoid touching the queue file belong before entering locked().

### 2026-12-16 01:38 — H603 (gemini, dfc2ebbf-6f7e-41ab-b378-9de73280c3be, first submit)
- **How was working on this job in our code base?** The brief's Today snapshot, exact reading path (naming every function in job.py plus startup.py and H532 fixtures), and three concrete 'What can fail' scenarios made the root cause and invariants immediately clear.
- **Any improvements you can think of?** None major; noting that handoff.touches_named requires a repo-relative path with a slash (e.g. tools/a.py) when building synthetic fixtures in test_integrate.py saves a quick surprise.

### 2026-12-16 07:48 — H594 (codex, 01a27f10-10c2-7731-99b4-c2c1ade65f37, first submit)
- **How was working on this job in our code base?** The native export probe and H590 restart fixtures made it easy to test real FreeCAD solids and the embedded journal. Forcing a handle collision made the before and after comparison reproducible.
- **Any improvements you can think of?** Give the test helper a bounded reply wait and report its latest output on timeout. Both ends were waiting for input when the initial run stalled, and the last passing assertion alone did not explain it.
### 2026-12-16 08:03 — H597 (codex, 01a27f1c-ddb1-7d12-946c-ab541f33e584, first submit)
- **How was working on this job in our code base?** The brief pointed to the right three functions. A disposable gate made it easy to check that the first script error stayed visible while a successful retry still passed.
- **Any improvements you can think of?** For future runner changes, include a redirected run in the manual checks. Watching the log during the run caught progress messages that were buffered until exit.

### 2026-12-16 08:36 — H592 (gemini, 67b8e635-06f1-4b4f-8118-69712db072cc, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** The return note's exact repro recipe and cedar's mid-job review of 344aecdb were crisp and actionable, catching both the rollback double-failure backup deletion and the scratch-move ordering before resubmission.
- **Any improvements you can think of?** Mid-job integrator Messages: edits dirty docs/handoff/ in the worker worktree, causing job.py test to label an otherwise clean commit as uncommitted changes; treating handoff-only changes as clean during job.py test would avoid spurious re-runs.
### 2026-12-16 09:00 — H595 (codex, 01a27f48-4d48-78d3-8292-a17d5b684c62, first submit)
- **How was working on this job in our code base?** The independent suite runner made it easy to compare every original check. Capturing requests at send time exposed a history test that had been editing its own evidence. The worker composites were harder to compare because the inventory misses generated labels.
- **Any improvements you can think of?** For a worker test retirement, compare the full run's PASS labels with multiplicities and review the unmatched assertions. This caught five standalone camera checks in test_native.py.

### 2026-12-16 11:40 — H608 (gemini, eb52f7b2-414b-4b61-9160-5c8fb7cd8d2c, first submit)
- **How was working on this job in our code base?** Yes: the brief named the exact files, callers, and guard requirement clearly, and tool.gd already preloading Units made the refactor straightforward.
- **Any improvements you can think of?** Nothing blocked me; the brief and reading path were crisp and well-scoped.
### 2026-12-16 09:16 — H598 (codex, 01a27f5e-acb8-7030-9774-a682f2a9c1f6, first submit)
- **How was working on this job in our code base?** The prior handoffs made it easy to separate solved items from the remaining cases. Circle's override and the private lifecycle suite gave clear before and after evidence.
- **Any improvements you can think of?** Keep one real caller and one false match in future dependency briefs. Mention the specific worker handler when using --contract, since each handler owns its declaration.
### 2026-12-16 09:03 — H599 (gemini, 86b0018c-d088-48f9-b9e3-c3d567dc88d1, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** The resumed worktree edits were mostly on track, but two real gaps remained: step_back_to_edit() needed an early return for stand-alone drawings, and PropertyPanel._build_values() skipped main sections for rectangular boards so shape.position.* would not render in the UI.
- **Any improvements you can think of?** When seeding loose drawings in quick tests via harness._fresh(), calling pres.profiles.rebuild_rect_drafts(m.doc.ops, m.doc.consumed_rects()) keeps selection intact across set_boards().
### 2026-12-16 09:19 — H604 (gemini, 36422b64-8fa1-4747-b8cf-887368d4fdaf, first submit)
- **How was working on this job in our code base?** Clear, focused brief with an exact observed pixel shift (x849 -> x865) and tight reading path; the narrow-width and stationary-pointer checks also uncovered a hidden 1281 px 2-board overflow at 1280.
- **Any improvements you can think of?** Nothing blocked the job; quicktest.sh --section registry made iterating on the before/after regression fast even under heavy machine load.
### 2026-12-16 09:48 — H606 (gemini, 4932de80-554c-4a15-a3e9-000b6a9145c5, first submit)
- **How was working on this job in our code base?** Checking worker/session.py early caught the A44 legacy-sidecar refusal on .napkin.json before saving; building the entire 22-part Moravian workbench purely through 109 contract-validated Napkin ops with live mirrors/links and zero collisions went smoothly, and the one 10-minute hang was my own capture_preview.gd passing --test (which sets start_fresh=true) plus calling non-existent doc.push.
- **Any improvements you can think of?** Update README.txt so it stops mentioning adjacent .napkin.json sidecars (obsolete under A44 and refused by session.py), and add a short note in probes/README.md that opening an existing .FCStd in headless/scripted Godot needs --heavytest (or no --test) because --test sets start_fresh=true.
### 2026-12-16 10:12 — H607 (gemini, 62e5ce08-16c9-4b02-a1e7-d4c818669c06, first submit)
- **How was working on this job in our code base?** Yes, clear and well-scoped; the Touches list and note about existing reach-throughs made the boundaries unambiguous.
- **Any improvements you can think of?** None needed; noting SpyRejections in test_reconcile.gd when Rejections.on_rejected is in scope is helpful context.
### 2026-12-16 10:17 — H609 (gemini, 31273bb2-57bd-4066-9558-5b7c5967815c, first submit)
- **How was working on this job in our code base?** Clean small refactor brief with clear Touches, What can fail, and reach-through notes.
- **Any improvements you can think of?** None needed; the brief pointed directly to the duplicated _radius_drag functions and neutral helper.
### 2026-12-16 11:46 — H612 (gemini, 91f61460-5fec-4c10-8828-eac85663ac09, first submit)
- **How was working on this job in our code base?** Smooth digest job: reading all 31 entries (checking main:docs/worker-feedback.md for the 8 entries merged after the worktree branch point) made grouping and verifying every point against main fast and unambiguous.
- **Any improvements you can think of?** None — the digest brief's structure (grouping, checking against main, P22 small fixes vs For the integrator: lines) worked cleanly.
### 2026-12-16 00:38 — H602 (gemini, 8b74b182-27e9-4817-9224-f8506535018b, first submit)
- **How was working on this job in our code base?** The brief and probes/T326-axis/README.md were super clear and immediately reproducible; the exact camera poses and shared-consumer checklist caught every angle cleanly.
- **Any improvements you can think of?** viewport/confirm_wave_lines.gdshader also passes perspective-interpolated side = UV.y to line_coverage(); worth a small follow-up if long near-clipped edges ever flicker during a confirmation wave.

### 2026-12-16 14:11 — H613 (gemini, 83da1760-2ae6-40ff-a8b0-9982fd00b452, first submit)
- **How was working on this job in our code base?** The H613 brief and reading path were super crisp — reproducing Cedar+Spruce took under two minutes, and discovering codex queue --thread --resume in codex-cli 0.178.0 made the Codex delivery path clean and native.
- **Any improvements you can think of?** None needed on the workflow; merging main mid-job cleanly picked up Cedar's overnight quota-reset and drawing-test fixes so the tools gate passed 650/0 without extra workarounds.

### 2026-12-16 14:46 — H614 (codex, 01a28091-939d-7533-aa9c-eb51b66a779c, first submit)
- **How was working on this job in our code base?** The injected clock, process and Terminal hooks let me replay real pair handoffs safely. Reloading the queue at each tick made the missing owner easy to isolate.
- **Any improvements you can think of?** Document where each outgoing window goes alongside the pair role transitions. A launch identifier independent of visible prompt text would help when a CLI rewrites its process title.

### 2026-12-18 00:52 — H619 (claude, claude-birch-1217-231028, first submit)
- **How was working on this job in our code base?** The bundles plus a FreeCAD replay of ops.json made the cause plain within minutes; the brief's two guessed causes for /2 were both slightly off (it was a fit, and the keys never reached the tool), so naming guesses as guesses helped.
- **Any improvements you can think of?** Editing worker/serve.py while the quick test ran gave a false worker-hash failure: the quick test could note when worker files changed during the run. The worker's IdRegistry rule (an ID keeps its op type) isn't in tools/CLAUDE.md's amend notes; it cost one quick-test round.
### 2026-12-17 23:10 — H617 (claude, claude-teak-1217-230232, first submit)
- **How was working on this job in our code base?** The brief said Line uses the axis arrows but line_tool.gd only has the Down perp lock; Move/Push/Guide were the real pattern.
- **Any improvements you can think of?** Brief could name which tool really uses the helper; a harness constant list (KEY_RETURN doesn't exist) would save a 40 s parse round.
### 2026-12-17 23:19 — H618 (codex, 01a28788-23a4-7e60-bf51-b270af162a4e, first submit)
- **How was working on this job in our code base?** The two feedback bundles and the single-function quick runner made the bugs straightforward to reproduce. I could hold the camera fixed, see the triangles vanish and test the spare drawing separately.
- **Any improvements you can think of?** Have the feedback reader print a pasteable harness._view call for the saved camera pose. That would save a manual conversion and make visual comparisons repeatable.

### 2026-12-18 01:24 — H621 (claude, a5720a8f-a7a6-4c62-9560-def5675ef0a3, first submit)
- **How was working on this job in our code base?** Brief's Touches list was off for a viewport-wide snap change; the real consumers were quick tests with sloppy drags.
- **Any improvements you can think of?** Quick tests that drag to non-grid points would benefit from a helper naming exact grid point vs near.
### 2026-12-18 01:04 — H620 (claude, claude-maple-1218-005242, first submit)
- **How was working on this job in our code base?** The brief's 'try it by hand in the built app' wasn't possible from this session; only the headless viewport case drove T, Esc and the two clicks. Otherwise the brief was clear, and #12's link made the worker half small.
- **Any improvements you can think of?** A harness helper to click through the Guide tool's tape (two clicks and a wave wait) would save each tape test rewriting it.

### 2026-12-18 02:04 — H625 (claude, 39f3a55f-d6de-42e8-b121-beb0da8edfd3, first submit)
- **How was working on this job in our code base?** Good shape: the handoff named the inner-form case, which made the test concrete. Hard part was the tape-link code that assumes one link per cell (lift, settle, unlink), so I reworked settle per cell rather than per link. The brief's viewport half is larger than one job and I said so.
- **Any improvements you can think of?** Split large jobs with a worker half and a viewport half up front; the Numbers picture and the built-app check need a GUI pass that a worker cannot do headless. A reseat/Make Unique test for formula cells would help.
### 2026-12-18 01:31 — H622 (claude, 75533c62-4539-4350-b045-cb96692b940c, first submit)
- **How was working on this job in our code base?** Done on claude/h622-fillet-radius-hint (fbc5f795, handoff 30e88550). Once a face or edge is listed, Fillet's cursor label says 'type a radius, or Return for 1/8"' (Chamfer: distance; profiles: size). The measurements box shows the last size used for that variant (each profile apart, this window) or 1/8" / 3 mm by the model's units; Return alone applies it, typing replaces it, and Return with nothing listed still does nothing. Quick test: Fillet section 20/0, full quick 1556/0, feature tests all pass on 30e8855.
- **Any improvements you can think of?** The 'last radius in this model' is kept per window, so switching models inside one window can carry the value over; a journal-derived value would need the document's ops exposed to tools. Also the outside-Touches accessor (default_length on UiCapability, default_length_mm on MeasureBox) is a small mechanical addition named in Changed from the brief.
### 2026-12-18 01:46 — H623 (claude, 1953b027-e13e-44b4-a911-9030ce494350, first submit)
- **How was working on this job in our code base?** H623 done (2381cb07, uid 6b59b37b). Board edges and wave edges thin from full width within 1 m to half width at 6 m and beyond (presenter EDGE_TAPER, tunable). Grid, axes, outlines and previews unchanged. Before/after shots: probes/H623-edge-taper-shots/. Quick test passed (1551 viewport checks, all feature suites). Changed from the brief: presenter.gd, board_view.gd, waves.gd, decision-log.md Tunables table; the wave edge shader now uses screen-linear coverage (T326).
- **Any improvements you can think of?** A far view of a small plank is too small to judge the taper by eye; the far shot should use a larger model or a zoomed crop by default.
### 2026-12-18 01:49 — H624 (claude, 24f25bd7-891c-40dd-a083-6775cee715fa, first submit)
- **How was working on this job in our code base?** The brief was clear; research on a measured bundle worked well. The probe was cheap because Part rebuilds the arc board from the ops in seconds; the picture needed qlmanage since matplotlib/PIL are absent.
- **Any improvements you can think of?** Put a note in probes/README that matplotlib and PIL are missing and SVG + qlmanage -t makes a PNG. Not tried: how the grid looks inside the Godot viewport.

### 2026-12-18 02:49 — H626 (claude, 2c184da5-4628-4ad0-83f6-6285cc156887, first submit)
- **How was working on this job in our code base?** Brief was clear; the face-token half needed a design choice (cell start point) the brief didn't give.
- **Any improvements you can think of?** A harness helper to type into a cell without the T-key tape shortcut firing would have saved me a debugging round.

### 2026-12-18 03:50 — H627 (claude, 8d54bf59-b342-49f5-ab18-0e5f5ca6440f, first submit)
- **How was working on this job in our code base?** The brief was clear and the proposal's frame design carried over directly. Missing from Touches: protocol_spec.py, requests.gd, main.gd, tool_context.gd. Lambdas that assign a captured local lose it; that cost me a debugging round.
- **Any improvements you can think of?** List the files a new protocol ask needs (spec, requests.gd ABOUT_THE_MODEL, main reply binding, tool_context) in the worker guide so briefs include them.

### 2026-12-18 04:08 — H628 (claude, 1c220632-d281-4668-928d-f6ea062d2e7d, first submit)
- **How was working on this job in our code base?** Brief was clear; the open question (where the face measurement starts) needed a loop-check exception I found by test. model.py (op contract) and ties.gd were unavoidable and unlisted in Touches.
- **Any improvements you can think of?** Briefs that add an op field should list model.py (op contract) and the docs/protocol.md field table in Touches.

### 2026-12-18 04:25 — H629 (claude, claude-maple-1218-041858, first submit)
- **How was working on this job in our code base?** The brief's guesses (start depth, normal vs axis) pointed away from the cause, which was the H394 step-back under trailing fillets; a two-minute probe that printed the Hole's BaseFeature and the Tip found it at once. Naming the step-back in the hole docstring as a suspect would have saved the guessing.
- **Any improvements you can think of?** Any op that steps back under trailing dress-ups should check that its face exists before them; push/pull and profiles may share this fault on a chamfer or fillet face. A shared helper in fillet.py (step back only if the pick is on pre_tip's surface) would cover them all.

### 2026-12-18 04:35 — H630 (claude, d72e2ee1-e03b-48e2-9ec0-f4cfb3803f2f, first submit)
- **How was working on this job in our code base?** Line now takes the same Right/Left/Up locks as the arc: axis, then plane, then free; typed lengths follow the locked axis; Esc and finishing clear them. Down stays as it was. Quick test 1622/0, including 10 new line_locks checks.
- **Any improvements you can think of?** Chained segments cannot take a plane lock (they must stay coplanar), so that case shows a status note and falls back to free. Docs in viewport/tools/CLAUDE.md still omit Arc and Line from the shared lock list; left for a docs pass.
### 2026-12-18 04:44 — H631 (claude, fff30dab-a7c6-42e1-a72e-c5262f4f93b5, first submit)
- **How was working on this job in our code base?** Good job: the change was small and sat on a path that already existed (the /N amend). The satisfying part was seeing that a plain number and /N are the same action with a different value, so one redo function served both. Frustrating: the spec left open what a fitted end should do with a typed distance, so I had to pick one and name it.
- **Any improvements you can think of?** The quick-test section is easy to add, but I could not tell from the log which lane a new section landed in, and the per-section line for each check would help. Also, accepts_idle takes letters once a number is typed; a tiny helper naming the unit vocabulary would make that rule easier to read.
### 2026-12-18 04:55 — H632 (claude, 55bb87aa-eb81-4918-a13a-e4c2affbfd7a, first submit)
- **How was working on this job in our code base?** The brief didn't say that changing an earlier op in a sync replays later ops (so the hole is redone at old coordinates); the working paths are an appended op or Properties edit. Say so in such briefs.
- **Any improvements you can think of?** A shared helper for Rotation(a,b) of equal vectors (NaN) would have saved a debug round.

### 2026-12-18 05:27 — H633 (claude, claude-juniper-1218-050535, first submit)
- **How was working on this job in our code base?** Clear, small brief. The per-test start/end probe found the cause in one run: the scenario held the whole coverage run alone, which featuretest.sh had already solved with lanes.
- **Any improvements you can think of?** A test that fails only under tracing (test_link_composite's one-off replay through the FREECAD wrapper) goes unnoticed: --coverage could print each test's exit code beside its counts. Committed generated files like test_coverage.json drift (22 of 43 tests) unless something regenerates them; the night run could run --coverage now that it takes 2 min.

### 2026-12-18 06:56 — H634 (claude, claude-walnut-1218-064617, first submit)
- **How was working on this job in our code base?** Brief was clear and its three faults were exact. The H633 parser fix covered only 'Response (who): text'; plain 'Response: text' and 'Response (who)' after a --- rule left 108 rows with departures None, found by refreshing every row and listing what changed.
- **Any improvements you can think of?** Refreshing derived row fields from the archive (job_metrics.refresh_rows) is cheap and shows parser misses at once; the integrator could run it after any response-parser change. docs/integrator.md could name Finishes: where it describes filing an item's later jobs.

### 2026-12-18 07:14 — H636 (claude, claude-alder-1218-070401, first submit)
- **How was working on this job in our code base?** The brief was precise and its list of broken rows was a ready test oracle. The one place it was off (H611 as a Duet job) was settled by the archive's own Response line, which was easy to find.
- **Any improvements you can think of?** integrate.py could call record-pr when it merges a GitHub PR, so the Duet route records itself; and Duet sessions could log their quota into napkin-usage.jsonl so duet gets a cost.
### 2026-12-18 07:03 — H635 (claude, bbf4bb21-dfb2-4812-a0a8-d620d41d2220, first submit)
- **How was working on this job in our code base?** Clear: the listed entries and the mismatch records were enough to work from without reading the whole feedback file. Checking each point was one grep per claim against main. No P22 fix was made; docs-only change.
- **Any improvements you can think of?** The brief title says 30 entries but the Entries list holds 23; the digest should print the count it lists and mark each entry closed-in or open, so the worker does not re-check closed ones.
### 2026-12-18 07:24 — H637 (claude, f7ade6d9-e05c-42f2-a30c-08ec5faa82f7, first submit)
- **How was working on this job in our code base?** The brief was clear and the integrator's mid-job message about (b) came early enough to steer the write-up; the existing SSOp marks and property_edit made translation far simpler than expected.
- **Any improvements you can think of?** probes/README.md's table could be generated from each probe's README first line, so a probe needn't touch a shared file outside its Touches.

### 2026-12-18 08:10 — H638 (claude, claude-elm-1218-075919, first submit)
- **How was working on this job in our code base?** The mismatch records were exact enough to reproduce William's numbers to the digit from his journal; the board's support/fit fields told the whole story. The brief's guesses (thickness rounding, inch conversion) for the 0.05 mm pointed away from the cause (mesh vs exact box).
- **Any improvements you can think of?** mismatch_log's deferred flush makes _rows.is_empty() after a wave a vacuous check; a test helper that reads the test log file (as _test_riding_fitted_moves does) would make every P21 log check real.

### 2026-12-18 09:05 — H639 (claude, b75530f9-4e79-4f08-af87-c967d7e49952, first submit)
- **How was working on this job in our code base?** The brief was clear and the probe's translator carried over; the surprise was that the old FreeCAD-save tests silently became translatable and needed an untranslatable edit.
- **Any improvements you can think of?** A one-line list in the brief of existing tests that simulate a FreeCAD save would have saved a debugging round; the runner's 'did not finish' for a summary line with an underscore needs a clearer message.

### 2026-12-18 09:31 — H640 (claude, 67542d46-c5af-4b0c-a6bb-87e636b0ffb7, first submit)
- **How was working on this job in our code base?** The brief named serve.py, document.gd, main.gd and the history panel, but the window already takes the worker's tree on reload, so only the worker and save_prompts.gd needed to change. Tests that read the journal's dropped list turned into IndexErrors hidden behind a misleading SSTargetId message.
- **Any improvements you can think of?** A runner that prints the real exception when freecadcmd reports 'Exception while processing file' would have saved me a bisect; tests that read old dropped lists could share one tree helper.

### 2026-12-19 08:18 — H641 (claude, 5d0d2c62-e554-4bd8-a66d-e5686124c883, first submit)
- **How was working on this job in our code base?** Brief was clear; the hand-made comitatus worktree for this job was needed because the tool didn't exist yet. Return/archive wording ('return cleans both') conflicts with return keeping the worktree for resume.
- **Any improvements you can think of?** Run test_integrate from a comitatus worktree needs a 08_Code_Bases/Napkin symlink (code_base root); a note in the engine README would save the next person a bisect.

### 2026-12-19 08:40 — H642 (claude, 2498a1bd-d5e8-46ba-97cb-b796fa09d302, first submit)
- **How was working on this job in our code base?** Brief said Touches excluded the comitatus engine it needed; the scope wait fixed that in one round, and the split into (a)/(b) was the right size. test_handoff silently needed records.py copied into its scratch engine, and the companion worktree can't run the comitatus tests at all (no code base beside it): I laid my files over a clone of main to test.
- **Any improvements you can think of?** Let a comitatus companion run RUN_THE_TESTS.py (symlink or COMITATUS_CODE_BASE default); have take add comitatus Touches when a brief says engine; a guard that scratch-engine copy lists in tests include every sibling module.

### 2026-12-19 09:08 — H646 (claude, acffd0f2-4d96-4eb1-b7a9-7e92fcd3f05e, first submit)
- **How was working on this job in our code base?** The brief was clear and the seven listed entries were enough to check without opening the file. Most claims were one grep each against main; the only slow part was the William bundle, which needed a look at the markup to understand what the dots were.
- **Any improvements you can think of?** 1) A digest prints closed-in or open beside each entry, so nobody re-checks a closed one (H635 again). 2) The runner's summary tag ignores names with underscores, so an underscore test reports 'did not finish' (H639); allow _ in the tag. 3) Print the real exception when freecadcmd reports it (H640).
### 2026-12-19 08:51 — H643 (claude, 10f5f0e0-8266-4c38-9f8b-029368e1a6f1, first submit)
- **How was working on this job in our code base?** Brief was clear; Touches excluding integrate.py left half of 'the merge numbers it' as a follow-up. The runner wants an 'X TESTS: n passed, m failed' line and says 'did not finish' otherwise.
- **Any improvements you can think of?** Follow-up job: integrate.py calls tools/number_protocol.py --apply and drops renumber_protocol; the runner could say what summary line it expects.
### 2026-12-19 09:03 — H644 (claude, claude-alder-1219-085138, first submit)
- **How was working on this job in our code base?** The brief named every data source, which made the start quick. The Touches line still said comitatus was another repo after H641 had landed, so taking made no companion worktree; I made it with job.make_companion.
- **Any improvements you can think of?** GET_A_JOB could warn when a brief's Touches names comitatus/ paths only inside '(not ...)' after H641, or the integrator could refresh such briefs. Running comitatus's test_integrate from a companion worktree fails 4 run_gate checks because 08_Code_Bases/Napkin is missing there; RUN_THE_TESTS.py could link or point at the code base.

### 2026-12-19 09:47 — H645 (claude, c61a7721-27d2-416e-87b0-2fd7f505ac66, first submit)
- **How was working on this job in our code base?** The brief's Touches excluded every file the job had to change, and the first take made no companion worktree; one scope question fixed it. Making the squash coexist with MERGE_HEAD-based resume logic by dropping MERGE_HEAD at commit time kept the change small. test_integrate only runs from a scratch comitatus with the code base symlinked beside it.
- **Any improvements you can think of?** Have briefs that lean on engine files say 'Changes: comitatus' at queue time; let test_integrate find its code base without a symlinked layout; a second job to batch the integrator's own decision-log commits (not done here).

### 2026-12-19 17:37 — H648 (claude, d7b887a8-093b-4ea1-9e6a-23967dbcaddf, first submit)
- **How was working on this job in our code base?** The brief was clear but far larger than one worker window: ~200 call sites plus a 129-line test layout, and the flip itself needs the hopper idle. The reading path was right.
- **Any improvements you can think of?** Split this into three jobs up front: call sites with IN_ORG still False, then the apply with the hopper idle, then org items and proposals. Also a helper to make a two-repo scratch layout for running comitatus tests from a companion worktree.

### 2026-12-19 18:03 — H650 (claude, 2bd534cd-a6cc-4cf3-b407-a28943860a03, first submit)
- **How was working on this job in our code base?** The brief's order (apply the move, then merge) can't work with the old engine merging a flipped branch; I left the apply for after the merge and said so. Running a real take/submit/merge in a scratch two-repo copy found two real bugs (feedback commit, unblock path) that no unit test had.
- **Any improvements you can think of?** A scripted scratch two-repo layout (clone both, apply the move, run take/submit/merge) as a comitatus test would have caught those bugs in H648; the runner also needs a layout to run test_integrate at all. Briefs should say which engine version performs their own merge.

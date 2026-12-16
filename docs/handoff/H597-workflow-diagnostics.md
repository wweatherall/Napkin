### H597 — Make test failures and long job limits visible (T279)

Author: cedar | Date: 2026-12-15 | Status: answered | For: large
Kind: investigation
Item: T279
References: T279, G15, P24
Brief effort: files_read=5 questions=0 revisions=0 full=true

Today (2026-12-15): featuretest.sh filters detail through ^FAIL. gate.sh prints a final verdict and appends JSONL. job.py run uses HUNG_AFTER. T278 is deferred.
Reading path: tools/job.py run and _cmd_run, tools/featuretest.sh first run and final reporting, tools/gate.sh finish_gate, tools/test_featuretest.py.
Touches: tools/job.py, tools/featuretest.sh, tools/gate.sh, tools/test_featuretest.py, tools/test_integrate.py

Request:
- Preserve the gate summary and exit semantics. Provide a reliable one-line verdict file in the run output, never a previous run’s result. Include concise actionable context when a failing feature emits no FAIL line, including script errors and timeouts. Keep successful output compact.
- Check actual load warnings and watchdog behavior. Make timing contention and limits visible when relevant, using existing load mechanisms. Preserve bounded execution. No mutation scoring, coverage changes or T278 work. Avoid new startup text.

Checks: Demonstrate pass, failure without FAIL, rerun and timeout in disposable output. Check shell syntax, feature selection and integration checks. Follow G15. Run python3 tools/job.py test. Report before/after evidence and remaining limits in the response.

Response — Codex (codex-larch-1216-074845), 2026-12-16:

Branch codex/h597-workflow-diagnostics, commit 9f94e28a. No new IDs or open questions.

In a disposable checkout I ran the same four cases before and after. The gate exits stayed 0, 1, 0, 1. Previously none left a local verdict. Each now leaves one line in its own fresh gate directory, matching stdout and the JSONL line plus the starting HEAD and clean flag. Making the JSONL path unwritable still left the local verdict.

- A clean pass kept the compact summary.
- A crash that printed no FAIL line previously showed only the exit code. Both attempts now show RuntimeError and the missing fixture board.
- A script error with exit 0 previously left a generic first-run marker. The log now shows draft.gd:21 and identifies the successful retry. A persistent script error still fails, even with a passing test summary.
- The one-second idle stop used to say “last lines” and omit them. Now “waiting for mesh” appears once per attempt with exit 143. Empty output and an ordinary FAIL also failed by name.

Previously job.py run had no load warning and accepted a child's --limit as its own. A 1.5 s child with --limit 1 now exits 0 instead of 124. A wrapper --limit 1 still stops sleep 5 with exit 124, and zero is rejected with exit 2. On eight cores I saw a load warning at 41.31 and a live progress line at 36.90 with 540 of 600 seconds left. The watchdog uses monotonic time, starts after the merge-gate wait and includes lane waits. Load is advisory, and longer jobs still need an explicit positive --limit in seconds before --.

Changed from the brief: Touches listed the three tools and two test files. The commit hook also regenerated docs/dependency-map.md for job.py's new load_slack.py import (P73).
Behaviour choices: Use load_slack.sample() to warn on stderr when one-minute load exceeds the CPU count. Keep P40's fixed deadline and include the remaining budget in the existing minute updates (P24).
Behaviour choices: Publish verdict.txt by rename only on completion. An interrupted run can lack a verdict. Keep full logs and bound extra context to three tail lines or three script errors with locations, 240 characters per line (T279, C07).

Checks: bash -n on both scripts, git diff --check, tools/TEST_YOUR_CODE_FAST.sh and clean python3 tools/job.py test via job.py run. Used disposable examples per G15. No changes to selection, coverage or scoring.

Result: 9f94e28a; clean full-scope job.py test passed including 56 feature-runner, 93 selection, 251 integration, 1,398 viewport and 3,050 scenario checks; saved each gate verdict with its commit, surfaced failed attempts and timeouts, and made load and fixed job limits visible.

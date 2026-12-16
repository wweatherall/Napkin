### H597 — Make test failures and long job limits visible (T279)

Author: cedar | Date: 2026-12-15 | Status: queued (after H596) | For: large, gemini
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

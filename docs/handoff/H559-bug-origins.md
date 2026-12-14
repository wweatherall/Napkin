### H559 — Bug and fix jobs trace their bug's origin, automatically (T366)

Author: opus-integrator | Date: 2026-12-13 | Status: answered | For: medium

Item: T366
Completes: T366
Kind: tooling
Brief effort: files_read=4 questions=0 revisions=0 full=false

References: William, 2026-12-13: "whether it makes sense to start tracing the origins of the bugs, like just as like
maybe an automatic thing. If it's like sees bug fix ... the hopper or whatever will add immediately to the job, trace
the origin of this bug ... And then we should figure out how to keep data on those things so we can figure out
routing." ChatGPT (via William): "Record correction causes. Distinguish coding errors, brief deficiencies, and your
design changes when creating corrective jobs." H550/H552 (`probes/H550-correction-causes/`) did this by hand after
the fact, with causes coder / brief / william; H542 proposed a `Fixes: H310 (a)` brief line. Run after T365's job
(both touch `merge_row`).

Touches: tools/job.py (where a brief is handed to its coder, and `review`), tools/integrate.py (response lines read
at merge), tools/job_metrics.py (`merge_row`), tools/test_integrate.py (job_metrics too), BOARD.md (the
brief template's note on Kind)

Request:
1. A job whose brief says `Kind: bug` or `Kind: fix` gets, when its coder is given the brief, one added request
   (the brief file is not edited): trace the bug to where it came from with `git log`/`git blame` and the handoff
   archive, and answer with one response line:
   `Origin: H0NN <cause> — <one line of evidence>`, cause one of `coder` (that job got it wrong against its
   brief), `brief` (its brief was wrong or left it out), `design` (William later asked for something different;
   not a fault), `older` (before H200 or no job). Several origins: several lines. Not found: `Origin: unknown —
   <what you tried>`. Keep the trace short: a few minutes, not a probe.
2. `job.py review` shows the Origin lines under "to read", so the integrator agrees or corrects them before merging
   (a corrected line in the brief's Resolution wins).
3. `merge_row` records `origins`: a list of `{job, cause}` from those lines. The scorecard (`job_metrics.py
   card`) counts, per model of the origin job, faults by cause.
4. A bug job without an Origin line isn't refused at merge; review says it's missing.
5. Tests: the added request appears for `Kind: bug` and `fix` and not for `feature`; Origin lines parse
   (one, several, unknown); review lists them; the merge records them.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.

Result line: what a bug job's coder now sees, and one Origin line recorded from a test merge.

Response — gemini, 2026-12-13:
Branch: `gemini/h559-bug-origins`, commit: `2e496c24`.

Implemented automatic bug-origin tracing across the coder brief handoff, integrator review, and metrics scorecard:
- `tools/job.py`: added `is_bug_or_fix` and `print_origin_request`, called in `_take()` after `print_reach_throughs` when `Kind:` is `bug` or `fix` (without editing the brief file). Prints the `note: this is a bug/fix job ... Origin: H0NN <cause> — <one line of evidence>` request.
- `tools/integrate.py`: added `Origin` to `RESPONSE_FIELD`, `RESOLUTION_HEADING`, `origin_lines`, `parse_origin`, and `origins` (with `Resolution:` `Origin:` lines winning over `Response:` `Origin:` lines). Updated `review()` to print `origin: <line>` under `-- to read --`, and `origin: missing (no Origin line for Kind: bug/fix)` when a bug/fix job has none (without refusing merge).
- `tools/job_metrics.py`: `merge_row` records `origins` (`[{"job": ..., "cause": ...}]`); added `origin_faults_by_model` and printed `"Bug origins by origin job's model"` in `card()`.
- `BOARD.md`: documented `Kind:` in the new entry template, noting that `bug` and `fix` ask for an `Origin:` line.
- `tools/test_integrate.py`: added H559 checks covering `print_origin_request` / `job.take`, `origins` parsing (one, several, unknown, Resolution override), `review` output (present + missing), `merge_row`, and `job_metrics.card`.

Verified with `python3 tools/job.py test` on `2e496c24`: all 16 tools suites passed (`INTEGRATE TESTS: 196 passed, 0 failed`).

Result: 2e496c24; tools/job.py test (16/16 tools suites, INTEGRATE TESTS 196/196); bug/fix coder sees "note: this is a bug/fix job — trace the bug to where it came from ... Origin: H0NN <cause> — <one line of evidence>" in take(), and test merge H932 recorded [{"job": "H310", "cause": "coder"}] in merge_row.

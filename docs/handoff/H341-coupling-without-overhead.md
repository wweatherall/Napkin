### H341 — Coupling findings without integrator overhead

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: claude

Completes: T286

References: P24 (the queue), P26 (follow-ups), G15 (workflow tools get no tests). William, 2026-12-07: "explore if
the coupling files can be automated somewhat so you don't have more overhead on startup."

Today: tools/job_metrics.py `findings_from_rows` (~496) yields a "Hidden coupling in `<file>`, missed in H.., H.., H.."
finding when a code file is changed without being in the brief's Touches in 3+ of the recent jobs; it lands in
docs/follow-ups.md as a `metrics-coupling-<hash>` line, which org_todos.py turns into a to-do and startup lists, and
only the integrator deleting the line retires it (12 such lines on 2026-12-07). The board check
(tools/job.py ~2183-2211) already prints "Touches may be missing" from tools/brief_touches.py.
The integrator's simulation on 284 merged jobs (docs/metrics/jobs.jsonl: touches_predicted, touches_missed,
changed_files): suggesting files that changed together with a listed file in ≥3 earlier jobs and ≥50% of the time
would have caught 25% of misses with 1.8 unneeded suggestions per job; Touches also drive which jobs may run side by
side, so suggestions are advice, never added to a brief automatically.

Touches: tools/job_metrics.py, tools/brief_touches.py, tools/job.py, tools/org_todos.py, tools/startup.py,
docs/follow-ups.md, docs/metrics/coupling.json (new, generated), docs/integrator.md.

Request:
1. job_metrics writes coupling to docs/metrics/coupling.json (generated, in the same metrics commit): per file, the
   jobs that missed it and the listed files it was most often changed with. An entry drops out by itself when the
   file hasn't been missed in the recent window. No more `metrics-coupling-` lines in docs/follow-ups.md; remove
   the twelve there now. Other metrics findings (mutation, trend, review) are unchanged.
2. The board check, after "Touches may be missing", prints per listed file "often changes with: <file> (missed in
   H.., H..)" from coupling.json plus the co-change rule above (≥3 earlier jobs and ≥50%), at most 5 lines per
   brief. Nothing is written into the brief.
3. startup.py and org_todos.py show no coupling items; docs/integrator.md says where coupling now appears.

Checks: on the current jobs.jsonl, coupling.json lists today's twelve files; putting a test brief that lists
worker/assembly.py on the board prints its companions; startup shows no coupling lines.

Result line: entries in coupling.json and the lines a sample brief got.

Kind: tooling

## Response

Done. Result: coupling.json has 3 entries (tools/integrate.py, tools/launch.py, worker/visibility.py); a brief listing
worker/assembly.py and tools/job.py got 5 lines: tools/job.py often changes with tools/integrate.py and tools/launch.py
(missed in H332, H333, H331/H334), worker/assembly.py with worker/move.py (18 of 20 jobs), worker/push.py (17 of 20),
worker/model.py (15 of 20). Startup/to-dos show no coupling items (lines removed; org_todos.py/startup.py needed no change).

Changed from the brief: coupling.json has 3 entries, not today's twelve. The twelve accumulated across earlier windows
(the 20-job window gives 3; 60 jobs would give 24, mostly noise), and the brief also says entries drop out with the window,
so I kept the 20-job window. No new tests (G15, workflow tools); brief_touches.py unchanged.

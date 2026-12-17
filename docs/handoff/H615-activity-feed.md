### H615 — Show recent Hopper and integrator actions at startup with history on demand (T387)

Author: cedar | Date: 2026-12-16 | Status: answered | For: medium
Kind: tooling
Item: T387
Completes: T387
References: T387, T385, H613, P74, G15

Today (2026-12-16): job.py keeps 100 events. integrate.py records individual merges through record_journal. One ten-job batch filled all five recent startup lines. The parent comitatus IM_THE_INTEGRATOR.py calls the tick and recent_activity across integrator logs.
Reading path: tools/job.py event, record_journal, tick and wake handling, tools/integrate.py both merge paths, tools/startup.py journal_lines, tools/integrator.py log_note. Read the parent IM_THE_INTEGRATOR.py outside Napkin.
Touches: tools/job.py, tools/integrate.py, tools/startup.py, tools/HISTORY.py (new), (not tools/test_integrate.py: preserve merge semantics and use disposable history probes)

Request:
- Give the incoming integrator a compact current Hopper summary and three recent meaningful actions across sessions. Reuse the tick for live counts and waiter status. Replace the five recent work lines within their existing space. Preserve access to human notes and personal journal. No manual steps, extra startup prose, daemon or new tracked runtime files.
- Reuse existing events and logs. Fill only real gaps such as failed merge or rollback, relaunch, wake delivery or acknowledgement, and failed window cleanup. Collapse a batch into one outcome. Keep questions, returns and failures visible. Never claim an unpushed merge was pushed. Omit heartbeat noise, secrets and raw prompts.
- Provide a read-only text command, default 20 newest actions, with limit and job filter. Keep history bounded and best effort. Supply the exact minimal parent IM_THE_INTEGRATOR.py change for cedar to apply at integration, with a fallback for older projects. Do not edit the parent checkout from the worker.

What can fail:
- Partial or absent records block startup or duplicate actions. Check empty, old, mixed and truncated inputs, ordering and a ten-job batch.
- Stale events contradict current state. Check a failed gate, rollback, successful retry, missed wake and later acknowledgement against live counts.

Checks: Supply disposable before/after startup excerpts and line counts, filtered history and evidence the read path has no side effects. Use normal affected checks and G15.

Response — Claude (claude-opus, cloud session for William), 2026-12-17:
Branch `claude/napkin-h615-activity-feed`, commit f40ebc6. Taken outside the hopper, at William's request: no queue
claim, no `job.py` gate. Done on Linux; no Godot (tools-only job, so nothing in the viewport to run).
- `tools/HISTORY.py` (new, read-only): reads the queue's events from `napkin-jobs.json` (plain read, no lock, no
  write), every `*-integrator/Log.md` under 04_Personal_Space (Journals and coders' Logs stay out) and the old
  `napkin-integrator-journal.log` for a checkout without spaces. The same action in a Log and the queue shows once
  (the Log's, which names who). One-job merge lines by one session within a minute are one batch line; the same wake
  line within 30 min shows once with a count. Questions, returns, stopped merges, failed gates, failed pushes, failed
  window cleanup and relaunches always show; `passed_over` and `taken` don't. A merge says "(pushed)" only when its
  recorded commit is an ancestor of `origin/main`, "(not pushed)" when not, nothing when the record has no commit. A
  failure whose jobs have all merged since gets "; since merged". Answers, questions and messages to coders are cut to
  60 characters, every line to 160, and token-like strings are masked.
  `python3 tools/HISTORY.py [--limit N] [--job H0NN]`, default 20, listed in tools/README.md.
- `HISTORY.startup_lines(root, member)`: five lines in place of the parent's five Log lines: "Hopper now" (working,
  asking, done from the queue; hopper and waiter state and any unacknowledged wake from job.py's own read-only helpers,
  the same ones the tick prints from), the three newest actions (skipping messages to coders and wake
  acknowledgements), then how to see more.
- Gaps filled: integrate.py logs a batch as one line with its merge commit (was one line per job, no commit), a
  single merge's line now carries its commit, a merge that began and then stopped ("merge of <branch> stopped: <why>"),
  a failed batch gate and a failed batch commit (both "nothing pushed") and a failed push. The hopper records wake
  delivery (first attempt, a change of status, the last attempt) and acknowledgement as `wake` queue events, through a
  `record=` callback, since it already holds the queue lock there; the tick's acknowledgement goes in the Log. Merge
  semantics are unchanged: each addition is a fail-open `record_journal` call after the step's own work.
- Parent change for cedar: `docs/proposals/H615-IM_THE_INTEGRATOR.diff` (`git apply` in comitatus; checked with
  `git apply --check` against comitatus 4f45b69). It calls `HISTORY.startup_lines` and falls back to
  `recent_activity` when the code base has no HISTORY.py. The parent checkout was read, not edited.
- Before (the parent's `recent_activity`, 5 lines) and after (`startup_lines`, 5 lines) on the probe's history:
    [astra-integrator] 2026-12-17 03:39 merge of codex/h404 stopped: gate failed: test_integrate.py
    [astra-integrator] 2026-12-17 03:38 returned H403 (claude): the test it adds never runs
    2026-12-17 03:34 merged H402 (gemini/h402) at 8269441
    2026-12-17 03:33 merged H400, H401 as a batch at 69df700
    2026-12-17 03:28 batch gate failed for H400, H401: reset main to 8269441 (nothing pushed)
  ->
    Hopper now: 1 working, 1 asking, 1 done; hopper not running, waiter absent
    12-17 03:42 [queue] relaunched H406 (codex) with full permissions
    12-17 03:42 [queue] window cleanup failed: window claude H402: no tab; will retry
    12-17 03:39 [astra-integrator] merge of codex/h404 stopped: gate failed: test_integrate.py
    More: python3 tools/HISTORY.py [--limit N] [--job H0NN]
- Checks: `probes/H615-history/probe.py [--show]` builds a throwaway comitatus layout with a bare origin and checks
  empty, old (journal only), mixed and truncated records, ordering across sources, a ten-job batch in the old per-job
  form and the new one-line form, a failed gate then its merge, a pushed and an unpushed merge, a missed wake and its
  acknowledgement, failed window cleanup, a relaunch, masking, the job filter and limit, and that reading leaves every
  file's mtime and contents as they were: 26 passed, 0 failed (three runs).
- Tests: tools/test_integrate.py 251 passed (before and after the change), test_integrator 37, test_job_digest 6,
  test_readme_help 44 (HISTORY.py's `--help`). test_sweep: 4 passed, 2 failed, the same 2 on main here (process
  cleanup on this Linux machine). Quick test not run: it needs Godot.
Changed from the brief: tools/startup.py unchanged; its journal_lines only serves a checkout without personal spaces, and HISTORY.py reads that same file.
Changed from the brief: one new committed probe, probes/H615-history/probe.py, as the repeatable evidence; tools/test_integrate.py untouched.
Behaviour choices: start-up shows the three newest actions other than messages to coders and wake acknowledgements, which stay in HISTORY.py; G15, P74.
Behaviour choices: "pushed" only from origin/main's ancestry of a recorded commit, never from the record's words; older records without a commit say nothing; G15.
Behaviour choices: a batch is one-job merges by one session within 60 s (old records) or one "as a batch" line (new ones); the same wake line within 30 min shows once with a count.
Follow-up: cedar applies docs/proposals/H615-IM_THE_INTEGRATOR.diff in comitatus at integration.
Follow-up: on William's Mac, run python3 tools/HISTORY.py once against the real queue and Logs and look at the start-up block after the parent change.
Result: f40ebc6; probe 26/26, tools tests as on main; recent Hopper and integrator actions in five start-up lines and python3 tools/HISTORY.py, with batches, pushes, stopped merges and wakes recorded

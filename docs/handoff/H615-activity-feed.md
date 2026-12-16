### H615 — Show recent Hopper and integrator actions at startup with history on demand (T387)

Author: cedar | Date: 2026-12-16 | Status: queued (after H613, H614) | For: medium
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

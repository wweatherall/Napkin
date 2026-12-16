### H614 — Investigate lingering worker Terminal windows across job and pair transitions (T386)

Author: cedar | Date: 2026-12-16 | Status: answered | For: large
Kind: investigation
Origin: William sees accumulated Terminal windows despite automatic cleanup. First bad transition unknown.
Item: T386
Completes: T386
References: T386, H207, H529, P79, G09, G15

Today (2026-12-16): _close_merged_windows checks current jobs, built contenders and abandoned launches. H600/H601 had older windows in attempts. H602 had unmarked attempt copies even though the current copies were marked closed. Stale metadata alone proves no leak.
Reading path: tools/job.py _close_merged_windows, _relaunch_session, _abandon_launch_window, pair role changes and window ownership transfers. Trace tools/launch.py window_tty, tty_pids and close_terminal.
Touches: tools/job.py, tools/launch.py, (not tools/test_integrate.py: no merge behavior changes, G15 disposable probes)

Request:
- Reproduce with disposable state and fake processes/windows. Trace ordinary submission, pair coder to challenge to repair, reassignment, abandoned launch and restart. Identify when a genuinely idle window becomes unreachable or cleanup fails. Fix confirmed leaks at the smallest shared ownership point. If none reproduce, report evidence and remaining uncertainty.
- Keep the existing submission grace period and identity checks. Deduplicate references and preserve active, resumed, reused and unrelated windows. Never act on an attempt record alone. Make an actual cleanup failure diagnosable through existing events without repeated noise.
- No changes to real windows, processes, lock or live queue during investigation.

What can fail:
- A reused TTY or window ID targets someone else's session. Check mismatches and missing identity cause zero close or kill calls.
- An earlier pair window survives indefinitely. Check a simulated role transition and repeated cleanup ticks, including a failed close and recovery.

Checks: Give before/after evidence with injected functions, normal workflow checks and G15 disposable probes. Identify the originating transition if found.

Response — Codex (codex-alder-1216-143552), 2026-12-16:

Branch codex/h614-terminal-cleanup, d597b2cc. No IDs added.

The first loss of ownership was the coder-to-challenger handoff. hand_over removed the current job after its window went into attempts. The hopper had no eligible owner until the pair finished, when it inherited every window under the last coder's timestamp. The same gap occurred on a failed challenge. The fix transfers the outgoing windows to pending_window_closes before either handoff, with a separate deadline for each submission.

I replayed disposable queue files with injected time, Terminal, processes and launches, reloading between polls. No live cleanup was run. In the before and after runs the ordinary worker closed at 120 seconds and was untouched at 119. With submissions at 1000, 1200, 1600 and 1900 the old code made no close calls through 1720, then closed all four at 1901. With the fix the first window refused at 1120 and 1130, logged one window_close_failed event and closed at 1140 during challenge. The others closed at 1320, 1720 and 2020.

A successful close command followed by no Terminal reply used to mark an open window closed. It now retries. A failed P79 close also retries after restart without touching the replacement. A stale relaunch formerly closed the new worker and launched again. It now does neither. Reassignment kept both windows until submission. A late take, a return during grace, a moved PID, unrelated processes, missing or reused identities and an attempt-only entry produced no unsafe close or signal. Three eligible references gave one close. The fake ps check distinguished a worker under node from another session. AppleScript was checked by dry run only.

The quick test and clean job.py test passed all 650 checks across 16 tools suites. App tests were skipped for tools scope. Disposable G15 checks are in scratch/before614.py, scratch/trace614.py and scratch/extra614.py in this worktree.

Changed from the brief: Touches listed tools/job.py and tools/launch.py; changed four lines in tools/bakeoff.py; the two pair handoffs must transfer ownership before replacing the job and stop copying history back at completion.
Behaviour choices: Keep a separate 120-second grace period per submitted role and retry failed closes across polls; H207, H529.
Behaviour choices: Give live owners priority and verify the launch, tty and process before acting, including on a stalled worker; G09, P79.
Follow-up: Historical attempts alone cannot establish whether H600, H601 or H602 had a live leak. They remain untouched. A CLI that hides its prompt may leave a window pending until it exits.
For the integrator: The running hopper needs to load the merged code on its next restart.
Result: d597b2cc; 650 tools checks passed plus disposable before/after probes; retained pair windows through individual grace periods, retried unconfirmed closes and protected replacement workers.

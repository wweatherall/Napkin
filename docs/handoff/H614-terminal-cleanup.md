### H614 — Investigate lingering worker Terminal windows across job and pair transitions (T386)

Author: cedar | Date: 2026-12-16 | Status: open | For: large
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

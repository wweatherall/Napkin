# H644: when each coder's quota really came back, against its listed reset (findings: page.html, H644's Result)

`measure.py` reads the usage monitors' history (codex-usage, claude-usage, agy-usage-monitor; they keep 7 days) and
every `rate_limits` line in Codex's session rollouts (back to the first session), finds each comeback (a reading
>= 15 points above the one before) and sorts it: on time, after the listed time with no reading in between, early
with a new window listed (real), or early with the same reset listed (a one-reading glitch).

    python3 probes/H644-quota-comebacks/measure.py [--json out.json]

Results on 2026-12-19 (27 Nov to 19 Dec):
- Codex 5-hour: 22 comebacks; 21 at or after the listed time (6 watched live: 0 to 0.4 min after it), 1 early by
  62 min (11 Dec 22:01, with the weekly).
- Codex weekly: 3; 1 on time (10 Dec), 2 early by 6.0 days (11 Dec 22:01) and 3.2 days (15 Dec, by 17:35), each with a
  new, later reset listed.
- Claude: 26 (5-hour) and 2 (weekly) on time; 48 + 111 early one-reading jumps, all with the same reset listed
  (none listed a later one; one listed an earlier one).
- Gemini: none; weekly at 0% for all 34 h on record, and the monitor doesn't save Google's `reset_time`.

`page.html` is the write-up for William (also a claude.ai artifact). The hopper change this led to: a quota hold
records each low window's listed reset and resumes when a later one is listed (comitatus `job.py` `_new_window`).
To settle Gemini: have agy-usage-monitor save each bucket's `reset_time` (agy's `/usage` JSON has it) and keep more
than 7 days, then rerun; `measure.py` reads a `resets` field in its rows already.

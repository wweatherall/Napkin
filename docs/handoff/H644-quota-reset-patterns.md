### H644 — Learn when each coder's quota really comes back (T423)

Author: opus-integrator | Date: 2026-12-19 | Status: answered | For: medium | Builds on: H641
Kind: investigation
Item: T423
Completes: T423
References: T423, T367, H618, H634

Today (2026-12-19): the hopper gives a coder jobs only above its quota floors, and when all are low it waits for the
"earliest reset" each provider lists (`job.py quota`, `_quota_state`). William, 2026-12-19: OpenAI's (Codex) and
Google's (Gemini) quota comes back sooner than they list: "it is always predicting further in the future than it will
actually be done." So the hopper sits idle while quota is already back. History exists: the hopper's quota readings
and `load_quota_history` in `09_Tools/MEASURE_TOKEN_USE.py` (which already splits at real resets, an upward jump),
Napkin's `.git/napkin-usage.jsonl`, the Codex and Gemini usage files it reads.
Touches: (not comitatus/09_Tools/engine/job.py: another repo until H641 lands),
(not comitatus/09_Tools/MEASURE_TOKEN_USE.py: another repo), (not comitatus/09_Tools/engine/test_integrate.py: another repo),
(not comitatus/09_Tools/engine/hopper_settings.toml: another repo)

Request:
- Measure, per provider and per window (5-hour, weekly): the listed reset time against when quota actually came back
  (the first reading that jumped up), over all the history there is. Also any other pattern a person planning work
  would want: time of day or weekday, partial refills, Claude for comparison.
- Write it up for William in a short page (a table and one chart at most, plain words), and say what the hopper
  should believe instead of the listed time.
- Then make the hopper use it, if the evidence is clear: e.g. look again at a learned time before the listed one, so
  a coder gets jobs as soon as its quota is really back. Keep it a small change in the quota code; keep the floors as
  they are. If the evidence isn't clear, change nothing and say what more data would settle it.
- Tests for any change in the quota code (a reading that has come back before its listed time gets jobs).

## Response — claude (claude-alder-1219-085138, 2026-12-19)

Branch claude/h644-quota-reset-patterns: Napkin bda81eb8 (probe + page), comitatus 0638a54 (job.py + test_integrate.py,
in the companion worktree h644-comitatus on the same branch).

Measured (probes/H644-quota-comebacks/measure.py; all history there is: Codex rollouts 27 Nov to 19 Dec, the three
monitors' 7 days): a comeback is a reading >= 15 points above the one before, sorted against the reset listed just
before it.
- Codex 5-hour: 22 comebacks, 21 at or after the listed time (6 watched live: 0 to 0.4 min after), 1 early by 62 min
  (11 Dec 22:01, with the weekly).
- Codex weekly: 3. One on time (10 Dec); two early by 6.0 days (11 Dec 22:01, 31% still left) and 3.2 days (15 Dec,
  by 17:35), each with a new, later reset listed. No pattern a clock could learn (a Friday night, a Tuesday
  afternoon), so no learned offset: the listed weekly time is a ceiling, not a forecast.
- Claude: listed times right (26 + 2 comebacks). 48 + 111 single readings jumped up early and fell back, every one
  with the same reset listed (none with a later one): glitches, not refills. Claude moved its weekly reset once,
  Thu 24 -> Mon 21 Dec 05:00. No partial refills anywhere (every real comeback to 97-100%).
- Gemini: nothing to measure. Weekly at 0% for all 34 h on record; the monitor keeps 7 days and never saves Google's
  reset_time (agy /usage lists one: Sat 19 Dec 23:39 now). The hopper never used a Gemini listed time: a Gemini hold
  already resumes on the first healthy reading.

What the hopper does: new jobs already go by the live reading every 20 s. The listed time only bound jobs on a quota
hold (H603): quota_wait_ready waited for the recorded reset even with a healthy reading. Changed: a hold records
each low bucket's listed reset (`windows`); quota_wait_ready also resumes when the reading is above the floors and
one of those buckets lists a later reset (`_new_window`): a new window began early. Same reset listed = an odd
reading, waits. Holds without `windows` behave as before. Floors untouched.

William's page: https://claude.ai/artifact/LehsAGsX5j3gPE2Cy5AQhV (probes/H644-quota-comebacks/page.html; private to
him until he shares it).

Verified: test_integrate.py 295/0 with the new H644 check (held -> odd reading waits -> new window resumes -> old hold
waits); main's run 294/0. job.py test (quick, tools scope) passed on bda81eb8.

Changed from the brief: Touches said comitatus files were another repo until H641 landed; H641 had landed, so I made the companion worktree by hand with job.make_companion (taking didn't, as the brief's paths were in "(not ...)"), and changed job.py and test_integrate.py there; the brief asked for that change.
Changed from the brief: "look again at a learned time before the listed one"; resume on a new window listed instead; the early comebacks have no learnable offset, and the new window is the signal that tells a real one from a glitch.
Behaviour choices: a reading above the floors with the same reset still listed keeps waiting; G09/P78 caution, and 159 of 159 Claude glitches looked exactly like that.
Follow-up: when the codex-usage monitor is stale the hopper can't see an early Codex comeback (rollouts only update when Codex runs; it was off 23 h on 14-15 Dec). Ask Codex directly then (the monitor's account/rateLimits/read, no tokens).
Follow-up: to settle Gemini, agy-usage-monitor (outside comitatus) should save each bucket's reset_time and keep more than 7 days; rerun measure.py after two or three weekly run-outs.
For the integrator: comitatus test_integrate run from the companion worktree fails 4 run_gate checks (no 08_Code_Bases/Napkin there, so integrate.py can't import dependency_map); with the code base linked in it is 295/0. The merge's own comitatus gate runs from comitatus itself.
Result: Napkin bda81eb8, comitatus 0638a54; test_integrate 295/0, quick test passed; Codex weekly comes back up to 6 days before its listed reset (5-hour and Claude are on time, Gemini unmeasured), and a quota hold now resumes as soon as a new window is listed.

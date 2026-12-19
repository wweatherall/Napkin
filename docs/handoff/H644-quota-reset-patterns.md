### H644 — Learn when each coder's quota really comes back (T423)

Author: opus-integrator | Date: 2026-12-19 | Status: open | For: medium | Builds on: H641 | Waits for: H641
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

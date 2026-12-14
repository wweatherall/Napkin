### H562 — Probe: William's bug-hunting time as part of a job's cost (T369)

Author: opus-integrator | Date: 2026-12-13 | Status: answered | For: medium

Item: T369
Completes: T369
Kind: research
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: William, 2026-12-13, on H561's result that Sol's higher first cost isn't paid back by fewer repairs: "I
also can't help but think that, like, wasting my time with bug hunting has got to count for something." H561
(`probes/H561-cost-per-lasting-job/`, `docs/proposals/T368-cost-per-lasting-job.md`) counted only quota, and only
coder/brief corrections from H550/H552; H553 (`probes/H550-correction-causes/feedback_items.csv`) attributed his
feedback items, including the `not_thought_through` ones, to the jobs that built what he reacted to.

Touches: probes/H562-william-time/ (new), docs/proposals/T369-william-time.md

Request (no app or tools code; scripts in the probe folder, rerunnable; read-only on the bundles, use
`tools/READ_WILLIAMS_FEEDBACK.py --no-mark`, never mark them read):
1. Estimate William's minutes per bug or `not_thought_through` item: from each feedback bundle in
   `~/Documents/Napkin/Feedback/` (the app session's span in `godot.log`/`input.json` `t_ms` before the report,
   `session_notes.json`, how long the note is), plus his chat messages about it in the integrator's transcripts
   (`~/.claude/projects/-Users-Will-Sites-comitatus*/`, user turns naming the bug or job). Say how you estimate,
   give low and high bounds, and hand-check 10.
2. Charge each item's minutes to its origin job (H553's attribution, H550/H552's pairs, and any `Origin:` lines
   recorded since H559), causes `coder`, `brief` and `not_thought_through`; not real design changes or new ideas.
3. Per model and Touches tier: William-minutes per job and per 1,000 app lines, beside H561's quota cost.
4. The exchange rate: total cost = quota % + minutes × r, where r is the weekly-quota % one of William's minutes is
   worth. Find, for each pair of models, the r at which their ranking flips (e.g. "Sol beats Hydrogen once a minute
   of William is worth more than 0.0X% of a week"), and show the ranking at three plain values (r for $0, $1 and $2
   per minute, using each plan's monthly price for a % of its week: say the prices you assume). William picks r.
5. What to record from now on so this needs no probe: e.g. a bundle's minutes recorded with it, carried into the bug
   job's brief and into `merge_row` beside `origins`. Propose; don't build.

Checks: the probe's scripts rerun from a clean checkout.

Result line: William-minutes per job by model, and the value of his minute at which Sol (and Neon, Opus) beats
Hydrogen and Sonnet.

### Response (gemini-juniper-1213-194811)

- Built `probes/H562-william-time/analyze_william_time.py` (pure Python stdlib, strictly read-only on `~/Documents/Napkin/Feedback/` and `~/.claude/projects/-Users-Will-Sites-comitatus*/`), `probes/H562-william-time/README.md`, CSV/JSON/TXT outputs, and `docs/proposals/T369-william-time.md`.
- Measured all 80 feedback bundles (`dialog_s` median `25.1 s`, within-session `gap_s` median `74.0 s`, discovery `gap_s - dialog_s` median `41.1 s`) plus 5 integrator chat bug/clarification threads and 2 decision-log items, yielding 38 post-H200 `coder`/`brief`/`not_thought_through` items (`55.2` min mid `[38.2–102.0]`; 10 hand-checked in `hand_check_10.csv`; `5` `H302` items = `9.95` min excluded from the `n=322` primary cohort for lack of H554 NNLS quota).
- Proposal for automatic recording in `viewport/feedback.gd`, `tools/READ_WILLIAMS_FEEDBACK.py`/`tools/job.py`, and `tools/integrate.py`/`tools/job_metrics.py` (`william_minutes` beside `origins`) is in `docs/proposals/T369-william-time.md` Section 5.
- Checks: `python3 probes/H562-william-time/analyze_william_time.py` reran cleanly from the worktree; `tools/TEST_YOUR_CODE_FAST.sh` passed all 16 tools suites (0 failed).

Result: William-minutes/job (`n=322` primary): Sol `0.057` (`0.26`/1kL), Hydrogen `0.078` (`0.51`/1kL), Sonnet `0.087` (`0.79`/1kL), Neon `0.188` (`0.47`/1kL), Opus `0.653` (`3.26`/1kL), Astra `0.000`; overall Sol beats Opus at `r > 2.24%` wk/min (`~$1.03/min` at `$200/mo`) and only beats Sonnet at `r > 78.6%` (`~$36/min`) or Hydrogen at `r > 97.9%` (`~$45/min`), while Neon and Opus never beat Sonnet or Hydrogen (dominated); in `4-5 (large)` Sol (`0.048` min/job) beats Opus at `r > 0.89%` (`~$0.41/min`) and Sonnet at `r > 3.94%` (`~$1.82/min`). Probe: `probes/H562-william-time/`.

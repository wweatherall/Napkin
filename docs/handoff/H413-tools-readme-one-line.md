### H413 — tools/README.md: one line per tool; the details live in each tool's --help

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: answered | For: small
Kind: docs
Brief effort: files_read=4 questions=0 revisions=0 full=true

References: William, 2026-12-10, on H411's result: "the coder ended up with a longer file at the end with the tools.
Is that justified? Is that as short as it could be?" C06 (one spot per idea), C07. H411 moved every tool detail from
`docs/integrator.md` into `tools/README.md` because its brief asked it to; but each tool's `--help` (its docstring)
already says most of it: `integrate.py --help` is 634 words, `job.py --help` 738. So the README is now a third copy.

Today: `tools/README.md` 2,306 words, 64 entries; the longest: RUN_THE_HOPPER 243 words, MERGE_JOB 209, job_metrics
111, MERGE_THE_BATCH 94. `comitatus/IM_THE_INTEGRATOR.py` prints each entry cut to one line.

Reading path: `tools/README.md` → `python3 tools/<the tool> --help` for each long entry → the docstring of the module
it wraps (`tools/job.py`, `tools/integrate.py`, `tools/handoff.py` ...).

Touches: tools/README.md, tools/job.py (docstring only), tools/integrate.py (docstring only), tools/handoff.py (docstring
only), tools/job_metrics.py (docstring only), docs/integrator.md

Request:
1. Each README entry: the name, what it's for and its usual form, on one line of about 25 words or less, then
   "(`--help`)" where the tool has more. [The README is the list you scan; `--help` is the one full copy.]
2. Every detail you take out of the README must already be in that tool's `--help`; where it isn't, add it to the
   docstring (docstrings only: no behaviour change).
3. `docs/integrator.md` names tools for when to use them; it doesn't describe them (check it still doesn't after H411).

Checks: `python3 tools/job.py test`; word count of `tools/README.md` before and after in the response; for each detail
removed, the tool whose `--help` now has it.

#### Response (claude-maple-1210-090518, 2026-12-10)
`tools/README.md`: 2,306 → 1,104 words, one line per tool (all ≤ 26 words), grouped under seven headings
(`startup.py` reads only the `- ` lines, so the briefs are unchanged apart from the trimmed text). `(--help)` marks
the tools whose `--help` says more.

Where each removed detail now lives:
- `job.py --help` (its `COMMANDS` help lines, which are what `--help` prints): `watch` (wake events, flush,
  read-only, `--once`, the usual waiter), `answer` (P47 ordering), `tell` (how the tab is found, `Messages:` line,
  Claude queueing), `return` (review notes), `reassign` (moves the worktree, P63), `relaunch` (outside the sandbox,
  first message before `--add-dir`, digest line), `hopper` (window, workshop picture, pid file, watcher,
  caffeinate, idle relaunch, waking or starting an integrator, feedback-digest at 10), `hopper-stop` (next poll,
  outside the sandbox, coders carry on), `send --now` (still waits for queued-after and file-sharing jobs),
  `save-settings` (checks, nothing else, not mid-merge, pushed with the next merge), `start-integrator` (`--william`).
- `integrate.py --help`: PROTOCOL_VERSION renumbering (A35), the gate's rerun-alone and verdicts file, Touches flag,
  Work list statuses (`On the board` / `Open` / `Done`), `Behaviour choices:` lines; `--batch --help`: what's left
  out, main reset, triage lines.
- `job_metrics.py --help`: each subcommand's detail and what merges record (the module docstring, now printed with
  `RawDescriptionHelpFormatter`).
- Already in `--help`: `handoff.py` (archive, list, overlaps), `integrator.py` (lock options), `launch.py` (models),
  `number_ids.py` (not numbered), `lanes.py`, `freecad_probe.py`, `kill_matrix.py`, `reading_cost.py`,
  `run_in_window.py`, `test_inventory.py`, `brief_touches.py`, `quota.py` (docstring).
- Kept in the README line, because the tool has no `--help` that says it and isn't in Touches: `QUEUE_A_JOB.py`,
  `hopper_settings.toml`, `mutate.py`, `line_trace.py`, the `.sh` scripts and `night_tests.plist`,
  `MEASURE_TOKEN_USE.py`. Dropped as trivia only: ticket numbers already in the tools' own help.

`docs/integrator.md` (2,302 → 2,162 words): the hopper bullet, the batch-merge sentence, the Results bullet and the
Job metrics paragraph described tools; they now say what to do and point to `--help`. The trap "two jobs that bump
PROTOCOL_VERSION to the same number merge silently" is gone: `integrate.py`'s `renumber_protocol` does that (A35).

Changed from the brief: `job.py`'s `--help` is built from its `COMMANDS` help lines, not its docstring, so the details
went there (text only); `job_metrics.py` gets `formatter_class=argparse.RawDescriptionHelpFormatter` so its docstring
keeps its layout in `--help` (help output only).
Follow-up: `comitatus/IM_THE_INTEGRATOR.py` line 137 still says "the full description of every tool:
tools/README.md"; it should say each tool's `--help` (outside this repo, so not touched).
Result: c15c6d5; job.py test passed (tools scope); tools/README.md 2,306 -> 1,104 words, one line per tool, details moved to job.py / integrate.py / job_metrics.py --help; integrator.md 2,302 -> 2,162 words.

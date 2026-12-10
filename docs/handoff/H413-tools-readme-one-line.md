### H413 — tools/README.md: one line per tool; the details live in each tool's --help

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: queued (after H412) | For: small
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

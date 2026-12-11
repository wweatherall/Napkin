### H470 — Tooling: four small fixes workers asked for (H467)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: queued (after H463) | For: small

Kind: tooling
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: H467 (the digest), H448, H451, H452, H464, H465; P93; G15.

Today: H467 read 15 worker feedback entries; these four are small and help every job.

Touches: tools/job.py, tools/quicktest.sh, viewport/tests/quick_runner.gd, probes/README.md, tools/test_integrate.py

Request:
1. Take-time "passed over" reasons (Touches overlap, dependency, quota) are printed by `job.py status` but not kept.
   Record them with the job metrics so the queue measure can count them (H452).
2. `quicktest.sh --section <file>:<func>` runs one function of a quick section (H448).
3. The quick run prints one line per section with its count of checks, so a new check is seen to run (H451).
4. `probes/README.md`: record process CPU time beside wall time on a shared Mac, and keep a probe's fixture or say
   how to rebuild it (H261's `source200.FCStd`) (H464, H465).

What can fail:
- `--section rotate` still runs the whole section; `--section rotate:<func>` runs that one and says so; an unknown
  function is an error naming the section's functions.
- A take that passes over a job leaves a record a later `job.py` metrics read can count.

Checks: tools quick lane.

Result line: what each of the four does now.

### H422 — Tools: digest briefs carry the answers; a --help check for the README; one scratch-repo helper

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: answered | For: small

Kind: tools
Brief effort: files_read=3 questions=0 revisions=0 full=true

References: H420's recommendations 2-4 (from H410, H413, H412); William, 2026-12-10: "make jobs to fix the tooling".
C05, C07 (token efficiency), C08. G15: workflow tools get no tests of their own except where named here.

Today:
- `tools/job.py` `digest_brief` (line 1476) lists each feedback entry by key only (`- entry: <key>`); every digest
  worker then opens `docs/worker-feedback.md` to find the two answers. The read-back at merge reads only the
  `- entry:` lines.
- `tools/README.md` marks tools whose `--help` says more with `(--help)` (H413). Nothing checks that those tools'
  `--help` runs.
- `tools/test_integrate.py` and `tools/test_handoff.py` (`scratch`, line 54) each build their own scratch git repo
  (init, hooks path, first commit).

Touches: tools/job.py (`digest_brief`), tools/test_job_digest.py (new, if a test is needed), tools/test_readme_help.py
(new), tools/scratch_repo.py (new), tools/test_integrate.py, tools/test_handoff.py

Request:
1. `digest_brief`: under each `- entry: <key>` line, the entry's two answers, indented, each cut to about 300
   characters. The `- entry:` lines stay as they are, so the read-back is unchanged. Why: the digest worker reads
   the brief, not the whole feedback file.
2. `tools/test_readme_help.py`: runs every tool marked `(--help)` in `tools/README.md` with `--help`, expects exit 0
   and some output, within a few seconds each. Why: the README's marks stay true.
3. `tools/scratch_repo.py`: one helper (a temporary repo with the hooks path set and a first commit), used by
   `test_integrate.py` and `test_handoff.py` in place of their own. Mark it `# runner: none`. No change to what the
   two tests check.

Checks: `python3 tools/job.py test` (tools scope); the two tests' counts unchanged; `test_readme_help.py` fails when a
marked tool's `--help` exits non-zero (plant it once).

Response (claude, claude-spruce-1210-131203):

Changed from the brief: tools/integrate.py, tools/run_in_window.py, tools/lanes.py, tools/dependency_map.py (one
`--help` branch each, P73: the new check found that these four printed their help but exited 2 or 1);
docs/dependency-map.md (rebuilt by the commit hook).

1. `digest_brief` takes `answers` ({key: entry lines}); under each `- entry: <key>` line it writes the entry's `- **`
   answer lines, indented two spaces, each cut to 300 characters (`FEEDBACK_ANSWER_CHARS`) with `…`.
   `queue_feedback_digest` passes the unread entries it already read. The Reading path now says the answers are in
   the brief and the full text under the `###` heading. The `- entry:` lines are unchanged: `digest_keys` reads
   back exactly the keys (tools/test_job_digest.py, 5 checks, including a resubmit's question and a long answer).
2. tools/test_readme_help.py: every README line `- \`X.py\` ... (\`--help\`)` runs `X.py --help` (10 s timeout,
   stdin closed), expecting exit 0 and output; 42 marked tools, 1.8 s in all. Planted: it failed on first run on
   four real tools (MERGE_JOB.py rc 2, run_in_window.py rc 1, dependency_map.py rc 2, lanes.py rc 1); fixed above.
3. tools/scratch_repo.py (`# runner: none`): `make(files, prefix, hooks, copy, dirs)`: files, a first commit on main,
   then `core.hooksPath=.githooks` (set after the first commit, so the base commit runs no hook, as before; with no
   .githooks folder none run). test_handoff's `scratch()` and test_integrate's `_template_repo()` use it.
   Counts unchanged: HANDOFF 25/0 and INTEGRATE 129/0, before and after.

Checks: `python3 tools/job.py test`, tools scope, passed on 999c729 (14 suites, all 0 failed).

Result: 999c7294; tools scope quick pass (14 suites, 0 failed; HANDOFF 25, INTEGRATE 129 unchanged); digest briefs carry
each entry's two answers (cut to 300 chars), README --help check (42 tools; 4 that exited non-zero fixed), one
scratch-repo helper for test_handoff and test_integrate.

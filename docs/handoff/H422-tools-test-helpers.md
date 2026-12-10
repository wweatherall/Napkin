### H422 — Tools: digest briefs carry the answers; a --help check for the README; one scratch-repo helper

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: open | For: small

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

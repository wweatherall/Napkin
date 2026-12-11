### H462 — Tooling: the brief check names missing Touches before the commit, not after

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

Kind: tooling
Brief effort: files_read=3 questions=0 revisions=0 full=true

References: William, 2026-12-11 (asked how the system works for the integrator): *"Sure I like the artifact and then make jobs to fix the complaints that you listed."*; fix in the tool, not the agents; G15 (workflow tools: no tests beyond use, existing tests stay green).

The complaint: `CHECK_JOBS_DONT_OVERLAP.py` prints its suggestions (`H446-...md: Touches + tests/op_creations.json
(op contract creations), ...`, `Touches: path does not exist`) only when run after the briefs are committed, so the
integrator commits, reads them, fixes the brief and commits again.

Reading path: `tools/handoff.py` (`check`, `check_touches`) → `tools/CHECK_JOBS_DONT_OVERLAP.py` → `tools/NUMBER_A_NEW_ID.py`
→ `tools/brief_touches.py` (the suggestion groups) → `docs/integrator.md` (Writing jobs).

Touches: tools/handoff.py, tools/CHECK_JOBS_DONT_OVERLAP.py, tools/NUMBER_A_NEW_ID.py, tools/brief_touches.py,
docs/integrator.md

Request:
1. `handoff.py check` (which the integrator runs after numbering, before committing) prints the same suggestions and
   overlaps for briefs not yet committed, and `NUMBER_A_NEW_ID.py` runs it at the end.
2. A path that doesn't exist and isn't marked "(new)" or "(new in H...)" is an error there, not a later note.
3. Suggestions stay suggestions (a coder may still need less), but say "add or say why not".

Checks:
- Write a scratch brief missing a usual file and with a bad path: numbering prints both before any commit;
  `tools/TEST_YOUR_CODE_FAST.sh` (handoff tests green).

Response — sonnet-coder (claude-maple-1211-082053), 2026-12-11: branch claude/h462-overlap-before-commit, commit fd2aa860.
- `handoff.py check` (no IDs) still checks every open and queued brief's paths, now prefixed `error:` (exit 1): a glob,
  a bare name, or a path that doesn't exist and isn't marked "(new)" (`touches_problems`, unchanged rules).
- Then, for each open or queued brief that differs from HEAD (`uncommitted_briefs`: new, staged or edited, via
  `git status`), `notes_before_commit` prints what `missing_touches` finds, the same list the hook's `fill --staged`
  would write in after: `H467-x.md: Touches: add or say why not ("(not <path>: why)"): tests/op_creations.json (op
  contract creations), ...`, and each overlap with an open job: `tools/handoff.py: overlaps: H462, H467 (run one after
  the other, or say | Builds on:)`. Both are notes, not errors. With IDs (`check H462`), the same for those briefs.
  Ends with `checked N briefs not yet committed` when nothing's wrong.
- "Say why not" is a `(not <path>: why)` aside in Touches: `missing_touches` already treats a path named anywhere in
  the paragraph as listed, the path check and overlaps already drop `(not ...)` asides, so fill_staged at commit then
  adds nothing.
- `NUMBER_A_NEW_ID.py` runs `handoff.py check` after numbering (not with --dry-run/--help) and exits with its code.
  `CHECK_JOBS_DONT_OVERLAP.py` docstring points there. `check --staged` (the hook's) is unchanged but for `error:`.
- docs/integrator.md: the numbering line says what it now prints; Build Touches says to write `(not <path>: why)`.
- Verified on a scratch clone: an H-new-1 brief with "a new op", two nonexistent paths and tools/handoff.py →
  numbering printed H467, both path errors, seven suggestions and the overlap with H462, exit 1, before any commit;
  with the paths fixed and the seven written as `(not ...)` asides: exit 0, overlaps only, and a hooked commit on main
  left Touches as written. test_handoff 25/0, test_number_ids 56/0; quick (tools) green.
Behaviour choices: overlaps and suggestions don't fail the check (overlaps can be meant; a coder may need less).
Changed from the brief: brief_touches.py untouched (missing_touches already wraps it).
Result: fd2aa860; quick (tools) green; numbering now prints a new brief's bad paths (error), missing Touches ("add or say why not") and overlaps before the commit

### H462 — Tooling: the brief check names missing Touches before the commit, not after

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: small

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

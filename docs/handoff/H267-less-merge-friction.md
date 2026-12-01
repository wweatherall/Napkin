### H267 — T218: less merge friction

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: either

References: T218; docs/proposals/job-friction.md (H263: frictions 2 and 4); G15 (workflow tools get no tests: use
finds their bugs). William, 2026-11-30. The integrator's own experience this session: a merge stops in four
different ways (P44 review, an architecture refusal, "write the map first", ARCHITECTURE.md's size limit), each
continued by a different command, and MERGE_THE_BATCH resets main entirely when one job conflicts.

Reading path: H263's sections 2 and 4; tools/integrate.py (the merge, `--continue`, `--impact`, `--batch`);
tools/handoff.py (`tidy`, the generated lists); tools/gate.sh; docs/integrator.md.

Touches: tools/integrate.py, tools/handoff.py, tools/gate.sh, tools/MERGE_JOB.py, docs/integrator.md,
docs/agent-handoff.md, .gitignore.

Request:
1. `docs/agent-handoff.md`'s generated job lists (92 of 103 conflicting merges, 74 of them its only conflict) stop
   being committed: generate them where they're read, or move them to an ignored file; keep the hand-written part.
   Say what reads them today.
2. The gate: when a feature test fails, rerun that one test alone once; pass only if it passes alone, and say so in
   the verdict ("passed on rerun: <test>"). Append each verdict and failing check to a log the integrator can read
   (`.git/napkin-gate-verdicts.jsonl`), so flaky checks show up by count.
3. `MERGE_JOB.py <branch> --impact "<why>"` takes the impact up front and goes from gate to push in one call when
   nothing else needs the integrator; the P44 review stays a stop only when the job's response has "Changed from the
   brief" lines.
4. `MERGE_THE_BATCH.py`: merge the jobs that merge cleanly, gate once, and list the ones that conflicted, instead of
   resetting main and merging none.

No tests for these (G15), except where integrate.py's existing tests (tools/test_integrate.py) cover the merge: keep
them passing and add a case for 3 and 4 there, since the merge is one of the things G15 keeps tested.

Result line: what changed in each of the four, and the integrate tests.

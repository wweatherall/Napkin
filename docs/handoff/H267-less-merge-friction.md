### H267 — T218: less merge friction

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: either

Completes: T218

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
3. (Done by the integrator on main, P90: the architecture map, `--impact` and the map stop are gone, so a merge
   already goes from gate to push in one call unless a response has "Changed from the brief" lines.)
4. `MERGE_THE_BATCH.py`: merge the jobs that merge cleanly, gate once, and list the ones that conflicted, instead of
   resetting main and merging none.

No tests for these (G15), except where integrate.py's existing tests (tools/test_integrate.py) cover the merge: keep
them passing and add a case for 4 there, since the merge is one of the things G15 keeps tested.

Result line: what changed in 1, 2 and 4, and the integrate tests.

## Response — Claude (Sonnet), 2026-11-30

Branch claude/h267-less-merge-friction, code at dc5b330.

1. `docs/agent-handoff.md` is now all hand-written. `python3 tools/handoff.py list` prints the open entries and the last
   10 archived; `tidy` and `list --check` are gone. What read the lists: nothing parsed them. People and agents read
   them in the file; number_ids, `archive`, integrate and the commit hook rewrote them; job.py checked the open list was
   current before reusing a quick-test pass; test_number_ids checked the real file. A branch taken before this that only
   changed the lists keeps main's file at merge; one that also changed the hand-written text stops, as before.
2. Under the gate a failed feature test (each scenario lane counts as one) runs once more, alone, after the others. The
   verdict ends "passed on rerun: <tests>". Each verdict and its failing checks (viewport ones too, which are not
   rerun) go to `.git/napkin-gate-verdicts.jsonl`; docs/integrator.md has the one-line count. A plain quick test never reruns.
4. The batch leaves out a job that doesn't merge cleanly (conflict, question, failed check) and any job built on it,
   lists each with its reason and MERGE_JOB.py command, and gates the rest once. A lost lock or dirty checkout still
   stops the whole batch, and a failed batch gate still resets it all.

Verified: the real gate passed on dc5b330 (QUICK 526/0, 0 reruns) and wrote its log line. The rerun and log were tried
on stand-in tests (one that fails once, one that dies once, one that always fails), not on a real flaky test. Integrate
tests 95/0 (new: the batch with a conflict and a job stacked on it; the old-lists branch), ID tests 56/0, lock 18/0.
In a throwaway clone, main's present integrate.py merged this branch, then the new one merged H266 up to its review
stop with no conflict to settle by hand.

Changed from the brief: Touches; the rerun is in `tools/featuretest.sh` (gate.sh only switches it on), because that is where each test is launched and where the summary the gate reads is built.
Changed from the brief: Touches; `tools/number_ids.py`, `tools/job.py`, `.githooks/pre-commit` and step 6 of `BOARD.md` dropped their calls to the removed list functions; `tools/test_number_ids.py` and `tools/test_integrate.py` follow (the two old settle_handoff checks are rewritten for a file with no generated lists).
Changed from the brief: Touches; `.gitignore` and `tools/MERGE_JOB.py` needed no change (the lists are printed, not written to an ignored file; the log lives in `.git/`).

For the integrator: this merge is run by main's old integrate.py, which writes the open list back into docs/agent-handoff.md once more. Nothing to do: the next merge removes it.

Result: dc5b330; gate PASS (QUICK 526/0), integrate 95/0, ID 56/0, lock 18/0; handoff lists printed not committed, gate reruns a failed feature test and logs verdicts, batch merges what merges

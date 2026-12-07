### H334 — Settle a merge conflict on the branch, not on main

Author: Claude (integrator) | Date: 2026-12-06 | Status: open | For: claude

Item: T263

References: P19, P44 (the merge pauses for the integrator's review), docs/integrator.md (line ~219: merge main into
an old branch in a scratch worktree). The merge itself is tested (tools/test_integrate*.py): keep it so.

Today: tools/integrate.py, on a conflict it can't settle itself (~line 890), stops with the merge in progress on
main. `MERGE_JOB.py --continue` then answers "nothing to continue: no paused merge", because it only resumes a P44
pause. On 2026-12-06 (H329, a conflict in worker/CLAUDE.md) the integrator ran `git merge --abort` on main, merged
main into the branch in its worktree, settled and committed there, and merged again. The message now says to do that
(small fix 45069c76); the tool should do it.

Touches: tools/integrate.py, tools/MERGE_JOB.py, the merge's tests, docs/integrator.md.

Request: on an unsettled conflict, abort the merge on main (main is never left mid-merge), merge main into the
branch in its worktree, leave the conflict markers there, and say which files and where. Rerunning MERGE_JOB.py on
the branch after the integrator commits the settled files merges as usual. MERGE_THE_BATCH.py skips such a branch and
goes on with the rest.

Checks: a merge test with a conflicting branch: main ends clean with no MERGE_HEAD, the branch's worktree holds the
conflict, and after committing a resolution a second MERGE_JOB.py run merges.

Result line: what a conflict leaves where now.

Kind: bug

Response: On a conflict integrate.py can't settle (files left, BOARD.md or handoff clashes, leftover markers) it now aborts the merge on main and resets main to HEAD, merges main into the branch in its worktree, and says which files hold markers and where. A branch with no worktree, or a dirty one, gets main left clean plus a message saying what to do by hand. Batch skips it as before. Test added in tools/test_integrate.py (conflict, then resolved, then second run merges); old "left in progress" checks updated. docs/integrator.md updated.

Result: A conflict now leaves main clean (no MERGE_HEAD) and the conflict markers in the branch's worktree, listed in the message; rerun MERGE_JOB.py after committing the settled files.

Status: answered

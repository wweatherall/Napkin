### H575 — Taking a job into a worktree with leftover changes says so (T372)

Author: opus-integrator | Date: 2026-12-13 | Status: open | For: small

Item: T372
Completes: T372
Kind: tooling
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: H564's digest, from H556's coder (Hydrogen): "untangling leftover partial edits in the resumed worktree
(`_transfer_outside_features` / duplicate methods)"; "When handing back a worktree from an interrupted session, reset
or note any uncommitted changes in the resume/handoff message so the next worker avoids duplicate-method collisions."
H556 was launched on Neon, returned, and relaunched on Hydrogen in the same worktree.

Touches: tools/job.py (`_take`, where it prints the handoff for a job whose worktree exists), tools/test_integrate.py

Request:
1. When `take` hands a job to a coder and the job's worktree already exists, it runs `git status --porcelain` there
   and, if anything is uncommitted, prints before the brief: "this worktree has uncommitted changes from an earlier
   session: <files, up to 20>. Read `git diff` before you start; keep what's right, discard the rest
   (`git checkout -- <file>`), and say which in your response." Also the commits on the branch ahead of main, one line
   each, if any.
2. Nothing is reset automatically (G09: never lose work).
3. Tests: a made-up worktree with an edited and an untracked file gets the note; a clean one doesn't.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.

Result line: what a coder now sees on taking a job with leftovers.

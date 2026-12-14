### H575 — Taking a job into a worktree with leftover changes says so (T372)

Author: opus-integrator | Date: 2026-12-13 | Status: answered | For: small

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

Response — gemini, 2026-12-14:
Added `worktree_leftovers()` and `print_worktree_leftovers()` in `tools/job.py` and wired them into `_take()` for resumed (`returned`) worktrees before copying any missing brief file and before printing the brief:
- Runs `git status --porcelain` in the resumed worktree; if any files are uncommitted, prints before the brief:
  `this worktree has uncommitted changes from an earlier session: <up to 20 files[, and N more]>. Read \`git diff\` before you start; keep what's right, discard the rest (\`git checkout -- <file>\`), and say which in your response.`
- Runs `git log --oneline main..HEAD` and, if any commits are ahead of `main`, prints `commits already on this branch ahead of main:` followed by one indented line per commit.
- Never resets or discards anything automatically (G09).
- Added 3 checks in `tools/test_integrate.py` covering a dirty resumed worktree (edited + untracked file + ahead commit, verifying warning placement before the brief and G09 preservation), a clean resumed worktree (no warning), and the 20-file cap (`and N more`).

Checks: `tools/TEST_YOUR_CODE_FAST.sh` — passed (16 tools suites, 593 passed, 0 failed; `INTEGRATE TESTS: 207 passed, 0 failed`).

Result: 011b25ca; quick; before the brief, a coder taking a resumed worktree sees a warning listing up to 20 uncommitted files with `git diff` / `git checkout -- <file>` instructions and one-line summaries of any commits already ahead of main, with nothing reset automatically.

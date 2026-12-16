### H596 — Preserve worker questions and enforce job ownership on return (T279)

Author: cedar | Date: 2026-12-15 | Status: answered | For: large, gemini
Kind: investigation
Item: T279
References: T279, P16, P24, G15
Brief effort: files_read=5 questions=0 revisions=0 full=true

Today (2026-12-15): return_job clears questions before recording notes. _cmd_return delegates directly. Stacking uses base links. Session ID fallbacks exist in job.py and integrator.py. H590 and current worker sessions must remain undisturbed.
Reading path: tools/job.py guard_checkout, _cmd_return, return_job, clear_question, stacked_on, overlap, worktree creation, resume and abandoned_windows. Inspect the job metrics writer and H185 history.
Touches: tools/job.py, tools/job_metrics.py, tools/test_integrate.py

Request:
- Exercise returns on a disposable queue. Reject a return from a worker worktree before mutation. Preserve unanswered questions once in returned notes and the intended local jobs.jsonl record without leaking unrelated transcripts. Verify nested or overlapping claims against two branches and prevent unsafe stacking. Verify ordinary worktree commits run repository hooks without altering global or unrelated checkout settings.
- Verify session attribution by both Codex IDs and closure of never-claimed launch windows with fakes. Report already-covered cases, fix demonstrated gaps. Never control live windows or edit live queue, quotas or routing. Follow G15 for workflow checks.

Checks: Use throwaway repos, dummy window IDs and isolated queue files to show reject/accept, return/resume, stack and hook behavior. Run tools/test_integrate.py. Run python3 tools/job.py test. Report before/after evidence and remaining limits in the response.

Response — gemini (gemini-cherry-1216-003820), 2026-12-16:

Branch: `gemini/h596-job-return-safety` | Code commit: `40ff9e78`

Before/after evidence (exercised on disposable repos, isolated queue files, and dummy window IDs; live queue, windows, quotas, routing, and global git config untouched):
1. **Return ownership & worktree rejection (`tools/job.py` `return_job`, `_return_ownership_refusal`, `_held_working_job`):**
   - Before: `return_job` ran from a worker worktree returned `True` and mutated `napkin-jobs.json` (`state="returned"`); a worker session holding a job could also call `return_job` from the main checkout; returning a `"merged"` job was not refused.
   - After: `return_job` refuses before acquiring/rewriting the queue lock when `toplevel(cwd) != main_root(cwd)`, when the caller's environment session holds a `WORKING` job or owns the target `ACTIVE` job, or when the job is outside `RETURNABLE` (`done`, `in progress`, `waiting`, `returned`), leaving `napkin-jobs.json` byte-for-byte unchanged.
2. **Unanswered questions preserved once in return notes and local `jobs.jsonl` (`tools/job.py` `unanswered_question_note`, `_with_unanswered_question`, `_append_return_note`, `return_job`, `reassign_job`, `_take`; `tools/job_metrics.py` `_return_notes_for`, `attempt_stats`):**
   - Before: `return_job` (and `reassign_job`) called `clear_question(j)` before recording `notes`, dropping open scope/William questions (`"Should A include X?"` absent from `notes`); `attempt_stats` did not record `return_notes` in `docs/metrics/jobs.jsonl` at all, and queue events truncate at 100 entries.
   - After: `_with_unanswered_question` captures any pending question once (skipping already-included text and already-answered/withdrawn questions) before `clear_question(j)`, stores a durable deduplicated `return_notes` list on the job entry preserved across `_take()` resumes, and `job_metrics.attempt_stats` writes deduplicated `return_notes` for only that job into the local `docs/metrics/jobs.jsonl` without scanning transcripts (`_build_transcript_index` never invoked on live `append_rows`) or leaking other jobs' notes.
3. **Nested vs multi-branch stacking safety (`tools/job.py` `_stacking_base`, `_branch_ancestors`, `_git_is_ancestor`, `takeable`, `_take`):**
   - Before: when `H901` (`tools/a.py`) and `H902` (`tools/b.py`) were two independent `done` branches, taking `H903` (`tools/a.py, tools/b.py`) stacked it only on `H902` (`stacked_on(H901) == []`, `tools/a.py` stayed stale at main's `a = 1`).
   - After: `_stacking_base` (shared by `takeable` and `_take`) allows stacking only when all overlapping `done` jobs form a single linear chain whose tip contains every overlapping `done` branch by both queue `base` links and git ancestry and rests only on `done`/`merged` ancestors. Overlapping two independent `done` branches, a diverged base that moved ahead, or a `done` branch stacked on a `returned` base is passed over/refused with a clear reason; nested linear stacks (`H951 -> H954 -> H955`) continue to stack on the chain tip and remain tracked by `stacked_on`.
4. **Worktree-local repository hooks (`tools/job.py` `configure_worktree_hooks`, `_take`):**
   - Before: in a repo without `core.hooksPath` in `.git/config`, ordinary `git commit` inside a job worktree skipped `.githooks/pre-commit`.
   - After: `_take` calls `configure_worktree_hooks(root, wt)` when `.githooks/` exists in `wt`, enabling repo-local `extensions.worktreeConfig=true` and setting `git config --worktree core.hooksPath .githooks`. Verified plain `git commit` from a worktree subdirectory runs `.githooks/pre-commit` while global, main checkout, and unrelated worktree `core.hooksPath` settings remain untouched.
5. **Codex session attribution (`tools/job.py` `default_session`, `_caller_sessions`, `guard_checkout`, `_take`; `tools/integrator.py`):**
   - Already covered: `default_session`, `_find_codex_session`, and `integrator.lookup_model` already checked both `CODEX_SESSION_ID` and `CODEX_THREAD_ID`, and `counted()` enforced `MAX_JOBS` for both.
   - Gaps fixed: `default_session(agent)` now prefers the requested agent's own session env vars (`CODEX_SESSION_ID`/`CODEX_THREAD_ID` for `codex`) so an inherited `CLAUDE_CODE_SESSION_ID` cannot hijack Codex attribution; `_take` scopes the `-{ANTIGRAVITY_CONVERSATION_ID[:8]}` suffix to `agent == "gemini"` so Codex sessions are not suffixed (which previously broke `guard_checkout` matching).
6. **Closure of never-claimed launch windows (`tools/job.py` `_abandon_launch_window`, `_close_merged_windows`, `hopper_wake_conditions`, `relaunch_idle`, `hopper_step`):**
   - Already covered: `relaunch_idle`, `hopper_wake_conditions` (`LAUNCH_TIMEOUT`), and `expire_hand_launches` already moved never-claimed windows to `abandoned_windows` for `_close_merged_windows`.
   - Gaps fixed: `_close_merged_windows` previously skipped any abandoned window whenever the job was `TAKEN` by the same agent, leaving an abandoned window open forever once a replacement window claimed the job; it now checks whether another live window owns the job while still preserving a true late take with no replacement window. `_abandon_launch_window` also detaches abandoned windows from `st["jobs"][jid]["windows"]`, `hopper_step` no longer attaches an unclaimed fresh-launch window to `j["windows"]` before `take`, and `hopper_step` closes newly abandoned windows immediately before launching the replacement or returning on launch timeout.

Checks run (G15: checks added only to `tools/test_integrate.py`):
- `python3 tools/test_integrate.py`: `INTEGRATE TESTS: 237 passed, 0 failed`
- `python3 tools/test_integrator.py`: `LOCK TESTS: 37 passed, 0 failed`
- `python3 tools/job.py run -- python3 tools/job.py test` on `40ff9e78`: `quick test passed` (tools scope, 16 feature suites, 636 passed, 0 failed, 52 s)

Remaining limits:
- If a Codex session runs with neither `CODEX_SESSION_ID`, `CODEX_THREAD_ID`, nor `NAPKIN_SESSION` set, `default_session("codex")` still falls back to `"codex"`, which `counted()` intentionally leaves uncounted so separate unattributed sessions do not block each other.
- `return_job` does not take `--as <integrator>` (matching `RETURN_JOB.py` and `reassign_job`), so ownership enforcement relies on rejecting job worktrees and active worker session env IDs rather than requiring an explicit integrator lock holder argument.
- Historical `docs/metrics/jobs.jsonl` rows predating H596 have no `return_notes` backfilled because older return text was not durably stored past the 100-event queue cap.
- Window closure verification uses fake window/tty/process hooks per the brief's safety rules; real Terminal.app closing behavior under macOS window-manager edge cases remains covered only by live hopper use.

IDs added: none. Open questions: none.
Result: 40ff9e78; test_integrate 237/0, test_integrator 37/0, job.py test 636/0 (16 tools suites); enforced return ownership and worktree refusal, preserved unanswered questions once in return notes and local jobs.jsonl, blocked unsafe multi-branch/diverged/returned-base stacking, configured worktree-local hooksPath, fixed Codex session isolation, and closed abandoned launch windows across relaunches.

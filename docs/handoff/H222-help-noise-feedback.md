### H222 — Tools that say only what's needed: job.py's help from its commands, quiet numbering, feedback counted by the hopper (P82)

Author: Claude (integrator, integrator-opus) | Date: 2026-11-28 | Status: answered | For: either

References: P82 (worker feedback batched; the hopper keeps the count, William 2026-11-28: "you shouldn't be doing
that"), William, 2026-11-28: "yes definitely fix -h in a small job; why doesn't h populate with commands automatically?",
"what is the cause of all the unnecessary information?", "yeah implement your fix ideas". Queued after H221 because both
change `tools/job.py` and `tools/startup.py`.

Today:
- `tools/job.py -h` prints the module docstring, written by hand; `main` dispatches with a chain of `if cmd == ...`.
  Nothing ties them together, so `relaunch`, `digest` and `hopper-stop` (and H221's `quota`) run but aren't in the help.
- `tools/number_ids.py`, run by `tools/integrate.py` at merge, reports every placeholder no row defines, one line each:
  today about 45 lines, all in `docs/handoff-archive.md` (history) and `tests/test_inventory.json` (generated), none a
  real pending ID. `MERGE_THE_BATCH.py` runs it once per job, so the list repeats (twice for a two-job batch).
- `tools/startup.py` prints every unread `docs/worker-feedback.md` entry in full in the integrator's brief: 13 entries,
  about 40% of today's 30 KB brief. Nobody marks them read, so the section only grows.

Touches: tools/job.py (`main`'s dispatch and `-h`, the hopper's feedback count), tools/test_job.py, tools/number_ids.py
(what it reports, not what it numbers), tools/test_number_ids.py, tools/integrate.py (where the batch prints the report),
tools/test_integrate.py, tools/startup.py (the worker-feedback section only), tools/test_startup.py, tools/featuretest.sh and
tools/RUN_ONE_TEST.sh (the temporary-folder environment only).

Request:
1. **Help from the commands:** one table in `job.py` lists each command once with its usage and help text; `main`
   dispatches from it and `-h` prints it, so a command can't exist without its help line. Keep the opening paragraph of
   the help. `python3 tools/job.py` with no command still shows the status.
2. **Quiet numbering:** placeholders in history files (`HISTORY_FILES`) and generated `tests/*.json` files aren't reported.
   Anything else unnumbered is one summary line, `not numbered: N placeholders in M files (python3
   tools/NUMBER_A_NEW_ID.py --dry-run lists them)`, and the batch merge prints it once, not per job. What gets numbered
   doesn't change.
3. **Feedback counted by the hopper (P82):** the integrator's start-up brief no longer prints feedback entries (at most
   one line: "worker feedback: N unread; a review to-do is added at 10"). The hopper, on each poll, counts unread
   entries; when 10 or more are unread and no review to-do is open, it adds one to-do for William and the integrator in
   `comitatus/06_To-dos/` naming the job IDs in the batch, using the same writer and naming as `tools/org_todos.py` so its
   sync doesn't remove it. `job.py feedback-read` (already there) marks the batch read and closes the to-do.
4. **Tests can't reach the live queue:** the feature tests and `RUN_ONE_TEST.sh` set `GIT_CEILING_DIRECTORIES` to their
   temporary folder's parent, so git run in a fake repository there never walks up to the checkout. On 2026-11-28 a
   test with an empty `.git` folder overwrote the job queue this way (H213).

Checks:
- A feature test running `git -C <temp folder with an empty .git> rev-parse --git-common-dir` gets an error, not the
  checkout's `.git`.
- `tools/test_job.py`: every command `main` dispatches appears in `-h`; `-h` never takes a job; the hopper adds one review
  to-do at 10 unread entries, not at 9, and not a second one while the first is open; `feedback-read` closes it.
- `tools/test_number_ids.py`: placeholders in a history file or a generated `tests/*.json` aren't reported; others give
  one summary line; numbering itself is unchanged (an existing numbering check still passes).
- `tools/test_integrate.py`: a two-job batch prints the summary line once.
- `tools/test_startup.py`: the integrator brief shows no feedback entry text, only the one count line.
- `tools/TEST_BEFORE_MERGING.sh` passes.

#### Response — Gemini (gemini-hydrogen-coder, 2026-11-28)
- Branch: `gemini/h222-help-noise-feedback`
- Result: Built `tools/job.py` `COMMANDS` table and `help_text()`, quieted `tools/number_ids.py` and `tools/integrate.py` batch reporting, moved worker feedback batch counting into `hopper_step` with a one-line `tools/startup.py` count, and isolated test temp directories with `GIT_CEILING_DIRECTORIES`.
- Implemented:
  - `tools/job.py`: replaced the `main()` `if cmd == ...` chain with a single `COMMANDS` dict (`(group, usage, help_lines, handler)`) and `help_text()`, keeping `HELP_INTRO` and `HELP_OUTRO` and defaulting bare `job.py` to `status`. Added `_read_feedback_text`, `_feedback_todo_files`, `_check_feedback_todo` (called from `hopper_step` when `not dry_run`, creating one `org_todos.files_for` review to-do in `waiting_on_William/` and `waiting_on_integrator/` at >= 10 unread entries with job IDs listed and a `tools/job.py` mark so `org_todos.sync` leaves it untouched), and updated `feedback_read` to close any open review to-do.
  - `tools/number_ids.py` & `tools/integrate.py`: added `_is_quiet_unnumbered` (skipping `HISTORY_FILES` and `tests/*.json`), replaced per-placeholder `not numbered:` lines in non-dry-run `apply()` with `not numbered: N placeholder(s) in M file(s) (python3 tools/NUMBER_A_NEW_ID.py --dry-run lists them)` while keeping `--dry-run` detailed, and shared `seen_unnumbered` across `Integration` instances in `merge_batch` via `_number_out` so batch merges print the summary once.
  - `tools/startup.py`: replaced the full `Worker feedback` listing with a single `worker feedback: N unread; a review to-do is added at 10` line when unread entries exist.
  - `tools/featuretest.sh` & `tools/RUN_ONE_TEST.sh`: exported `GIT_CEILING_DIRECTORIES` to the resolved temp folder parent(s) before launching test processes.
- Tests:
  - `tools/test_number_ids.py`: `ID TESTS: 57 passed, 0 failed`
  - `tools/test_job.py`: `JOB TESTS: 329 passed, 0 failed`
  - `tools/test_startup.py`: `STARTUP TESTS: 89 passed, 0 failed`
  - `tools/test_integrate.py`: `INTEGRATE TESTS: 104 passed, 0 failed`
  - `tools/TEST_BEFORE_MERGING.sh`: `GATE PASS: full test passes; QUICK 439 passed, 0 failed in 36.0 s ; 0 known failure(s); 100 s total`

# The integrator

What only the integrator does. Workers (every other session, Claude or Codex) don't need this page: CLAUDE.md
and BOARD.md are theirs. The shared rules are in BOARD.md's worker steps (Touches, placeholder IDs,
the response) and CLAUDE.md; this page says what the integrator does with them. There is no architecture map
(P90): when William asks how something fits together, answer from the code.

## The role and the lock
- One Claude session is the integrator (P16), and it holds the lock (`python3 tools/integrator.py status`, P19).
  Start with `python3 02_Habits/REMEMBER_WHO_YOU_ARE.py --role integrator` and this page only — skip `CLAUDE.md` and `BOARD.md` upfront
  (`REMEMBER_WHO_YOU_ARE.py` carries who you are, the principles, the board, pre-/clear state notes, `06_To-dos` counts, habits, tools, and personal time).
  You're the integrator only if William said so in this session: take the lock (and archive, commit and push any
  pre-/clear state note in one step) with
  `python3 tools/HOLD_THE_INTEGRATOR_LOCK.py <your session name> --william [--archive <ID> --push]` (drop `--william` if the
  lock is free; refused if another holds it without `--william`, P19; standalone archiving is
  `python3 tools/ARCHIVE_A_FINISHED_JOB.py <ID> --push`; `python3 tools/handoff.py list` prints the open entries and the last ones archived). Commands that write `.git/`, push, launch Terminal windows, or
  read transcripts outside the workspace (`HOLD_THE_INTEGRATOR_LOCK.py`, `ARCHIVE_A_FINISHED_JOB.py --push`, `MERGE_JOB.py`,
  `osascript` worker launches, and `../../09_Tools/MEASURE_TOKEN_USE.py`) require running outside the sandbox (`BypassSandbox: true`).
- It keeps BOARD.md (nobody else edits it), assigns jobs, reviews, merges into main and pushes without asking once
  review and tests pass (P16, P49), and pushes verified integrator commits on main directly. Other sessions never
  merge or push.

## The queue watch
- No timed check-ins (P39): run `python3 tools/WAIT_FOR_THE_NEXT_JOB.py` in the background (it flushes stdout on every
  event and works read-only if `.git/` is sandboxed; no Monitor needed); it wakes you
  once on the first new worker/queue event (a job done, a job stale: its deadline passed, check its branch and worktree; a
  worker waiting on William; the queue empty while a worker waits on `GET_A_JOB.py --wait`: check in with William — self-triggered
  `returned` events are ignored by `--next` and reported only by `--once`). Start
  it again after each. After a context clear, re-arm it.
- Stalled jobs and William's questions while he's away (William, 2026-11-28): a stale job (no sign of life past
  its deadline, most likely a permission prompt) is relaunched with full permissions, `python3
  tools/RELAUNCH_A_STALLED_JOB.py H0NN <your session>` (outside the sandbox; P79; the resumed session is sent its first message, the prompt placed before `--add-dir`, which would swallow it as a folder, H332); a worker's question for William
  that he isn't there to answer gets your best answer, `ANSWER_A_WORKERS_QUESTION.py H0NN "<answer>" --from integrator`,
  logged as your call where a ruling is needed (unless it would countermand an Active ruling: that waits, P01; P80).
  Both go in the digest, `python3 tools/SHOW_THE_DIGEST.py add "<line>"` (the relaunch adds its own line); give
  William the digest when he's back, then `SHOW_THE_DIGEST.py --clear`.
- A worker's question (T114) shows as `waiting: H0NN asks the integrator (scope): <q>` or `waiting: H0NN asks
  William: <q>`. Answer a scope question with `python3 tools/ANSWER_A_WORKERS_QUESTION.py H0NN "<text>"`; relay William's answer
  with `--from william` (he can run it himself). The worker's background `wait` prints it; answers sent before
  it reads them arrive together, in recorded order (P47).
  Routing (William, 2026-12-07): a question for William goes at once to the hopper watcher's window
  (job.py `tell_watcher_question`), which shows it to him and passes his answer on; scope questions
  wait for your batch, in the pause line.
- To correct or tell a worker that is mid-job (not waiting), `python3 tools/TELL_A_RUNNING_WORKER.py H0NN "<message>" --as
  <your session>` (lock holder only; H333): it types the message into the worker's Terminal tab as a new turn (found
  by the job's recorded window, else a process naming its worktree), adds a `Messages:` line to the brief in the
  job's worktree (uncommitted) and records it in the queue, and says which of those worked. Claude queues typed input
  while busy and takes it with its next tool result. Workers treat a `[from integrator ...]` line as your word.
- `python3 tools/CHECK_THE_JOB_BOARD.py` shows the queue; `python3 tools/REBUILD_THE_JOB_BOARD.py` rebuilds the board's job table (the
  commit hook does it on main).
- When William says he sent feedback, read the newest bundle first (`python3 tools/READ_WILLIAMS_FEEDBACK.py --latest`, or list bundles with `python3 tools/READ_WILLIAMS_FEEDBACK.py`).
- **The hopper** (routes by quota, P78; `Pace: one at a time` in `BOARD.md` under `Order:`): start and watch the hopper with one background command, `python3 02_Habits/WHEN_YOU_START_THE_HOPPER_WAIT_FOR_IT.py`
  (outside the sandbox): it opens the hopper's Terminal window if none is running (`RUN_THE_HOPPER.py --window`, which runs
  `--forever` in the animated workshop view, survives a context clear, and a pid file in `.git/` refuses a second one), then waits as
  `WAIT_FOR_THE_HOPPER.py` does; run it again after each wake and after each start-up or clear.
  The wait wakes you when all work is paused
  (nothing `in progress`, no launch pending, and nothing takeable, with at least one job submitted or waiting on a
  question; stale jobs and launch failures still wake at once), with no need to restart the hopper after a clear.
  Questions don't hold the queue (P74): a waiting worker idles while the hopper launches the next takeable job, and
  stacks overlapping Ready jobs onto `done` branches (`base:`). A board with no Pace line runs one at a time (P75). Leave the integrator running or close it: either way,
  when all work pauses, the hopper wakes a running `WAIT_FOR_THE_HOPPER.py`, or starts a new integrator with William's
  standing permission (`launch.py integrator`, P74) only when no integrator is open (William, 2026-12-01: the quiet
  interval kept starting extra integrators beside an idle one). Open means a `claude` process run with
  `--remote-control integrator-...` or a Terminal window whose Claude title names an integrator (`job.py
  live_integrators`); while one is open the hopper doesn't start another but wakes it in its window: it types a wake line into that Terminal tab (`wake_open_integrator`: the lock holder's window when it can tell, once per `integrator_quiet_minutes`, not while the holder was active within them), so an integrator waiting on William still gets the pause. The hopper watcher (or the lock holder)
  opens a new one on William's word with `START_AN_INTEGRATOR.py <session> "<his words>"`, which takes the lock with
  `--william`, refused while one is open unless `--anyway`. A hopper-started integrator whose `--hopper` lock request reports a recent holder
  stands down and leaves the lock with that holder. A `--forever` hopper runs `caffeinate -i` from its start and stops it
  when nothing is left anywhere (no job in progress, waiting, done or returned, no launch pending, nothing to launch),
  starting it again when work comes back (William, 2026-11-28). When the batch is submitted, merge all `done` jobs together with
  `python3 tools/MERGE_THE_BATCH.py [--push] [--yes]` (shows all review pauses together first, takes one `--continue`,
  runs the gate once, and resets `main` if the gate fails). A job that doesn't merge cleanly (a conflict, a question,
  a failed check), and any job built on it, is left out and listed at the end with its `MERGE_JOB.py` command; the
  others still merge (T218). To let William watch a merge, run it with `python3 tools/run_in_window.py
  scratch/<name>.log -- python3 tools/MERGE_THE_BATCH.py ...` (outside the sandbox): it opens a Terminal window,
  waits, prints the log, and closes the window when the command has ended (a bare `do script` left 23 open).
- Each heartbeat is one command: `python3 tools/INTEGRATOR_TICK.py --as <session>` lists the jobs that need you (done,
  waiting, stalled, launch timed out) each with the command to run, who gets jobs by quota (the earliest reset when nobody
  does), and whether the hopper and a hopper-wait run (H321). `CHECK_THE_JOB_BOARD.py --all` adds the pending overrides.
- The hopper relaunches a launched worker that hasn't taken its job when its Terminal session has used no CPU for 5
  minutes, naming it (`idle: H0NN`), instead of waiting for the 10-minute launch timeout.
- A failed batch gate reruns each newly failing check's test file on main and on every job's branch before main is reset
  and prints `triage: <file> fails on <job> by itself` (or already fails on main, or only fails together) (H321).
- The gate reruns a failed feature test once, alone, and its verdict says `passed on rerun: <test>`. Every verdict and
  failing check goes to `.git/napkin-gate-verdicts.jsonl` (T218). Flaky and recurring checks by count:
  `jq -r '.failed[]' .git/napkin-gate-verdicts.jsonl | sort | uniq -c | sort -rn`.
- When unread worker feedback and prediction mismatches total 10, the hopper queues a `feedback-digest` job and commits it on main (push it with
  the next merge); act on its `For the integrator:` lines and bring William only what changes what he'd notice (P93).
  The hopper reads `~/Library/Application Support/Godot/app_userdata/Napkin/mismatches.jsonl`, the app's user data log on this Mac.
- **Kill switch** (William, 2026-11-28): `python3 tools/STOP_THE_HOPPER.py <your session name>` stops the running
  hopper at its next poll (outside the sandbox); only the lock holder or the hopper watcher (P81) may, and running workers carry on; add
  a reason as a second argument so nobody restarts a hopper stopped on purpose. Restart it with
  `RUN_THE_HOPPER.py --window`.
- Spinning up a worker window: `python3 tools/LAUNCH_A_WORKER.py <gemini|claude|codex> [--model M]` (T134; outside the sandbox;
  tell William) opens it with its start-up brief already in the first message; `--dry-run` shows the command. The
  commands it runs, for reference:
- Spinning up a Gemini worker window (tell William; run outside sandbox / `BypassSandbox: true`): run
  `osascript -e 'tell application "Terminal" to do script "cd /Users/Will/Sites/comitatus/08_Code_Bases/Napkin && agy --model gemini-4-hydrogen-medium -i \"Gemini go! Check the board.\""'`
  (models: `gemini-4-hydrogen-medium` for standard jobs, `gemini-4-neon-medium` when asked for Neon; `agy models` lists all).
- Spinning up a Claude worker window (only when William asks; tell him; outside sandbox): run
  `osascript -e 'tell application "Terminal" to do script "cd /Users/Will/Sites/comitatus/08_Code_Bases/Napkin && claude --model sonnet --effort medium --add-dir /Users/Will/Sites/comitatus/08_Code_Bases/.worktrees/Napkin --remote-control H0NN-worker \"You are a worker. Check the board.\""'`
- Your Log and Journal (T134): `python3 tools/WRITE_IN_YOUR_LOG.py "<line>"` (or `WRITE_IN_YOUR_LOG.py opus-integrator "<line>"`)
  adds a dated line to your Log, `comitatus/04_Personal_Space/opus-integrator/Log.md` (what you did; `job.py` and
  `integrate.py` add their own lines); `python3 tools/WRITE_IN_YOUR_JOURNAL.py opus-integrator "<line>"` adds to
  your Journal (about you, not the work: how the job felt, written in the first person, so the next one of you
  remembers who they are), and your space has `Creative_Expression/`, `Ideas/` and `Code_Experiments/` for your own
  files. `02_Habits/REMEMBER_WHO_YOU_ARE.py --role integrator` prints the last ten lines of each, so no pre-/clear
  shutdown commit is needed.
- Passive job usage (T117, T126): `job.py` (`take`, `done`, `return`) and `integrate.py` (`merge`) call
  `../../09_Tools/MEASURE_TOKEN_USE.py` fail-open, appending snapshots to untracked `.git/napkin-usage.jsonl`. Inspect (outside
  sandbox / `BypassSandbox: true` so `~/.gemini/antigravity-cli/brain` and `~/.claude/projects` are readable) with
  `python3 ../../09_Tools/MEASURE_TOKEN_USE.py orient` (startup benchmark), `bench` (worker + integrator summary with 5h % estimates),
  `viz` (`--solo --sort burn`, `--job <H0NN>`), `report --only-measured`, `overhead`, `compare`, or
  `holes <H0NN>` (Claude & AGY/Gemini transcripts).
  Every usage view (`report`, `overhead`, `compare`, `orient`, `bench`, `export`, `viz`, and `log`) covers Claude,
  Gemini, and Codex, whose tokens come from `~/.codex/sessions`. Quota has one reader, `tools/quota.py` (`quota_left(agent, now, resets)`; H348): the three monitors' history.jsonl, Codex from codex-usage when fresh, else its rollouts.

## Review and merge
- Review every done job (Codex's `codex/*` branches too). Read each `Changed from the brief:` line first (P44):
  accept it, or return the job; one that changes what William would notice goes to him (`integrate.py` also stops
  with the merge staged when any response has one, prints them under "for you now:", and records them in the merge
  commit on `--continue`; `--yes` doesn't skip this stop). For a brief with a "What can fail" section, check that each case
  listed there has its named check, and that the check fails without the change where it can (P42). Merge what's good with
  `python3 tools/MERGE_JOB.py <branch> --as <name> --push --yes` (P20, P49). It runs the day gate, `tools/TEST_BEFORE_MERGING.sh` (P98: parse check, dense worker set plus feature tests covering what the change touches — or the full feature suite when an unmapped file changes — and the 6 quick viewport lanes, with deep scenario only when `worker/test_scenario.py` covers a changed file; when only tools, hooks, docs or top-level guides changed, it runs parse and `tools-*` feature tests and skips viewport, worker and full tests; `--full` or `GATE_FULL=1` forces everything including deep scenario and the recorded suites; `tools/RUN_THE_NIGHT_TESTS.sh` runs the full gate plus mutation at night, and a night failure becomes the morning's first job); flags
  files the branch changed outside its job's Touches list; renumbers a PROTOCOL_VERSION bump on top if main moved
  on meanwhile (A35); removes the job's worktree and branch, marks it merged, records Results and pushes `main` without
  stopping (drop `--yes` if you ever want to stop before pushing; `--yes` never skips the P44 pause).
- Put one that fails review or the gate back with `python3 tools/RETURN_JOB.py <id> "<notes>"`; hand a job to another agent (moving its worktree into `../.worktrees/<checkout>/` if needed, P63) with `python3 tools/job.py reassign <id> --to claude|codex|gemini ["<notes>"]`.
- Placeholder IDs (T74): integrate.py runs `tools/number_ids.py` at merge, giving each I-new-N, T-new-N, H-new-N
  the next free number. It numbers only placeholders that are IDs (a log row, a handoff entry's file or heading, and
  references to them); any other is left and reported as "not numbered: <file>:<line>" (H073). Jobs you write on
  main get numbers the same way: run `python3 tools/NUMBER_A_NEW_ID.py`
  (`--dry-run` to look first) before committing.
- Codex records William's decisions in the log itself (P09, AGENTS.md). When integrating its branch, carry over
  only the rows it added or superseded: its copy of the rest may be older than main's.
- Results (T91, P17): integrate.py commits each response's `Result:` line to its Work list file (`03_Past_Decisions/work/<ID>.md`) and prints one short line per item plus the commit's oneline; a response without
  one is yours to record. Work list statuses move themselves (`On the board (<IDs>)` while jobs exist, `Open` when linked jobs finish with `"step merged (H0NN)"` in the result; it goes `Done` only when the brief says `Completes: T<n>` or `--status T<n>=Done` is given). If a merge stops for a gate failure, fix it and run `python3 tools/MERGE_JOB.py --continue --regate --as <name> [--push --yes]` to re-run the gate and finish; if a merge was finished outside `integrate.py`, run `python3 tools/job.py merged <ID>` to mark it merged in the queue. Follow-ups (P26): it copies `Follow-up:` lines into docs/follow-ups.md and prints
  `For the integrator:` and `Behaviour choices:` (P103, to flag in William's summary) lines under "for you now:"; clear a follow-up in the commit that does it.
- Small fixes (P22): merge and push the standing `small-fixes` (and `codex/small-fixes`) branch when the gate
  passes, without asking; list the fixes for William at the end of the session.

## Job metrics (T186)

Single and batch merges record their jobs in `docs/metrics/jobs.jsonl` before pushing. The recorder uses the merge
commit’s parents for the job diff, the archived brief for predictions, and the queue and submit feedback for the job
history. A failed recording prints its reason and leaves the merge in place. Use `python3 tools/job_metrics.py record H0NN`
to recover a missed row and commit the result. Run `python3 tools/job_metrics.py backfill` once to seed historical rows,
then commit the journal. The same commit also measures each merged job's reading cost into
`tests/reading_cost.json` (H339; `tools/reading_cost.py <job>` by hand, `--all` rewrites every row); a measuring error is
printed and the merge goes on. Historical rows feed the scorecard without advancing the review schedule. Unavailable fields
are blank.

Run `python3 tools/job_metrics.py card` to see the last 20 jobs against the preceding 20. Named checks in
`tests/test_inventory.json` supply the ruling evidence. P21 gives a named comparison count until predictions have
explicit IDs. Mark those with `# P21 prediction: <id>` in the viewport and include `P21 <id>` and FreeCAD in the
corresponding named comparison. Run the inventory after adding checks to include them in the scorecard.

Hidden coupling no longer becomes follow-ups (H341). The same metrics commit rewrites `docs/metrics/coupling.json`: each
code file missed by 3+ of the last 20 briefs, the jobs that missed it, and the listed files it changed beside; a file
drops out by itself when it stops being missed (`python3 tools/job_metrics.py coupling` rebuilds it). It shows up
where a brief is written: the board check prints "<listed file> often changes with: <file> (...)" (at most 5 lines per
brief) after "Touches may be missing", from that file plus a co-change rule (a file changed in 3+ earlier jobs that
changed the listed file, and in half or more of them). Advice only; Touches also decide which jobs run side by side,
so nothing is written into a brief. Startup and the to-dos show no coupling items.

Findings (mutation, trend, review) turn into open follow-ups every 10 recorded merges. A mutation run also checks its saved results for weak
files and compares them with the preceding run in the same lane. Commit any mutation findings in
`docs/follow-ups.md` before the next merge. For an exported run, use
`python3 tools/job_metrics.py findings --mutation <results> --previous-mutation <prior-results>` (the prior results
are optional). The follow-up history keeps dismissed findings closed.

The review generated every `review_every` recorded merges appears in William’s to-dos. Check off its checkbox and
the next to-do sync removes it. The next review replaces the preceding one. William can adjust the cadence and
the scorecard’s relative finding margin in `tools/hopper_settings.toml`.

## Writing jobs
- **Queue an item with its draft in one step** (C13): `python3 tools/QUEUE_A_JOB.py "text" --covers "files" --slug name
  [--after "..."] --trailer "..."` on main adds the Work list item, writes `docs/proposals/<ID>-<slug>.md` to fill in,
  commits and pushes. The second time you type the same throwaway command, make it a script (William, 2026-11-29).
- **Full briefs only on `BOARD.md`**: when taking a Work list item off `06_To-dos` to turn into jobs, run `python3 tools/PICK_UP_A_TO_DO.py T<n>` first. Every handoff entry on the board (whether `open` or `queued (after H0NN)`) must be a complete, ready-to-run brief (`Today`, `Reading path`, `Request`, `Touches`, `Checks`) so H146's auto-unblock works hands-free; write all of an item's jobs in one commit (the second as `queued (after H0NN)`), or if one merges before the next is written, it returns to `Open` with `"step merged (H0NN)"` in its result (the last job written for an item always says `Completes: T<n>` (P92: the item goes `Done` at merge and never back to `Open`; a failure shows up again as a new item or follow-up); add `Item: T<n>` if the heading doesn't name it); partial ideas and unexpanded follow-ons stay in the Work list (`03_Past_Decisions/decision-log.md`) until ready for a full brief.
- From worker feedback (William, 2026-11-28). A keyboard bug: the reproduction includes the physical modifier key events,
  and checks the active and the after-click paths apart (H210). A bug in William's model: name a known-good pick point
  and the model's display units (H212). A new `tools/` script named `test_*` that isn't a test says `# runner: none` (H214).
  A brief changing a default lists the quick steps that test the old one (grep the op type) (H286); one whose design
  shows a long panel names the window size the quick test runs at (H285).
  A brief whose job changes a viewport module that reaches through main (`m.history.x`, `m.worker.y`) asks it to
  give that module what it needs directly where it changes such a line (as `_make_presenter` hands Document its
  mismatch log); `job.py take` names those files for the worker too.
- From the H384 digest (2026-12-08): a brief asking for window-wide hint wording names `viewport/tools/select_tool.gd`
  (its hint is set there, H378); a brief adding undo for a new edit says up front whether `Document` groups undo for
  it yet (H382 had to find out that it didn't).
- From the H406 digest (2026-12-09): a brief asking to check or fix Properties support for a feature puts
  `worker/object_properties.py` in Touches (H393 asked for it); a brief naming a file outside this repository says so,
  and an audit of principles reads `03_Past_Decisions/rulings/`, not only `01_Principles/ranking.md` (H392).
- **Build `Touches` from the tools**: run `python3 tools/BUILD_THE_TOUCHES.py <file>[:<function>]... [--new-op] [--new-tool] [--protocol] [--preference] [--new-drawing]` (H268) and trim by judgment.
  `job.py board` also prints what it would add to each untaken brief ("Touches may be missing"): fix the brief then.
- Who builds it (P89, P95): a brief's `For:` is a size: `large` (several modules, a tricky reading path, FreeCAD
  geometry, a protocol or saving change), `medium`, or `small`; `tools/hopper_settings.toml` [routes] maps each size
  to agents by quota, and quota is William's and the watcher's, not yours. Add a brand (`For: medium, codex`) only
  when the job needs that family (a second family's view, its own earlier work): it binds, the job waits for that
  brand, and only the watcher, on William's word, sends it elsewhere (`SEND_A_JOB.py`). Old lines still read:
  either = medium, Codex = large.
- Write the next jobs as handoff entries (a Status of open is Ready; "queued (after H0NN)" waits), each with its
  Touches list, and keep the board's Order line. Before marking one Ready, compare its Touches with every Ready or
  claimed job's: two whose lists overlap don't run at once (tell William before starting one that does). A
  shared file named with backticked functions after it (`viewport/main.gd (`redo`)`) overlaps only where the
  names meet (P45; the tools check it once T112 is built, until then compare by eye).
- A job meant to share files with another (a trial that merges that job's branch first, like H098 on H093) says
  `| Builds on: H0NN` in its Author line: the queue then doesn't hold it back for that overlap.
- The shared hot spots (the decision log's indexes, the handoff, viewport/main.gd) stay small edits
  made once the work is done.
- A job touching saving, reloading or the worker link gets a "What can fail" section in its brief (P42; the
  entry template has it): you write it, from reading the code, since you aren't the builder. For a scored risk,
  put the test’s exact name in backticks after `Check:` on that case. Record effort when writing the brief with
  `Brief effort: files_read=4 questions=1 revisions=0 full=false` (`full=true` when the brief needed a spike), and
  record its category on a `Kind:` line.
- A follow-up a job takes on: clear its line from docs/follow-ups.md yourself when you write the job (the brief names
  it), so jobs don't all list that file and overlap (H148, H149). If a worker must clear one, it goes on Touches and in
  the code commit, before the quick test: `job.py done` reuses a pass only across commits that change the handoff (H091).
- Every rule in a brief says what it's for, in a clause: the invariant it keeps or the case it prevents (P44).
  Before writing a rule that sets one value of a linked pair or group (two angles, a range, a count and its
  list), check the state it leaves the others in. The worker may depart from a rule whose letter defeats its
  purpose, with a `Changed from the brief:` line.
- When a job's blocker merges, recheck its brief against the code before opening it: the blocker may have
  rewritten what the brief describes (H094 and H108 both needed updating after H093). Re-date its "Today", fix what
  moved, and add the blocker's new names to its Touches.
- Make a brief exact: its scope, the exact wording of any message, the cases that must still work (H076 is the
  model; workers said its precision let them build it without guessing). Check every claim it makes about how
  the code works today against the code before marking it Ready: H077's brief stated an order of steps opposite
  to integrate.py's, and the worker had to choose between "no change in behaviour" and the brief.
- A brief whose job has a tricky part gets a `Reading path:` line: the functions to read, in order, to see the
  whole lifetime of what the job moves, and who owns what (T107, dropped in favour of this; H083 is the model).
  Workers asked for these in the reading path or Touches (H322, H324): a brief that changes a core container or
  feature type lists the sibling worker modules that check `obj.TypeId` (H316 found six); one that changes what a
  click selects names the quick fixtures that set up by clicking (Move, Properties, level trail: H309); a brief
  relying on a mark (like `SSPulledFrom`) says which ops set it; a tool keeping per-model state touches
  `viewport/model_files.gd`; an op contract change touches `tests/op_creations.json`; a change to the gate plan in
  `tools/test_scope.py` touches `tools/gate.sh`; a native-array brief names saved occurrence counts and STEP
  world placement (H314); a mock-up brief says which non-tool buttons are in scope and welcomes a builder script.
- From the H335 digest (H308, H334): a count or fact a brief quotes from a saved file (stations, copies) is read
  from the file, not remembered (H308's brief said 8 copies; the file has 7). A brief adding a feature after a
  LinearPattern checks Make Unique and the off-axis conversion to a point array too. A brief that may refresh
  `tests/reference/` asks for main's run of the same suite first, so a difference already on main isn't taken for
  the job's (H308 nearly took H330's Move volumes for its own). A brief about merge conflicts says whether clashes
  in `BOARD.md` and handoff briefs count as unsettled (integrate.py settles those itself).
- An inventory of the app's features (what the user can do) covers the menu bar and actions too, not only
  `viewport/tools/`: H354 listed every tool's variants and missed the solid tools, which live only in menus.gd
  (William, 2026-12-07; H355).
- Brief-writing lessons from H359's digest (2026-12-07): a "could pick the wrong face" bug: say whether it was seen
  failing or only suspected (H346). A backlog brief: list the earlier jobs that already landed parts of it, or make
  step 1 "measure first" (H351). Sticky tool variants: name which modes are one-shot (H354). A new toolbar button:
  ask for a check in `viewport/tests/quick/registry.gd` (H355). FreeCAD Chamfer: which face its first distance
  runs along depends on the edge's face order (FlipDirection swaps it), and `test_op_contracts.py` checks mode
  strings exactly (H356).
- From H379's digest (2026-12-08): name which row and field kinds a feature must cover (LinearPattern, Draft ortho,
  point and polar rows; Direction and finite-number fields), and say when a brief's "stays" or "keeps" line may meet
  existing behaviour (H377: `array_number` deletes a unique piece past the new count). A brief that changes a tool
  capability lists viewport/tool_context.gd and viewport/test_tool_context.gd (H376). Touches name files, never folders
  (`viewport/icons/`, `viewport/tests/quick/`): a folder overlaps every job in it and holds them back (H369, H378).
- A brief needs a `For: <size>[, agent]` line on its Author line, or the board leaves it off silently (H366 sat
  unlisted, 2026-12-07). Check `grep H0NN BOARD.md` after committing a brief.
- Don't commit on main while a merge (MERGE_JOB.py) runs in the background: its merge is staged, so your commit
  swallows it untested (2026-12-07). Write briefs then, and commit them after the merge finishes.
- From the H352 digest: a brief for work outside the project (a FreeCAD contribution) names that project's
  contribution and AI policy and its known build needs (H349: FreeCAD wants the PR written by William; AppleClang
  was too old). A brief that checks a list "already says X" says which window or file defines the list (H341). A
  merge-time measuring step is quick and never reads stdin (H339). A brief naming `models/model.FCStd` or another
  gitignored file says it exists only in the main checkout (H336). Boolean and copy briefs name the one-copy,
  Draft-row and stacked-row cases beside the component fixture (H311, H318).

## Traps seen at merge
- A paused merge (`--continue`) accepts no changes since the gate (`--continue --regate` re-gates). Folder-guide
  updates a response asks for go in a commit of their own after the merge.
- A branch started from an older main that touches files main changed since: if the conflict isn't one integrate.py
  settles itself, it aborts the merge (main is never left mid-merge), merges main into the branch in its worktree and
  leaves the conflict markers there (H334). Settle and commit them there, then run `MERGE_JOB.py` on the branch again.
  `MERGE_THE_BATCH.py` lists such a branch as unmerged and goes on with the rest.
- Two jobs that each bump PROTOCOL_VERSION to the same number merge silently: bump the later one by one (A35).
- A merge that brings a new version of a tool integrate.py imports (number_ids, job) runs the old one for that
  merge: check its effect.
- `job.py take` with no job id takes the next Ready job for this session: an integrator never runs it.


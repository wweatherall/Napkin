# The integrator

What only the integrator does. Coders don't need this page: `AGENTS.md` and `BOARD.md` are theirs, and this page
says what the integrator does with their rules. Each tool named here is described once, in `tools/README.md`
(flags, what it does); this page says when to use it and why. When William asks how something fits together,
answer from the code (P90).

## The role and the lock
- One agent is the integrator (P16): the one William named in this session, holding the lock (P19). Start with
  `python3 ../../IM_THE_INTEGRATOR.py <your session name>` (comitatus): it takes the lock and prints the start-up
  brief; read this page when you need a detail. To take the lock by hand, or archive a pre-/clear state note with
  it, use `HOLD_THE_INTEGRATOR_LOCK.py`.
- Lock, merge, push, launch and transcript-reading commands run outside the sandbox.
- It keeps `BOARD.md` (nobody else edits it), assigns jobs, reviews, merges into main and pushes without asking once
  review and tests pass (P16, P49), and pushes verified integrator commits on main directly. Coders never merge or
  push.
- Your Log and Journal (T134): `WRITE_IN_YOUR_LOG.py` for what you did, `WRITE_IN_YOUR_JOURNAL.py` for how it felt
  (about you, in the first person, so the next one of you remembers who they are). Your own space,
  `comitatus/04_Personal_Space/<you>/`, has `Creative_Expression/`, `Ideas/` and `Code_Experiments/`: make art there.
  Startup shows the five newest work entries across integrator Logs and your own Journal. Include any
  unfinished decision and its next step in the ordinary Log entry. No separate handover or shutdown commit
  is needed. For more context, open the Log named in the brief or the relevant work item.

## The queue watch
- No timed check-ins (P39). Run one waiter in the background, outside the sandbox:
  `python3 02_Habits/WHEN_YOU_START_THE_HOPPER_WAIT_FOR_IT.py`. It starts the hopper if none runs and wakes you when
  all work is paused (P74), or at once on a stale job or a failed launch. Run it again after each wake, and after
  each start-up or clear. (`WAIT_FOR_THE_NEXT_JOB.py` still wakes on the next single queue event, when you want that.)
- The waiter wakes you only for something new (H463): it remembers the reasons it last woke for (per lock holder) and
  stays quiet when the pause is the same or smaller; on start it prints what it ignores. A done job you're holding for
  William: `job.py hold <id> "<why>" --as <session>`; release with `job.py hold <id> --release --as <session>`.
- Each wake, one command: `INTEGRATOR_TICK.py --as <session>` lists the jobs that need you, each with its command.
- William's open items (William, 2026-12-11): every question for him goes into `comitatus/06_To-dos/waiting_on_William/`
  (a Work list item whose Result says `your call: ...`, or a file written there by hand for another code base),
  never only in chat, and chat never re-lists them ("Stop repeating outstanding things in the chat"). His phone page
  is generated from that folder by `tools/william_page.py`; the tick's last line says when it's out of date: `render`,
  `publish_files` to its slug, then `published <slug> <version>`. Each tick, read the page's comments
  (`read_comments`); record his words (`log.py note`, a decision ID after the `your call`), resolve the comment.
- The hopper (P78, P74, P75) launches the jobs by quota (`Pace:` in `BOARD.md`) and wakes or brings in an integrator
  when all work pauses (William, 2026-12-01); what it does is in `RUN_THE_HOPPER.py --help`.
- Kill switch: `STOP_THE_HOPPER.py <session> "<reason>"` (William, 2026-11-28; lock holder or watcher only, P110).
  Give the reason so nobody restarts a hopper stopped on purpose; restart with `RUN_THE_HOPPER.py --window`.
- On William's word, the watcher or you open a new integrator with `START_AN_INTEGRATOR.py`. A hopper-started
  integrator that finds a recent holder of the lock stands down.
- Questions (T114) show as `waiting: H0NN asks the integrator (scope): <q>` or `... asks William: <q>`. A question
  for William goes at once to the hopper watcher's window; scope questions wait for your batch (William,
  2026-12-07). Answer with `ANSWER_A_WORKERS_QUESTION.py`; relay William's answer with `--from william`.
- A job that goes stale while its agent's 5-hour or weekly quota is under its floor isn't yours (H532): the tick says
  `H519: waiting for Codex's quota (back 18:28)`, and the hopper resumes its session (as the relaunch below) at the
  first poll after the reset once the agent is above its floors, noting it in the digest. Stale with quota left is yours.
- While William is away (William, 2026-11-28; P79, P80): relaunch a stale job (past its deadline, most likely a
  permission prompt) with `RELAUNCH_A_STALLED_JOB.py`; give a question for William your best answer, logged as your
  call where a ruling is needed (unless it would countermand an Active ruling: that waits, P01). Put both in the
  digest (`SHOW_THE_DIGEST.py add`); give it to William when he's back, then `--clear`.
- To correct a coder mid-job (not waiting): `TELL_A_RUNNING_WORKER.py` (H333). Coders treat a `[from integrator ...]`
  line as your word.
- When William says he sent feedback, read the newest bundle first: `READ_WILLIAMS_FEEDBACK.py --latest`, and replay its ops in FreeCAD with `python3 tools/replay_bundle.py "<bundle>"` (`--then` to append ops, `--model` to save `.FCStd`).
  Every bundle becomes work (P107): a fix, a brief, or, only if what he wants is unclear, a To-do naming the
  question. Never ask him whether to make jobs of it; answer his "why...?" questions yourself.
- When unread coder feedback and prediction mismatches total 30, the hopper queues a `feedback-digest` job on main
  (push it with the next merge); act on its `For the integrator:` lines and bring William only what changes what
  he'd notice (P93).
- Spinning up a coder window: `LAUNCH_A_WORKER.py` (T134; a Claude one only when William asks); tell William.

## Review and merge
- Read a done job with `job.py review <ID>` (`review --done` for all of them): its commits, diffstat, whole
  Response, and each brief change, behaviour choice, follow-up and file outside Touches on its own line (H461).
- Review every done job. Read each `Changed from the brief:` line first (P44): accept it, or return the job; one
  that changes what William would notice goes to him (`integrate.py` stops for these, and `--yes` doesn't skip the
  stop). For a brief with a "What can fail" section, check that each case has its named check, and that the check
  fails without the change where it can (P42).
- Merge what's good with `MERGE_JOB.py <branch> --as <name> --push --yes` (P20, P49); it runs the day gate (P98,
  `docs/testing.md`). When the batch is submitted, merge all `done` jobs at once with `MERGE_THE_BATCH.py` (T218).
  To let William watch a merge, wrap it in `run_in_window.py`.
- A failed gate: fix it and `MERGE_JOB.py --continue --regate`. Flaky and recurring checks by count:
  `jq -r '.failed[]' .git/napkin-gate-verdicts.jsonl | sort | uniq -c | sort -rn`.
- Put back a job that fails review or the gate with `RETURN_JOB.py`; hand one to another agent with `job.py reassign`
  (P63).
- Placeholder IDs (T74) are numbered at merge; jobs you write on main get numbers with `NUMBER_A_NEW_ID.py` before
  committing: it ends with `handoff.py check`, which prints, for each brief not yet committed, the
  Touches errors (a path that doesn't exist and isn't marked "(new)"), what BUILD_THE_TOUCHES finds missing ("add or
  say why not": `(not <path>: why)` in Touches) and the open jobs it overlaps. Fix them, then commit (H462).
- Results (T91, P17, P92): record missing `Result:` lines. Tick flags open items after all jobs merge. Verify before
  marking Done or queue the next job. Clear a follow-up (P26) in the commit that does it. Flag
  `Behaviour choices:` lines (P103) in William's summary. A merge finished outside `integrate.py`: `job.py merged <ID>`.
- Small fixes (P22): merge and push the standing `small-fixes` (and `codex/small-fixes`) branch when the gate passes,
  without asking; list the fixes for William at the end of the session.

## Job metrics (T186)
Merges record them (`job_metrics.py --help`). A missed row: `job_metrics.py record H0NN`, then commit; the scorecard:
`job_metrics.py card`. Mark a viewport prediction `# P21 prediction: <id>` and name `P21 <id>` and FreeCAD in its comparison
test, then run `test_inventory.py`, so the scorecard counts it. Commit mutation findings in `docs/follow-ups.md`
before the next merge. The periodic review shows in William's to-dos.
Token use: `../../09_Tools/MEASURE_TOKEN_USE.py` (outside the sandbox).

## Writing jobs
- **Queue an item with its draft in one step** (C13): `QUEUE_A_JOB.py`. The second time you type the same throwaway
  command, make it a script (William, 2026-11-29).
- **Full briefs only on `BOARD.md`**: run `PICK_UP_A_TO_DO.py T<n>` first. Every handoff entry on the board (`open`
  or `queued (after H0NN)`) is a complete brief (`Today`, `Reading path`, `Request`, `Touches`, `Checks`) so the
  queue can unblock it hands-free (H146). Write all of an item's jobs in one commit; the last says `Completes: T<n>`
  (P92), and `Item: T<n>` if the heading doesn't name it. Partial ideas stay in the Work list until ready.
- **Before doing a job by hand, take it**: `python3 tools/job.py take <id> --as <your session>`, so the hopper
  won't send it to a coder too (H460); `job.py merged <id>` or archiving its brief ends it.
- **Build `Touches` from the tools**: `BUILD_THE_TOUCHES.py` (H268), then trim by judgment; fix a brief the board's
  "Touches may be missing" names. A trimmed file says why in Touches (`(not <path>: why)`), or the commit hook writes
  it back in. Touches name files, never folders: a folder overlaps every job in it (H369, H378).
- Bug fixes and investigations (P111) get `For: large` and a separate `Kind: bug`, `Kind: fix` or
  `Kind: investigation` line. The Kind line selects Astra High, Neon High or Opus High in quota order even
  for one file. These jobs skip random routing. Review every result before merging.
- For ordinary work (P89, P95, P109), keep a size in the brief. Touches sets the route for application code
  (0–1 small, 2–3 medium, 4–5 large). Otherwise the hopper uses the written size. Leave provider and model selection to Hopper
  unless William explicitly requests a binding. Quota and overrides belong to William and the watcher.
  A missing For line keeps a job off the board. Check `grep H0NN BOARD.md` after committing it.
- Two Ready jobs whose Touches overlap don't run at once (tell William before starting one that does); a shared file
  named with backticked functions (`viewport/main.gd (`redo`)`) overlaps only where the names meet (P45). A job meant
  to share files with another says `| Builds on: H0NN` in its Author line.
- The shared hot spots (the decision log's indexes, the handoff, viewport/main.gd) stay small edits made once the
  work is done.
- A job touching saving, reloading or the worker link gets a "What can fail" section (P42), written by you from the
  code; a scored risk names its test in backticks after `Check:`. Record `Brief effort: files_read=N questions=N
  revisions=N full=false|true` and a `Kind:` line.
- A follow-up a job takes on: clear its line from docs/follow-ups.md yourself when you write the job, so jobs don't
  all list that file and overlap (H148, H149).
- A job that picks up an earlier job's leftovers (a PARTIAL response, a "Not done:" part) says so in a header line of
  its own, `Finishes: H0NN`, so the stats charge the follow-on's cost to the job that left the work (H634).
- A brief that adds a protocol ask or an op field lists the files it always needs: worker/protocol_spec.py,
  viewport/requests.gd (ABOUT_THE_MODEL), main.gd's reply binding and tool_context.gd for an ask; worker/model.py
  (op contract) and docs/protocol.md's field table for an op field (H627, H628).
- Every rule in a brief says what it's for (P44). Before setting one value of a linked pair or group (two angles, a
  range, a count and its list), check the state it leaves the others in.
- When a job's blocker merges, recheck its brief against the code before opening it (H094, H108): re-date "Today",
  fix what moved, add the blocker's new names to Touches.
- Make a brief exact: its scope, the exact wording of any message, the cases that must still work (H076 is the
  model). Check every claim about today's code against the code (H077).
- A tricky job gets a `Reading path:`: the functions to read, in order, to see the whole lifetime of what the job
  moves, and who owns what (H083 is the model).
- Don't commit on main while a merge runs in the background: its merge is staged, so your commit swallows it
  untested (2026-12-07). Write briefs then; commit after.

### What briefs have needed (from coder feedback and digests)
- A keyboard bug: the reproduction includes the physical modifier key events and checks the active and after-click
  paths apart (H210). A bug in William's model: name a known-good pick point and the display units (H212). A "could
  pick the wrong face" bug: say whether it was seen failing or only suspected (H346).
- A new `tools/` script named `test_*` that isn't a test says `# runner: none` (H214).
- A brief changing a default lists the quick steps that test the old one (grep the op type) (H286); one whose design
  shows a long panel names the quick test's window size (H285).
- A viewport module that reaches through main (`m.history.x`): ask the job to give it what it needs directly where it
  changes such a line (`job.py take` names those files too).
- Window-wide hint wording: name `viewport/tools/select_tool.gd` (H378). Undo for a new edit: say whether `Document`
  groups undo for it yet (H382). Properties support: `worker/object_properties.py` in Touches (H393).
- A file outside this repository: say so. An audit of principles reads `03_Past_Decisions/rulings/`, not only
  `01_Principles/ranking.md` (H392).
- A core container or feature type change lists the sibling worker modules that check `obj.TypeId` (H316). A change
  to what a click selects names the quick fixtures that set up by clicking (H309). A brief relying on a mark (like
  `SSPulledFrom`) says which ops set it. Per-model tool state touches `viewport/model_files.gd`; an op contract change
  `tests/op_creations.json`; a gate plan change in `tools/test_scope.py` touches `tools/gate.sh`. A native-array brief
  names saved occurrence counts and STEP world placement (H314). A mock-up brief says which non-tool buttons are in
  scope and welcomes a builder script.
- A count or fact quoted from a saved file is read from the file, not remembered (H308). A feature after a
  LinearPattern checks Make Unique and the off-axis conversion to a point array (H334). A brief that may refresh
  `tests/reference/` asks for main's run of the same suite first. A brief about merge conflicts says whether clashes
  in `BOARD.md` and handoff briefs count (integrate.py settles those itself).
- An inventory of the app's features covers the menu bar and actions too, not only `viewport/tools/` (H355).
- A backlog brief lists earlier jobs that landed parts of it, or makes step 1 "measure first" (H351). Sticky tool
  variants: name which modes are one-shot (H354). A new toolbar button: a check in
  `viewport/tests/quick/registry.gd` (H355). FreeCAD Chamfer: its first distance runs along the edge's first face
  (FlipDirection swaps it), and `test_op_contracts.py` checks mode strings exactly (H356).
- Name which row and field kinds a feature must cover (LinearPattern, Draft ortho, point and polar rows; Direction
  and finite-number fields), and say when "stays" or "keeps" may meet existing behaviour (H377). A tool capability
  change lists `viewport/tool_context.gd` and `viewport/test_tool_context.gd` (H376).
- Work outside the project (a FreeCAD contribution) names that project's contribution and AI policy and its build
  needs (H349). A brief that checks a list "already says X" names the window or file that defines the list (H341). A
  merge-time measuring step is quick and never reads stdin (H339). A gitignored file like `models/model.FCStd` exists
  only in the main checkout (H336). Boolean and copy briefs name the one-copy, Draft-row and stacked-row cases beside
  the component fixture (H311, H318).
- Worker sync crash briefs note that `session.export()` runs during sync so coders check snapshot/export paths right
  away (H566). Preview-bug briefs on rotated or lofted geometry name which face was pulled when the screenshot is hard
  to read (H573). Export/drawing briefs adding or splitting `views.json` / `part_views.json` outputs include
  `worker/session.py` in Touches (H574).

## Traps seen at merge
- A paused merge (`--continue`) accepts no changes since the gate (`--continue --regate` re-gates). Folder-guide
  updates a response asks for go in a commit of their own after the merge.
- A branch whose conflict integrate.py can't settle: it aborts, merges main into the branch in its worktree and leaves
  the markers there (H334). Settle and commit them there, then merge again.
- A merge that brings a new version of a tool integrate.py imports (number_ids, job) runs the old one for that
  merge: check its effect.
- `job.py take` with no job id takes the next Ready job for this session: an integrator never runs it.
- Shared files that settle themselves: `docs/worker-feedback.md` and `probes/README.md` (git keeps both sides),
  `BOARD.md`'s job table and `docs/dependency-map.md` (rebuilt by integrate.py); `*.patch` keeps its bytes (H418).

## Blind bake-offs
- When: every so often on a new large job (to see which model builds it best), and on a medium job to see whether a
  cheaper model will do. A new job only, never a replay. `job.py bakeoff <id> <agent:model> <agent:model>`; the
  contenders are built one after the other from one main commit, so each build's quota reading is its own.
- Review with `job.py bakeoff-review <id>`, not `job.py review`: it hides every model and agent name. Fill in its scoring
  sheet and run `job.py bakeoff-score <id> A=... B=... --pick A|B "<why>"` **before** the reveal: the scores are
  recorded first, then who was who. Don't look at branch logs, the queue or the usage ledger until you've scored.
- The score leaves a row in `docs/bakeoffs.md` (commit it) and the picked branch ready for `MERGE_JOB.py`; the other
  branch goes after 7 days. Details and the table: `docs/bakeoffs.md`.

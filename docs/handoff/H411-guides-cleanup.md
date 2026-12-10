### H411 — Guides cleanup: one copy of each rule, AGENTS.md shared, a testing manual, a shorter integrator.md

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: answered | For: medium
Kind: docs
Brief effort: files_read=8 questions=0 revisions=0 full=true

References: William's handwritten markup of the integrator round (2026-12-10; the marked PDF isn't in the repo, his
words are quoted below). C06 (one spot per idea), C03 (simplify), C07 (token efficiency), P104 (ask forgiveness, not
permission, on scope), P103 (behaviour choices). The integrator's start-up is now `comitatus/IM_THE_INTEGRATOR.py`
(outside this repo, don't edit it): it prints the habits, `tools/README.md`'s tool list and a short "job in short",
and points at `docs/integrator.md` for details.

Today (word counts): `CLAUDE.md` 1,607 (loaded by Claude in every session), `AGENTS.md` 425 (Codex), `GEMINI.md` 167
(Gemini: AGENTS.md plus differences), `docs/integrator.md` 4,750, `tools/README.md` 1,224. The same rules are written
in several of them; the tool list is described in both `tools/README.md` and `docs/integrator.md`.

Reading path: `CLAUDE.md` → `AGENTS.md` → `GEMINI.md` → `docs/integrator.md` → `tools/README.md` →
`worker/CLAUDE.md` (its head, to find where the FreeCAD version goes).

Touches: CLAUDE.md, AGENTS.md, GEMINI.md, docs/integrator.md, docs/testing.md (new), tools/README.md, worker/CLAUDE.md

Request (William's words in quotes; what each change is for in brackets):
1. **AGENTS.md holds what every agent shares** ("perhaps fold what we can into AGENTS.md"). [One copy for Claude, Codex
   and Gemini (C06).] Move the shared project guide into AGENTS.md: what Napkin is, the decision log, working with
   William, how it works, run, conventions. `CLAUDE.md` becomes `@AGENTS.md` (Claude Code imports it) plus only what
   is Claude's own, if anything; `GEMINI.md` stays AGENTS.md plus Gemini's differences. Folder guides
   (`worker/CLAUDE.md`, `viewport/CLAUDE.md`, `viewport/tools/CLAUDE.md`) stay as they are.
2. **Cut from the project guide**, as William marked it on CLAUDE.md:
   - the line about him: "Owner: William (teacher; shop and construction background). He thinks in systems and likes
     values he can tune." (crossed out);
   - "FreeCAD 1.1.4 is installed: don't work around bugs it no longer has" (struck out; "new line, but maybe not
     necessary in here"): keep the version, move it to `worker/CLAUDE.md`'s FreeCAD section;
   - "Nothing notifies either agent of the other's changes: when you leave Codex something, tell William" (struck);
   - "There is no architecture map to keep (P90): William asks the integrator, who answers from the code;
     `python3 tools/dependency_map.py callers <file:fn>` finds callers." (struck);
   - any rule a principle or ruling already states, written out again ("repeated?"): cite the ID instead.
3. **Words**: "worker" → "coder" for the role (he wrote "coder" over "worker" twice), and "the one Claude session" →
   "the one agent" ("agent" written over "Claude" in integrator.md). Prose only: flags, file and folder names, and code
   (`--role worker`, `worker/`, the FreeCAD worker process) stay; the FreeCAD `worker/` is a different thing.
4. **A testing manual, `docs/testing.md`** ("Maybe have a more summarized explanation of the tests"). [Agents read the
   mechanics only when they need them.] Move the Tests section of CLAUDE.md there, as it is or tighter. The project guide
   keeps two or three sentences: run `tools/TEST_YOUR_CODE_FAST.sh` after every change; a merge runs the tests covering
   what the job changed and the rest run at night (P98); everything else is in `docs/testing.md`. Every pointer to the
   old Tests section goes to the manual.
5. **`docs/integrator.md`, shorter and agent-neutral.**
   - "Some of this overlaps w/ the tool list; make sure there is only one copy and you can use it": `tools/README.md` is
     the one description of each tool (flags, what it does). integrator.md says when to use a tool and why, by name,
     without describing it again; move any detail only integrator.md has into `tools/README.md`.
   - The hopper paragraph: "there may be some room to make this tighter".
   - Delete the Codex bullet ("Codex records William's decisions in the log itself ... carry over only the rows it added
     or superseded"), struck out.
   - Job metrics (T186): "this explanation could be made shorter": keep what to run and when; drop how recording and
     recovery work inside.
   - The queue watch: the integrator now runs one waiter, `02_Habits/WHEN_YOU_START_THE_HOPPER_WAIT_FOR_IT.py`; say so
     and drop `WAIT_FOR_THE_NEXT_JOB.py` as a start-up step (the tool stays).
   - The start-up is `comitatus/IM_THE_INTEGRATOR.py <session>`; Log and Journal and the personal folders ("make sure
     you know where to make art") stay, shortly.
6. Keep every rule that is still in force: move or shorten, don't drop meaning. Anything you're unsure is still in
   force: keep it and say so in your response.

What can fail:
- A rule lost in the move. Check: for each removed sentence, say in the response where it now lives, or why it went
  (William's mark, or the ID that states it).
- Claude not loading AGENTS.md through `@AGENTS.md`. Check: `claude -p "What is the first heading of your project
  instructions?" --max-turns 1` run in the worktree names AGENTS.md's heading (or say why you couldn't run it).

Checks: `python3 tools/job.py test`; word counts before and after for each file in the response.

### Response — Claude (sonnet-coder, claude-spruce-1210-080120), 2026-12-10
Branch `claude/h411-guides-cleanup`, commit 1881100f.

Word counts, before → after: `CLAUDE.md` 1,604 → 1 (`@AGENTS.md`); `AGENTS.md` 460 → 977 (now the shared guide);
`GEMINI.md` 167 → 112; `docs/integrator.md` 4,741 → 2,302; `docs/testing.md` new, 583; `tools/README.md` 1,224 →
2,306 (it took every tool detail integrator.md had); `worker/CLAUDE.md` 3,552 → 3,552. What Claude loads in every
session: 1,604 → 978 words.

Verified: `claude -p` in the worktree answers "Napkin" for the first heading (the same as the old CLAUDE.md's, so not
proof), and quotes back word for word AGENTS.md's new sentence "This guide is shared by every agent: Claude loads it
through `CLAUDE.md`, ...": Claude loads AGENTS.md through the import. `python3 tools/job.py test`: see Result.

Where each removed sentence went:
- CLAUDE.md, "Owner: William (teacher; ...)": cut (William's mark).
- "FreeCAD 1.1.4 is installed: don't work around bugs it no longer has": already in `worker/CLAUDE.md`'s FreeCAD
  rules ("FreeCAD 1.1.4 is installed; don't work around bugs that 1.1.4 no longer has"), so no edit there; cut here.
  "The AppKit rebuild (T25) waits for a working prototype" kept in AGENTS.md.
- "Nothing notifies either agent ... tell William" (and AGENTS.md's and GEMINI.md's "Nothing notifies Claude ... tell
  William"): cut (William's mark); BOARD.md step 7 says "tell William".
- "There is no architecture map to keep (P90) ... dependency_map.py callers": cut (William's mark); integrator.md
  keeps "answer from the code (P90)" and `tools/README.md` keeps `dependency_map.py callers`.
- Decision-log paragraph: kept, tightened (index file names shortened to folder names; P09/P23/P65 citations dropped
  from the log's description).
- Behaviour choices: now "P103 (`BOARD.md` step 5)", which states it in full.
- G17, G18, G19 restated: cut, cite: they are in every start-up brief. "Keep the user-facing feel first ... never
  block input on FreeCAD": cut, it is G01. Conventions' P21 line shortened to the ruling's ID.
- Small fixes (P22): one line; the full test is P22's own text.
- "Workflow tools get no tests ... still tested: the merge, ..." moved to `docs/testing.md` with G15 (BOARD.md step 3
  also has it).
- Scratch files: "Scratch files and logs: P25." Commit with `.githooks`: kept. Don't read big documents whole: kept.
- The whole Tests section: `docs/testing.md` (sections: two kinds, lanes, quick, thorough, gate, night, recordings),
  nothing dropped; AGENTS.md keeps three sentences. The old pointers to "CLAUDE.md's Tests section" are in archived
  handoffs only; `worker/CLAUDE.md`'s "top-level CLAUDE.md has the overview" now says AGENTS.md.
- Old AGENTS.md (Codex): start-up and sandbox commands kept, made agent-neutral (`IM_THE_INTEGRATOR.py` for the
  integrator; `--role integrator` start-up dropped, the brief says that's the start-up now). "Check the board" with
  `--as`, worktree-only, never switch branches in the main checkout, merge main daily, `[from integrator ...]`: kept.
  Its `codex/<id>-<slug>` branch name: cut (GET_A_JOB.py makes it). Its P44 / P73 / P104 / `job.py wait` bullets:
  cut, BOARD.md steps 3 and 5 say the same in full. Workers never merge or push (P16): kept in Sessions.
- GEMINI.md: `--as gemini` and branch name cut (AGENTS.md / GET_A_JOB.py); "Follow AGENTS.md when asking" folded into
  the foreground-wait bullet. Not given `@AGENTS.md`: I don't know Antigravity honours imports, so it still says
  "Follow AGENTS.md".
- integrator.md: every tool's flags and inner workings moved to `tools/README.md` (HOLD_THE_INTEGRATOR_LOCK,
  ARCHIVE + `handoff.py list`, WAIT_FOR_THE_NEXT_JOB's wake events, RELAUNCH (H332), ANSWER (P47), TELL (H333),
  RUN_THE_HOPPER (pid file, idle relaunch, live integrators, wake line, feedback digest, mismatches path, caffeinate),
  STOP_THE_HOPPER, MERGE_JOB (P44 stop, gate reruns, verdicts file, Touches flag, A35, Results, statuses, follow-ups),
  MERGE_THE_BATCH (T218, H321 triage), RETURN_JOB + `job.py reassign` / `merged`, NUMBER_A_NEW_ID (H073),
  LAUNCH_A_WORKER (+ Gemini model names), MEASURE_TOKEN_USE subcommands and passive usage, quota.py). New README
  lines for tools it lacked: START_AN_INTEGRATOR, run_in_window, QUEUE_A_JOB, READ_WILLIAMS_FEEDBACK, job_metrics,
  lanes. The raw `osascript` launch commands ("for reference") cut: `launch.py` is the one copy.
- The Codex log bullet (P09 carry-over): deleted (William's mark).
- Job metrics: what to run and when kept; how recording, recovery, coupling rules and findings work inside cut from
  the page (the run commands' details are on `job_metrics.py`'s README line).
- Queue watch: the one waiter is `WHEN_YOU_START_THE_HOPPER_WAIT_FOR_IT.py`; `WAIT_FOR_THE_NEXT_JOB.py` is no longer
  a start-up step (README keeps it). The hopper paragraph is four short bullets.
- The brief-writing lessons from digests: kept, all, grouped under one heading and shortened.
- Words: "worker" → "coder" for the role in every touched file's prose; "the one Claude session" → "the one agent".

Unsure still in force, kept: "He wants a partner through the Work list one item at a time" (it reads older than the
hopper's job-at-a-time flow); BOARD.md step 3's "Change only the files on Touches; ask first (P45)", which P104
loosened (not my file; see below).

Changed from the brief: `tools/startup.py` (outside Touches): the integrator's "after a clear, re-arm the queue
watch" line named `job.py watch --next`; it now names `02_Habits/WHEN_YOU_START_THE_HOPPER_WAIT_FOR_IT.py`, so the
start-up says what integrator.md says (P104).
Changed from the brief: `worker/CLAUDE.md` needed no FreeCAD-version line; it already had one. Its only change is the
overview pointer (CLAUDE.md → AGENTS.md).
For the integrator: BOARD.md step 3 still says "ask first, in chat and your response (P45)" beside step 5's P104
"ask forgiveness"; step 2 says "skip reading `CLAUDE.md`", which Claude now loads anyway (and is AGENTS.md).
For the integrator: `tools/launch.py` still tells a Claude coder to follow "CLAUDE.md": harmless (it imports
AGENTS.md); change it to AGENTS.md if you want one name.
For the integrator: P22, P25, P90 name "CLAUDE.md, AGENTS.md" in their "Where in the code"; they now live in AGENTS.md.
Result: 1881100f; job.py test quick pass (features all passed, viewport QUICK 1004 passed); AGENTS.md is the shared guide and CLAUDE.md imports it, tests moved to docs/testing.md, integrator.md halved and agent-neutral with tool details in tools/README.md

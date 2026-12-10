### H411 — Guides cleanup: one copy of each rule, AGENTS.md shared, a testing manual, a shorter integrator.md

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: open | For: medium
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

# T176 — Coder-round review (H215 markup vs current `main`)

Review of William's 2026-11-28 markup of the H215 Gemini coder transcript (`comitatus/07_Org_Chart_and_Roles/briefs/coder-round-markup-gpt-2026-12-08.md`, checked against `comitatus/07_Org_Chart_and_Roles/briefs/coder-round-full-markup.md`) against today's `main` (`f431cecc`).

Summary across 29 action items (+ 8 questions): **5 already done**, **10 partly**, **14 not done**.

---

## 1. Hopper responsibilities

### HOP-01 — Job acquisition (pp. 1–3, 11)
- **Today**: **partly**. The hopper picks one Ready job and launches a worker per job (`tools/job.py:3246-3261`), but `tools/launch.py:82-94` still tells the worker to run `python3 tools/GET_A_JOB.py --as <agent>` and follow `BOARD.md`, and `AGENTS.md:11`, `GEMINI.md:5-6`, `BOARD.md:15` still instruct manual board-checking.
- **In the way**: `BOARD.md` worker step 1; `P37` (mentions `take`).
- **Simplest change**: Have `launch.py` / `hopper_step` pass the pre-claimed job's worktree and brief directly (or run `job.py take` before launching the agent), then remove the `GET_A_JOB.py` instruction from `launch.py`, `GEMINI.md`, `AGENTS.md`, `BOARD.md`. Files: `tools/job.py`, `tools/launch.py`, `AGENTS.md`, `GEMINI.md`, `BOARD.md`.

### HOP-02 — Session identity (pp. 1–2)
- **Today**: **already done**. `tools/launch.py:52-61,91` generates `<agent>-<word>-<MMDD-HHMMSS>` and puts it in the first prompt; `tools/job.py` reads `ANTIGRAVITY_CONVERSATION_ID` automatically for Gemini (`GEMINI.md:8-9`).
- **In the way**: `GEMINI.md:9-11` still documents the manual `gemini-<word>-<MMDD-HHMM>` fallback.
- **Simplest change**: Drop the manual session-name fallback lines from `GEMINI.md`. Files: `GEMINI.md`.

### HOP-03 — Git and sandbox administration (p. 2)
- **Today**: **partly**. `tools/launch.py:37,206-207,237` launches Gemini with `--dangerously-skip-permissions` and `P79` (`relaunch_full`) resumes stalled workers with `FULL_PERMISSIONS`; fresh Claude/Codex still use William's permission settings, and `AGENTS.md:8-10`, `BOARD.md:15` still instruct `BypassSandbox: true`.
- **In the way**: `P79` (fresh Claude/Codex launches keep William's permission settings).
- **Simplest change**: Remove the `BypassSandbox: true` prose from `AGENTS.md` and `BOARD.md` (already handled structurally for Gemini and stalled relaunches). Files: `AGENTS.md`, `BOARD.md`.

### HOP-04 — Handoffs and notifications (pp. 2–3)
- **Today**: **partly**. `tools/job.py:1781` tells the worker `the integrator is told` and `hopper_step` wakes the integrator automatically, but `tools/job.py:1781` still prints `Tell William "ready for review: <ID>"`, and `AGENTS.md:31`, `GEMINI.md:12`, `BOARD.md:56-60` still instruct manual handoff/William notification.
- **In the way**: `P26`, `T77`, `T91`, `docs/agent-handoff.md`.
- **Simplest change**: Drop "tell William" from `tools/job.py:1781`, `AGENTS.md`, and `GEMINI.md` (the hopper already wakes the integrator). Moving away from `docs/handoff/` files is covered under `Q05`. Files: `tools/job.py`, `AGENTS.md`, `GEMINI.md`.

### HOP-05 — Startup initialization (p. 2)
- **Today**: **already done**. `tools/launch.py:398-402,92` runs `tools/startup.py --role worker --space <space>` and pastes its output into the first message (`02_Habits/REMEMBER_WHO_YOU_ARE.py --role worker has already been run for you, so don't run it again`).
- **In the way**: `AGENTS.md:5-6` and `CLAUDE.md:38` still tell sessions to run `REMEMBER_WHO_YOU_ARE.py`.
- **Simplest change**: Remove the manual `REMEMBER_WHO_YOU_ARE.py` instruction from `AGENTS.md` and `CLAUDE.md` (keep it only in `docs/integrator.md` for manual starts). Files: `AGENTS.md`, `CLAUDE.md`.

### HOP-06 — Personal time (p. 11)
- **Today**: **not done**. `tools/startup.py:823-831,976-979` and `tools/job.py:1788-1805` still print the 1% `P71` instruction; `tools/job.py:1784` auto-commits/pushes the personal space on `done`, but the hopper does not budget or grant personal time structurally.
- **In the way**: `P71` (describes the 1% / 3% rule as self-administered).
- **Simplest change**: Either keep personal-time prompts only on clean `done` (removing it from `startup.py` for workers) or have the hopper launch/budget a short personal-space turn after clean merge. Files: `tools/startup.py`, `tools/job.py`.

---

## 2. Documentation and startup context

### DOC-01 — Separate shared and agent-specific documentation (pp. 1–2)
- **Today**: **not done**. `AGENTS.md:3` still says `CLAUDE.md describes the project; its folder guides apply to you too`; `GEMINI.md:3` still says `Follow AGENTS.md (written for Codex; every rule applies to you)`; `CLAUDE.md` mixes project architecture/tests with Claude/workflow rules.
- **In the way**: `P91` (lists `CLAUDE.md, AGENTS.md, GEMINI.md` as workflow owners); `C06` (one spot per idea).
- **Simplest change**: Move shared project/workflow rules to `BOARD.md` (or `README.md` / `docs/project.md`), leaving `CLAUDE.md`, `AGENTS.md`, and `GEMINI.md` with only agent-specific rules and no cross-references. Files: `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `BOARD.md`.

### DOC-02 — Simplify question instructions (pp. 2–3)
- **Today**: **not done**. `AGENTS.md:19-27`, `GEMINI.md:13-14`, `BOARD.md:48-50`, and `tools/startup.py:641` all repeat the multi-line `job.py wait` / `ask William in chat` / timeout / quote-answer instructions.
- **In the way**: `P01`, `P73`, `T114`.
- **Simplest change**: Keep one short line in `BOARD.md` / `startup.py`: `Outside Touches (non-mechanical): run python3 tools/job.py wait --scope "<question>" in the background.` Remove the `ask William in chat` / `job.py wait` rules from `AGENTS.md` and `GEMINI.md` (pending `AUT-01`). Files: `AGENTS.md`, `GEMINI.md`, `BOARD.md`, `tools/startup.py`.

### DOC-03 — Recent commits (p. 5)
- **Today**: **partly**. `tools/startup.py:1080-1082` runs `git log --oneline -5 main`, which is already reverse chronological (newest first), but has no timestamps.
- **In the way**: None.
- **Simplest change**: Change `git("log", "--oneline", "-5", "main", ...)` to `git("log", "--format=%h %cd %s", "--date=format:%m-%d %H:%M", "-5", "main", ...)` in `tools/startup.py:1081`. Files: `tools/startup.py`.

### DOC-04 — Startup information placement (p. 5)
- **Today**: **partly**. `tools/startup.py:1061-1115` already hides worktrees, branches, and waiting-on-William for `--role worker`, but still prints `This checkout: <path> on <branch>, clean` (flagged as confusingly written), `Recent main:`, `Ready on the board`, and `Job queue`.
- **In the way**: None.
- **Simplest change**: Reword `This checkout:` (`tools/startup.py:1063`) to `Worktree: <path> (branch: <branch>, clean)` and drop `Ready on the board` / `Job queue` from `--role worker` once the hopper pre-assigns jobs (`HOP-01`). Files: `tools/startup.py`.

### DOC-05 — Log ordering and length (p. 6)
- **Today**: **not done**. `tools/personal_space.py:196-215` (`last()` / `brief_lines()`) and `tools/startup.py:757` return the last `10` lines in chronological order (`lines[-n:]`).
- **In the way**: `tools/personal_space.py:5,10,205` (documents 10 lines).
- **Simplest change**: Default `n=5` in `brief_lines()` / `space_lines()` and reverse the returned list (`list(reversed(lines[-n:]))`) so newest entries are at the top. Files: `tools/personal_space.py`, `tools/startup.py`.

### DOC-06 — Relevant habits and tools (pp. 9–11)
- **Today**: **not done**. `tools/startup.py:954-974,1199-1201` dumps every bullet from `02_Habits/README.md`, `comitatus/09_Tools/README.md`, and `tools/README.md` (61 lines of mostly integrator/admin tools) into every worker's brief.
- **In the way**: `P91` / `C06` (READMEs are shared).
- **Simplest change**: For `--role worker`, omit `habits_lines()` (see `Q07`) and filter `tools_lines()` to coder-facing tools only (or inline the 6 coder commands: the 4 test scripts, `WRITE_IN_YOUR_LOG.py`, `WRITE_IN_YOUR_JOURNAL.py`, `SUBMIT_JOB.py`). Files: `tools/startup.py`.

### DOC-07 — Role description (p. 3)
- **Today**: **not done**. `comitatus/07_Org_Chart_and_Roles/coders.md:5` still reads `Receive work from the integrator as a job brief; code solutions, write tests to catch bugs, improve habits.` (`tools/startup.py:852-867` prints it under `Who you are:`).
- **In the way**: `P70` (org chart in force).
- **Simplest change**: Update `comitatus/07_Org_Chart_and_Roles/coders.md` to define the role as `coder`: take jobs from the hopper, code solutions, write tests to catch bugs, improve habits, and keep your journal. Files: `comitatus/07_Org_Chart_and_Roles/coders.md`.

---

## 3. Coder autonomy and scope

### AUT-01 — Behavioural decisions (p. 3)
- **Today**: **not done**. `AGENTS.md:19-20,25-26`, `CLAUDE.md:24`, `BOARD.md:48-49`, and `P01` still require referring all behavioural choices to William and recording every answer (names, keys, defaults, wording) individually.
- **In the way**: `P01` (`Active`), `G17` (`Log important decisions for future guidance`).
- **Simplest change**: Replace `P01`'s blanket rule with: coders make routine naming/default/wording choices themselves (following `G03` SketchUp/Mac and existing patterns) and only escalate architectural/user-facing forks or log decisions that change future guidance (`G17`). Files: `AGENTS.md`, `CLAUDE.md`, `BOARD.md`, `03_Past_Decisions/rulings/` (new ruling superseding `P01`).

### AUT-02 — Small fixes (p. 1)
- **Today**: **not done**. `GEMINI.md:7` still says `No small fixes: anything outside your job goes in your response as a Follow-up line`, while `AGENTS.md:30` and `CLAUDE.md:29-33` allow `P22` small fixes. `P22` itself does not exclude Gemini.
- **In the way**: `GEMINI.md:7`.
- **Simplest change**: Remove `No small fixes:` from `GEMINI.md` so Gemini follows `P22` (or keep `Follow-up:` only for things bigger than a ~30-line small fix). Files: `GEMINI.md`.

### AUT-03 — Mechanical changes outside scope (p. 3)
- **Today**: **already done**. `P73` is `Active` and documented in `AGENTS.md:21-24`, `BOARD.md:44-47`, and `tools/startup.py:641`.
- **In the way**: None.
- **Simplest change**: Keep as-is.

### AUT-04 — Worktree isolation (p. 2)
- **Today**: **already done**. `P16`, `P49`, `P63`, `AGENTS.md:13-15`, `BOARD.md:11-13`, and `tools/job.py` enforce worktree isolation and integrator-only merge/push.
- **In the way**: None.
- **Simplest change**: Keep as-is.

---

## 4. Principles requiring revision

*(No principle was changed here; current texts and two candidate wordings for William follow.)*

### PRI-01 — Principle hierarchy (`P70`) (p. 4)
- **Today**: **partly**. `tools/startup.py:913` prints `Higher wins when two pull against each other; a code base's principles answer to the organization's (P70).` `comitatus/01_Principles/ranking.md:5` mentions `comitatus principle 01`, and `Napkin/01_Principles/ranking.md:5` says `Higher wins when two pull against each other (comitatus principle 01)` without stating that Napkin's principles answer to Comitatus's.
- **In the way**: `comitatus/09_Tools/SORT_PRINCIPLES.py` (generates `ranking.md`).
- **Current text**: `Higher wins when two pull against each other (comitatus principle 01). From William's answers, by Elo.` (`01_Principles/ranking.md:5`)
- **Two options**:
  1. `Higher-ranked principles prevail; project principles answer to Comitatus principles (C01, P70).`
  2. `Higher wins when two pull against each other, and Napkin's principles answer to Comitatus's (C01, P70).`
- **Simplest change**: Update the header template in `comitatus/09_Tools/SORT_PRINCIPLES.py` and `comitatus/01_Principles/C01.md` / `principles.md` and regenerate both `ranking.md` files. Files: `comitatus/09_Tools/SORT_PRINCIPLES.py`, `comitatus/01_Principles/ranking.md`, `01_Principles/ranking.md`.

### PRI-02 — Rejected actions (`G10`) (p. 4)
- **Today**: **not done**. `03_Past_Decisions/rulings/G10.md` and `01_Principles/ranking.md:13` still read:
- **Current text**: `A rejected action says why and leaves nothing behind.`
- **Two options**:
  1. `A rejected action says why, shows itself being undone, and leaves nothing behind.`
  2. `A rejected action says why, visually shows the undo, and leaves nothing behind.`
- **In the way**: None (`G10` is `Active`; update via new ruling or `G10` revision + `ADD_A_PRINCIPLE.py`).
- **Simplest change**: Record the chosen wording in `01_Principles/` and `03_Past_Decisions/rulings/`. Files: `01_Principles/principle_ratings.json`, `01_Principles/ranking.md`, `03_Past_Decisions/rulings/G10.md`.

### PRI-03 — Colour language (`G07` -> `G20`) (p. 4)
- **Today**: **partly**. `G07` was already superseded by `G16` (2026-11-30) and `G20` (2026-12-05), which is `Active`; however `01_Principles/principle_ratings.json` and `01_Principles/ranking.md:16` were never updated and still print `G07`, and `G20` still lists every colour inline.
- **Current text**: `One meaning per colour: violet cuts, red rejects, amber is new; nothing else uses them except the red/green/blue axis guides.` (`01_Principles/ranking.md:16`, stale `G07`; `G20` adds blue, teal, graphite, passing hints).
- **Two options**:
  1. `Colours have a visual language: one meaning per colour, documented once.` (move the colour table to `docs/colours.md` or `G20`).
  2. `Colours form a consistent visual language: each colour has one meaning across the app.`
- **In the way**: `G20` (`Active`).
- **Simplest change**: Replace `G07` in `01_Principles/principle_ratings.json` and `ranking.md` with the chosen wording (and put the full colour legend in one design doc, `C06`). Files: `01_Principles/principle_ratings.json`, `01_Principles/ranking.md`, `03_Past_Decisions/rulings/`.

### PRI-04 — Testing and decisions (`G11` -> `G17`/`G18`/`G19`) (p. 4)
- **Today**: **partly**. `G11` was already superseded by `G15` (2026-11-30) and split into `G17` ("Log important decisions for future guidance"), `G18` ("Correct code comes from design first, tests second"), and `G19` ("Use testing when building features") on 2026-12-03, with `P98` governing merge/night tests. However, `01_Principles/principle_ratings.json` and `01_Principles/ranking.md:18` were never updated and still print `G11`.
- **Current text**: `Nothing rests on memory: every decision is logged, every behaviour has a named test, and every prediction of FreeCAD's answer is checked against FreeCAD.` (`01_Principles/ranking.md:18`, stale `G11`).
- **Two options**:
  1. Sync `01_Principles/ranking.md` to `G17`, `G18`, `G19` as already approved on 2026-12-03 (drop `G11`).
  2. Fold `G17–G19` into one concise principle: `Log important decisions, design before testing, and test features against FreeCAD.`
- **In the way**: `G17`, `G18`, `G19` (`Active`).
- **Simplest change**: Sync `01_Principles/principle_ratings.json` and `01_Principles/ranking.md` to replace `G11` with `G17–G19` (or the single combined line). Files: `01_Principles/principle_ratings.json`, `01_Principles/ranking.md`.

### PRI-05 — Division of work (`G12`) (p. 5)
- **Today**: **partly**. `P45` and `tools/handoff.py:261-300` (`touches_named()`) already allow parallel jobs to share a file by function/constant (`file.py (fn_a)` vs `file.py (fn_b)`), though `G12` still says `Work splits by files`.
- **Current text**: `Work splits by files, and one integrator merges, numbers and keeps the records.` (`01_Principles/ranking.md:20`, `G12`).
- **Two options**:
  1. `Work splits cleanly by files or functions, and one integrator merges, numbers, and keeps the records.`
  2. `Parallel jobs avoid overlapping edits (by file or function), and one integrator merges and keeps the records.`
- **In the way**: `G12`, `P45`.
- **Simplest change**: Update `G12` wording in `01_Principles/` and `03_Past_Decisions/rulings/G12.md` to match `P45` (function-level splitting). Files: `01_Principles/principle_ratings.json`, `01_Principles/ranking.md`, `03_Past_Decisions/rulings/G12.md`.

### PRI-06 — Geometric references (`G08`) (p. 5)
- **Today**: **not done**. `03_Past_Decisions/rulings/G08.md` and `01_Principles/ranking.md:21` still read:
- **Current text**: `Refer to geometry, never to FreeCAD's internal numbers.`
- **Two options**:
  1. `Refer to geometry by position and normal, never by FreeCAD's internal element numbers.`
  2. `Address geometry by where and what it is, never by FreeCAD's unstable internal indices.`
- **In the way**: None (`G08` is `Active`).
- **Simplest change**: Update `G08` with William's chosen wording. Files: `01_Principles/principle_ratings.json`, `01_Principles/ranking.md`, `03_Past_Decisions/rulings/G08.md`.

---

## 5. Testing organization

### TEST-01 — Separate tests from implementation (p. 36)
- **Today**: **not done**. 13 `tools/test_*.py` files sit inside `tools/`, 20 `worker/test_*.py` files sit inside `worker/`, and `viewport/test_*.gd` sit in `viewport/`; `tools/featuretest.sh:184` and `tools/gate.sh:172` glob those paths.
- **In the way**: `T95` (`featuretest.sh` discovery); `tools/test_scope.py`, `tools/test_featuretest.py`.
- **Simplest change**: Move `tools/test_*.py` into `tests/tools/` (and optionally `worker/test_*.py` into `tests/worker/`), updating the globs in `tools/featuretest.sh:184`, `tools/gate.sh:172`, `tools/test_scope.py`, and `tools/brief_touches.py`. Files: `tools/featuretest.sh`, `tools/gate.sh`, `tools/test_scope.py`, `tools/brief_touches.py`, moved test files.

### TEST-02 — Shared test files (p. 13)
- **Today**: **partly**. `P45` already allows sharing a file by function in `Touches:`, and `P73` allows mechanical updates to pinned test assertions. There is no dedicated "coder proposes dense-test changes for the integrator" step.
- **In the way**: `P45`, `P73`, `P98`.
- **Simplest change**: Document in `BOARD.md` that coders add new scenario/feature tests in their own files and list any shared/dense-test addition as a `Follow-up:` or `For the integrator:` line (or under `Touches:` with function scope per `P45`). Files: `BOARD.md`.

### TEST-03 — Keep coder-facing testing tools (p. 11)
- **Today**: **already done**. `TEST_YOUR_CODE_FAST.sh`, `TEST_YOUR_CODE_THOROUGHLY.sh`, `TEST_WITHOUT_THE_APP.sh`, and `RUN_ONE_TEST.sh` are all present and listed in `tools/README.md:50-53`.
- **In the way**: None.
- **Simplest change**: Keep all four in the coder's trimmed tool list (`DOC-06`).

---

## 6. Agent identity and personal development

### PER-01 — Automatic identity (p. 10)
- **Today**: **not done**. `tools/personal_space.py:222-223` (`WRITE_IN_YOUR_LOG.py` / `WRITE_IN_YOUR_JOURNAL.py`) requires `<name>` as the first argument (`WRITE_IN_YOUR_LOG.py gemini-hydrogen-coder "..."`).
- **In the way**: `tools/personal_space.py:8-10,222`, `tools/launch.py:95-96`.
- **Simplest change**: Pass `NAPKIN_SPACE=<space>` in the launched agent environment (`tools/launch.py`) or resolve it from `ANTIGRAVITY_CONVERSATION_ID` / `CLAUDE_CODE_SESSION_ID` in `personal_space.py`, making `<name>` optional when running inside a launched session. Files: `tools/personal_space.py`, `tools/launch.py`.

### PER-02 — Personality and task preferences (p. 7)
- **Today**: **not done**. Journals are saved in `comitatus/04_Personal_Space/*/Journal.md`, and `tools/job.py` / `tools/hopper_settings.toml` route jobs only by `For:`, `[routes]`, and quota floors.
- **In the way**: `P78`, `hopper_settings.toml`.
- **Simplest change**: Add an integrator-side helper (or periodic review step) that reads each space's `Journal.md` to summarize task preferences, and optionally expose a `[preferences]` hint in `hopper_settings.toml` for soft routing. Files: `tools/personal_space.py` (or `tools/startup.py`), `tools/hopper_settings.toml`.

### PER-03 — Forward-looking journals (p. 11)
- **Today**: **not done**. `tools/personal_space.py:29-30` and `tools/launch.py:99-100` say `what you'd like to try`, not `what you are looking forward to`.
- **In the way**: None.
- **Simplest change**: Add `what you are looking forward to` to `JOURNAL_DESC` in `tools/personal_space.py:29-30` and `prompt()` in `tools/launch.py:99-100`. Files: `tools/personal_space.py`, `tools/launch.py`.

---

## 7. Questions requiring investigation

### Q01 — Follow-ups (p. 1)
- **Answer**: **Yes**, coders have and use the `Follow-up: <what>` mechanism. It is documented in `GEMINI.md:7`, `BOARD.md:58`, and `docs/agent-handoff.md:12`. `tools/integrate.py:506,544,590` parses `Follow-up:` lines from answered handoff entries at merge and appends them to `docs/follow-ups.md` (currently 7 open lines plus metrics-review notes), and `tools/startup.py:1138-1139` surfaces them to the integrator.

### Q02 — Startup metadata (p. 12)
- **Answer**: **Gemini's app (`agy`), not Comitatus.** `<ADDITIONAL_METADATA>` (local timestamp) and `<USER_SETTINGS_CHANGE>` (model selection notice) are injected into the first user turn by Antigravity CLI itself (seen in H215 `transcript.jsonl` row 0 and in this session). Coders do not need them, and we cannot disable them from Napkin.

### Q03 — Duplicate timestamps (p. 12)
- **Answer**: **Gemini's app (`agy`), not Comitatus.** In H215's `transcript.jsonl` (rows 2, 4, 5, 6, 8, etc.), `Created At:` and `Completed At:` appeared twice inside the `content` string of `GENERIC` (`run_command`) tool results. It was an Antigravity CLI formatting bug at the time (note: in today's `agy` version, `run_command` output no longer includes `Created At:` / `Completed At:` lines at all).

### Q04 — Repeated Gemini system messages (pp. 46, 51, 58)
- **Answer**: **Gemini's app (`agy`), not Comitatus.** In H215's `transcript.jsonl`, `<SYSTEM_MESSAGE> Reminder: work efficiently. In this turn, issue in parallel...` (`source: "SYSTEM", type: "SYSTEM_MESSAGE"`) was injected **10 times** across 153 steps (rows 14, 25, 30, 41, 59, 76, 93, 112, 134, 151). It is generated by `agy` when the model makes sequential tool calls, is not configurable by Napkin, and stays in the conversation context (costing context tokens on every subsequent turn).

### Q05 — Handoff documents (p. 77)
- **Answer**: **Partially redundant.** Today `docs/handoff/H0NN-*.md` carries the brief, `Touches:`, `Status:`, `Response`, and `Result:`. `tools/job.py` (`done`) and `tools/integrate.py` both read and validate it, and `docs/agent-handoff.md` + `BOARD.md` + `docs/handoff/` duplicate instructions and cause merge-time status commits (`H0NN: record response and mark answered`). Putting the brief/response/result in the job queue record (or letting `SUBMIT_JOB.py --result "..."` record it without a tracked `.md` file) would eliminate the extra file read, status-edit commit, and archive step.

### Q06 — Gemini server restart (p. 81)
- **Answer**: **Normal resume after job return, not a mid-job crash (`agy` behaviour + hopper recovery).** In H215's `transcript.jsonl`:
  - Row 101 (`16:31:27Z` / `10:31:27`): the coder finished and output `ready for review: H215`.
  - Row 102 (`16:33:03Z` / `10:33:03`, 1m36s later): the integrator returned H215 and the hopper resumed the session (`USER_INPUT`).
  - Row 103 (`16:33:03Z`): resuming the session in `agy` restarted its server and emitted `<SYSTEM_MESSAGE> [Notice] All your subagents and background tasks have been stopped due to server restart.`
  - For actual mid-job stalls, `tools/job.py:3156` (`relaunch_idle`) handles idle launches and `tools/job.py:2476` (`relaunch_full`, `P79`) relaunches stalled jobs with full permissions.

### Q07 — Coder-relevant habits (p. 9)
- **Answer**: **None** of the 4 habits in `02_Habits/README.md` need to be presented to coders at startup:
  - `REMEMBER_WHO_YOU_ARE.py` — already run automatically by `tools/launch.py` (`HOP-05`).
  - `WHEN_THE_LOG_IS_COMMITTED_TIDY_IT.py` — runs automatically via `.githooks/`.
  - `WHEN_MAIN_CHANGES_FILL_THE_TO_DOS.py` — integrator-only (`comitatus/06_To-dos/`).
  - `WHEN_YOU_START_THE_HOPPER_WAIT_FOR_IT.py` — integrator-only.

### Q08 — Automatically loaded documentation (p. 1)
- **Answer**: **Yes, for `AGENTS.md` and `GEMINI.md` (`agy` behaviour); no for `CLAUDE.md`.** Antigravity CLI automatically injects both `AGENTS.md` and `GEMINI.md` from the workspace root into `<user_rules>` on every turn (confirmed in this session's prompt). `CLAUDE.md` is not auto-loaded by Gemini.

---

## Jobs

Ordered by most reading/token overhead removed per coder round first:

1. **Trim worker startup brief & hide admin tools/habits** (`DOC-03`, `DOC-04`, `DOC-05`, `DOC-06`, `PER-03`) — *small*
   - Omit `habits_lines()` and filter `tools_lines()` for `--role worker` (removes ~65 lines of admin docs every round); add timestamps to `Recent main:`; reword `This checkout:`; reverse `Log`/`Journal` to last 5; add "looking forward to" to `JOURNAL_DESC` / `prompt()`.
   - Files: `tools/startup.py`, `tools/personal_space.py`, `tools/launch.py`.

2. **Split shared vs agent-specific docs & simplify question/handoff prose** (`DOC-01`, `DOC-02`, `AUT-02`, `HOP-02`, `HOP-03`, `HOP-04`, `HOP-05`, `TEST-02`) — *medium*
   - Move shared project/workflow rules out of `CLAUDE.md` into `BOARD.md` (or a shared doc); keep only agent-specific rules in `CLAUDE.md`, `AGENTS.md`, `GEMINI.md` (removing `No small fixes:`, `REMEMBER_WHO_YOU_ARE.py`, `BypassSandbox`, manual session names, `tell William`, and long `job.py wait` prose).
   - Files: `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `BOARD.md`, `tools/job.py`.

3. **Hopper pre-claims jobs & automatic personal-space identity** (`HOP-01`, `PER-01`) — *medium*
   - Have `hopper_step` / `launch_agent` assign the job and pass `NAPKIN_SPACE` + worktree/brief in the first prompt so coders skip `GET_A_JOB.py` and omit `<name>` in `WRITE_IN_YOUR_LOG.py` / `WRITE_IN_YOUR_JOURNAL.py`.
   - Files: `tools/job.py`, `tools/launch.py`, `tools/personal_space.py`.

4. **Sync `01_Principles/` with `G17–G20` & apply William's principle wording choices** (`PRI-01..06`, `DOC-07`) — *small*
   - After William picks wordings below: update `01_Principles/principle_ratings.json`, `01_Principles/ranking.md`, `comitatus/09_Tools/SORT_PRINCIPLES.py`, `comitatus/07_Org_Chart_and_Roles/coders.md`, and `03_Past_Decisions/rulings/`.

5. **Move `tools/test_*.py` into `tests/tools/`** (`TEST-01`) — *small*
   - Separate tool tests from implementation and update `tools/featuretest.sh`, `tools/gate.sh`, `tools/test_scope.py`, `tools/brief_touches.py`.

6. **Autonomy & personal-time / journal-preference improvements** (`AUT-01`, `HOP-06`, `PER-02`, `Q05`) — *design + medium*
   - Pending William's decisions on `P01`, hopper-managed personal time, journal preference extraction, and whether `docs/handoff/` stays as files or moves into `job.py`.

---

## For William

- **AUT-01**: Confirm superseding `P01` so coders make routine naming/default/wording choices themselves (following `G03`) and only escalate architectural/user-facing forks or log lasting guidance (`G17`).
- **AUT-02**: Confirm allowing Gemini coders to use `P22` small fixes (removing `No small fixes:` from `GEMINI.md`).
- **PRI-01..06**: Pick your preferred wording (Option 1 or 2, or your own) for `P70` (`PRI-01`), `G10` (`PRI-02`), `G20` (`PRI-03`), `G17–G19` (`PRI-04`), `G12` (`PRI-05`), and `G08` (`PRI-06`).
- **HOP-06**: Decide whether personal time (`P71`) should simply be dropped from startup briefs (shown only on clean `done`) or launched/budgeted by the hopper after a clean merge.
- **PER-02**: Decide whether the integrator should read `Journal.md` to suggest `[preferences]` in `hopper_settings.toml` for soft job routing.
- **Q05**: Decide whether to keep `docs/handoff/H0NN-*.md` files or move job briefs/responses/results into `job.py` queue state.

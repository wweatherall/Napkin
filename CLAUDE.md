# Napkin

A SketchUp-feel modeller over FreeCAD for woodworking: tool-first (no workbenches), fast to draw,
while the model stays a real, editable FreeCAD file with FreeCAD's drawings. Blender is for renders only.
Owner: William (teacher; shop and construction background). He thinks in systems and likes values he can tune.

## Before changing behaviour, read the decision log
Each ruling (`G` principle or `A`, `D`, `I`, `M`, `P`, `U`, `W`... decision), Work list item (`T`), and question (`Q`)
lives in its own file under `03_Past_Decisions/` (`rulings/<ID>.md`, `work/<ID>.md`, `questions/<ID>.md`), except
`Subject: Process` rulings, which live in `comitatus/03_Past_Decisions/rulings/<ID>.md` (T146).
`03_Past_Decisions/decision-log.md` (P09, P23, P65) holds the generated indexes (`Subjects`, `Principles`, `Decisions`,
`Open questions`, `Work list`) and the `Tunables` table; `03_Past_Decisions/decision-archive.md` indexes superseded
rulings, decided questions, and done Work list items. Don't read them whole: use `python3 tools/log.py show --top` for
the subjects and principles, `python3 tools/log.py show <subject>` for a subject's rulings, and
`python3 tools/log.py show <ID>` (or read the entry file) for one entry and its principles. Add entries with `RECORD_A_DECISION.py`,
append notes with `ADD_A_NOTE_TO_A_DECISION.py`, update status with `log.py set`, and add principles (at either level)
with `../../09_Tools/ADD_A_PRINCIPLE.py`, never by hand. Rule P01: a change that
contradicts a logged decision gets a new ruling naming the old ID, and the old ruling is marked `Superseded` (never
deleted). Ask William before countermanding an Active decision.

## Working with William
- He wants a partner through the Work list one item at a time: say which item you're on, and finish it before the
  next. The files carry the state, not the chat.
- Behaviour choices (P103): take your best guess from the principles and previous decisions, and add a
  `Behaviour choices:` line per choice in your response so the integrator flags it for William.
- Log important decisions for future guidance (G17). Correct code comes from design first, tests second (G18).
  Use testing when building features (G19). A merge runs the tests covering what it changes; the rest run at night
  (P98). Our own workflow tools (queue, hopper, briefs, logs, metrics) get no tests: use finds their bugs. Still
  tested: the merge, the integrator lock, ID numbering, and what decides which app tests run.
- Small fixes (P22): nothing he'd notice changes (or the code is made to do what a logged decision says), no
  protocol, file format, module boundary or saving is touched, ~30 lines or less. Commit on the `small-fixes`
  branch after the quick test, no Work list row or handoff; the
  integrator merges and pushes it when the gate passes. List the fixes for him at the end of the session. Bigger
  becomes a Work list item.
- FreeCAD 1.1.4 is installed: don't work around bugs it no longer has. The AppKit rebuild (T25) waits for a
  working prototype.

## Working with Codex (ChatGPT) and other sessions
- Start every session with `python3 02_Habits/REMEMBER_WHO_YOU_ARE.py --role worker`; if William named you integrator,
  `python3 ../../IM_THE_INTEGRATOR.py <your session name>` instead. Nothing notifies either agent of the other's changes: when
  you leave Codex something, tell William.
- The integrator is the one Claude session William named, holding the lock (P16, P19); only it merges and pushes,
  and its work is in `docs/integrator.md`. Every other session is a worker: "check the board" means follow
  `BOARD.md`. Codex reads `AGENTS.md` and Gemini `GEMINI.md` (AGENTS.md plus its differences); keep them in step.
- Commit with `git -c core.hooksPath=.githooks commit`. There is no architecture map to keep (P90): William
  asks the integrator, who answers from the code; `python3 tools/dependency_map.py callers <file:fn>` finds callers.
- Scratch files and logs go in `scratch/` inside your worktree, never /private/tmp (P25).
- Handoff entries: `BOARD.md` (`docs/handoff/`). Don't read big shared documents whole: read a ruling with
  `python3 tools/log.py show I34` (or `03_Past_Decisions/rulings/I34.md`); read `Codex's suggestions.md`,
  `FREECAD_FEATURE_MAP.md` and `docs/protocol.md` by section.

## How it works
Each part has its own guide, loaded when you work in that folder: `worker/CLAUDE.md` (the FreeCAD side: modules,
how a model is built, sync and saving, FreeCAD's traps, worker tests), `viewport/CLAUDE.md` (Godot: drafts,
confirmed meshes, the worker link, typed values, drawing rules, viewport tests) and `viewport/tools/CLAUDE.md`
(the tool interface and how a tool makes an action). `docs/protocol.md` is the window-worker protocol.
- `viewport/` (Godot 4.6) draws every action at once as a draft and sends the op list to the worker; FreeCAD
  catches up and the real mesh replaces the draft, with the confirmation wave (W01–W09).
- `worker/` (inside `freecadcmd`, started by `replay.py`) keeps a live FreeCAD document per model and turns each
  action into native features in one undo transaction (A22, A23). The .FCStd file is the model (A21); its journal
  lives inside it, in the document's Meta (A44). One worker serves every window (W13), one window per model.
- `sync(ops)`: keep the common prefix, take back the rest with FreeCAD undo, apply new ops (A23).
- Units: model space is Z-up millimetres; Godot is Y-up metres (`m2g` / `g2m`). Faces are referenced by geometry
  `{body, normal, point}`, never by face numbers (A03).

## Run (macOS)
- `tools/BUILD_THE_APP.sh` builds `dist/Napkin.app` (A30): a copy of the Godot program runs
  `Resources/Napkin.pck` (`--export-pack`, preset in `viewport/export_presets.cfg`; no export templates needed),
  with `Resources/worker/*.py`, an icon from `tools/napkin_icon.svg`, ad-hoc signed. Files next to the viewport are found
  with `_beside_project()` (repo when run from source, bundle Resources in the app).
- The app opens the last model (`user://settings.cfg`), else `~/Documents/Napkin/Untitled.FCStd`; File > New /
  Open call `switch_model()`. Each model's outputs go in `user://out/<name>-<hash>/` (tests keep `--out` as is).
- Renderer: Compatibility (on a Mac it draws through Metal). Forward+ works (`--rendering-method forward_plus`,
  background matched) but hatches edges on thin faces; see Q5.
- `./Start Napkin.command` opens `models/model.FCStd`; the app starts its worker. Worker log: `worker.log`.
- FreeCAD's command-line program: `/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd`
- Godot: `/Applications/Godot.app/Contents/MacOS/Godot`

## Tests
- Two kinds of test (P07): feature tests check Napkin's answers against FreeCAD with no window
  (`tools/TEST_WITHOUT_THE_APP.sh`, all side by side; it finds every `worker/test_*.py`, `tools/test_*.py` and
  `viewport/test_*.gd` itself, T95, `--list` shows them; the folder guides say how); UI tests drive the viewport.
  A new feature gets a numbered file in `worker/scenario/` first (run the feature tests while building it), then a
  quick-test step once its tool exists.
- Every test run on the machine shares 6 test lanes (P99, tunable `TEST_LANES`): each viewport window, feature test
  and full-suite Godot run waits for a clear lane, and its time limit starts once it has one. A slow run may just
  be queued: `python3 tools/lanes.py status` shows who holds the lanes.
- After every change: `tools/TEST_YOUR_CODE_FAST.sh`. It runs the dense worker
  set (T188, ~6 s on its own) and the tests covering changed files (background priority via `nice -n 10`, capped
  at `FEATURE_JOBS`, defaulting to cores − 2). A change without a coverage mapping triggers
  the full feature suite. Six small, no-focus Godot windows in the corner check each viewport feature once
  (`--quicktest --quick-lane=N`, T49; `--one` for a single window). Each window starts its own worker on its own port.
- Before a merge: `tools/TEST_BEFORE_MERGING.sh` (P98: by day, runs the parse check, the dense worker set plus
  the feature tests covering what the change touches — or the full feature suite when an unmapped file changes —
  and the quick viewport lanes, with `NAPKIN_SCENARIO_DEEP=1` only when `worker/test_scenario.py` covers a changed
  file; failures listed in `tests/known_failures.txt` with their Work list item pass, nothing else). When only
  tools, hooks, docs or top-level guides changed, quick and gate runs skip viewport, worker and full tests and run
  parse plus `tools-*` feature tests (`--full` or `GATE_FULL=1` forces everything including deep scenario and the
  recorded suites).
- At night (01:30 via `tools/night_tests.plist`): `tools/RUN_THE_NIGHT_TESTS.sh` runs `GATE_FULL=1 tools/gate.sh`
  (everything, recorded suites and deep scenario included; a night failure becomes the morning's first job) on a
  fresh worktree of `origin/main`, then `mutate.py` and `mutate.py --gd` for the rest of `NIGHT_BUDGET_MINUTES`
  (default 240), appending one JSON line to `.git/napkin-night.jsonl`. With the screen locked it runs parse plus all
  feature tests with `NAPKIN_SCENARIO_DEEP=1` instead and records "pass (windowed suites skipped: screen locked)" or
  "fail"; `NIGHT_FORCE_LOCKED=1` forces that path for testing. It prints the install line if launchd didn't run it.
- When the quick test fails: `tools/TEST_YOUR_CODE_THOROUGHLY.sh` (~15 s): the six recorded suites compared
  with `tests/reference/` (`tools/COMPARE_TEST_SUITES.py`), the targeted suites, and the feature tests; the suites run in
  four lanes side by side, each with its own worker (T49). Suites run at the
  quick test's pace (`--fast`, same results); `--full-pace` as recorded. After an intended change in behaviour:
  `tools/TEST_YOUR_CODE_THOROUGHLY.sh --update-reference`.
- Both scripts first run `tools/CHECK_THE_SCRIPTS_PARSE.sh` (every viewport script, side by side, ~1 s); the quick test's Godot run stops
  after 120 s. Which tests exist and what they cover: the folder guides.
- Recordings use `--true-latency` (P03) with Godot's `--write-movie`.

## Known problems / open work
- Q18: FreeCAD booleans slow down along a chain (24 chained cuts: 5 → 358 ms). Done: hole arrays, one boolean
  per run (A22b): hole 48 on a panel is 290 ms (was 4.3 s). In reserve (T9): answer from plain shapes first.
- The work list is the decision log's "Work list" section (T1, T2, ...).
- Q19: stage 2, watch the file and merge FreeCAD-side changes. Q17 / stage 3: adopt solids from files Napkin didn't make.
- Q4: feel test on real hardware. Earlier tuning was judged from software-rendered recordings.

## Conventions
- Where the viewport predicts what FreeCAD will compute (lengths, circles, split-face regions), a test compares the
  two answers, like `tests/length_cases.json` (P21).
- Keep the user-facing feel first: drafts appear instantly. Never block input on FreeCAD.
- Rules for one part live in its guide: drawing and test-mode rules in `viewport/CLAUDE.md`, FreeCAD's traps in
  `worker/CLAUDE.md`, the tool interface in `viewport/tools/CLAUDE.md`. Change them there.

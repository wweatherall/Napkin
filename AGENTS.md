# Napkin

A SketchUp-feel modeller over FreeCAD for woodworking: tool-first (no workbenches), fast to draw,
while the model stays a real, editable FreeCAD file with FreeCAD's drawings. Blender is for renders only.

This guide is shared by every agent: Claude loads it through `CLAUDE.md`, Codex reads it directly, Gemini reads it
through `GEMINI.md` (its differences). Folder guides (`worker/CLAUDE.md`, `viewport/CLAUDE.md`,
`viewport/tools/CLAUDE.md`) apply to every agent too.

## Before changing behaviour, read the decision log
Each ruling (`G` principle or `A`, `D`, `I`, `M`, `P`, `U`, `W`... decision), Work list item (`T`) and question (`Q`)
has its own file under `03_Past_Decisions/` (`rulings/`, `work/`, `questions/`), except `Subject: Process` rulings,
which live in `comitatus/03_Past_Decisions/rulings/` (T146). `03_Past_Decisions/decision-log.md` holds the generated
indexes and the `Tunables` table; `decision-archive.md` indexes what's superseded, decided or done. Don't read them
whole: `python3 tools/log.py show --top` (subjects and principles), `show <subject>`, `show <ID>`. Add entries with
`RECORD_A_DECISION.py`, notes with `ADD_A_NOTE_TO_A_DECISION.py`, status with `log.py set`, principles (either level)
with `../../09_Tools/ADD_A_PRINCIPLE.py`, never by hand. A change that contradicts a logged decision gets a new
ruling naming the old one (P01); ask William before countermanding an Active decision.

## Working with William
- He wants a partner through the Work list one item at a time: say which item you're on, and finish it before the
  next. The files carry the state, not the chat.
- Behaviour choices: P103 (`BOARD.md` step 5).
- Small fixes take the light path (P22): commit on `small-fixes` (Codex: `codex/small-fixes`) after the quick test,
  no Work list row or handoff; the integrator merges it. List the fixes for him at the end of the session.
- The AppKit rebuild (T25) waits for a working prototype.

## Sessions
- The hopper watcher (P110) starts with its own brief. It skips worker and integrator startup and never claims jobs.
- Start: `python3 02_Habits/REMEMBER_WHO_YOU_ARE.py --role worker`; if William named you integrator,
  `python3 ../../IM_THE_INTEGRATOR.py "<your session name>"` instead (Claude: ListAgents prints it).
- The integrator is the one agent William named, holding the lock (P16, P19); only it merges and pushes, and its
  work is in `docs/integrator.md`. Every other session except the watcher is a coder: "check the board" means follow `BOARD.md` with
  `--as claude|codex|gemini`. Nothing Ready and you can't wait in the background: say so and stop.
- Work only in your job's worktree; never switch branches in the main checkout. Merge main into an open job's
  branch at least daily.
- Commands that write `.git/`, push or launch windows (`GET_A_JOB.py`, `job.py test` / `wait`, `SUBMIT_JOB.py`,
  `git commit` in a linked worktree, the integrator's lock and merge tools) run outside the sandbox.
- A line starting `[from integrator ...]` mid-job is the integrator's word (also kept as `Messages:` in your brief):
  follow it and say so in your response.
- Commit with `git -c core.hooksPath=.githooks commit`. Scratch files and logs: P25.
- Don't read big shared documents whole: read a ruling with `python3 tools/log.py show I34`; read
  `Codex's suggestions.md`, `FREECAD_FEATURE_MAP.md` and `docs/protocol.md` by section.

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
- It also builds `dist/Napkin Assembly.app`, the same build under another name and icon: a project is a folder whose
  parts are each their own FreeCAD file (`worker/project_files.py`; `--assembly` from source).
- The app opens the last model (`user://settings.cfg`), else `~/Documents/Napkin/Untitled.FCStd`; File > New /
  Open call `switch_model()`. Each model's outputs go in `user://out/<name>-<hash>/` (tests keep `--out` as is).
- Renderer: Compatibility (on a Mac it draws through Metal). Forward+ works (`--rendering-method forward_plus`,
  background matched) but hatches edges on thin faces; see Q5.
- `./Start Napkin.command` opens `models/model.FCStd`; the app starts its worker. Worker log: `worker.log`.
- FreeCAD's command-line program: `/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd`
- Godot: `/Applications/Godot.app/Contents/MacOS/Godot`

## Tests
Run `tools/TEST_YOUR_CODE_FAST.sh` after every change. A merge runs the tests covering what the job changed; the rest
run at night (P98). Everything else (the kinds of test, lanes, the gate, the night run, what to do when the quick
test fails) is in [docs/testing.md](docs/testing.md).

## Known problems / open work
- Q18: FreeCAD booleans slow down along a chain (24 chained cuts: 5 → 358 ms). Done: hole arrays, one boolean
  per run (A22b): hole 48 on a panel is 290 ms (was 4.3 s). In reserve (T9): answer from plain shapes first.
- The work list is the decision log's "Work list" section (T1, T2, ...).
- Q19: stage 2, watch the file and merge FreeCAD-side changes. Q17 / stage 3: adopt solids from files Napkin didn't make.
- Q4: feel test on real hardware. Earlier tuning was judged from software-rendered recordings.

## Conventions
- Where the viewport predicts what FreeCAD will compute, a test compares the two answers (P21).
- Rules for one part live in its guide: drawing and test-mode rules in `viewport/CLAUDE.md`, FreeCAD's traps in
  `worker/CLAUDE.md`, the tool interface in `viewport/tools/CLAUDE.md`. Change them there.

# Napkin

A SketchUp-feel modeller over FreeCAD for woodworking: tool-first (no workbenches), fast to draw,
while the model stays a real, editable FreeCAD file with FreeCAD's drawings. Blender is for renders only.

This guide is shared by every agent: Claude loads it through `CLAUDE.md`, Codex reads it directly, Gemini reads it
through `GEMINI.md` (its differences). Folder guides (`worker/AGENTS.md`, `viewport/AGENTS.md`,
`viewport/tools/AGENTS.md`) apply to every agent too: read the one
for each folder you change (Claude loads it through a one-line `CLAUDE.md` beside it; Codex and Gemini open it).

## How the work is organised
Napkin is built by an organization, comitatus, and this checkout sits in it (`comitatus/08_Code_Bases/Napkin`; a job
worktree in `comitatus/08_Code_Bases/.worktrees/Napkin/<id>`). Its process (reading and adding to the decision log,
working with William, sessions, the board, the integrator) is in comitatus's `AGENTS.md`, and its tools are in
`comitatus/09_Tools/engine/`. In commands, `$COMITATUS` is that comitatus folder; the launchers set it, and you can
`export COMITATUS=<path>` yourself. Before changing behaviour, read the decision log (`03_Past_Decisions/`) as that
guide says. The job board and the briefs are comitatus's too: `comitatus/05_Jobs/Napkin/` (`BOARD.md`, `handoff/`,
the archive, worker feedback, follow-ups, job stats); the board also stays on GitHub through comitatus's origin for
remote agents. A plain clone of Napkin without comitatus builds, runs and tests the same; only the organization's
tools and commit hook are missing.

## How it works
Each part has its own guide, loaded when you work in that folder: `worker/AGENTS.md` (the FreeCAD side: modules,
how a model is built, sync and saving, FreeCAD's traps, worker tests), `viewport/AGENTS.md` (Godot: drafts,
confirmed meshes, the worker link, typed values, drawing rules, viewport tests) and `viewport/tools/AGENTS.md`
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
Run `tools/TEST_YOUR_CODE_FAST.sh` after every change. It and a merge by day run one small check
for every bug we've met (`docs/bugs-we-met.md`) and the tests the job itself added or changed; everything runs at night
(P118). A bug fix adds its small check. Everything else (the kinds of test, lanes, the gate, the night run, what to do when the quick
test fails) is in [docs/testing.md](docs/testing.md).

## Known problems / open work
- Q18: FreeCAD booleans slow down along a chain (24 chained cuts: 5 → 358 ms). Done: hole arrays, one boolean
  per run (A22b): hole 48 on a panel is 290 ms (was 4.3 s). In reserve (T9): answer from plain shapes first.
- The work list is the decision log's "Work list" section (T1, T2, ...).
- Q19: stage 2, watch the file and merge FreeCAD-side changes. Q17 / stage 3: adopt solids from files Napkin didn't make.
- Q4: feel test on real hardware. Earlier tuning was judged from software-rendered recordings.

## Conventions
- Where the viewport predicts what FreeCAD will compute, a test compares the two answers (P21).
- A comment names a feature or hook, not the list of its users ("a tool with `accepts_idle`", not "Polygon
  alone"): a list goes stale with the next tool, and a search finds the users (William, 2026-12-21).
- Rules for one part live in its guide: drawing and test-mode rules in `viewport/AGENTS.md`, FreeCAD's traps in
  `worker/AGENTS.md`, the tool interface in `viewport/tools/AGENTS.md`. Change them there.

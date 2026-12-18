# Assembly mode probe, 2026-12-17

Goal (William, 2026-12-17, by voice): a probe into FreeCAD's Assembly workbench for **explicit** components. Each
component is its own FreeCAD file, they're joined through an assembly with master sketches, and Napkin's own moves
drive placement. The interface stays basically the same; what changes is that a component is a file. Work on its own
"assembly mode" branch.

Prototype: `probes/assembly-mode/assembly_mode.py` (not wired into the worker or the viewport), tests in
`probes/assembly-mode/check_assembly_mode.py` (198 checks, run with `freecadcmd`; probes are outside the gate). Measured on
Linux with FreeCAD 1.1.3, headless. Fifteen challenger rounds; the last found nothing new.

## Short answer

It works headless, with one big caveat: FreeCAD's Assembly solver can't be trusted to place parts, so Napkin places
them itself and uses the Assembly only as the record that FreeCAD (and a person opening the file) understands.

- A project is a folder: `<Name>.FCStd` (the Assembly, one App::Link per component, the joints),
  `<Name> master.FCStd` (the master sketch) and `parts/<Part>.FCStd` (one Body, sketch and Pad each, drawn at zero).
- Napkin's moves write the Link's placement. A **tie** (Napkin's face link, T334) becomes a FreeCAD **Fixed** joint
  between two whole Links (no face names, A03), with an expression so the joint follows the target face's size.
- Master sketch values drive part sizes across files through expressions (`Master#MasterSketch.Constraints.Depth`).
- One action is one undo step across every file it touched. Save writes all files or none.
- The folder can be moved or copied; opening the assembly loads the parts and the master.

## What FreeCAD's Assembly workbench offers headless (1.1.3)

- `Assembly::AssemblyObject` + `Assembly::JointGroup`; joints are Python objects (`JointObject.Joint(j, 0)` for
  Fixed, `JointObject.GroundedJoint(g, link)`). All of it runs in `freecadcmd`; no GUI needed.
- A joint that names no face works: `Detach1/Detach2 = True`, `Reference = [link, ["", ""]]`, and the two joint
  coordinate systems are plain placements. The solver then keeps `fixed.Placement * JCS1 == moving.Placement * JCS2`.
- **Cross-file links and expressions need the owning file saved first** ("Owner document not saved").
- **The master can't live in the assembly file**: the assembly links the part, the part reads the assembly, and
  FreeCAD refuses the loop ("The graph must be a DAG"). Hence its own file.
- **Names that read as units break expressions**: a constraint or file called `W`, `H`, `A`, `m`, `in`... is read
  as a unit. Sizes are `Width/Length/Thickness`; names that read as units are refused.
- Relative paths survive moving or copying the folder. Two projects can be open at once.
- **The MbD solver is unreliable from where Napkin needs it**: from a stale start it turned grounded parts by
  rotations, it gave up far from the origin, and at about 4.8 km it didn't stop. So Napkin works out every Fixed
  joint itself (`fixed * JCS1 * JCS2⁻¹`), puts the parts there before the assembly recomputes, and checks the result
  by geometry. The solver never decides a placement. This matters for any later joint type that isn't Fixed: those
  would need the solver, and they'd need their own probe.
- Assembly 4 and Assembly 3 are add-ons with their own solvers; neither ships with FreeCAD 1.1. The built-in
  workbench was used.

## Undo and save across files

- `doc.openTransaction()` per file **splits** a step: each call starts a new app-wide transaction and commits the
  other files' open steps. What works: `App.setActiveTransaction(name)` / `App.closeActiveTransaction(abort)`, one
  step of the same name in every file touched, new files included. FreeCAD also opens an (empty) step in the active
  document, so the assembly is made the active document first.
- Undo is per file (`doc.undo()`); the prototype undoes, in each file, the step whose name carries the newest
  action number (`Napkin N: ...`).
- **FreeCAD keeps only 20 undo steps per file headless**, and `setMaxUndoStackSize` isn't reachable from Python. The
  assembly records every action (a counter property), so undo stops at the assembly's 20th step and says so.
- No redo in the probe.
- Undoing a make keeps the part file until save, which moves it to `parts/.unlinked/` (the saved assembly may still
  link it). Aborting a make deletes the file at once.
- Save: every file is written as a copy beside itself first, then all are swapped in (A44's way, across files). If
  any copy can't be written, nothing on disk changes. FreeCAD can fail to write without saying so on a full disk; the
  probe checks each file isn't empty.

## How it would map into Napkin

**Worker.** Today a component is a hidden definition plus App::Link instances in one document
(`worker/move.py op_make_component`). In assembly mode the definition moves to its own file and the instance
becomes a cross-file App::Link: the same shape, so A47 (the holder holds the position, the thing sits at zero) holds
unchanged. The Session would own several documents per model; W13's "one window per model, one document per
window" becomes "one window per project".

**Op log.** Two ways:
- (A) one log in the assembly file for the whole project, or
- (B) each part file keeps its own journal (as today, A44) and the assembly keeps the joins, placements and master.

I'd pick B: a part file opened on its own (or used by another project) still carries its history, and the
assembly's log stays short.

**What Napkin's moves replace.** Napkin's snapping, typed values and face links already decide where things go;
the Assembly is the record. T334's face link becomes the Fixed joint, made implicitly when you snap a part to a face
(so the user never sees "joints"). Explicit is only the file boundary: you say "this is a component", it becomes a
file. My take: **explicit files, implicit joints**.

**Drawings.** One file per part fits T22's "a sheet per part" (parked).

## Rules the probe settled on (each held by tests)

- Every part not tied to another is grounded, so nothing drifts. One tie per part.
- A project changed outside Napkin in ways it can't read is **refused at open, not repaired**: joints it didn't
  make, ties to look-alike objects in another file, parts neither grounded nor tied, loops of ties, two links to one
  file, labels that don't match their file names, damaged part or master files, parts beyond 100 km.
- Sizes 0.01 mm to 100 m; nothing may be put beyond 100 m from the origin (a part opened out there may come
  back, not go farther). Names: letters, digits, spaces, `-` and `_`, up to 80 characters, nothing that reads as a
  unit.
- One project per folder. No project can be opened, made or closed while another's action is open.

## Costs and limits

- Every action recomputes the master and each part file, then places and checks every tie. Reads inside an action
  (where is this part now?) do the same each time: about 37 ms a read on a 40-part chain. Fine for a probe; a real
  version would track what changed.
- 20 undo steps, no redo.
- Plain-FreeCAD edits that change joints or links aren't merged; the project is refused (Q19's territory).

## Against the decision log

- **A44** (one file per model, nothing beside it) — assembly mode is several files by design. Needs a ruling naming
  A44 if this goes ahead (P01).
- **I103** (one kind of group, no separate Component or Assembly) — an explicit "component = file" is a second kind
  of thing. Needs William's word on whether it's a new kind or a property of a group ("save this group as a file").
- **W13** — one worker still serves every window; each window now holds a project of several documents.

## Choices for William

1. ~~**Component = file**: a separate kind, or a group you mark "own file"? (I103)~~ Settled below (A-new-1): neither.
2. ~~**Where the master sketch lives**: one per project (the probe) or one per assembly level if assemblies nest?~~ Settled (A-new-7): one per assembly level; each sub-assembly has its own.
3. ~~**Moving a tied part**: keeps the tie with the new offset (the probe), or breaks the tie?~~ Settled below (A-new-2).
4. ~~**The op log**: one log in the assembly (A) or a journal per file (B, my pick)?~~ Settled below: the history works as it does today.
5. ~~**A part file used by two projects**: allowed (each project links it), or copied into each?~~ Settled (A-new-6): shared; when it changed since you last saw it, Napkin flags it and offers an unlinked, unique copy for this project.
6. ~~**Edited in plain FreeCAD**: refuse at open (the probe) or try to repair?~~ Settled below (A-new-2): neither; open them.
7. **Undo depth**: live with FreeCAD's 20 per file, or keep Napkin's own history (as the single-file worker does)?
8. **The probe's checks**: keep them as a probe (now), or move them into worker tests that run at night?

## William's answers, 2026-12-17 evening (A-new-1)

By voice: assembly mode is **its own app with its own icon**, and it **feels exactly like Napkin**. The only
difference is that every component you make is a new file, and the components go together in a FreeCAD Assembly.

So choice 1 is settled without a per-group setting and without a new tool: in the assembly app, Make Component
always makes a file. I103 still holds (one kind of group); the app decides where a component is stored. A44 holds
for each file, and a project is a folder of them.

**What's in main now isn't that app.** The integrator added `probes/assembly-mode/build_app.sh`, which builds
`Assembly.app`: a small PySide window with number boxes over a three-piece bench. It shows the project files
work on a Mac, but it isn't Napkin's interface. It can stay as the probe's demo until the real app replaces it.

### What the separate app needs

1. **Launch.** `tools/BUILD_THE_APP.sh` builds a second bundle, `Napkin Assembly.app`, from the same
   `Napkin.pck`: its own icon (a variant of `tools/napkin_icon.svg`), its own bundle id, and a launcher that runs
   the same Godot with `-- --assembly`. One build, two apps; nothing in the viewport is copied.
2. **Viewport.** One `assembly` flag read in `main.gd` with the other arguments. With it: its own settings file
   (last project), the window title "<Project> — Napkin Assembly", and File > New / Open take a project folder.
   Tools, Properties, history and the measure box are unchanged.
3. **Worker.** A second kind of session built on the probe's `Project`: the assembly document, the master and
   each part document. `make_component` makes a part file and a Link to it; actions inside a component go to its
   file; moving a component writes its Link's placement (A47 unchanged); a face link (T334) between two
   components becomes a tie, the Fixed joint the probe makes.
4. **History and undo.** The hard part. The single-file worker replays its own history (`sync(ops)`, H569's
   undo tree); the probe uses FreeCAD's undo, 20 steps. The app needs Napkin's own history across files: one
   journal per file (choice 4, option B) plus the assembly's own for placements and ties.
5. **Saving.** The probe's all-or-nothing save across files, on A44's quarter-second pause.
6. **Master sketch.** Master values show as Properties cells; a part's size links to one the way T345's linked
   values do.

### History (William, 2026-12-17, by voice)

Keep today's split history. The model history on the left is the whole project's history; the component's own
history sits at the top of Properties, above its values, as board history does today. In files: each component
file keeps its own journal (option B), and the left panel shows the project's actions across every file in order.
Undo from the left panel steps back across files; undo from a component's history acts in that file.

### Links and outside files (William, 2026-12-17, by voice; A-new-2)

**A link is directional**: from the face you pulled to the object you pulled it into, T334's face link reaching
across files. Moving that object keeps the link and the pulled face follows. Moving the part that owns the pulled
face keeps the link too. Moving the linked face itself breaks it, as deleting a link does now.

The probe differs and has to change: its tie is a Fixed joint that carries the whole tied part along with its
target and keeps a new offset when the tied part moves. Under A-new-2 the link drives the pulled face (the part's
size), as it does in one file today, through a cross-file expression; the Assembly's joints only ground each part.

**Plain FreeCAD files are welcome.** The probe refuses projects changed outside Napkin; A-new-2 reverses that.
Assembly mode opens plain FreeCAD files and can take in many at once as components. Where an outside change leaves a
link that no longer fits, Napkin flags it rather than guessing. Taking in solids Napkin didn't make is Q17 (stage 3)
for one file; assembly mode needs it for each component file.

### First build (2026-12-17, job 1 and the first half of job 2)

**What it does.** `tools/build_app.sh` now builds `dist/Napkin Assembly.app` beside `dist/Napkin.app`: the same
pack and worker, its own icon (`tools/napkin_assembly_icon.svg`), name and bundle id. The viewport knows it's Napkin
Assembly by its program's name (`--assembly` does the same from source), so no launcher script is needed. In it:

- File > New names a project folder and File > Open takes the folder or its Assembly file. A project `P` is a
  folder: the FreeCAD Assembly `P/P.FCStd`, each part in `P/parts/`, and Napkin's own model `P/.napkin/P.FCStd`.
  New never moves into a folder already there, project or not ("Desk 2"). The title is "P — Napkin Assembly"; the last project is
  remembered apart from plain Napkin's last model.
- Drawing, tools, Properties, the history panels and undo are Napkin's own, unchanged: `P/.napkin/P.FCStd` is a
  normal Napkin model with its journal.
- After each save the worker writes every independent part as its own FreeCAD file (A-new-3) and the Assembly
  that places each with an App::Link and grounds it (`worker/project_files.py`). A board is a PartDesign Body at
  zero (A47), placed by its link; copies of a component share one part file; a group made a component is one
  file; a row of copies (an array) is one solid, placed once per copy. Mirrored boards and kinds that aren't a
  Body are written as plain solids for now. Placement is checked against the model's own solid before it's
  trusted. Unchanged parts aren't rewritten, and a save that changed nothing opens no part file; moving or
  turning a part rewrites only the Assembly. A part file another window has open is linked to, never closed.
  Renaming a board by case alone keeps one file (a Mac's disk ignores case). If a write fails partway, what was
  written is still recorded as Napkin's, so the next save doesn't set Napkin's own files aside.
- Open takes only a project (its folder, its Assembly file, or its `.napkin`/`parts` folders), also once the
  folder was renamed or copied in Finder; it never turns a folder that isn't one into a project, and New refuses
  names the worker can't take (`parts`, a leading dot). A file dropped into `parts/` by hand is set aside at the
  next save, as the window says. Names keep letters from any language; only what a Mac or Windows disk
  won't take is replaced.
- A file changed outside Napkin is moved to `P/.napkin/set aside/` before Napkin writes, never overwritten; the
  window says so on opening and after the save.

**Why this shape.** Napkin's history, undo (H569's tree), ties and links all live in one document. Writing the
files from that document gives William the files on disk now, and the app feels exactly like Napkin because it is
Napkin. Making the worker edit many documents at once (job 2's second half, job 3) is the large, risky step;
this build doesn't need it, and doesn't block it: the folder layout and the part files are the same either way.

**Not in this build** (each its own job):
- Reading the part files back: edits made to them in FreeCAD are set aside, not taken in (A-new-2; Q17 for
  solids Napkin didn't make). Scooping up plain FreeCAD files as components.
- Face links across files as cross-file expressions (A-new-2): a part file keeps the value the link gave it.
- The master sketch (A-new-1, A-new-7) and master values in Properties.
- Nested components as sub-assemblies with their own master sketches (A-new-5).
- A part file shared by two projects, with its flag on refocus and the unlinked-copy offer (A-new-6). Until
  then, a save that rewrites a part file another window has open replaces it on disk without a word.
- A part file opens in plain Napkin (A-new-4), but edits saved there are set aside at the project's next save.
  Opening the project's own model `P/.napkin/P.FCStd` in plain Napkin also writes the project's files on save.
- If `.napkin/files.json` is lost or damaged, the next save sets every project file aside (safe: nothing is
  overwritten) and writes them again.
- Each part file keeping its own journal (the history split William chose): today the project's one journal is
  in `.napkin/`.

**Needs a check on a Mac**: the build script's second bundle and its icon (macOS tools only), the app opening
its last project, New/Open picking folders in macOS's own file panel, and a part named with accents (here,
without a UTF-8 locale, FreeCAD can't save such a name; a Mac app started from the Finder may have none). Tested here headless on Linux: the
worker (`worker/test_project_files.py`, a socket check in `worker/test_link_composite.py`), the viewport
(`viewport/tests/quick/assembly_app.gd`, `viewport/test_preferences.gd`) and the program-name switch.

### Suggested order of jobs

1. The launcher, the icon, the flag, project folders for New and Open (small; nothing else changes yet).
2. The worker session: a new board or component is a new file at once (A-new-3); move it, save, reopen. Port the probe's checks into worker tests.
3. Drawing and pulling inside a component's file, with history and undo across files.
4. Face links across files (A-new-2), and master values in Properties.
5. Taking in plain FreeCAD files as components (Q17), flagging links that no longer fit.

### New choices this raises

9. ~~**Boards drawn outside any component**: stay in the assembly file until you make them a component, or does
   every board become its own file at once?~~ Settled (A-new-3): every independent part is its own file at once; a
   complex object built as one component stays one file. The assembly file holds only links, placements and
   the master.
10. ~~**A component inside a component**: its own file too (a sub-assembly), or kept inside its parent's file?~~
    Settled (A-new-5): the outer component gets its own assembly file, holding its parts as files, and sits in
    the project's assembly beside the other components. FreeCAD 1.1.3 does this headless: an
    `Assembly::AssemblyLink` in the main assembly links an Assembly in another file (rigid by default, so it moves
    as one; `Rigid = False` lets its parts move inside the parent). Reopening the main file loads every level with
    the right placement. Napkin still places parts itself, as the probe does. Each level has its own master sketch
    (A-new-7).
11. ~~**Opening a part file in plain Napkin**: allowed while the assembly app has its project closed, or
    refused?~~ Settled (A-new-4): allowed.

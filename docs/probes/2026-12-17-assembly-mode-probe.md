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

1. ~~**Component = file**: a separate kind, or a group you mark "own file"? (I103)~~ Settled below (A62): neither.
2. ~~**Where the master sketch lives**: one per project (the probe) or one per assembly level if assemblies nest?~~ Settled (A68): one per assembly level; each sub-assembly has its own.
3. ~~**Moving a tied part**: keeps the tie with the new offset (the probe), or breaks the tie?~~ Settled below (A63).
4. ~~**The op log**: one log in the assembly (A) or a journal per file (B, my pick)?~~ Settled below: the history works as it does today.
5. ~~**A part file used by two projects**: allowed (each project links it), or copied into each?~~ Settled (A67): shared; when it changed since you last saw it, Napkin flags it and offers an unlinked, unique copy for this project.
6. ~~**Edited in plain FreeCAD**: refuse at open (the probe) or try to repair?~~ Settled below (A63): neither; open them.
7. **Undo depth**: live with FreeCAD's 20 per file, or keep Napkin's own history (as the single-file worker does)?
8. **The probe's checks**: keep them as a probe (now), or move them into worker tests that run at night?

## William's answers, 2026-12-17 evening (A62)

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

### Links and outside files (William, 2026-12-17, by voice; A63)

**A link is directional**: from the face you pulled to the object you pulled it into, T334's face link reaching
across files. Moving that object keeps the link and the pulled face follows. Moving the part that owns the pulled
face keeps the link too. Moving the linked face itself breaks it, as deleting a link does now.

The probe differs and has to change: its tie is a Fixed joint that carries the whole tied part along with its
target and keeps a new offset when the tied part moves. Under A63 the link drives the pulled face (the part's
size), as it does in one file today, through a cross-file expression; the Assembly's joints only ground each part.

**Plain FreeCAD files are welcome.** The probe refuses projects changed outside Napkin; A63 reverses that.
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
- After each save the worker writes every independent part as its own FreeCAD file (A64) and the Assembly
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
- Reading the part files back: edits made to them in FreeCAD are set aside, not taken in (A63; Q17 for
  solids Napkin didn't make). Scooping up plain FreeCAD files as components.
- Face links across files as cross-file expressions (A63): a part file keeps the value the link gave it.
- The master sketch (A62, A68) and master values in Properties.
- Nested components as sub-assemblies with their own master sketches (A66).
- A part file shared by two projects, with its flag on refocus and the unlinked-copy offer (A67). Until
  then, a save that rewrites a part file another window has open replaces it on disk without a word.
- A part file opens in plain Napkin (A65), but edits saved there are set aside at the project's next save.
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
2. The worker session: a new board or component is a new file at once (A64); move it, save, reopen. Port the probe's checks into worker tests.
3. Drawing and pulling inside a component's file, with history and undo across files.
4. Face links across files (A63), and master values in Properties.
5. Taking in plain FreeCAD files as components (Q17), flagging links that no longer fit.

### New choices this raises

9. ~~**Boards drawn outside any component**: stay in the assembly file until you make them a component, or does
   every board become its own file at once?~~ Settled (A64): every independent part is its own file at once; a
   complex object built as one component stays one file. The assembly file holds only links, placements and
   the master.
10. ~~**A component inside a component**: its own file too (a sub-assembly), or kept inside its parent's file?~~
    Settled (A66): the outer component gets its own assembly file, holding its parts as files, and sits in
    the project's assembly beside the other components. FreeCAD 1.1.3 does this headless: an
    `Assembly::AssemblyLink` in the main assembly links an Assembly in another file (rigid by default, so it moves
    as one; `Rigid = False` lets its parts move inside the parent). Reopening the main file loads every level with
    the right placement. Napkin still places parts itself, as the probe does. Each level has its own master sketch
    (A68).
11. ~~**Opening a part file in plain Napkin**: allowed while the assembly app has its project closed, or
    refused?~~ Settled (A65): allowed.

## FreeCAD edits back into Napkin (H637, 2026-12-18)

William (A69): "If we edit something in FreeCAD, it should update into the napkin drawing as well as the napkin
assembly." The integrator's word during the job: the direction is shape (b), the part files become the real model
and the hidden `.napkin` model goes (T410); say what (a) would cost, but put the effort into how (b) takes in
FreeCAD edits. Probe: `probes/H637-freecad-edits-back/` (`probe.py`, `b_checks.py`, results in `results.json` and
`b_results.json`). Measured on a Mac with FreeCAD 1.1.4, headless.

### Short answer

Every ordinary edit came back as an action Napkin already has, and rebuilt exactly the solid the person made in
FreeCAD. That works because a part file keeps the model's object names and each feature's `SSOp` (the op that made
it), so a changed feature names its own step in the history. Only a feature Napkin has no action for (a Thickness)
can't come back as history. In (b) that's not a loss: the feature stays in the file as FreeCAD's own and undo for that
part stops there, as it does today for a plain model FreeCAD saved (A36). Ties across files can't be a plain FreeCAD
expression through the Assembly (a loop). Napkin has to keep them, which is also how they stay right while FreeCAD
is closed.

### What was measured

A cabinet built headless as a project: five carcass boards; a shelf drawn on the left side's inner face and pulled to
the right side's, tied there (T334); a notch cut in the top; a door made a component with a copy beside it (both
share `parts/Door.FCStd`). Each edit was made on a fresh copy the way FreeCAD's GUI leaves the file (a sketch on a
picked face is `FlatFace` on `FaceN`; a dress-up names `EdgeN`) and saved. Then `come_back.py` compared the file with
the one Napkin wrote, turned the changes into ops, and Napkin synced them onto its model. Then each board was compared
with the edited file, placed where the edited Assembly puts it.

| Edit in FreeCAD | Comes back as | Same solid as FreeCAD's? | Shelf tie |
|---|---|---|---|
| left side's Pad Length 720 → 760 | `property_edit` Length on that Pad | yes | holds |
| bottom's sketch Width datum 400 → 380 | `property_edit` `Constraints.Width` (Napkin names its datums Length/Width) | yes | holds |
| a 100 × 30 pocket, 6 deep, on a sketch on the door's front face | `rect` on that face (by its plane and corner, A03) + `push_pull` −6 | yes, **both doors** | holds |
| a 5 mm hole, 12 deep, in the left side's inner face | `hole` (blind, centre and face from the sketch) | yes | holds |
| a 3 mm fillet on the top's front upper edge | `fillet` on the edge found by its two ends | yes | holds |
| right side moved +100 mm in the Assembly | `move` of that board | yes | **follows**: shelf 564 → 664 long |
| carcass 100 wider (the move, and the top's and bottom's Length datums +100) | `move` + two `property_edit` | yes | follows |
| shelf's Body renamed "Shelf 1" | `rename` | yes | holds |
| the top's notch Pocket and its sketch deleted | its ops (`np`, and the drawing `nr`) taken out of the history | yes | holds |
| the shelf's (tied) Length typed as 500 | `property_edit`, which breaks the tie as A63 says (moving the pulled face itself) | yes | breaks, as it should |
| a Thickness (shell) on the bottom | nothing: Napkin has no action for it ("native only") | n/a | holds |

Reading a part file and translating it took 8–13 ms. With the Assembly, which loads every part, it took 67–92 ms.
Syncing the ops took 2–29 ms. In the move case, the shelf in FreeCAD's own files stays 564 long: FreeCAD doesn't know
about the tie, and only Napkin makes the shelf follow. Today's save then sets every edited file aside
(`.napkin/set aside/`), which A69 replaces.

What (b) needs from FreeCAD (`b_checks.py`):
- **A journal in a part file's `Meta` survives** FreeCAD opening, editing and saving the file. So does every `SS*`
  property, so a part file can carry its own history (A44) through a FreeCAD edit.
- **A tie read straight from the Assembly is a loop**: the shelf's Length reading the Assembly's Link for the right
  side recomputes (664 after a 100 mm move) and survives a save. But FreeCAD reports `The graph must be a DAG` working
  out the dependent documents. That's the same refusal the first probe met with the master inside the assembly. Not
  usable.
- **Through a master file it works, but goes stale.** The right side's Link x and the shelf's Length both read
  `Cabinet master#Sizes.RightSide`. A person edits the master alone in FreeCAD (582 → 682) and saves. When the
  Assembly is opened, it shows the old 582 and 564 even after a recompute, because nothing is marked touched. Touching
  every object with an expression and recomputing gives 682 and 664. Whoever opens it (Napkin, or a person in
  FreeCAD) has to force that recompute.
- **A Link whose place is an expression can't be dragged**: moved by hand 50 mm, it went back to the master's 682
  on recompute. In FreeCAD, a tied placement is changed in the master.

### Shape (a): keep the single Napkin model and translate into it

Costs: the translator (`come_back.py`, about 250 lines, becoming a worker module), a copy of each file as written to
diff against (or one regenerated from the model), and the manifest taking the edited file as Napkin's own so it isn't
set aside. About one medium job; it would work today.

What breaks or stays weak: a feature with no action (the Thickness) can only come in as a FreeCAD edit to the whole
`.napkin` model. That's A36's floor, which stops undo for the **whole project**, not one part. There are two copies of
every part (`.napkin/P.FCStd` and `parts/`) that can disagree, and every save rewrites the person's file with
Napkin's. T410 removes the `.napkin` model anyway, so (a) would be work thrown away, except for the translator,
which (b) needs as well.

### Shape (b): the part files are the model. How it takes in FreeCAD edits

Each part file is a normal Napkin model with its own journal (A44, option B). The Assembly file keeps the project's
placements and ties in its own journal. A FreeCAD edit to one file is then exactly today's single-file case, one
file at a time:

1. **Notice**: the file's content hash differs from the `NapkinContentSha256` its journal recorded. That's
   `Session.is_freecad_save` today, and the journal survives FreeCAD's save (measured).
2. **Before and after**: Napkin's last version is the journal replayed, or the checkpoint already kept in the file
   (H468). The diff is object by object, by name (about 10 ms a part).
3. **Translate** each change, as the table above. When every change translates: append the ops to that file's
   journal and rebuild the file from it, then check the rebuilt solid against the person's (`_same_solid`). If they
   match, the history panel shows ordinary steps, marked "in FreeCAD", and undo goes through them. The person's
   face-numbered sketch attachments become Napkin's placed ones (A03), which is what G14 asks of the file anyway.
4. **Otherwise keep FreeCAD's file as it is**: a native-only feature, a rebuild that doesn't match, or a change
   nothing reads. The journal's floor moves there for **that part only** (A36's reload, per file). The history shows
   one "Changed in FreeCAD" step, and undo for that part stops there. No plain solid is needed (Q17 is only for
   files Napkin didn't make): the features are FreeCAD's own and stay editable.
5. **The Assembly**: a Link moved by hand becomes a `move` in the Assembly's journal. A turn becomes a `rotate` (not
   tried in the probe). A Link or joint added or removed by hand is flagged, or for a new part file taken in as a
   component (Q17, A63).
6. **Ties across files**: Napkin keeps them as it does now (`SSTiedBoard` and the plain value in the pulled part's
   file). After any file changes, in Napkin or FreeCAD, it re-evaluates them and rewrites each pulled part as one
   step. That's how the shelf followed the moved side, which FreeCAD alone can't do without the loop. Values shared
   through the master file (A62, A68) are written as expressions for FreeCAD's sake, and Napkin forces their
   recompute on open. A tie an outside edit no longer fits is flagged (A63). One whose pulled length was typed in
   FreeCAD breaks, with the breaking-link animation.

**What breaks in (b)**: the worker holds many documents per window (W13's "one document per window"), undo across
files (the probe's 20-step limit, unless each file keeps Napkin's own history as the single-file worker does), and
saving all files or none (the first probe's way). A44 holds per file. Projects made with the first build have to be
split once: their `.napkin` journal's ops go to each part's file by the `SSOp` on its features.

### When Napkin notices, and what the window shows

- **On open**: every file's hash against its journal, the Assembly too. Napkin forces a recompute of anything
  with an expression, since a master edited alone leaves the Assembly stale. Then it takes in what changed, part by
  part.
- **While open**: watch the project folder. `serve.py`'s `watch()` already stats each open model every `WATCH_S`;
  in (b) it stats every file of the project (a cabinet is nine). A change must hold still for one look, as in A36.
  FreeCAD doesn't watch its files, so the usual flow (edit in FreeCAD while Napkin stays open) depends on this.
- **On window focus**: look again at once (cheap, and A67 already asks for it for shared files).
- **The window**: the changed parts play the wave (W01). The history gets one step per translated change, marked
  "in FreeCAD" (e.g. "Pad Length 760 mm, in FreeCAD"), or one "Changed in FreeCAD" step where undo stops for that
  part, with a note saying so. A tie that broke plays the breaking-link animation. A tie that no longer fits is
  flagged. If Napkin had unsaved actions on that same file, A36's dialog is asked for that file.

### Order of jobs for (b)

1. **The translator in the worker, for plain Napkin first.** When FreeCAD saves a plain Napkin model (A36's
   reload), turn what it can into ops on the journal instead of a floor. This is useful today, needs no project, and
   is tested by this probe's eleven edits. Medium.
2. **A project is a set of sessions**: each part file its own document and journal, the Assembly its own (placements,
   ties), and a new board or component a new file at once (A64). This is the first probe's job 2. Large.
3. **Drawing inside a part's file, history and undo across files** (the left panel merged in time order, the part's
   own at the top of Properties), and saving all or none. The first probe's job 3. Large.
4. **Watch the folder and take edits in**: job 1's translator per file, the per-file floor otherwise, Link moves into
   the Assembly's journal, the open-time hash check and forced recompute. Medium.
5. **Ties across files kept by Napkin** (A63), re-evaluated after any file changes, and the master file's values as
   expressions with Properties cells (A62, A68). Medium.
6. **Remove the hidden `.napkin` model (T410)**: split a first-build project's journal into its part files once.
   Small to medium.
7. **Plain FreeCAD files as components (Q17) and part files shared by two projects (A67).**

### New choices this raises

12. **The person's own features after a translated edit**: Napkin rebuilds the file from its history, so FreeCAD's
    tree shows Napkin's "Push", "Cut" and placed sketch where the person had drawn "Pocket001" on `Face6` (the same
    solid, checked). The alternative is keeping the person's features and recording the ops only for undo. That
    keeps their tree, but the next undo or replay rebuilds Napkin's version anyway. I'd rebuild.
13. **One file saved with both kinds of change** (a translatable Pad length and a Thickness): the probe treats a save
    as all or nothing, so the whole save goes behind the floor. Translating the part before the native-only feature
    is possible, but it's more to get wrong.

## Job 2 of (b): each part file keeps its own history (T410, 2026-12-19)

**What it does.** The hidden `.napkin` model still takes every action first (job 6 removes it). After each save,
`worker/part_history.py` works out, for each part, the project's actions that built it: the ones that made its
features (their `SSOp`), the drawings they pushed and the edits naming its board (Properties values, rename before
it was shared, paint, grain, resize). Each is moved into the part's own frame, the board drawn at zero (A47): where
the board stood when the action was made is worked out back from where it stands now, through the moves and turns
after it (its own, its group's while it was in one). Moves, turns, copies, groups and hiding stay with the Assembly.
A drawing on another part's face becomes that plane, written out; a pull tied to another part's face (T334) its
plain distance, as the first build kept it (job 5 ties files). A property edit names the part file's own object.

`project_files._history_part` replays that list in the part file's own `Session`, which the worker keeps between
saves (`project_files._LIVE`, one per part file, closed when the project closes): a project is a set of sessions.
Undo and redo in the project take the steps back and forward in each part's session. The part is kept only when it
rebuilds the model's board to within 0.5 mm³ either way (`_same_part`) with the same wood and grain; then the session
saves it with its own journal (A44), so the file opens in plain Napkin with its history and undo (A65). Otherwise the
part is copied as before and the `saved` note's `no_history` says why. The Assembly's Meta `NapkinProject` records
each board's file, object and place, the ties between parts, each file's actions and the placing actions; each
Link carries its own board's name.

**Not yet** (each falls back safely to the copy, with its reason): groups made one component, rows, mirrors and plain
solids as parts; region pushes; formulas, tape and face references and positions typed in Properties; a cut moved on
its own; board steps (`set_board_tip`, Apply just this step); fits; a board whose copy source was deleted or made
unique; nested groups ungrouped and copies inside a moved group. A lone Link whose copy was deleted keeps the
definition's file name when renamed (plan()). Edits saved to a part file in FreeCAD or plain Napkin are still set
aside at the project's next save (job 4 takes them in). Cost: on 20 boards the first write after opening and a deep
undo about double (about 3.9 s against 1.9 s), an incremental save adds up to 0.2 s.

**Order from here.** Job 3 sends drawing straight to a part's session, and the left panel merges the files' histories
by the IDs the Assembly record keeps. Job 6 is then mostly done: the split is this module's derivation, run once.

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

1. **Component = file**: a separate kind, or a group you mark "own file"? (I103)
2. **Where the master sketch lives**: one per project (the probe) or one per assembly level if assemblies nest?
3. **Moving a tied part**: keeps the tie with the new offset (the probe), or breaks the tie?
4. **The op log**: one log in the assembly (A) or a journal per file (B, my pick)?
5. **A part file used by two projects**: allowed (each project links it), or copied into each?
6. **Edited in plain FreeCAD**: refuse at open (the probe) or try to repair?
7. **Undo depth**: live with FreeCAD's 20 per file, or keep Napkin's own history (as the single-file worker does)?
8. **The probe's checks**: keep them as a probe (now), or move them into worker tests that run at night?

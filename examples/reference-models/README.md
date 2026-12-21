# Reference FreeCAD models

Three FreeCAD files made by other people, kept as shared examples of how things are represented in FreeCAD:
a single 3D-printable part, a multi-part assembly, and a model that reuses a multi-part component.
They are references to read, not Napkin models: Napkin doesn't open them as its own (Q17), and nothing in the
app or tests reads this folder. William's own woodworking references, rebuilt from SketchUp by script, are in
`probes/freecad-models/`.

All three files are unmodified copies of their sources. Each opens and recomputes with no errors in FreeCAD
1.1.3 (checked headless with `freecadcmd`, Dec 17 2026). To print any file's structure again:

```sh
FCSTD=examples/reference-models/3-reused-components/Lumber_coffee_table.FCStd \
  /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd examples/reference-models/inspect_fcstd.py
```

## How Napkin builds documents today (for comparison)

From `worker/AGENTS.md`, `worker/move.py` and `worker/assembly.py`:
- A board is one `PartDesign::Body` with a placed sketch (never attached to a generated face, A03), a `Pad`,
  then `Pad`/`Pocket` features with readable labels (`Board N`, `Push`, `Cut`).
- A component is an `App::Part` holding member Bodies; copies are `App::Link`s to a definition kept in a
  `Component definitions` group.
- An assembly is an `App::DocumentObjectGroup` plus an `App::Placement` (`AssemblyPosition`) shared by its
  members, deliberately not an `App::Part` (link scope) and not the Assembly workbench. There are no joints.
- Faces are referenced by geometry `{body, normal, point}`, never by `Face12`-style names.

## 1. Printed part: `1-printed-part/PartDesignExample.FCStd`

- **Source:** FreeCAD's own example files, tag 1.1.4:
  https://github.com/FreeCAD/FreeCAD/blob/1.1.4/data/examples/PartDesignExample.FCStd
  (installed with FreeCAD in its examples folder).
- **Licence:** part of the FreeCAD source, LGPL-2.1-or-later (FreeCAD's `LICENSE`).
- **What it is:** a 145 × 70 × 100 mm holder block with a round seat and a slotted channel. One valid solid.
- **Structure:**
  - One `PartDesign::Body`; nothing else in the document but its origin.
  - Four sketches, every one **fully constrained** and attached to an **origin plane** (three on XY, one on XZ),
    none to a generated face.
  - `Pad` (100 mm, Refine on) from the outline, then three `Pocket`s: 15 mm, 50 mm, and one `ThroughAll`
    from the XZ side profile.
  - No spreadsheet, expressions or named constraints; default names (`Sketch001`, `Pocket002`).
- **Good pattern for Napkin:** this is the same shape as a Napkin board: one Body, placed sketches, Pad then
  Pockets, nothing tied to topological face names. `ThroughAll` stays through when the stock changes, like
  Napkin's through-cuts (I24). Fully constrained sketches are what FreeCAD users expect to find when they open
  a Napkin file.
- **Don't copy:** the default names. Napkin's readable labels are better.

## 2. Multi-part assembly: `2-multi-part-assembly/AssemblyExample.FCStd`

- **Source:** FreeCAD's own example files, tag 1.1.4:
  https://github.com/FreeCAD/FreeCAD/blob/1.1.4/data/examples/AssemblyExample.FCStd
- **Licence:** part of the FreeCAD source, LGPL-2.1-or-later.
- **What it is:** an excavator arm (base, boom, stick, bucket, three hydraulic cylinders, two bucket links):
  13 parts and 17 joints, built with FreeCAD 1.x's built-in Assembly workbench.
- **Structure:**
  - A plain group `CAD` holds the 13 source parts. Each is a `Part::Feature`, a plain solid with no feature
    history (imported geometry).
  - `Assembly` (`Assembly::AssemblyObject`) holds one `App::Link` per part (`Boom001` → `Boom`) and a `Joints`
    group: 1 grounded joint (on the base pin), 9 Revolute, 3 Slider, 4 Cylindrical.
  - Each joint names two links and an element on each, by topological name: `Boom001:['Face1','Edge5']` |
    `Base001:['Edge61','Edge61']`.
  - The joints solve headless: `Assembly.solve()` in `freecadcmd` returns 0 (the MbD solver drops a few
    redundant constraints and converges).
- **Good pattern for Napkin:** sources kept apart and placed by links, like Napkin's component definitions.
  This is the native form if Napkin ever wants parts that move against each other (a folding leg, a drawer on
  slides, a hinged lid), and it works without the GUI.
- **Don't copy:** joints point at `Face1`/`Edge107` names, which A03 avoids; a Napkin joint would need to be
  rebuilt from geometry before saving. The parts have no history, so the file teaches nothing about how a part
  is made, and no part is used twice (the two cylinder rods with equal volumes are separate copies).

## 3. Reused multi-part components: `3-reused-components/Lumber_coffee_table.FCStd`

- **Source:** FreeCAD-library (the FreeCAD project's parts library), commit `b80f219` by hasecilu, Oct 12 2023:
  https://github.com/FreeCAD/FreeCAD-library/tree/abe9eaf5243196137c68b25dda740b30dae6a423/Industrial%20Design/Coffee%20Tables/Lumber_coffee_table
- **Licence:** CC-BY 3.0 (https://creativecommons.org/licenses/by/3.0/), author hasecilu, as the library's
  README states for every part. Unmodified. Saved with FreeCAD 0.21.
- **What it is:** an 800 × 500 × 426 mm coffee table from 80 × 40 lumber: two side frames, two rails and a
  6 mm glass top. 11 solids, no overlaps.
- **Structure** (labels are Spanish: izquierda = left, derecha = right, abajo/arriba = lower/upper,
  madera = wood, grosor = thickness, ancho = width, cristal = glass):
  - `Coffee table` (`App::Part`) holds everything.
  - `Izquierda` (`App::Part`) is the left side frame: two Bodies (`Madera_500`, the horizontal board;
    `Madera_300`, the post) plus two `App::Link`s to them for the second board of each pair. Four boards.
  - `Derecha` is an `App::Link` to the whole `Izquierda` part: **a multi-part component reused**.
  - `Abajo` (`App::Part`, one Body) is the lower rail; `Arriba` is a Link to it.
  - Each board is a Body with one `PartDesign::AdditiveBox`.
  - One `Spreadsheet` with aliases: `grosor` 40 mm, `ancho` 80 mm, `l_h` 400, `l_v` 340, `l_u` 560 (board
    lengths), `cristal_*` for the glass. 24 expressions drive the box sizes, `LinkPlacement` of the links inside
    the frame, and `Placement` of the frames and rails.
  - Checked here: setting `l_v` to 400 mm and `grosor` to 30 mm regrows both frames together (the reused one
    follows), with no broken objects and no overlaps.
- **Good pattern for Napkin:** it is woodworking, and it matches Napkin's component model: an `App::Part` of
  Bodies placed with Links, and a Link to the whole part as the copy. The spreadsheet shows the linked-values
  idea (T345) in native FreeCAD: one named cell drives every board that shares a size.
- **Don't copy:**
  - The definitions live inside the left frame, so editing "the left frame" edits the right one too. Napkin's
    separate `Component definitions` group keeps that clear.
  - Boards are `AdditiveBox` primitives, not placed sketches, so there is no profile to push or cut from.
  - Labels that encode a size (`Madera_500`) go stale when the sheet changes.
  - Placement by expression on nested `App::Part`s is fragile: typing `30` instead of `30 mm` in a cell broke
    three placements (unit mismatch). Napkin's typed values should always carry units (T345's "units consistent").
  - The glass floats 0.1 mm above the frames (a fudge in its expression).

## Runners-up and rejects

- **Corner_bracket.FCStd** (FreeCAD-library, hasecilu, CC-BY 3.0): extrusion corner brackets in 5 sizes, each
  switched by a configuration table (a Spreadsheet row picked by an enum). A good example of size variants, but
  it copies the whole part five times.
- **T8_housing_bracket.FCStd** (FreeCAD-library, hasecilu): a clean PartDesign part with `Hole` features and a
  `PolarPattern`, but it is a machined aluminium block and its sketches sit on generated faces.
- **Adirondack Chair, wooden folding chair, Wooden Folding Table** (FreeCAD-library): good woodworking with
  many Links, but built with the Assembly3 add-on, so they don't load in stock FreeCAD.
- **Kitchen_cabinet_base.FCStd** (FreeCAD 1.0): 191 objects with generated names and many outside any group.
- **EngineBlock.FCStd** (FreeCAD examples): Part workbench booleans of primitives, not PartDesign.

## Community examples from the FreeCAD forum (links only)

Checked 2026-12-17 on forum.freecad.org. None of these files is in this folder: forum attachments
state no licence, and the one GitHub-hosted pick (GPL-3.0) is not a model to copy. Reddit could not
be checked from here. Praise is what other forum members wrote in the thread.

### Printed parts
- [Challenges? (modeling, milling, 3d printing etc)](https://forum.freecad.org/t/62477): a long-running
  thread (1,200+ posts) where members model the same exercise part and post their files.
  Best-practice point from the replies: attach sketches straight to the part's own geometry or origin,
  not to a pattern feature, and one polar pattern beats several. Same rule as Napkin's (A03).
- [PUMA 3D Printed Microscope](https://forum.freecad.org/t/54758) (source:
  https://github.com/TadPath/PUMA, GPL-3.0): one of the most praised showcase projects, but built with
  Part-workbench primitives and booleans (boxes, cylinders, cuts, fillets), most of it in FreeCAD 0.19/0.20.
  Its own README says not to recompute it in FreeCAD 1.x. Opened here in 1.1.3: `XY_Stabiliser.FCStd`
  is ~50 loose CSG objects and needs the Fasteners add-on. Useful as a counter-example: a Part Design
  Body with named features (example 1 above) is what Napkin writes.
- Also checked and rejected: [STEMFIE construction toy](https://forum.freecad.org/t/45723)
  (https://github.com/enginy3D/STEMFIE_project, GPL-3.0): Part-workbench CSG in App::Parts,
  6 features fail to recompute in 1.1.3.

### Complex multi-part
- [Atkinson Differential Engine](https://forum.freecad.org/t/69271) (ppemawm, 2023): PartDesign bodies
  assembled bottom-up from sub-assemblies with the Assembly4 add-on. Advice from the author: give each
  body an LCS attached to an origin plane as its connector, insert existing bodies as links instead of
  copying them, drive motion with variables and expressions. Files on request only.
- [Top Down Assembly Design Using Assembly4](https://forum.freecad.org/t/43133) (ppemawm, 11 models):
  everything in one file, each body built from carbon copies of a master sketch. Its workflow list is
  the most-cited best-practice summary on the forum: attach to the master sketch, never to body edges;
  change dimensions, not geometry count, in the master; keep nesting to assembly / sub-assembly / body.
- Both use Assembly4 (an add-on). FreeCAD 1.x's own Assembly workbench is example 2 above;
  [Integrated assembly: workflow testing](https://forum.freecad.org/t/81447) has small test files for it
  and notes that a fillet added after a joint can break the joint until the Body's Tip is reset.

### Reused components
- [Pantograph assembly in FreeCAD 1.1](https://forum.freecad.org/t/84382) (Assembly category,
  ~28k views): five members posted their versions of the same linkage with the built-in Assembly
  workbench (a linkage of repeated bars; I could not open the files to confirm how they are reused).
  FCuser2019's version reads as the cleanest
  (a distance joint at 0 plus cylindrical and revolute joints with angle limits).
- [Recycled Oak Bench](https://forum.freecad.org/t/97759) (woodbutcher, Oct 2026): a real reclaimed-oak
  bench modelled to fit the timber on hand; the posted files are split into slats and frame.
  Closest in spirit to Napkin's woodworking use. Praised in replies, no licence stated.

# T243 · Guide lines in FreeCAD 1.1.4

Keep guides in Napkin's journal as decided in I90. Six hidden sketches can store fixed construction lines in
the same .FCStd, but a construction line supplies no selectable shape edge for another sketch. The storage
and recompute measurements below apply to construction sketches without dependent features.

## What FreeCAD can reference

Sketcher construction geometry participates in its own sketch's solver and is excluded from that sketch's
output shape. FreeCAD 1.1's External Projection can import an ordinary edge as construction geometry in the
*receiving* sketch. In the Python API, `addExternal(source.Name, "Edge1")` defaults to reference geometry.
[Sketcher construction geometry](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/Sketcher_ToggleConstruction.md),
[Sketcher External Projection](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/Sketcher_Projection.md),
[FreeCAD 1.1.4 Python binding](https://github.com/FreeCAD/FreeCAD/blob/1.1.4/src/Mod/Sketcher/App/SketchObjectPyImp.cpp#L604-L650).

Draft Construction Mode puts ordinary Draft objects in a group and styles them. A Draft line still has a
shape edge, so it offers a different source representation with a different exclusion requirement.
The installed Draft implementation does this in `draftutils/gui_utils.py` (`format_object`).
[FreeCAD Draft Construction Mode](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/Draft_ToggleConstructionMode.md).

The probe put two defining segments at Y = 20 mm and Y = 80 mm in one grouped sketch. A top-level sketch could
reference the first edge directly. A sketch inside a PartDesign Body rejected the direct cross-body reference
and accepted the same edge through a `PartDesign::SubShapeBinder` in its own Body. Each receiving sketch used
a point-on-object constraint on the projected guide to locate the bottom edge of an 80 × 50 mm profile. Both
the Part Extrusion and the PartDesign Pad were 18 mm thick.

| Edit | Extrusion and Pad |
|---|---|
| Move the guide with its existing dimension, Y = 20 → 35 mm | Both sketches stayed fully constrained. Both solids moved to Y = 35 mm and retained 72,000 mm³ of volume. |
| Undo the move | Both live references and solids returned to Y = 20 mm. |
| Delete the referenced segment while the Y = 80 mm segment survives | Both live external reference lists became empty. The cached projected geometry and both solids stayed at Y = 20 mm. FreeCAD still reported both sketches and solids as valid. |
| Reopen the saved file after deletion | Both sketches and solids remained valid with the same frozen geometry and empty live reference lists. |
| Undo the deletion and reopen a fresh save | Both live references returned and both solids stayed at Y = 20 mm. |

Deletion can silently freeze a dependent board while it still looks healthy. Editing the original line's
dimension preserved the reference in this probe. A guide implementation that replaces segments during edits
would need its own reference-lifetime tests. Shared plane sketches also put every guide on a plane in the
same source object. If William wants to expose selected guides to native Sketcher later, prototype one
hidden, defining edge per explicitly shared guide. That gives each guide a stable source object to edit in
place. Verify how FreeCAD-side edits round-trip into Napkin and decide how to handle guides with dependents
before making them deletable. The timings here cover the per-plane construction sketches only.

## Measurement and undo

The timed fixture uses forty boards made by Napkin's Rectangle and New Board operations. These produce
`App::Part` containers with `Part::Extrusion` tips. The PartDesign Pad was a separate test of a native
FreeCAD sketch workflow. The guide fixture used six distinct planes and 24 fixed construction segments per
plane. Each segment was 4 m long and had one Sketcher Block constraint. The machine was an M1 Mac mini
running macOS 15.8.3 and FreeCAD 1.1.4 (build `4fd3bf320`).

An add sample starts with an existing guide sketch on a clean 40-board document. It covers opening the
transaction, adding and blocking one line, recomputing, and committing. It excludes creating a plane sketch,
undoing the addition, and saving the file. Each timed addition recomputed two objects. The probe took 30
measurements at each starting count after a warm-up. All 93 undos, including the warm-ups, restored the guide
coordinates, flags, constraints, placement, and visibility. Save and reopen retained all six placements,
all 144 lines and their constraints, and the hidden group and sketches.

| Existing lines in the same sketch | Median add | Observed range |
|---:|---:|---:|
| 0 | 1.26 ms | 1.18–1.69 ms |
| 12 | 1.44 ms | 1.38–2.00 ms |
| 48 | 1.74 ms | 1.66–2.00 ms |

An earlier run gave medians of 0.98, 1.20, and 2.10 ms respectively. The measurements use a simple board
fixture, finite 4 m segments to stand in for infinite guides, and no dependent board from the linked-sketch
experiment.

A clean `doc.recompute()` recomputed zero objects. For the full recompute, the probe touched every object
before starting the clock. Each cell gives the medians from two passes of 20 measured calls, with the pass
order reversed on the second comparison.

| Reopened model | Objects in full recompute | Clean recompute | Full recompute | Saved .FCStd |
|---|---:|---:|---:|---:|
| 40 boards | 441 | 0.327 / 0.308 ms | 16.48 / 16.33 ms | 95,241 bytes |
| 40 boards + 6 guide sketches | 448 | 0.333 / 0.339 ms | 17.20 / 16.00 ms | 100,528 bytes |

The guide group and its 144 fixed lines added 5,287 bytes, about 37 bytes per guide including its share of
the sketch and group. The two full-recompute comparisons on this run differed by +0.72 and −0.33 ms. An
earlier run took 36–49 ms across the two models' full-recompute medians, so a small fixed overhead is
difficult to isolate from host timing variation. [Recorded benchmark results](../../probes/H303-guides-in-freecad/timings.json).

## Drawings and export

Napkin selects the source objects explicitly. `Session.write_views` passes only `SSRole == "body"` objects
to the four TechDraw views, and `worker/drawing.py` composes those views and the exported board list.
`Session.export` and `write_glb` use `Model.bodies()`, which also requires the body role and a body ID.
The sketches should sit in a plain `Guides` group with no board role, with visibility off on both the group
and its sketches. Napkin's `.FCStd` save writes those visibility flags into `GuiDocument.xml`.

The probe exported the same forty original boards with and without the six sketches. `bodies.json`,
the four TechDraw view SVGs in `views.json`, `cutlist.csv`, and `model.glb` were byte-identical.
The shop drawing SVG matched after normalizing its two printed revision labels. The GLB contained 40 board
nodes in both cases. This checks Napkin's drawing and export paths. A FreeCAD user's own drawing or export
should select only the intended source objects.

[Probe and rerun instructions](../../probes/H303-guides-in-freecad/README.md).

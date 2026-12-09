Measures FreeCAD `PartDesign::Body` feature order, edge resolution, failure modes, and transaction undo when a Pad/Pocket is inserted before Fillet, Chamfer, and ProfilePipe dress-ups; findings are in H394's Result.

Rerun:
```sh
python3 tools/freecad_probe.py probes/H394-fillets-stay-last/probe.py
python3 tools/freecad_probe.py probes/H394-fillets-stay-last/probe2.py
```

Key findings:
- **Today** (`Pad` after `Fillet`): `Group = [BaseSketch, Pad, Fillet, PushSketch, PushPad]`, `Tip = PushPad`. Pushing the `+X` face of a 100x60x20 board with a 4 mm top fillet extrudes only the remaining 16 mm face height, leaving a step (vol 138,125.8 mm³).
- **Moved before `Fillet`**: setting `body.Tip = pad` before adding `PushSketch`/`PushPad` inserts them before `Fillet` in `body.Group` (`[BaseSketch, Pad, PushSketch, PushPad, Fillet]`) and FreeCAD re-points `Fillet.Base[0]` to `PushPad`, invalidating the old mapped element names until `Fillet.Base = (push_pad, resolved_edges)` is reassigned by geometry. Re-resolving edges on the pre-dressup solid yields the full 120x60x20 board with the 4 mm fillet on top (vol 142,788.4 mm³).
- **Removed edge**: a pocket cutting away a filleted edge leaves the remaining 3 edges valid when the removed edge is dropped from `Fillet.Base`.
- **Fillet no longer fits**: thinning the board to 3 mm with an R=4 fillet leaves `Fillet.isValid() == False` (`BRep_API: command not done`).
- **Rounded face**: cylindrical fillet faces are non-planar (`Part::GeomCylinder`), already refused by `resolve_face`.
- **Stacked dress-ups** (`Fillet` + `Chamfer` + `SubtractivePipe`): re-resolving each in order (and shifting `ProfileSketch.Placement` when its spine edge moved with a pushed face) keeps all three valid on top of `PushPad`.
- **Undo**: FreeCAD's `doc.openTransaction` / `doc.commitTransaction` + `doc.undo()` restores `body.Group` order, `body.Tip`, `Fillet.Base`, and solid volume identically.

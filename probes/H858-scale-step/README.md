What it measures: how FreeCAD's Part::Scale can sit in a Napkin board, and what it does to faces and edges. Findings: FREECAD_FEATURE_MAP.md S10 and H858's Response.

Rerun, from the checkout: `python3 tools/freecad_probe.py probes/H858-scale-step/native_scale.py` (layouts, undo, save and
reopen, an ellipse pulled, an ellipsoid) and `.../kinds.py` (the kind of each face and edge after an even and an uneven Scale; a
sweep through an App::Link).

- Works: the first step in an inner Body, Part::Scale of that Body, the board's Body with the Scale as BaseFeature.
- Doesn't: scaling a feature inside another Body directly ("out of the allowed scope").
- An uneven Scale turns every face and edge into a B-spline, flat faces and straight edges too; Refine doesn't turn them back.
  An even one (Uniform) keeps planes, lines, circles and spheres.

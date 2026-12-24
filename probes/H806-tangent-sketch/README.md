Can a FreeCAD sketch attached to a curved face at a point follow it, and can a Pad or Pocket off it reach the surface? Findings: H806's Result and worker/curved_face.py.

Run each with `python3 tools/freecad_probe.py <script>` from the checkout.

- `attach.py`: a sketch on a cylinder (`MapMode = TangentPlane`, supports: the face and a PartDesign::Point) follows the radius. A Pad's second side `UpToFace` fills the gap under it exactly; `UpToFirst` gives an invalid shape.
- `scope.py`: a sketch outside the Body attached to its face is read in the Body's own coordinates, so it doesn't follow a moved board (only the sketch inside the Body is attached). On a hollow face a Pocket's second side `Length` removes what rises above the plane; `UpToFace` there removes nothing (and says it is valid).
- `bundle.py`: William's bundle 2026-12-24 005222: his circles and a rectangle, pulled in and out, volumes against FreeCAD's booleans (differences up to ~600 mm³ in 86 million on his spline face: OCC's own volume precision), then undo, redo and reopen.
- `napkin-his-board.png`, `freecad-his-board.png`: his three circles drawn in Napkin; a cut and a boss on his board, opened in FreeCAD.

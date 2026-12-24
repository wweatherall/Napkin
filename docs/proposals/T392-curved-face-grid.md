# T392 — A grid on a curved face, for placing screws (H624)

William (2026-12-17, bundle 222446): "screw should be able to snap to grid on a curved surface; some thinking through
will be required." Draft: `probes/H624-curved-grid/shots.png` (his arc-topped board; rerun in its README).

## Today
`Inference.on_grid` snaps the world coordinates the face normal doesn't point along, then slides the last one back
onto the face (H350). On a cylinder that is a *plan* grid: on the bundle's board (R 1212 mm) neighbours at a 50 mm
step land 50 mm apart at the crown but 63 mm apart near the edges, and the rows have nothing to do with the board's
edges. The worker already puts a hole's centre on the true surface and drills along its normal there
(`worker/hole.py` drill_frame), so only the *choice of point* is missing.

## Proposal: the grid is measured on the wood
Two coordinates on the face, both real lengths:
- **s** — arc length along the curved profile, counted from the face's own edge (the arc's end that is lower in
  x/y/z order, or the one the pointer is nearer to: one fixed rule, shown by the grid itself).
- **t** — distance along the straight direction (the extrusion), from the face's own edge.

The snapped point is the nearest (s, t) multiple of `Inference.grid` to the cursor's (s, t), mapped back to 3D. Spacing is
even on the wood, and rows and columns start at the board's edges, so screws sit a round distance in from them
(what a woodworker measures). Same step, same toggle, same hold-key to turn snapping off (H621) as flat faces.

Which faces: the face is *ruled by a straight direction* when it is an extrusion of a curve.
1. **Cylinder** (and arc extrusions, which FreeCAD makes cylinders): s = R·θ; exact.
2. **Extruded other curves** (spline, ogee, fillet-to-fillet chains): s = arc length of the profile edge
   (`Edge.getParameterByLength`, `Edge.Length`); t as above. Same code as 1.
3. **Cone**: s along the circle at the hit's height is not even on the wood; use s along the generator (straight,
   from the apex or lower rim) and t = arc length around the circle at that height. Spacing is even in one direction
   only; say so with the grid's cue.
4. **Sphere, torus, lofts, anything doubly curved**: no even grid exists (a sphere cannot be flattened). Fall back to the
   tangent-plane grid at the first hover point (flat grid on the plane touching the face there, projected on the
   face): even near the pointer, honest that it drifts further out. Not worth building before someone asks.

## Where it runs
Only the pick needs the face's shape, and the viewport has a mesh, not a B-rep, so ask the worker once per face
(hover enters the face, like hole's draft) for a *grid frame*: `{kind: "ruled", origin, s_dir(profile as arc: centre,
axis, radius, start angle, sweep; or a polyline of the profile with cumulative lengths), t_dir, length_s, length_t}`.
The viewport then snaps by itself at once (G01): a cylinder is closed-form (angle = s/R); a polyline interpolates by
cumulative length. The reference snap is only a draft: the worker re-projects the point on the true surface as it does now.
Show the grid on hover as faint lines on the face (G13), with the one colour already used for the grid (G20).

## Storage (G08)
A screw is stored as today: the `hole` op's `face {body, normal, point}` and `center` in model mm; the worker puts the
centre on the real surface and the hole's axis is the surface normal there. No s, t, and no element numbers.
The grid is not stored: it is recomputed from the face. Consequence: if the board's arc later changes, the screws
keep their model positions (like on a flat face), not their grid cell. Following a changed arc would need the op to store
(s, t); decide only if William asks (G04 would favour it, at the cost of a second form of position).

## What FreeCAD offers
Nothing for this natively: no grid on faces (PartDesign has no snapping; Sketcher grid is planar). Building blocks
verified in the probe: `face.Surface` (`Part::GeomCylinder`: Radius, Axis, Center), `surf.parameter(point)` -> (u, v),
`face.normalAt(u, v)`, `Edge.Length`, `Edge.getParameterByLength(d)`, `Edge.valueAt`, `face.distToShape` (all 429
grid points lay 3e-13 mm from the face). A sketch placed on the face (PartDesign Hole's own route) is planar: its
tangent-plane grid is what option 4 gives.

## Suggested build (a later job)
1. Worker `face_grid(body, face)` -> frame (cylinder + extruded curves); protocol row; hello unchanged.
2. `Inference.on_curved_grid(p, frame)`, called by Hole when the hovered face is not flat; tests: grid points lie on
   the face; spacing even; first point at the edge.
3. Hover grid drawing. Cone/sphere only after William's say.
Open question for William: count s from the board's edge (proposed), or from the middle of the arc (symmetrical
about the crown)? The probe uses the edge.

## Answered (T401, T574, H805)
William: an open curve counts in normal units from its middle; a whole cylinder gets pi*r in as many steps as its
diameter has on the ground grid (a preference goes back to normal units). Built in `Inference.curved_rule`.

### H344 — A click picks the far face through the near one

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: claude

Completes: T269

References: G03 (the app does what you point at), H310 (where it was seen), I93 (geometric selection).

Today: on some views Godot's ray against a board's trimesh collider returns the bottom face through the top. Seen in
the fillet quick section: view (-20, -40, 1.4), a 600 x 400 x 18 plank, the hit at z = 0 when aimed at z = 18. A click
on a top edge can pick the wrong face. Colliders are ConcavePolygonShape3D with `backface_collision = true`
(viewport/presenter.gd ~370); picking is viewport/inference.gd `pick` (~41-50, `intersect_ray`).

Reading path: inference.gd `pick` and `pick_board`; presenter.gd `add_collision` (~360-375); how the collider's
triangles are built from the confirmed mesh (winding and normals).

Touches: viewport/inference.gd, viewport/presenter.gd, viewport/tests/quick/fillet.gd or a new picking section.

Request: find why the ray passes the near face (winding, backface_collision, a degenerate or duplicate triangle at
the edge, the ray's origin inside the collider at near zoom...) and fix it in picking so the nearest face along the
ray always wins. Add a quick step with the view above that asserts the top face is picked.

Checks: the new step fails before the fix and passes after; quick test passes.

Result line: the cause and the fix.

Kind: bug

Response: With `hit_back_faces = true`, Godot's `intersect_ray` against the board's trimesh can return a face farther along the ray (the bottom at z = 0, through the top aimed at z = 18). Winding, normals and the collider were not at fault. `inference.gd` `_nearest_hit` now casts again, ending just short of each answer, until nothing nearer is hit; `pick` uses it for boards and drawings. New quick section `picking.gd` aims 441 rays at the top face in the fillet view: 3+ of them hit z = 0 before the fix, none after. Quick test passes (684 checks).

Result: Cause: the back-face ray test can answer with a farther triangle. Fix: repeat the ray short of each hit until the nearest remains.

Changed from the brief: none.

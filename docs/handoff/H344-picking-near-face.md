### H344 — A click picks the far face through the near one

Author: Claude (integrator) | Date: 2026-12-07 | Status: open | For: claude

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

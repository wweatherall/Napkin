### H314 — Native structure trial: Napkin's file two ways, against William's FreeCAD-made one

Author: Claude (integrator) | Date: 2026-12-06 | Status: open | For: large

Completes: T254 | Builds on: H229

References: William, 2026-12-06: he made the same model twice, in Napkin (04_Napkin_Drawings/morror array holes.FCStd, 58
objects) and by hand in FreeCAD (04_Napkin_Drawings/array example from free cadi.FCStd, 14: one PartDesign Body,
Sketch → Pad, Sketch001 on the Pad → Pad001, one LinearPattern of both), and asked to move Napkin's files toward the
native structure. He chose a trial of two structures before deciding; the array-stacking job H308 waits for it.
Where Napkin's 58 come from: each board an App::Part with its own App::Origin (8 objects each); the array as 7
separate App::Links plus an App::Placement holding its settings; the piece pulled off one copy (A50) as a second
board, 7 links to it and 7 assembly groups each with an App::Placement; each drawn line its own sketch plus a Face;
labels that are Napkin's IDs (b1_22e0…, nb1_… push). Rulings: A22c (boards are App::Part chains; copies are
links), A49 (a piece pulled off a face is its own board, in a component with it), A52 (operations stack on an array
from outside, on its component from inside), I42 (tree names), T168 and docs/spikes/t168/README.md (H229's link-array
trial: Ortho Link Array for a row, Point Link Array once a copy moves), T177, T178 (a readable tree), Q18 (chained
booleans slow down), G02 (the file stays a real, editable FreeCAD model).

Reading path: docs/spikes/t168/README.md and its rows.py and trial.py (how H229 built and checked candidates; reuse
its harness); worker/CLAUDE.md; worker/push.py (`_new_board_op`, `attach_linked_pull`), worker/move.py (arrays and
links), worker/session.py (save); both FCStd files above, read only (journals and Document.xml).

Touches: docs/spikes/t254/README.md (new), docs/spikes/t254/build.py (new, the build scripts and fixtures beside it), docs/follow-ups.md.

William's lean (2026-12-06): "I prefer part design on its surface. I think it is lower burden intellectually on
the user (but let's try to think through some problems in advance)." So weigh B fully, and answer the problems below.
If you find no real blocker for B, say so plainly: William has said the build may then go ahead without him.
Breaking changes are fine now: old files can be converted once by a Python script or rebuilt from their journals.

Problems to answer for B (each with a fixture where it can be shown):
- One solid per Body: a shape pulled off a board's face is a Pad in that board's Body by default (A53, William
  2026-12-06, replacing A49); ⌥ makes it a separate piece, its own Body in a component with the board. How do a
  component of several Bodies and an array of that component look?
- Cuts that cross boards: one Napkin push-cut through two boards becomes a Pocket in each Body. Do they share one
  sketch (a ShapeBinder or SubShapeBinder) or get a copy each, and what does FreeCAD show?
- Sketch attachment: attach every sketch by placement (or to the Body's origin planes with an offset), never to a
  generated face, so FreeCAD's topological naming can't break it (A03 keeps Napkin's own references geometric).
- Mirrors of a whole board, plane fits (resize_stock, fit), cut depth tied to another board's face (to_face, T59):
  what replaces each, natively.
- Hole runs (A22b, Q18): one Pocket from a sketch of many circles: time it for 48 holes against today.
- Solid tools (I95, H311): PartDesign::Boolean with other Bodies, or Part booleans of Bodies; which stays editable.
- Recompute time for a long chain (20 features on one Body) against today's App::Part chain.

Request:
1. Change no product code. Build in docs/spikes/t254/ with FreeCAD 1.1.4 (freecadcmd, and the GUI once to look).
2. Structure A, today's App::Part boards tidied: one Draft link array (Ortho; Point once a copy moves, per H229) for
   the row; the piece added from inside the component (A52) as a feature in the component's own definition, so the
   array repeats it with no per-copy assemblies; the three drawn lines in one sketch on their plane; readable labels
   ("Board 1", "Circle", "Push", "Board 1 row").
3. Structure B, PartDesign: each board a PartDesign Body (Sketch → Pad, cuts as Pocket); the piece as a Pad in the
   board's Body, or as its own Body when it's a separate piece of wood; the row as a link array of the Body (not a
   LinearPattern, which would fuse the boards into one solid: say if you think otherwise); lines as in A.
4. Rebuild 'morror array holes' both ways from its journal. For each, and for William's FreeCAD file: object count;
   the tree as FreeCAD shows it (a screenshot); whether each of these works by hand in FreeCAD's window and rebuilds:
   change the big circle's radius, change the row's count, move one copy, change the small piece's height, add a
   hole through one copy from outside (A52) and one through the component from inside; recompute time for 8 and 40
   copies; TechDraw and STEP export of the row.
5. What each structure costs Napkin: which op handlers change, how old files (journals) still open, what A49 (pieces
   as separate boards, in components) and A52 need in each, and anything that gets harder (face references by
   geometry, A03; plane fits; mirrors).
6. Recommend one, with the case for it, and list the build jobs it needs in order (H308 among them), each a line.

Checks: the scripts run from the worktree root and rebuild every fixture; the README's tables come from their
output; William's two files are unchanged.

Result line: the object counts (FreeCAD-made, today, A, B) and the recommendation.

Kind: trial

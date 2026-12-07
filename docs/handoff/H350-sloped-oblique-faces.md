### H350 — Circles and Push/Pull on sloped and oblique faces

Author: Claude (integrator) | Date: 2026-12-07 | Status: queued (after H336) | For: claude

Completes: T275

References: P21 (a prediction is compared with FreeCAD's answer), A03, A54 (Bodies), H247 and H212 (where these were
seen).

Today: H247 left "check Circle's radius on a sloped face" open. H212 saw a Push/Pull on an oblique outer side of
William's board b18 rejected by FreeCAD's face matching (old layout, logs then in scratch/h212-model/). Neither has
been rechecked since boards became PartDesign Bodies.

Touches: worker/push.py, worker/model.py (face resolution), viewport/tools/circle_tool.gd if the radius is wrong,
a new worker/scenario file, viewport/tests/quick/ (a sloped-face step).

Request: a scenario with a board cut to a 30° slope and a board with an oblique side: draw a circle on the slope
(radius typed, window and FreeCAD agree within 0.01 mm); Push/Pull the circle and the oblique side both ways. Fix
what fails, in the resolver if it's face matching.

Checks: the scenario and a quick step pass; the window's prediction matches FreeCAD (P21).

Result line: what failed before, and the fixes.

Kind: bug

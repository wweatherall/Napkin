### H533 — Mirror: the middle-plane snap for groups and selections, and the dashed plane

Author: opus-integrator | Date: 2026-12-12 | Status: open | For: small

Kind: feature
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: H523 (single boards' middle plane, merged 7fc2d847; its response: "it asked for group and selection bounds
and a dashed one-per-axis plane; I did single boards only and drew the usual plane ghost; kept small (C03), groups and
selections left"); William's bundle `2026-12-12 141139` ("there should be a way to make the mirror plane snap to the
middle of an object"); I104, T357 (5).

Touches: viewport/tools/move_tool.gd, viewport/inference.gd, viewport/presenter.gd, viewport/tests/quick/,
viewport/tests/suites/mirror.gd, tests/reference/mirrortest, viewport/test_tools.gd, viewport/model_files.gd (clears the snap state on model switch if any is kept)

Request:
1. H523's middle-plane snap also works on a group (its members' joint bounds, hovered from outside it) and on the current
   selection's bounds (hovering any selected board offers the selection's middle, as Move treats a selected board as the
   whole selection), on each of the three axes, keeping H523's 8 px rule so faces stay reachable.
2. The offered middle plane draws as a dashed plane outline across the object's bounds (`ctx.view.dashed`), the one most
   facing the camera first, so it reads as "the middle" and not as a face; the usual plane ghost is kept for faces.
3. Quick-test steps: two boards grouped, a third mirrored across the group's middle lands symmetric; the same with two
   selected boards instead of a group. Refresh the Mirror suite's reference only if the dashed outline changes it, and say so.

Result line: the group and selection snaps, with a screenshot of the dashed middle plane.

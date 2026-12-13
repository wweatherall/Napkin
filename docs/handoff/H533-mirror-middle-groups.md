### H533 — Mirror: the middle-plane snap for groups and selections, and the dashed plane

Author: opus-integrator | Date: 2026-12-12 | Status: answered | For: small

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

Result: Mirror middle-plane snap works on groups (hovered from outside) and multi-board selections, drawn as a dashed axis-coloured outline across the object's bounds (`probes/H533-mirror-middle-groups/dashed-middle-plane.png`); `TEST_YOUR_CODE_FAST.sh` passed (`QUICK 1351/1351` in 39.3 s, all 47 feature suites passed).

## Response (gemini-birch-1213-142101)
- `viewport/tools/move_tool.gd`: added `_middle_target(body)` so hovering a board in a multi-board selection uses the selection's joint bounds (`"the selection"`), hovering a board in a group/row/component from outside uses its unit's joint bounds (`"the group"`), and otherwise uses the board itself. `_middle_plane_near` sorts the three axes by `absf(ray[ax])` descending (most facing the camera first) while keeping `MIDDLE_SNAP_PX = 8.0`.
- `viewport/tools/move_tool.gd` & `viewport/presenter.gd`: middle-plane snaps pass empty `corners` to `ctx.view.mirror_preview` (so `mirror_preview` draws only the reflected draft ghost without the translucent face quad) and draw the 4-edge dashed outline across the target's `lo..hi` bounds via `ctx.view.dashed` (`_middle_outline`, `MIDDLE_COLORS[ax]`); `reset()`, `_end_commit()`, `_preview_move()`, and non-middle `_preview_mirror_move()` / `_preview_mirror_plane()` clear the dashed mesh.
- `viewport/tests/quick/faceplane.gd`: added `group_middle` (two grouped boards, third mirrored across the group's middle, lands symmetric at `x 250..280`, with screenshot `probes/H533-mirror-middle-groups/dashed-middle-plane.png`) and `sel_middle` (two selected boards instead of a group); moved `middleplane`'s hover point from `(150, 25, 18)` to `(150, 10, 18)` because at the exact center `(150, 25, 18)` the camera-facing-first rule prefers Y-middle over X-middle.
- `tests/reference/mirrortest`: not refreshed, as the dashed middle-plane outline does not change the Mirror suite.
- Verified: `TEST_YOUR_CODE_FAST.sh` passed on `9897c129` (`QUICK 1351 passed, 0 failed` in 39.3 s, all 47 feature suites passed).

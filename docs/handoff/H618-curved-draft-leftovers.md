### H618 — Draft leftovers on curved boards: Push triangles and a Move ghost arc (T389)

Author: opus-integrator | Date: 2026-12-17 | Status: answered | For: medium
Kind: bug
Origin: William's bundles, 2026-12-17
Item: T389
Completes: T389
References: T389, G01, W01

Today (2026-12-17): two bundles show draft geometry that shouldn't be there, both on a board made from a 2-point arc and
a pull (an arc-topped board):
- "~/Documents/Napkin/Feedback/2026-12-17 222206" ("some weird triangle artifacts on pushing"): Push/Pull (separate) over the board's side shows purple
  triangles fanned across the side and top faces (screenshot.png). Looks like the face highlight or the pull draft
  triangulating a face that has a curved edge as if it were a straight polygon.
- "~/Documents/Napkin/Feedback/2026-12-17 222552" ("artifact left behind; maybe has good reason or maybe doesn't"): after Move, a dark arc line stays in
  the air where the board was (screenshot.png). It may be a guide or the arc's own sketch edge left visible; he asks a
  coder to find out.
Replay each with `python3 tools/replay_bundle.py "<bundle>"` and its input.json.
Touches: viewport/tools/push_tool.gd, viewport/tools/move_tool.gd, viewport/presenter.gd, viewport/test_tools.gd,
viewport/tests/quick/push.gd, viewport/tests/quick/move.gd
(not viewport/model_files.gd: no new per-model state)

Request:
- Find each cause and fix it, or, for the arc line, say why it's meant to be there and make that clear on screen.
- Face highlights and pull drafts on faces with curved edges follow the curve (no triangles outside the face).

What can fail:
- Fixing triangulation for curved faces must not change flat faces' highlights. Check: an existing push suite passes
  unchanged, and a new case with an arc-topped board.

Checks: quick test; a regression case for each bundle.

Response — Codex, 2026-12-17:
Branch codex/h618-curved-draft-leftovers, commit 949a772a. No new IDs or open questions.
- 222206. The hover already follows the concave region. The cut prism shares planes with the stock, so parts of its side and top lost the depth test. The same depth-biased violet overlay now covers the drag and the committed draft until FreeCAD answers. The mesh, picking and flat face hover are unchanged.
- 222552. The dark line was the saved 2-Point Arc. Move correctly targeted only the board. The drawing layer now stops showing and snapping to a complete arc once a cut makes it a solid edge. The journal and FreeCAD sketch survive. Undo of the cut restores the drawing.
- Verified both bundles with tools/replay_bundle.py (7/7 and 17/17 operations). Used input.json and the screenshots to reproduce the gestures in reduced UI cases. Before the fix both material checks failed and the ghost survived Move and drawing rebuild. The before/after shots in scratch/before/arc_cut.png and scratch/after/arc_cut.png show the same camera and cut depth. All 75 Push checks passed. Move also checks the spare arc, Undo and Redo.
Origin: H079 older — a52d692f selected the plain cut material for both drag and commit, including faces coplanar with the stock.
Origin: H085 older — 5212f66d registered arc drawings on the saved line path, where H046 (47c3c2fa) kept every line stroke after confirmation.
Changed from the brief: viewport/profiles.gd owns saved strokes and drawing edits after the presenter split. Suppressing the duplicate there also covers reload and undo without Move-specific state.
Changed from the brief: viewport/drafts.gd owns committed draft surfaces. It now reads the same style table as the live preview.
Changed from the brief: viewport/main.gd supplies that table to the draft layer so it no longer reaches through the presenter to the window for these materials.
Changed from the brief: viewport/test_tool_context.gd supplies the corresponding materials to the headless draft fixture.
Behaviour choices: Use the existing biased cut highlight for inward pushes of drawn regions, including straight ones, because they share the same stock planes (G01, G13, viewport drawing rules).
Behaviour choices: Retire only a complete arc on the cut board that follows the saved boundary in either direction. Keep partial and unrelated drawings usable because region.lines lists every coplanar stroke (G09, I51).
Result: 949a772a; tools/TEST_YOUR_CODE_FAST.sh and clean job.py test passed, 1,540 viewport checks and all affected suites; fixed triangular gaps in arc cut previews and the ghost stroke after Move.

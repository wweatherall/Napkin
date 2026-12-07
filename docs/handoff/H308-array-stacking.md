### H308 — Operations stack on an array from outside, on its component from inside

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: large

Completes: T248

References: A52 (William, 2026-12-06, replacing A50): operations stack like FreeCAD's feature tree. From outside an array or
component, a piece pulled off a copy, or a cut through it, is one feature on top of the whole array: it happens once,
where drawn, belongs to the array and moves with it. After double-clicking in (I82), it goes on the component and
every copy gets it, as today. A later edit of the component happens beneath an outside feature, which re-applies at
the same place in the array's frame. A50 (superseded), A49 (a piece pulled off a face makes a component with that
board), I82 (arrays and components, the SketchUp way), I28, A22c, T233/H286 (how A50 was built), G02, G04.
His model 04_Napkin_Drawings/morror array holes.FCStd shows today's behaviour: a circle pulled off one of eight
array copies reached all eight (`share_piece`). Read it, don't edit it.

Today: push_tool.gd sets `share_piece` (around line 546) whenever a piece is pulled off a linked board from outside,
and worker/push.py `attach_linked_pull` gives every sibling the piece. Cuts on a linked board or array member reach
every copy (worker/move.py, A22c).

Reading path: viewport/tools/push_tool.gd around `share_piece` and the cut path; viewport/selection.gd
`context_assembly` and how "inside" is known; worker/push.py `_new_board_op` and `attach_linked_pull`;
worker/move.py (arrays, cutters on linked boards); worker/CLAUDE.md; docs/protocol.md for any op field you add.

Touches: viewport/tools/push_tool.gd, worker/push.py, worker/move.py, worker/model.py (op fields), worker tests and a
worker/scenario/ file, viewport/tests/quick/ (the linked or array section), docs/protocol.md if an op changes,
viewport/tools/CLAUDE.md, worker/CLAUDE.md, viewport/main.gd (PROTOCOL_VERSION), worker/serve.py (PROTOCOL_VERSION), worker/test_link_composite.py (pins it).

Request:
0. The structure is decided: A54 (PartDesign Bodies, Draft link-array rows), built by H316 and H317. Follow
   docs/spikes/t254/README.md's H308 notes: a one-off outside cut or joined pull is a native Part feature above the
   row, its profile and tool in the row frame; ⌥'s separate piece stays in that frame; inside edits the shared
   definition before the row with stable station ids; one transaction updates and undoes the row and its outside
   feature together; the outside feature keeps its place in the row frame when the definition changes beneath it.
   Historic `group`/`share_piece` pulls stay separate linked pieces repeated at every station (H314). Recheck
   items 1-5 against this.
1. Design first, in the Response before code: how an outside feature is stored in FreeCAD so it sits on top of the
   array (one cut of the whole array, or one board grouped with the array), how it keeps its place in the array's
   frame when the array moves, and how it re-applies after the component changes. Native FreeCAD features, exact,
   editable in FreeCAD.
2. From outside (no array or component entered): a piece pulled off a copy is added once, where drawn, and belongs
   to the array; a cut through a copy cuts that copy only, as one feature on the array. Moving the array moves them.
3. From inside (entered): as today, every copy gets the piece or cut.
4. Old files with `share_piece` ops keep opening and rebuild as they did (journals are history).
5. Undo takes back an outside feature in one step.

Checks: scenario: an array of 4 boards; from outside, a piece pulled off copy 2 exists once (one solid more than
before, at copy 2's place); a hole through copy 3 makes copy 3's volume smaller and leaves 1, 2, 4 unchanged; moving
the array moves the piece and the hole with it; then, from inside, a cut on copy 1 reaches all 4, and the outside
hole is still exactly where it was. Quick step: the same from the viewport. Old 'morror array holes' still opens
with the circle on all eight. Gate passes.

Result line: how the outside feature is stored; anything A52 doesn't settle.

Kind: feature

Response — Codex, 2026-12-06 (design)

Keep the row as the upstream native feature. A single-board row keeps its
PartDesign LinearPattern (A56), and a multi-board or irregular row keeps its
Draft link array. An outside cut uses Part Cut, and an outside joined pull
uses Part Fuse. Each links to the preceding result and to an editable profile
extrusion placed in the row frame. Option creates one independent
PartDesign Body in that same frame. A move carries the profiles and separate
pieces with the row. An inside Pad or Pocket updates the shared definition
upstream, so the outside feature recomputes at its fixed row coordinates.
Napkin keeps station IDs and reads their geometry from the evaluated result.
Each action and its visibility changes belong to one existing transaction.
An explicit journal scope selects the new path. Existing journals keep their
original shared-pull and cut behavior. The extra-solid acceptance check uses
Option, following A53.

Verified on `codex/h308-array-stacking` at `6832071f`. FreeCAD 1.1.4 reopened the five-solid example with only the
final Cut visible. The editable sketch extrusion stays under that Cut and the earlier Fuse. A native Compound
holds the separate Body and preceding row result. The viewport and worker scenarios verified one outside join,
one separate Option piece, a cut on one station, whole-row translation, an inside cut on all four copies, and
one-step undo. The worker also checked cuts on a standalone component and a Draft component row, conversion to
Point Arrays, and editable through-depth and pocket-floor ties.

Changed from the brief: `morror array holes.FCStd` has seven saved stations (the source plus six copies). All seven
retained their circles when opened and replayed. A replay with an eighth station also retained all eight circles.
Changed from the brief: A56 keeps a single-board row as a LinearPattern. The outside Part stack wraps its Body
or the Draft array, using the same placement rule in either case.
Changed from the brief: `viewport/selection.gd`, `viewport/tool_context.gd` and `viewport/selection_view.gd` expose the
entered scope to profile drawing, picking and draft replication. `viewport/test_tool_context.gd`, the viewport
harness and quick gesture tests follow A53's default join and explicit Option piece.
Changed from the brief: `worker/assembly.py` carries the stack through shared-piece row conversion and includes
outside pieces in row inventory. `worker/export.py`, `worker/plane_fit.py` and `worker/visibility.py` read the evaluated
stack for meshes, the shape cache, TechDraw and native visibility. The hook regenerated `docs/dependency-map.md`.
Changed from the brief: the recorded face and mirror suites use Option where the fixture needs distinct pieces.
The face reference includes the outside panel hole that A52 now permits and the joined shelf extension from A53.
Follow-up: the recorded Move suite reports three /3 copies at 12,000,000 mm³ each instead of 2,400,000 mm³.
The pre-H308 branch produces the same positions, volumes, cuts and operation statuses in that suite.
Result: 6832071f; day gate passed 673 viewport, 1,761 deep scenario and 349 contract checks, five recorded suites match and Move reproduces its pre-H308 difference; editable Part Cut, Fuse and Compound stack over the row or component in its own frame.

Response to A57 review — Codex, 2026-12-06

Merged main at `810813d4`. A single-board row keeps its outside Pads and Pockets after the LinearPattern in the
same Body. Inside sketches and features insert before the pattern, even with an outside feature already present.
Option keeps a separate Body that follows the row. Draft rows and standalone components keep the native Part stack.
An off-axis conversion to a Draft Point array retains the outside sketches and their fixed row coordinates. Make
Unique preserves the picked station's geometry without retaining a reference to the original pattern. The scope
rules and old-journal replay still work. The new scenario checks the single Body's Pad → LinearPattern → Pocket
sequence, an inline row where the through-Pocket reaches only one station, and Make Unique on the cut station.

Changed from the brief: A57 supersedes the earlier Part stack for LinearPattern rows. `worker/assembly.py` carries
the native profiles through shared-piece conversion, `worker/visibility.py` keeps the independent Option Body visible,
and `worker/export.py` keeps post-pattern tools out of repeated per-board cut metadata.

Move reproduced on main at `810813d4`. The recorded `movetest` reports `b8`, `b9` and `b10` at 12,000,000 mm³
each. The reference expects 2,400,000 mm³ each. Operation statuses match. The subsequent main commit
`2488b564` changes three workflow documents and leaves the running code and Move recording identical.
The reproduction ran from this worktree:

```sh
mkdir -p scratch/h308-a57-main scratch/h308-a57-baseline
git archive 810813d4 | tar -xf - -C scratch/h308-a57-main
python3 tools/job.py run -- zsh -c 'export TMPDIR="$PWD/scratch/h308-a57-baseline"; cd scratch/h308-a57-main && tools/TEST_YOUR_CODE_THOROUGHLY.sh --gate-ui-only'
```

Result: 044fd0db; quick suite passed 673 viewport, 1,717 scenario and 349 contract checks; A57 puts outside Pocket and Pad in the LinearPattern Body, with the Part stack retained for Draft rows and standalone components. Move mismatch reproduced on main 810813d4.

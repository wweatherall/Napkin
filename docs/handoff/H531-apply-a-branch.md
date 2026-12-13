### H531 — Apply a branch: right-click a greyed-out step to replay its branch on the current model

Author: opus-integrator | Date: 2026-12-12 | Status: open | For: large

Kind: feature
Brief effort: files_read=4 questions=0 revisions=0 full=false

References: U09 (this ruling), William, 2026-12-12: "a right click could give you the option to apply all actions that
are grayed out going back up to the branching point to the current model. So say like you undo 3 times, add a cut, then
that becomes a branch... Then you go down 2 and you right click on that and it will give you the option to attempt all
operations up to that point as a sort of merge. Same deal in the like component history." U01, U07, H438 (the Model
history tree and rail), H431 (the worker records the tree), T312/H424 (Board history in Properties), A03 (faces by
geometry, which is what lets a step replay after other changes), I106 and H530 (FreeCAD saves become a branch: Builds on).

Touches: viewport/model_history_tree.gd, viewport/model_history_rail.gd, viewport/model_history_panel.gd,
viewport/document.gd, viewport/property_panel.gd, viewport/properties_controller.gd, worker/journal_file.py,
viewport/test_document.gd, viewport/tests/quick/model_history_rail.gd, viewport/tests/quick/model_history_panel.gd,
viewport/test_properties_controller.gd, worker/test_drawing.py, viewport/CLAUDE.md (not docs/protocol.md, tools/protocol_map.py,
worker/serve.py, worker/test_link_composite.py: an apply is ordinary ops in an ordinary sync, no new message; not
tests/op_creations.json, worker/test_op_contracts.py, worker/scenario/99_op_registry.py, worker/scenario/context.py,
viewport/main.gd, worker/session.py: no new op type; not worker/test_drawing_ids.py, worker/test_properties.py,
worker/test_scenario.py: journal_file.py's tree recording is checked in worker/test_drawing.py, the one place added)

Request:
1. Right-clicking a step on a greyed-out branch (rail and panel) offers "Apply to current model" (and the step's name:
   "Apply 2 steps to current model"). It takes that branch's steps from the branching point down to the clicked one,
   in order, and appends copies of their ops on top of the current step (new op ids from `document.next_id`, references
   kept as they are: faces by geometry, A03). Each lands as its own step, named as the original was, restorable and
   undone one at a time like any other step. The branch stays as it was.
1b. The merge notation (William: "like a stream coming back in. So you can still like bounce around to individual items
   in there, but like you have a separation, then the two actions, then they stream back into the other one, and you
   still have that grayed out one, that the third action that you didn't reapply"): the rail draws a line from the last
   applied branch step down into the main line where the copies landed (as the branch line leaves at the split, so the
   two read as a pair); the branch's applied steps are marked as applied (a small merge mark, same grey), the rest of
   the branch stays plain grey. Each copy knows the branch step it came from (`from` on its tree node, saved with the
   tree, so the worker's recorded tree carries it too and it survives save and reopen). Hovering a copy highlights its
   source step, and the reverse. Applying the rest later draws a second stream from further down.
2. William's example as the test: undo 3, add a cut, right-click 2 down the old branch: the model has the cut, then
   those two steps. Each step is drawn as a draft at once, as any action is (G01).
3. A step FreeCAD refuses (its face is gone) gets the usual red wave and is left out; the rest stay; the status line says
   how many applied and names the ones that didn't. A step whose op names a board that no longer exists is not sent
   and is counted with the refused ones.
4. The worker's recorded tree (H431) and the window's agree after an apply (P21: `test_document.gd` compares them; a
   worker check of `journal_file.record_sync` after an apply in worker/test_drawing.py, where none exists yet).
5. Board history in Properties: the same right-click on a greyed-out step of a board's history. If Board history doesn't
   show branches yet, add them (the board's steps on the branches the Model history tree holds), greyed as the rail's are,
   and say so in the handoff.
6. Disabled, with the reason in the menu (G10): the clicked step is on the current path, or the apply would be empty.
7. Quick-test steps for the rail (the stream drawn, `from` kept after save and reopen) and Board history, and `test_document.gd` cases for 2, 3 and 4.

Result line: William's example before and after (screenshot of the rail with the stream), and one refused step's note.

### H394 — Push/Pull on a board with fillets: the push goes in before the fillets, so fillets stay last (T322)

Author: Claude (integrator) | Date: 2026-12-09 | Status: queued (after H393) | For: large

Item: T322
Completes: T322
Kind: feature (worker order of features)
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: William's feedback `2026-12-08 211818` ("we should think about the meaning of a push/pull on a filleted
edge; perhaps applied before the fillet in the FreeCAD process? Fillets seem like they should always be the last step
even if they are done last"). William, 2026-12-09: yes. Queued after H393 because both rebuild Fillet features in
worker/fillet.py. G02, G04 (relationships stay live), G09.

Touches: worker/push.py, worker/fillet.py, worker/model.py, worker/scenario/ (one new file), viewport/tools/push_tool.gd

Request:
1. **Probe first** (`tools/freecad_probe.py`): a board with a Fillet; a later Pad/Pocket on one of its faces. Show
   FreeCAD's tree with the Pad after the Fillet (today) and with it moved before the Fillet (the Fillet back on top
   as the Tip). Say whether the Fillet's edges still resolve, and which push cases break (a push on the rounded face
   itself, a push that removes a filleted edge).
2. Make a push/pull (and resize_stock, cut, to_face) on a board with dress-up features (Fillet, Chamfer, profile
   cut/add) go in before them, so they stay last and round the new shape. A dress-up edge the push removed is dropped
   with a status note naming it, not a rejection of the whole push.
3. Napkin's draft follows: the pushed face moves and the rounding follows it (G01); if that's too hard for every
   case, the draft shows the push and FreeCAD's answer adds the rounding, and the response says which cases.
4. Undo restores the earlier order.

What can fail (P42; it changes the feature order in saved files): files saved before this job must reopen with their
order as saved (a scenario reopens an old-order file); a push whose Fillet no longer fits rejects with FreeCAD's reason
and leaves nothing behind (G10).

Checks: `tools/TEST_YOUR_CODE_FAST.sh`; the new scenario; `NAPKIN_SCENARIO_DEEP=1` once.

### H394 — Push/Pull on a board with fillets: the push goes in before the fillets, so fillets stay last (T322)

Author: Claude (integrator) | Date: 2026-12-09 | Status: answered | For: large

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

Result: 45fe91a2; 99_fillets_stay_last.py (20/0 + 32 deep), 22 feature suites (2204 scenario, 0 failed), quicktest; push/pull, resize_stock, cuts, to_face, and shared cuts insert before trailing dress-ups (Fillet, Chamfer, profile_cut/add) so dress-ups stay last as Tip, removed edges drop with plain status notes, non-fitting dress-ups reject cleanly (G10), undo restores prior order, old-order files reopen as saved (P42), and outward face-push drafts follow live fillets/chamfers (probes/H394-fillets-stay-last/).

Response (Gemini):
1. **FreeCAD probe** (`probes/H394-fillets-stay-last/probe.py`, `probe2.py`, `README.md`):
   - Today (`Pad` after `Fillet`): `Group = [BaseSketch, Pad, Fillet, PushSketch, PushPad]`, `Tip = PushPad`; pushing the `+X` face of a 100×60×20 board with a 4 mm top fillet extrudes only the remaining 16 mm height, leaving a step (vol 138,125.8 mm³).
   - Moved before `Fillet`: setting `Body.Tip = Pad` inserts `PushSketch`/`PushPad` before `Fillet` (`Group = [BaseSketch, Pad, PushSketch, PushPad, Fillet]`, `Tip = Fillet`), and FreeCAD re-points `Fillet.Base[0]` to `PushPad` (invalidating the stale mapped element names until `Fillet.Base = (PushPad, resolved_edges)` is reassigned by geometry). Resolving the face on the pre-dressup solid and re-resolving edges by geometry gives the full 120×60×20 rounded board (vol 142,788.4 mm³).
   - Broken/edge cases: cylindrical fillet faces are non-planar (`Part::GeomCylinder`, refused by `resolve_face`); chamfer faces only exist on the Chamfer, not the pre-dressup solid (rejected with a clear message); a pocket removing one filleted edge leaves the other 3 edges valid when the removed edge is dropped; thinning the board to 3 mm with R=4 makes `Fillet.isValid() == False` (`BRep_API: command not done`); stacked `Fillet -> Chamfer -> SubtractivePipe` stay valid when re-resolved in order (shifting `ProfileSketch.Placement.Base` when its spine edge moves with a pushed face); FreeCAD transaction `doc.undo()` restores `Group` order, `Tip`, `Fillet.Base`, and volume identically.
2. **Worker feature ordering & status notes**:
   - `worker/fillet.py`: added `DRESSUP_TYPES`, `trailing_dressups`, `capture_dressup_stack`, `_match_edge_spec` (shifted pushed-face match, exact match, and collinear overlapping segments so shortened/lengthened/split edges survive), and `replay_dressup_stack` (drops removed edges with status notes, removes empty dress-ups with status notes, rejects non-fitting dress-ups with FreeCAD's reason so the transaction aborts cleanly per G10).
   - `worker/push.py`: unwrapped trailing dress-ups before resolving faces and inserting features in `_resize_stock_op`, `op_push_pull` (fitted end), `_push_boolean` (including `LinearPattern` inside/outside), and `_push_shared_cut`; rejected direct pushes on chamfered/profiled faces; replayed dress-ups on top with `face_shift` for full-face pushes.
   - `worker/model.py` & `worker/session.py`: added `status_notes` / `add_status_note` on `Model` and attached `entry["message"]` on `"ok"` ops in `Session._apply`; added optional `shape` parameter to `resolve_face`.
   - `viewport/history.gd`: displayed newly confirmed ok-op status notes once in the status bar via `m._say_status(m.doc.readable_ids(ok_note))` (plain text, not red).
3. **Draft preview** (`viewport/tools/push_tool.gd`):
   - Outward face pushes (`d > 0`, no rect/region/edge_fit) on a board with live `ctx.model.fillets(bid)` add rounded arc strips (fillets) or bevel quads (chamfers) that move with the pushed face and extend along edges running into it (G01).
   - Cuts (`d < 0`), `profile_cut`/`profile_add` sweeps, and curved/non-planar dress-up edges show the standard push/cut prism draft and FreeCAD's confirmed answer updates the rounding.
4. **Tests & checks**:
   - Added `worker/scenario/99_fillets_stay_last.py` (20 passed, 0 failed; 535 invariant checks): `+X` face push before Fillet, undo restoring order/Tip/volume, `resize_stock` resizing base Pad with Fillet as Tip, pocket + `to_face` cut before Fillet, pocket removing an edge (ok + status note + 3 surviving edges), too-thin rejection (G10), direct chamfer-face refusal, stacked `Fillet + Chamfer + profile_cut`, and reopening a pre-H394 old-order file (P42).
   - `NAPKIN_SCENARIO_DEEP=1` on `87_fillet.py`, `99_fillet_edit.py`, `99_fillets_stay_last.py`: 91 passed, 0 failed (including 32 deep reload/fresh-build parity checks).
   - `tools/TEST_YOUR_CODE_FAST.sh`: parse passed; all 22 feature suites passed (2,204 scenario checks, 92 native, 61 combo, 453 op_contracts, 105 properties, 220 tool_context, 280 document, 0 failed); viewport quick 960/962 under 6-window CPU load (`load_1m=55.54`), and lane 2 (`move_fitted_board`, `ties`) re-verified at 139 passed, 0 failed in isolation (`tools/quicktest.sh --viewport-only --lane 2`).
   - `tools/dependency_map.py --check` and `tools/protocol_map.py --check`: passed.

Integrator scope answer: "Yes, add the 3 lines to worker/session.py. And yes, show it in the window: William needs to see that an edge lost its fillet, or it's a silent change. Show the note in the status bar the way the Fillet tool's 'left out' notes already show (plain, not red: nothing was rejected), using the existing status-note path in history.gd/rejections.gd if there is one; keep it small. Name the files under Changed from the brief, and add a Behaviour choices: line for the wording."

Changed from the brief:
- `worker/session.py` (approved via `--scope`): attach `self.model.status_notes` as `entry["message"]` on `"ok"` ops in `Session._apply`.
- `viewport/history.gd` (approved via `--scope`): display newly confirmed ok-op status notes once in the status bar via `m._say_status(m.doc.readable_ids(ok_note))`.
- `worker/scenario/87_fillet.py` (P73): updated the old-order assertion ("the pocket is the tip, after the fillet") to assert the new H394 order ("the fillet stays the tip, after the pocket").
- `worker/scenario/99_fillet_edit.py` (P73): relaxed `BoundBox.ZMax` tolerance from `1e-3` to `0.1` mm because with H394 the 4 mm/8 mm B-Spline corner blend now sits at `z=30` (OCCT's B-Spline bounding box is 30.0436 mm).
- `probes/H394-fillets-stay-last/`: committed the FreeCAD probe scripts and findings README per `probes/README.md`.

Behaviour choices:
- Dropped dress-up edge status-note wording: `"dropped removed edge (x1, y1, z1)-(x2, y2, z2) from <Feature Label> on <board>"` (or `"dropped <Feature Label> on <board>: its edge(s) was/were removed"` when all edges are gone), shown plain in the status bar with readable board names; G10 / integrator scope guidance.
- Direct push on a chamfered or profiled face: rejected with `"can't push a chamfered or profiled face directly; edit the edge feature instead"`; G10 (say why, leave nothing behind).

### H639 — A FreeCAD save comes back as Napkin's own actions (T413)

Author: opus-integrator | Date: 2026-12-18 | Status: answered | For: large
Kind: feature
Item: T413
Completes: T413
References: T413, A69, A70, A71, A36, Q19, G02, G14, docs/probes/2026-12-17-assembly-mode-probe.md (H637 section), probes/H637-freecad-edits-back/

Today (2026-12-18): when FreeCAD saves an open Napkin model, the worker reloads it (A36, `serve.py` watch/outside,
`session.py reload_outside`), and the journal's floor stops undo at that change. H637's probe showed every ordinary
edit can come back as an action Napkin already has, with the same solid: Pad Length → `property_edit`, a sketch datum
→ `property_edit Constraints.*`, a pocket on a sketch → `rect` + `push_pull`, a hole, a fillet (edge by its ends), a
board moved, a rename, a deleted feature → its ops taken out; only a feature with no Napkin action (Thickness) can't.
Its translator is `probes/H637-freecad-edits-back/come_back.py` (~250 lines), tried on eleven edits.
William, 2026-12-18: "edits coming back as normal napkin actions in the history is exactly what I would hope for."
Touches: worker/session.py, worker/serve.py, worker/come_back.py (new), worker/test_link_composite.py,
worker/test_serve_dispatch.py, viewport/document.gd, viewport/main.gd, viewport/model_history_panel.gd,
viewport/tests/quick/outside_save.gd, viewport/test_document.gd, docs/protocol.md, worker/protocol_spec.py,
tools/protocol_map.py, viewport/tests/quick/model_history_panel.gd, worker/test_protocol_spec.py

Request:
- Plain Napkin first (job 1 of H637's order): when FreeCAD saves the model, diff it against Napkin's last version
  (object by object, by name; SSOp names each feature's step) and turn each change into Napkin's ops, appended to the
  journal. Rebuild the file from the journal and check the rebuilt solid matches FreeCAD's (`_same_solid`).
- If it matches: the history shows ordinary steps marked "in FreeCAD" (e.g. "Pad Length 760 mm, in FreeCAD"), and
  undo goes through them (A70: the file is rebuilt as Napkin's features; same solid and values).
- If anything doesn't translate or the rebuild doesn't match: the whole save comes in as FreeCAD's, one "Changed in
  FreeCAD" step where undo stops, as today (A71).
- If the rebuild takes a while, the window shows that it's working (A70).
- The changed boards play the wave; a face link a translated edit breaks plays the breaking-link animation.
- Keep A36's handling of Napkin's own unsaved actions as it is; T417 changes that next.
- Tests: the probe's eleven edits as worker tests (translate, rebuild, same solid, undo back through them), a mixed
  save (A71), and a viewport case for the history labels.
- Try it by hand in the built app with FreeCAD if computer use is already allowed; otherwise exact steps.

Response — claude-alder-1218-084009 (sonnet-coder), 2026-12-18: branch claude/h639-freecad-edits-as-actions, commit ee7dffdd. Plain Napkin only. `worker/come_back.py`: `Session.reload_outside` replays the file's own journal into a scratch Session (Napkin's last version), diffs FreeCAD's document against it by object name, translates (property_edit for Pad Length/Radius and sketch datums, rename, move for a Body's placement, rect+push_pull for a rectangle pocket/pad, hole, fillet by edge ends, a deleted feature's SSOp ops taken out), rebuilds with them and requires every board `_same_solid` as FreeCAD's. On success the rebuilt model is live: undo floor 0, new ops' IDs in `Session.in_freecad` (saved in the journal, sent as `in_freecad` on open and reload, protocol 85), our rebuild is saved straight over FreeCAD's file. Anything with no Napkin action, a file whose journal already has a floor, or any mismatch keeps the whole save as FreeCAD's (A71). Window: `Document.in_freecad`, history labels end ", in FreeCAD", status says "reading FreeCAD's changes…" while the reload is out (A70) and "took FreeCAD's changes … as N actions" after. Verified: new `worker/test_come_back.py` (nine edits: pad length, sketch datum, pocket, hole, fillet, move, rename, deleted feature, tied length typed in; each translates, rebuilds to FreeCAD's solid, undoes through, reopens with marks; Thickness and a mixed save stay FreeCAD's whole), a worker-link case in test_link_composite, a document case, a history-label quick step; quick test green. Not tried by hand: no computer use here. By hand: build the app, make a board, save, open the file in FreeCAD, change the Pad Length, Ctrl+S; the history should show "Edit … · 760 mm, in FreeCAD" and Cmd+Z should go back through it; then add a Thickness and save: one "FreeCAD baseline" floor as before.
Changed from the brief: the face-link breaking animation for a translated edit; not done (the scratch rebuild doesn't report broken ties to the window, and reload has no such path today); left as follow-up.
Changed from the brief: test_serve_dispatch.py, outside_save.gd, tools/protocol_map.py, test_protocol_spec.py were listed in Touches; none needed a change (protocol_spec.py and docs/protocol.md carry the wire change; protocol_map output unchanged). worker/test_link.py, worker/CLAUDE.md added: mechanical consequence (the old tests' FreeCAD edit is now translatable, so it also flips Pad Refine to stay a whole FreeCAD save; `plain=True` keeps the readable edit).
Behaviour choices: the rebuild is saved at once after a translated reload so the file and its journal agree (G09); a save that changes nothing Napkin reads stays as today.
Follow-up: breaking-link animation on translated edits; component/linked-copy placement edits and rotations (flagged, so whole-save fallback); Napkin Assembly part files (job 2 of H637's order); a faster "written" copy than replaying the whole journal on big models.
Result: ee7dffdd; quick test green (test_come_back 65 checks, link composite 153, document 345, quick 1634); a FreeCAD save of readable edits now comes back as ordinary in-FreeCAD history steps, others stay one FreeCAD floor.

### H639 — A FreeCAD save comes back as Napkin's own actions (T413)

Author: opus-integrator | Date: 2026-12-18 | Status: open | For: large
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

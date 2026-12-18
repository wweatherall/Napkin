### H640 — Napkin's unsaved actions go to a branch when FreeCAD saves (T417)

Author: opus-integrator | Date: 2026-12-18 | Status: open | For: medium | Builds on: H639
Kind: feature
Item: T417
Completes: T417
References: T417, A72, A36, Q19, T65, G09

Today (2026-12-18): when FreeCAD saves a model while Napkin has actions not yet saved, A36 waits up to 10 s, then asks
"Use FreeCAD's version" (Napkin's actions go to the journal's dropped list) or "Keep Napkin's" (FreeCAD's file copied
aside). William, 2026-12-18 (A72): "if both are edited and the freecad is saved, then the napkin section gets moved to
a branch in the history." The history already has branches (the undo tree, H569).
Touches: worker/serve.py, worker/session.py, worker/test_link_composite.py, worker/test_serve_dispatch.py,
viewport/document.gd, viewport/main.gd, viewport/model_history_panel.gd, viewport/tests/quick/outside_save.gd,
viewport/test_document.gd, docs/protocol.md, worker/protocol_spec.py, tools/protocol_map.py,
viewport/tests/quick/model_history_panel.gd, worker/test_protocol_spec.py

Request:
- No dialog. FreeCAD's save becomes the history's line (taken in as T413 does: as actions where it can, else one
  "Changed in FreeCAD" step). Napkin's unsaved actions move to a branch off the point FreeCAD's version started from,
  shown in the history like any other branch, and you can go back to them.
- Nothing is lost: FreeCAD's file is never written over without its version being in the history first.
- Replace A36's dropped list with the branch; existing journals with a dropped list open with it as a branch.
- A stuck or crashed worker still goes to worker.log and the window says so.
- Tests: Napkin actions pending + FreeCAD save → branch holds them, line is FreeCAD's, going back to the branch
  restores Napkin's model; reopen keeps both; an old journal's dropped list becomes a branch.

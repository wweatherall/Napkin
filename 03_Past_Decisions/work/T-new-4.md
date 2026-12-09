# T-new-4 — Push/Pull on thin filleted face: William couldn't push b1's left face in wall mount.FCS...

Status: Open | Covers: viewport/tools/push_tool.gd, worker/push_pull.py

Push/Pull on thin filleted face: William couldn't push b1's left face in wall mount.FCStd where 13 mm fillets leave a 1.325 mm flat strip (2026-12-08 205545)

Result / next step: From replay & ops.json: repeated small drags/clicks on b1 left face ([-1,0,0]) produced no push_pull/resize_stock op (while back face rs16 worked earlier). Needs reproduction on wall mount.FCStd to see if _push_drag projects 0 mm or resize_stock/push_pull refuses.

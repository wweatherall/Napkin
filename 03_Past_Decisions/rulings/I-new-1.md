# I-new-1 — Feature order (T415): in a board's FreeCAD Body, screw holes go last, fillets, chamfers...

Status: Active | Subject: Push/Pull | Principles: G02, G14 | Date: 2026-12-18
Replaces / replaced by: Builds on T322 (fillets stay last, H394); replaces H629's exception (a hole on a dress-up's own face went after it; now every hole does)
Where in the code: worker/fillet.py (trailing_dressups, op_bake), worker/hole.py, viewport/property_panel.gd

Feature order (T415): in a board's FreeCAD Body, screw holes go last, fillets, chamfers and edge profiles second to last, and everything else before them. A push, pull or cut goes in under the dress-ups and holes, which are put back on top and follow the board; a new fillet, chamfer or edge profile goes in under the holes; a new hole goes on top. So Push/Pull never lands on a fillet. Right-click a fillet, chamfer, edge profile or screw hole step in Properties and pick Bake in: it moves into the board's ordinary steps, so later steps go on top of it (a chamfer on a hole's rim, a push of a chamfer's face) and it no longer moves to the end.

Why: William, 2026-12-18: 'T415, I think the new logic has to be: screws last applied, fillets second to last and everything else before. Thereby preventing push or pull on a fillet. However, I'm thinking there might be a command to bake in the fillets and screw holes, by right clicking them.'

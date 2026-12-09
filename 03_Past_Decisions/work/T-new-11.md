# T-new-11 — Push/pull on a filleted edge / keeping fillets last in FreeCAD's order: decide how push...

Status: Open | Covers: worker/push_pull.py, worker/fillet.py, G02

Push/pull on a filleted edge / keeping fillets last in FreeCAD's order: decide how pushing a face or edge on a filleted board interacts with existing fillets (2026-12-08 211818)

Result / next step: Recommendation (G02): in FreeCAD PartDesign, inserting Pad/Pocket before Fillet (reordering Fillet to the tip) matches parametric CAD practice so dress-up features stay last, provided topological edge refs on the Fillet still resolve after the earlier edit.

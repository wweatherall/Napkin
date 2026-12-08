# I-new-1 — Rotate turns only Placements; a live fit follows a turn of its board or its target, and...

Status: Active | Subject: Move, copies and arrays | Principles: G04, G10, G02, G03 | Date: 2026-12-08
Replaces / replaced by: —
Where in the code: worker/rotate.py fit_partner, fits_touched; viewport/tools/rotate_tool.gd

Rotate turns only Placements; a live fit follows a turn of its board or its target, and a turn after which the fit can't reach its face (it would pause) is refused, naming both boards

Why: probes/H370-rotate-fit: refit reaches a turned face at its new angle and stays a valid solid for small turns (Butt to plane squares the end where the face's plane meets the board); a quarter turn of the fitted board pauses the fit and leaves it 400 mm short. G04 keeps fits live, G10 refuses the broken case. Angle sign: counter-clockwise when the axis points at you (right-hand rule), as FreeCAD's Rotation.

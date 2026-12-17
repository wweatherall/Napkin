# I-new-1 — A bare number takes the model's units in Properties length cells too, and wherever it i...

Status: Active | Subject: Measurements | Principles: G06 | Date: 2026-12-17
Replaces / replaced by: —
Where in the code: worker/length_input.py bare_terms_in_unit and _FEET_TAIL, viewport/units.gd twin; default_unit on property_edit and unfit ops (worker/object_properties.py, plane_fit.py, viewport/properties_controller.gd)

A bare number takes the model's units in Properties length cells too, and wherever it is added to or taken from a length: 1' 6 is 1′ 6″, 10 mm + 5 is 10 mm plus 5 model units. Beside * or / it stays a factor. A sole unit at the end still covers the arithmetic before it (I35), so 5 + 10 mm stays 15 mm.

Why: Your words, 2026-12-17 (voice): you accepted both suggestions of the bare-numbers probe (docs/probes/2026-12-17-bare-numbers-probe.md), 'All right. Sounds good.'

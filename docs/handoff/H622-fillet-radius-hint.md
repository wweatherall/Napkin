### H622 — Fillet: say "type a radius" at the cursor, and start from the last radius (T394)

Author: opus-integrator | Date: 2026-12-17 | Status: open | For: small
Kind: feature
Item: T394
Completes: T394
References: T394, G06

Today (2026-12-17): Fillet's status line (fillet_tool.gd `hint()`) says "type a radius and Return", but nothing near the
cursor does, and the radius starts empty each time.
William's bundle "~/Documents/Napkin/Feedback/2026-12-17 223347": "should have a tool tip to suggest that you start typing radius; perhaps also have a
default or last used as default".
Touches: viewport/tools/fillet_tool.gd, viewport/tests/quick/fillet.gd
(not viewport/test_tools.gd: the cases go in tests/quick/fillet.gd)

Request:
- Once at least one edge is listed, the cursor label (as Push shows "to face behind") says "type a radius" (Chamfer:
  "type a distance"; a profile: "type a size").
- The Measurements box shows the last radius used in this model (else 1/8" or 3 mm by the model's units) as a
  suggestion: Return alone applies it; typing replaces it. Remember Fillet, Chamfer and each profile apart.

What can fail:
- Return with nothing listed must still do nothing. Check: a viewport case for Return-with-default and for typed-over.

### H622 — Fillet: say "type a radius" at the cursor, and start from the last radius (T394)

Author: opus-integrator | Date: 2026-12-17 | Status: answered | For: small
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

## Response

Done on `claude/h622-fillet-radius-hint` (commit fbc5f795).

- Cursor label (`fillet_tool.gd` `tip()`): once a face or edge is listed it reads "Fillet: type a radius, or Return for
  1/8"" (Chamfer: "type a distance"; a profile: "type a size"). Nothing listed: no label.
- Measurements box (`vcb_value()`): shows the suggestion while nothing is typed. Return alone (`enter_pressed()`, called
  by the box with nothing typed) applies it through `typed()`; typing replaces it. With nothing listed Return still does
  nothing (no rejection, no op).
- The suggestion is the last size typed for that variant in this window (Fillet, Chamfer, each profile apart; the key is
  `variant()` plus the profile's name). Else `ctx.ui.default_length()`: 1/8" (3.175 mm) when the model's default unit is
  inch/foot/yard, else 3 mm.
- Quick test (`tests/quick/fillet.gd`, after the Esc step): the label, the suggestion's value, Return alone makes a 3 mm
  fillet on the face's four edges, typing 4 over it makes 4 mm, Return with nothing listed makes nothing, and Chamfer
  suggests the model's default until a distance is typed. Fillet section: 20 passed, 0 failed; the full quick run
  1556 passed, 0 failed; feature tests all passed.

Result: fbc5f795; quick 1556 passed, feature tests passed (30e8855); cursor label and Return-default suggestion in fillet_tool.gd, quick cases in tests/quick/fillet.gd.

## Changed from the brief

- Outside Touches, a mechanical consequence (P73): `viewport/tool_context.gd` gets `UiCapability.default_length()`,
  `viewport/measure_box.gd` gets `default_length_mm()` (the model's default unit, read from its units), and
  `viewport/test_tool_context.gd` adds `default_length` to the pinned `ui` allowlist.

## Behaviour choices

- "The last radius used in this model" is kept per window (one window = one model, AGENTS.md). Switching models inside a
  window keeps the last value, so it can carry over from another model. A journal-derived value would need the document's ops,
  which tools can't read; say if you want it done that way.
- The cursor label shows the suggestion too ("or Return for 1/8""), so the default is visible where the eye is.
- The label appears once any row is listed (an edge, a face or a board), not only edge rows.

## Follow-up

- Remembered size is not persisted across launches (settings.cfg); only this window's session.


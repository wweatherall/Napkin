### H230 — Properties panel: selecting a polygon board fails, and the native properties section misbehaves

Author: Claude (integrator) | Date: 2026-11-29 | Status: answered | For: either

References: T46, I69. William, 2026-11-29: "figure out what the runtime error is when I go to select shapes";
"When you click other native properties, it's dead, nothing happens"; "The native FreeCAD properties shows a glitch
in its width."

Today:
- Reproduced by the integrator: `object_properties.inspect` raises `RuntimeError: shape is invalid` for boards built
  from a Polygon sketch. `describe` reads `.Volume` of every `Part::PropertyPartShape`, and the sketch's
  `InternalShape` is null. One such value fails the whole panel. The app's worker.log shows the same error.
- The other two are not reproduced. `viewport/property_panel.gd` `_show_feature` adds the "Other native properties"
  button above a hidden `details` box. The first bug may explain them; check, don't assume.

Reading path: worker/object_properties.py (`describe`, `inspect`); viewport/property_panel.gd; viewport/CLAUDE.md.

Touches: worker/object_properties.py, worker/test_properties.py, viewport/property_panel.gd,
viewport/tests/quick/properties.gd.

Request:
1. A null or unreadable shape (or any one unreadable value) shows as such in its row; the rest of the panel loads.
2. Reproduce the dead button and the width glitch in the app. Fix what you reproduce; for what you can't, say what
   you tried and ask the integrator.

Checks: a named feature test inspects a polygon board (and a linked copy of it); a quick-test step clicks "Other
native properties" and sees rows appear, and checks the panel keeps its width with the section open. Full gate.

What can fail (P42):
- A test that builds a fresh rectangle only: its shapes are never null. Use a polygon.
- A width check on a hidden panel passes without measuring anything.

Response — Codex, 2026-11-29 (`codex/h230-properties-errors`, `0a5c0f7`):

- Reproduced FreeCAD 1.1.4's `shape is invalid` on a polygon sketch's null `InternalShape`. The native fields now show a read-only `Null shape` or `Unreadable` row and keep the other fields visible. Verified the polygon board, its linked copy, and an unreadable non-shape getter.
- Reproduced the apparent dead button in the app by scrolling to **Other native properties** and clicking it at the bottom of the scroll area. The first extra row appeared below the viewport. Opening the section now scrolls that row into view.
- Reproduced the width glitch with a long sketch label. The feature picker grew the panel from 350 to 596 pixels and pushed its right edge outside the window. The panel now stays at 350 pixels when opening both sections and when selecting the long label.

Result: 0a5c0f7; full merge gate passed with 465 quick viewport checks, 105 Properties checks, and the full viewport suites; polygon inspection and the two native-properties UI regressions fixed.

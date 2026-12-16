### H604 — Keep every toolbar icon and hit target in place (T377)

Author: cedar | Date: 2026-12-16 | Status: open | For: large
Kind: bug
Origin: Live Napkin review with William, 2026-12-16, selecting and deselecting a rectangular board.
Item: T377
Completes: T377
References: T377, H378, H507, P111
Brief effort: files_read=3 questions=0 revisions=0 full=true

Today (2026-12-16): At 1280 wide Undo moved from about x849 to x865 when a board was selected. Redo and Export moved too. It reversed on deselection.
Reading path: viewport/ui.gd toolbar construction, set_button_face and group state, viewport/tests/quick/registry.gd. Trace changing minimum sizes and state-dependent controls.
Touches: viewport/ui.gd, viewport/tests/quick/registry.gd

Request:
- Reproduce and identify the source of horizontal drift. Keep all persistent toolbar icons, arrows and click areas stationary at fixed window size across selection, grouping eligibility, tool variants, disabled states and undo/redo. Preserve clear state feedback, accessible tooltips and menus. Let genuine resizing adapt without clipping. Avoid hardcoded screen coordinates.
- Add a focused regression that measures actual global button rectangles after layout settles across those transitions. Show it fails before the fix.

What can fail:
- A fixed icon can hide a moving or overlapping click target. Check both split-button regions and adjacent buttons at 1280 and a narrow supported width in viewport/tests/quick/registry.gd.

Checks: Include before/after coordinate deltas and a repeatable manual sequence. Confirm Undo and Redo under a stationary pointer as selection changes.

### H604 — Keep every toolbar icon and hit target in place (T377)

Author: cedar | Date: 2026-12-16 | Status: answered | For: large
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

Response — Gemini (gemini-maple-1216-090400), 2026-12-16:
- Branch: `gemini/h604-stable-toolbar` | Commit: `dcc1d8e1`
- Root cause: `viewport/ui.gd` `_make_theme()` defined `normal`, `hover`, `pressed`, `hover_pressed`, and `focus` styleboxes for `Button` (`pad = Vector2(12, 3)`), `Segment` (`Vector2(6, 3)`), and `SegmentArrow` (`Vector2(1, 3)`), but omitted `disabled` styleboxes on all three. Disabled buttons fell back to Godot's default `Button/disabled` stylebox (`content_margin_left/right = 4`), making disabled push buttons 16 px narrower (`38` vs `54` px) and disabled `SegmentArrow` buttons 6 px wider (`21` vs `15` px). That also hid a 1 px overflow at 1280 wide (`1255` px at startup vs `1281` px once `Solid` and `Group` both enabled), and shrinking the window below the single-row width clipped the right-hand controls.
- Fix (`viewport/ui.gd`):
  - Added matching-padding `disabled` styleboxes (with muted disabled background/border plus `font_disabled_color` and `icon_disabled_color = Color(1, 1, 1, 0.38)`) for `Button`, `Segment`, and `SegmentArrow`, and added a `ToolbarButton` variation (`pad = Vector2(8, 3)` in every state, `46 × 40` px at 30 px icons) for all 7 toolbar icon push buttons so the entire single-row toolbar fits cleanly inside 1280 px (`1225 px` at 30 px icons, `969 px` at 20 px, `1490 px` at 40 px).
  - Cleared `b.text` whenever an icon is applied in `set_button_face`, `set_icon_px`, and `sync_variant_faces`, and re-applied `icon_max_width` on variant face switches.
  - Added adaptive two-row wrapping (`_toolbar_stack`, `_toolbar_row`, `_toolbar_overflow`, `toolbar_single_row_width()`, `_layout_toolbar()` connected to `root.resized` and `set_icon_px`) so narrow windows (e.g. `960 px` at 30 px icons) wrap the trailing controls onto a second row without clipping or hardcoded coordinates, and restore cleanly to one row when widened back.
  - Removed `m.menus.run` reach-throughs on the modified toolbar button lines in favor of `ui.run_menu`, and used local module refs in `viewport/tests/quick/registry.gd`.
- Regression (`viewport/tests/quick/registry.gd`): added `_toolbar_stability()` measuring settled global button rectangles across 0/1/2-board selection, grouping/entering/ungrouping, all 6 tools' variants, Solid/Export face changes, Grid/New board toggles, disabled styling/tooltips/menus, stationary-pointer Undo and Redo clicks as selection changes, and narrow-width (`~960 px`) wrap + restore to `1280 px`.
- Before/after coordinate deltas (1280 wide, 30 px icons):
  - Before (`quicktest.sh --section registry`, 5 failed in `toolbar_stability`):
    - 0 -> 1 board selected: `Group (⌘G)` `dw=+16.0`; `Group actions` `x=799.0->815.0 (+16.0)`; `Undo (⌘Z)` `x=822.0->838.0 (+16.0, center 849.0->865.0)`; `Redo (⇧⌘Z)` `x=884.0->900.0 (+16.0)`; `Export` `x=946.0->962.0 (+16.0)`; `Export options` `x=1000.0->1016.0 (+16.0)`.
    - 0 -> 2 boards selected: `Solid: Union` `dw=+16.0`; `Solid tools` `dx=+16.0, dw=-6.0`; `Group (⌘G)` `dx=+10.0, dw=+16.0`; `Group actions` `dx=+26.0`; `Undo (⌘Z)` `x=822.0->848.0 (+26.0)`; `Redo (⇧⌘Z)` `x=884.0->910.0 (+26.0)`; `Export` `dx=+26.0`; `Export options` `dx=+26.0`; right-hand controls (`Grid snap`, `New board`, `Properties`, `Feedback`) shifted `+1.0` from `1281 px` overflow.
    - Group selected: `Solid` enabled / `Group` disabled shifted `Undo`/`Redo`/`Export` `+10.0 px`.
    - Narrow `~960 px` window: `Export`, `Export options`, `Grid snap`, `New board`, `Properties`, and `Feedback` clipped past `x=960` (`x=946..1245`), plus the same `+16/+26 px` selection drift.
  - After (`quicktest.sh --section registry`, 18 passed, 0 failed):
    - All persistent toolbar buttons and split arrows: `dx=0.0, dy=0.0, dw=0.0, dh=0.0` across every transition at both `1280 px` and `~960 px`.
    - Stationary pointer over Undo (`[P: (832.0, 7.0), S: (46.0, 40.0)]`, `delta=(0.0, 0.0)`) and Redo (`[P: (886.0, 7.0), S: (46.0, 40.0)]`, `delta=(0.0, 0.0)`): clicks hit Undo with 1 board selected and Redo with 2 boards selected without moving the pointer.
    - Narrow `~960 px` window: zero clipping, zero overlap, aligned split buttons, zero drift, and single-row height restored at `1280 px`.
- Repeatable manual sequence:
  1. Open Napkin at `1280 × 800` with two separate boards.
  2. Rest the pointer on the center of `Undo` (nothing selected).
  3. Select one board, then shift-select the second board, then click `Group`, then deselect (`Esc`): confirm `Solid`, `Group`, `Undo`, `Redo`, `Export`, and all arrows stay stationary with clear disabled dimming and tooltips, and clicking under the stationary pointer still triggers `Undo` / `Redo`.
  4. Switch tool variants (`R`, `A`, `M` copy/mirror, `F` chamfer/profile, `P` join/separate, `L` curve) and Solid/Export arrow picks: confirm zero horizontal movement.
  5. Drag the window narrower to ~960 px and repeat selection changes: confirm trailing controls wrap cleanly to a second row with no clipping or drift, then widen back to 1280 px to confirm single-row layout returns.
- Verified: `python3 tools/job.py test` on `dcc1d8e1` — viewport `QUICK 1405 passed, 0 failed`, all 21 headless feature test suites `0 failed` (also inspected `toolbar.png` screenshot).
- IDs added: none. Open questions: none.

Origin: H355 coder — disabled solid_button and solid_arrow without defining disabled styleboxes for Button or SegmentArrow in viewport/ui.gd _make_theme(), falling back to Godot's 4 px default disabled padding (+16 px on Button, -6 px on SegmentArrow)
Origin: H378 coder — toggled group_button.disabled on selection changes following H355's pattern without adding a Button disabled stylebox, causing the 16 px Undo/Redo/Export shift on single-board selection
Behaviour choices: Toolbar icon push buttons use a ToolbarButton variation with pad Vector2(8, 3) instead of Button's text-oriented Vector2(12, 3) so uniform enabled/disabled widths fit inside 1280 px at 30 px icons (1225 px vs 1281 px overflow); C03, G03, T377.
Behaviour choices: When the window is narrower than toolbar_single_row_width(), the trailing toolbar controls wrap onto a second row instead of clipping off the right edge; G03, T377.
Result: dcc1d8e1; job.py test passed (viewport QUICK 1405/0, 21 feature suites 0 failed); added matching disabled styleboxes for Button/ToolbarButton/Segment/SegmentArrow, adaptive two-row narrow toolbar wrap, and before/after regression in registry.gd

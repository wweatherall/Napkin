### H323 — Toolbar icons: William's picks in the toolbar, with dark-mode contrast and a real tape measure

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: medium

Item: T249 | Builds on: H307, H312, H313

References: I96 (William's picks and notes, 2026-12-06), G03 (as a Mac app does: icon toolbar, name in the tooltip), G05
(one key per idea: the tooltip shows the key), G07 (one meaning per colour: amber is new, violet cuts, red rejects;
icons don't borrow those).

The picks (I96): Opus (docs/design/toolbar-icons/opus/) for Select, Line, Push/Pull, Move, Undo, Redo, Drawing,
New board, Properties; Neon (…/neon/) for Paint, Rectangle, Circle, Polygon, Guide, Grid snap; Sol (…/sol/) for Arc.
Compare them at https://claude.ai/artifact/42QUWNgoPdLw3SQWF1bWhL (William's private page; the SVGs are on main).

Reading path: viewport/ui.gd (the toolbar: tool_buttons, toggles, action buttons, Properties; the theme's light and
dark colours from c()), viewport/tool_registry.gd and one tool's TOOL constant, viewport/tools/CLAUDE.md,
viewport/tests/quick/registry.gd, the three sets' index.html for their palettes.

Touches: viewport/icons/ (new: the 16 chosen SVGs, adjusted), viewport/ui.gd, viewport/tool_registry.gd,
viewport/tools/CLAUDE.md, viewport/CLAUDE.md, viewport/tests/quick/registry.gd, viewport/test_tools.gd,
tools/check_icon_contrast.py (new), probes/H323-toolbar-icons/ (new: light and dark screenshots).

Request:
1. Copy the 16 picked SVGs into viewport/icons/<id>.svg. Make them read as one set: same 24 px grid, same outline
   weight and corner style where the sets differ (Opus's is the base), without changing what each depicts.
   Colour (William, 2026-12-06: "I really like the color of Neon's"): the whole set uses Neon's palette (its wood
   tones, graphite and sage; see neon/index.html). The Opus and Sol picks keep their shapes but take Neon's
   colours, and where they draw hollow outline circles or points (Line's ends, Move's, Select's), fill them with
   Neon's colours instead.
2. Contrast, dark mode especially (William): every icon must read on Napkin's light toolbar and on its dark one
   (bar, track and selected-segment colours from ui.gd). Give each icon a light and a dark variant where its
   strokes would vanish (dark outlines on the dark bar), chosen from the theme. Write tools/check_icon_contrast.py:
   rasterise each icon on each background colour and check its outline-to-background contrast is at least 3:1
   (WCAG non-text); it prints a table and fails below.
3. Guide, redrawn (William): keep Neon's spirit and colours, but make it look like a real tape measure: the case,
   the blade pulled out of it, and the hook at the end, a small bent plate that catches on an edge. Readable at
   20 px.
4. The toolbar shows the icons instead of the text labels (density, I96); each button's tooltip keeps the name and
   key ("Rectangle (R)"). Each tool's icon comes from its TOOL id, so a new tool needs only its SVG (say so in
   viewport/tools/CLAUDE.md); a tool with no SVG falls back to its text label.
5. Light and dark screenshots of the toolbar in probes/H323-toolbar-icons/.

Checks: registry quick test checks every tool, toggle and action button has its icon and tooltip;
tools/check_icon_contrast.py passes; parse check; quick test.

Result line: the contrast table's lowest value on each background; the toolbar's width before and after.

Kind: feature

## Response (Claude, claude/h323-toolbar-icons)
Done. 16 icons as viewport/icons/<id>.svg plus <id>_dark.svg (written by viewport/icons/build_icons.py: one 24 px grid, 1.5 outline, Neon's palette; Guide redrawn as a tape measure with case, blade with ticks and bent hook). ui.gd `icon_for` / `set_button_face` put them on every tool, toggle and action button, tooltips keep name and key; Fillet has no pick so it keeps its text label. tools/check_icon_contrast.py rasterises with Godot (ImageMagick's SVG renderer draws no strokes) and checks 3:1 on bar, track, selected and button backgrounds. Docs: tools/CLAUDE.md, viewport/CLAUDE.md. Registry quick section checks icons and tooltips and takes the toolbar screenshot.

Result: lowest contrast light 4.52:1 (grid, ink2 on the track), dark 3.13:1 (grid, on a pressed button); toolbar width 1256 -> 662 px at 1280. Probes: probes/H323-toolbar-icons/. Tests: TEST_YOUR_CODE_FAST passed (663 viewport, all feature tests).
Changed from the brief: viewport/icons/build_icons.py (the generator) is new; the Properties button label became an icon with the tooltip "Properties".

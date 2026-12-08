### H354 — Every tool's modes can be found: a down arrow beside a toolbar button opens its variants

Author: Claude (integrator) | Date: 2026-12-07 | Status: open | For: claude

Completes: T290

References: William, 2026-12-07: "the alternative modes of the various things aren't easily discoverable. So what we
need next to each button is a little arrow, like a little down arrow, that allows the user to expand the menu and
select what the tool should be ... rectangle, then rotated rectangle, and then move ... copy and mirror, both in
move. And then arc, the two different types of arcs. And the icon for the arcs should be reflecting the way it's
created, and so on." G18 (design first), G03, G07; I64 (rotated rectangle), I41 (fit end conditions), A53 (pull:
join or separate piece), I58 (line: chain or single segment), I85 (H342's palette: blue is selected), H323 (toolbar
icons, light and dark).

Today: modes hide behind keys and modifiers, and only the toolbar hint (`toolbar_hint()`) names some of them:
- Rectangle (R): R again toggles Rotated Rectangle (viewport/tools/rect_tool.gd ~4, ~49).
- Arc (A): A again toggles 2-Point and Centre (viewport/tools/arc_tool.gd ~4, ~57).
- Move (M): Ctrl/Option toggles Copy, Shift toggles Mirror; arrows cycle axis lock, plane lock, free; typed 5x / /5
  make arrays (viewport/tools/move_tool.gd ~4-5).
- Push/Pull (P): Option cycles the fit end (Butt, Slice, Fully reach, `FIT_MODES` ~17); Option on a pull makes a
  separate piece (`PULL_MODES`); Tab switches the face (viewport/tools/push_tool.gd ~5-7, ~420).
- Polygon: typed side count (polygon_tool.gd ~4-7). Line: chain or single drag (line_tool.gd ~3). Select: Shift adds.
The toolbar is built from tool_registry.gd (each tool's `TOOL` dict: id, label, tip, key, order) in viewport/ui.gd
(segments, icons from viewport/icons/<id>.svg and <id>_dark.svg, made by viewport/icons/build_icons.py).

Reading path: viewport/tools/CLAUDE.md (the tool interface); tool_registry.gd; ui.gd toolbar build (~75-120);
each *_tool.gd's header and key handling; viewport/icons/build_icons.py; main.gd `set_tool` (~530-560).

Touches: docs/proposals/T290-tool-variants.md (new), docs/proposals/T290-tool-variants.svg (new), viewport/tool_registry.gd, viewport/ui.gd,
viewport/main.gd, viewport/keys.gd, viewport/menus.gd, viewport/tools/ (the tools with variants), viewport/icons/
(new variant icons), viewport/icons/build_icons.py, viewport/tools/CLAUDE.md, viewport/tests/quick/ (a toolbar section).

Request:
1. Inventory, then design first (G18), and stop to ask. Find every mode, variant and modifier of every tool in the
   code (the list above is a start, not the whole). For each, say whether it is a variant you pick before using the
   tool (belongs in the menu: Rotated Rectangle, Centre Arc, Copy, Mirror, the fit end, separate piece...) or a
   gesture during use (axis lock, Tab for the face: stays a key, shown in the hint). Write
   docs/proposals/T290-tool-variants.md with that table and a mock-up docs/proposals/T290-tool-variants.svg:
   the toolbar with the small down arrows, one menu open, and every variant icon (each arc's icon shows how it is
   drawn: 2-Point shows the two ends and the bulge, Centre shows the centre and the radius). Proposed behaviour to
   check against: a button shows the variant last picked; clicking the button uses it; the arrow opens the menu;
   each menu item names its key or modifier; the menu also lives in the Tools menu bar as a submenu; picking with a
   key still cycles as today and the button's icon follows. Then ask with the proposal (job.py wait "<question>"
   naming the proposal file) and wait: William approves or marks it up, as he did T182.
2. Build what he approves: variants declared by each tool (e.g. a `VARIANTS` list beside `TOOL`, read by
   tool_registry.gd, so nothing shared lists them), the arrow and menu in ui.gd, the icons through build_icons.py
   (light and dark), set_tool taking a variant, and the toolbar hint naming the current variant.
3. Quick-test steps: open each menu, pick a variant, check the tool's state and the button's icon; key toggles still
   work and update the icon.

Checks: quick test passes; screenshots of the toolbar with each menu open, light and dark.

Result line: the variants per tool and where the proposal lives.

Kind: feature

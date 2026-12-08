### H355 — Solid tools on the toolbar, behind a down arrow

Author: Claude (integrator) | Date: 2026-12-07 | Status: open | For: claude

Completes: T291

References: I95 (solid tools, SketchUp style: Union, Subtract with the first picked, Intersect, Trim keeps the
cutter), I97 (variants behind a toolbar down arrow; H354 built it), G03, H323 (toolbar icons, light and dark).
William, 2026-12-07: "I didn't notice the solid tools in the arrow down icon pack" (approved this design the same day).

Today: the solid tools are reachable only from the menu bar, Tools > Solid Tools (viewport/menus.gd `SOLID_TOOLS`
~10, submenu ~79-82, `_update_solid_menu` ~120 greys them under two boards, `_run_solid` ~127, `run` "solid:" tags
~277). They aren't tools (no gesture: one action on the selection), so H354's inventory of viewport/tools/ missed them.
H354 added the arrow and the shared variant menu (viewport/ui.gd `variant_arrows`, `_variant_menu`, `_variant_arrow`
~149-175; `set_button_face`), tool `VARIANTS` (tool_registry.gd, tools/tool.gd ~54-61) and "<Tool> Variants"
submenus (menus.gd `pick_variant`).

Reading path: menus.gd solid section and `run`; ui.gd toolbar build and the T290 arrow; viewport/icons/build_icons.py;
tests/quick/variants.gd (H354's section) and the quick section that runs the solid tools today.

Touches: viewport/ui.gd, viewport/menus.gd, viewport/main.gd, viewport/icons/ (new icons),
viewport/icons/build_icons.py, viewport/tests/quick/variants.gd, viewport/CLAUDE.md, viewport/tools/CLAUDE.md.

Request (the design William approved):
1. A **Solid** button on the toolbar (after Fillet, or where the action buttons sit: say which), with H354's down
   arrow. The arrow opens Union, Subtract, Intersect, Trim, each with its icon and the current one ticked, from the
   same `SOLID_TOOLS` list (one list, read by both the toolbar and the menu bar).
2. Clicking the button runs the last picked operation on the current selection (`_run_solid`); picking from the
   arrow runs that operation at once and becomes the button's face. The default is Union.
3. Button and arrow items greyed while fewer than two boards are selected (the rule `_update_solid_menu` uses),
   updated when the selection changes. The tooltip says what each does in a few words, and for Subtract and Trim
   that the first picked board is the cutter (I95).
4. Icons in build_icons.py, light and dark, in the toolbar's style: two overlapping rounded boxes; Union the joined
   outline; Subtract the second with the first's bite gone; Intersect only the overlap; Trim the bite gone with the
   cutter still drawn. Run tools/check_icon_contrast.py.
5. Quick steps: with one board selected the button is greyed; with two, each item from the arrow runs its op (op
   type `solid`, kind right) and the button's face follows; clicking the button repeats the last.

Checks: quick test passes; tools/check_icon_contrast.py passes; screenshots of the toolbar with the Solid menu open,
light and dark (probes/H355-solid-toolbar/).

Result line: where the button sits, and the screenshots.

Kind: feature

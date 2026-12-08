# T290 — Finding every tool's variants (H354)

For William, 2026-12-07. Mark up as you like: `~~remove~~`, `==add==`, `{comment}`.

## What is hidden today (read from the code)

A **variant** is picked before the gesture and changes what the tool makes (belongs in the menu). A **gesture key** is used during the gesture (stays a key, shown in the hint).

| Tool | Mode / modifier | Today | Kind |
|---|---|---|---|
| Rectangle (R) | Rotated Rectangle (3-point, I64) | R again | **variant** |
| Arc (A) | 2-Point Arc / Centre Arc (I60) | A again | **variant** |
| Move (M) | Copy | tap ⌥/Ctrl | **variant** |
| Move (M) | Mirror | tap ⇧ | **variant** |
| Move (M) | Copy + Mirror together | both flags | **variant** (mirror copy) |
| Move (M) | axis / plane / free lock | arrows | gesture key |
| Move (M) | array `5x`, `/5` | typed | gesture (typed) |
| Push/Pull (P) | Join into one solid / Separate piece (A53) | ⌥ during a pull off a face | **variant** |
| Push/Pull (P) | fit end: Butt / Slice / Fully reach (I41) | ⌥ while a pull meets a plane | gesture key (only exists once the cursor finds a plane; it can't be picked first) |
| Push/Pull (P) | next face | Tab | gesture key |
| Push/Pull (P) | New board | B and the New board toggle | already a toggle button; stays |
| Line (L) | chain / single segment (I58) | decided by click vs drag | gesture (no mode) |
| Polygon | side count | typed `8s` | typed value; stays (Polygon has no variants) |
| Circle, Select, Paint, Guide, Fillet | none | | Select's Shift-add is a gesture; Paint's wood is the Wood menu |

Four tools get a menu: **Rectangle, Arc, Move, Push/Pull**. Line, Circle, Polygon, Select, Paint, Guide and Fillet get no arrow.

## Proposal

![[T290-tool-variants.svg]]

- A small **down arrow** on the right of the button, only on tools that have variants. It opens a menu of the variants; the current one is ticked.
- **The button shows the variant last picked** (its icon changes: Rotated Rectangle's icon, Centre Arc's icon). Clicking the button uses that variant.
- Each item names its **key or modifier** on the right ("Rotated Rectangle  R, R").
- The same menu is a **submenu in the Tools menu bar** under the tool's item.
- Keys still work as today (R again, A again, ⌥, ⇧) and the button's icon follows.
- Move's Copy and Mirror are independent, so the menu has four items: Move, Copy, Mirror, Mirror copy.
- Push/Pull's menu has two items: Join into one solid, Separate piece. It applies to pulls that start off a face; with a key you can still flip it mid-pull. The fit end (Butt, Slice, Fully reach) stays on ⌥ with the hint, because it only exists once a plane is found.
- **Arc icons show how each is drawn:** 2-Point shows the two end dots with a bulge dot between; Centre shows the centre dot with a radius line to the start and the swept arc.
- Colours (G07): the selected button stays blue (I85). The menu uses the ordinary interface colours. No new colour.
- Departure from SketchUp (G03): SketchUp has a Rotated Rectangle and 2-Point/Centre arcs as separate toolbar buttons. Napkin keeps one button each and the arrow, to keep the bar short.

## How it's built (after your approval)

- A `VARIANTS` list beside each tool's `TOOL`: `[{"id": "rotated", "label": "Rotated Rectangle", "keys": "R, R", "icon": "rect_rotated"}]`, read by `tool_registry.gd`; nothing shared lists them.
- `ui.gd` draws the arrow and the menu; `set_tool(id, variant)` hands the variant to the tool; `toolbar_hint()` names the current one.
- Icons from `build_icons.py` (light and dark): rect_rotated, arc_centre, move_copy, move_mirror, move_mirror_copy, push_separate.

## Your call

1. Four menus (Rectangle, Arc, Move, Push/Pull) and none elsewhere? (Recommended.)
2. Push/Pull's pick is Join/Separate only, with the fit end staying ⌥ in the hint? Or put Butt/Slice/Fully reach in the menu as a starting default too?
3. Move: four items (with Mirror copy), or three (Move, Copy, Mirror)?

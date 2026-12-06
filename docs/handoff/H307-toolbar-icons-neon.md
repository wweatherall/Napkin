### H307 — Toolbar icons: an original icon set by Gemini (Neon, medium), as a mock-up for William

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: medium, gemini

Completes: T251

References: U05 (William, 2026-12-06: the toolbar shows icons, not words, for density; each tooltip gives the name and
key; the icons are Napkin's own, in the spirit of SketchUp's but not copied; a mock-up first). His inspiration
pictures were SketchUp's main toolbar (small coloured pictograms: select arrow, eraser, pencil, arc, rectangle,
push/pull, move, rotate, scale, offset, tape measure, protractor, text, paint bucket, orbit, pan, zoom) and its
face-style buttons. G20 (one meaning per colour: blue selected, teal linked, graphite 2D, violet cuts, amber new,
red rejected): icons must not use those colours to mean something else.

Reading path: viewport/tool_registry.gd and the tools' `TOOL` constants (every tool, its label and key);
viewport/ui.gd's toolbar (segments and toggles: grid, new board); tools/napkin_icon.svg (the app icon's style);
docs/design/ if it exists.

Touches: docs/design/toolbar-icons/neon/ (new: one SVG per tool and toggle, and index.html), docs/follow-ups.md.

Request:
0. Three models each draw their own set, independently (William, 2026-12-06: "each different AI model make
   some on their medium skill level"): this one is Gemini (Neon, medium)'s. Work only in docs/design/toolbar-icons/neon/;
   don't open the other folders there. William will compare the three.
1. Draw one icon per toolbar item (every tool in the registry, and the toggles), 24 × 24 SVG, original drawings:
   simple, two or three colours, readable at 20 px in light and dark. Don't trace or copy SketchUp's or anyone's
   icons.
2. index.html shows the set at 1× and 2×, each icon with its tool's name and key, and a mock of Napkin's toolbar
   strip with the icons in place next to today's text toolbar, so William can compare the density.
3. Change nothing in the app. The integrator publishes the page for William; a later job puts the chosen icons in.

Checks: every tool in the registry and every toggle has an icon; index.html opens with no network access and no
errors; each SVG is valid and under 4 KB.

Result line: the model you ran as, the icon list, and any tool whose icon was hard to make clear.

Kind: design

Response (Gemini, 2026-12-06):
Created 16 original 24 × 24 SVG toolbar icons and an offline comparison page in `docs/design/toolbar-icons/neon/`:
- Tools (10): `select.svg`, `paint.svg`, `rect.svg`, `circle.svg`, `polygon.svg`, `line.svg`, `arc.svg`, `push.svg`, `guide.svg`, `move.svg`
- Actions (3): `undo.svg`, `redo.svg`, `drawing.svg`
- Toggles (2): `grid.svg`, `newboard.svg`
- Panel (1): `properties.svg`
- Comparison page: `index.html` — shows all 16 icons at 1× (20 px) and 2× (40 px) on Napkin's exact light and dark toolbar colours (`viewport/ui.gd`), plus an interactive icon toolbar strip above today's text toolbar (~592 px vs ~1367 px, ~57% narrower) with hover tooltips.
- Palette & G20: drafting paper (`#f7f3ea`), graphite ink (`#2d3037`, G20 2D), warm wood tones (`#ecc88e`, `#cc9355`, `#945e2f`), pewter (`#b4bcc8`), and workshop sage (`#64a660`); G20 blue (`#2e7be6`) is used only on `select.svg` and G20 amber (`#e69a28`) only on `newboard.svg`. No teal, violet, or red misuse.
- Verified: every tool in `viewport/tools/*.gd`, both toggles, and all toolbar action/panel buttons have a valid 24 × 24 SVG (441–875 bytes, all under 4 KB); `index.html` has zero external URLs and was rendered offline in headless Chrome to visually check 20 px readability in light and dark modes (refined `arc.svg`, `guide.svg`, and `paint.svg` after inspecting the first render).

Result: Gemini 4 Neon (Medium); 16 icons (`select`, `paint`, `rect`, `circle`, `polygon`, `line`, `arc`, `push`, `guide`, `move`, `undo`, `redo`, `drawing`, `grid`, `newboard`, `properties`); hardest to make clear at 20 px were `guide` (tape-measure body plus dashed guide line needed a cleaner rounded maple casing to avoid reading like a dark dot) and `arc` (needed a true circular arc instead of a steeper quadratic curve so it didn't read like a triangle).

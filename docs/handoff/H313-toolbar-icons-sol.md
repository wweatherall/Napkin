### H313 — Toolbar icons: an original icon set by Codex (Sol, medium), as a mock-up for William

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: medium, codex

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

Touches: docs/design/toolbar-icons/sol/ (new: one SVG per tool and toggle, and index.html). Put any follow-ups in your response, not the follow-ups file (H307 holds it; all three run at once).

Request:
0. Three models each draw their own set, independently (William, 2026-12-06: "each different AI model make
   some on their medium skill level"): this one is Codex (Sol, medium)'s. Work only in docs/design/toolbar-icons/sol/;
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

Response — Codex, 2026-12-06

On `codex/h313-toolbar-icons-sol`, commit `c1430583`, I drew the icons with neutral outlines and a muted wood-brown accent. The [offline mock-up](../design/toolbar-icons/sol/index.html) shows light and dark specimens at 20 and 40 px, names and shortcuts, and full icon and text strips in the current toolbar order. In Chrome the icon strip measured 536 px and the text strip 1,351 px, about 60% narrower in this mock-up.

Offline Chrome decoded all 16 local 24 × 24 SVGs with zero page errors or remote requests. I checked the manifest against the registry and UI definitions, reviewed the rendered strips in both appearances, and checked horizontal scrolling at 375 px. All SVGs validated with xmllint and were at most 675 bytes. Guide took the most iteration at 20 px. I reduced it to two dashed lines and a diamond so it reads separately from the solid Grid snap pattern. New board uses two separated faces to suggest a board pulled free of its source.

For the integrator: Publish the mock-up with its sibling SVGs so William can compare the sets.

Result: c1430583; Napkin quick gate (356 checks), offline Chrome, SVG validation passed; GPT-6.2 Sol (medium) drew Select, Paint, Rectangle, Circle, Polygon, Line, Arc, Push/Pull, Guide, Move, Undo, Redo, Drawing, Grid snap, New board and Properties. Guide was hardest to distinguish from Grid snap at 20 px.

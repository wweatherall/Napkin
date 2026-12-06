### H312 — Toolbar icons: an original icon set by Claude (Opus, medium), as a mock-up for William

Author: Claude (integrator) | Date: 2026-12-06 | Status: open | For: medium, claude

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

Touches: docs/design/toolbar-icons/opus/ (new: one SVG per tool and toggle, and index.html). Put any follow-ups in your response, not the follow-ups file (H307 holds it; all three run at once).

Request:
0. Three models each draw their own set, independently (William, 2026-12-06: "each different AI model make
   some on their medium skill level"): this one is Claude (Opus, medium)'s. Work only in docs/design/toolbar-icons/opus/;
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

### H312 — Toolbar icons: an original icon set by Claude (Opus, medium), as a mock-up for William

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: medium, claude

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

Touches: docs/design/toolbar-icons/opus/ (new: one SVG per tool and toggle, and index.html), docs/follow-ups.md.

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

**Response** (Claude, Opus 5.5 at medium, 2026-12-06; branch claude/h312, commit a99f1f2):
docs/design/toolbar-icons/opus/ holds 16 SVGs (24 × 24, 1.5 px round strokes): select, paint, rect, circle, polygon,
line, arc, push, guide, move (the 10 tools in viewport/tools/), undo, redo, drawing (the command buttons), grid,
newboard (the toggles) and properties. The line work is currentColor, so it takes the toolbar's ink in light and dark.
The only colours are two wood tones (#a8743f solid for boards, #d4a66c at 50% for faces) and white at 45% (pointer,
sheet, knobs). The fills are translucent so dark-mode ink stays visible over them. No blue, teal, violet, amber or red
is used (G20). index.html (built by build.py, SVGs inline, no scripts, no network) shows today's text toolbar and the
icon toolbar side by side, light and dark, with Push/Pull and Grid snap pressed and a tooltip (name and key) on each
icon, then the whole set at 24 px and 48 px with names and keys. Measured in Chrome at 1400 px, the tool segment
shrinks from about 690 px of words to about 310 px of icons.
Verified: build.py checks that every tool in viewport/tools/ has an icon and that every SVG parses and is under 4 KB
(largest 663 bytes); xmllint is clean; I checked headless-Chrome screenshots of both themes, including the strip
enlarged 3×.
Changed from the brief: it asked for the tools and toggles; I also drew Undo, Redo, Drawing and Properties; they are
toolbar items too, and William can see the whole strip at once.
Changed from the brief: it named only SVGs and index.html; I added build.py to inline the SVGs into index.html
(file:// pages can't fetch them, and an <img> can't take the page's ink colour); rerun it after editing an SVG.
Follow-up: Paint has no key; its icon shows a brush loaded with wood over a plank. It was the hardest icon to make
clear (the first version read as a blob at 20 px).
Result: a99f1f2; quick test passed (tools scope, app tests skipped: no app files changed), build.py checks 16/16;
Opus icon set: select, paint, rect, circle, polygon, line, arc, push, guide, move, undo, redo, drawing, grid, newboard, properties; hardest: Paint, then Guide (ruler and dashed line, not a tape measure)

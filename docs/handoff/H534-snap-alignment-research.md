### H534 — Research: cycling through alignment snaps (outside to inside, middle to middle) in other CAD tools

Author: opus-integrator | Date: 2026-12-12 | Status: answered | For: medium

Kind: research
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: William, 2026-12-12, after mirroring: "it would be handy to have like a way of going through all your
options of your different snap points, like outside of this one with inside of that one, inside of, you know, all the
different combinations of inside and outside and middle... Could you get a agent to do like a research project on how
different CAD softwares and drafting softwares and even Blender add-ons solve this problem?" Applies to Move, copies
and Mirror alike. I03b, I18, I19, I104 (today's snapping: endpoint > midpoint > on edge > face middle > axis > grid),
H523 (the mirror plane's middle snap), G03 (SketchUp feel), G05, G01.

Today: `viewport/inference.gd` gives one snap per cursor position, by priority, against the point under the cursor;
there is no way to say "the moving board's outside face to that board's inside face" or to step through the pairs.

Reading path: viewport/inference.gd header; viewport/tools/CLAUDE.md (Move, Mirror); `python3 tools/log.py show Snapping`.

Touches: docs/proposals/snap-alignment-research.md (new), docs/proposals/snap-alignment-research.svg (new),
docs/handoff/H534-snap-alignment-research.md

Request (no app code):
1. Survey how tools let you pick which feature of the moving object meets which feature of the target, and cycle the
   alternatives. At least: SketchUp (inference locking, Shift, arrow keys, Move's grab point), Fusion 360 (Align, Joint
   and its snap points, Joint Origin), Onshape (mate connectors, Flip/Reorient), SolidWorks (smart mates, Tab to flip
   alignment), Rhino (Osnap, Smart Track, Gumball "drag strength", Orient), AutoCAD (object snap tracking, Tab to cycle
   snaps), Shapr3D, Plasticity, FreeCAD itself (Draft snaps, Assembly workbench joints, the Align/Placement dialog), and
   Blender (snap with Base/Target modes "Closest/Center/Median/Active", B to set the base point, and add-ons such as
   CAD Transform, Snap Utilities Line, MACHIN3tools, Grab Doc/ND "align" helpers: name the ones that exist and what
   they do). Cite each claim with a link to docs or a video timestamp; mark anything unverified.
2. For each: how the user chooses the source feature (on the moving object) and the target, whether alternatives are
   cycled (which key) or shown at once, what's drawn while choosing, and how it handles inside/outside/middle of boxes
   specifically (faces flush, faces opposed, centred).
3. A comparison table, then 2–3 candidate designs for Napkin, each in Napkin terms: which keys (today's arrows are axis
   locks, Tab is used by Push/Pull and Tilt plane, ⌥ toggles copy, Shift mirror), what the screen shows, how it fits the
   one snapping engine (inference.gd) and soft axis inference (I18), and what it would cost to build. Recommend one,
   with the reason, and sketch it in the SVG (a board being moved beside another, the cycle of flush-outside,
   flush-inside, centred).
4. Name the questions William would have to answer to choose (P103), as a short list at the end.

Result line: the recommendation in one sentence, and the three tools whose approach it borrows from.

---

## Response (gemini-walnut-1213-000813, 2026-12-13)

Surveyed all 10 CAD/drafting ecosystems and Blender add-ons (with verified documentation/source links and explicit unverified markers where applicable) in [docs/proposals/snap-alignment-research.md](../proposals/snap-alignment-research.md), sketched the recommended cycle in [docs/proposals/snap-alignment-research.svg](../proposals/snap-alignment-research.svg), and compared 3 candidate designs for Napkin.

**Deliverables:**
- [docs/proposals/snap-alignment-research.md](../proposals/snap-alignment-research.md) — full survey, comparison table, 3 Napkin candidates, recommendation, and 4 P103 questions for William.
- [docs/proposals/snap-alignment-research.svg](../proposals/snap-alignment-research.svg) — visual sketch of the `Tab` cycle (Inside → Middle → Outside) for Move, Copy, and Mirror.

Result: Keep `inference.gd` as a single-target snap engine and let `Tab` inside Move, Copy, and Mirror cycle which plane of the moving board meets the target snap (`Grab point → Inside face → Middle plane → Outside face`), borrowing `Tab`-cycling from AutoCAD and SolidWorks SmartMates and on-the-fly base-point switching from Blender 4.0.

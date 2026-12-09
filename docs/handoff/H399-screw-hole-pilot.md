### H399 — Screw hole tool: a pilot study of FreeCAD's Hole and how it fits Napkin (T311)

Author: Claude (integrator) | Date: 2026-12-09 | Status: answered | For: medium

Item: T311
Kind: research (pilot; writes one proposal file and probes)
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: William, 2026-12-08: a Screw hole tool that brings in FreeCAD's whole PartDesign Hole (countersink,
counterbore, threads and the rest). William, 2026-12-09: "a coder can do a pilot study and come back with some ideas
of how to implement in a way that fits with existing implementations of features". Today a hole is Circle + Push/Pull
through (+ Chamfer for a countersink); ops live in worker/ (one module per op, contracts in worker/model.py), tools in
viewport/tools/ (Circle's gesture, variants as in H354).

Touches: docs/proposals/T311-screw-hole.md (new), probes/H399-hole.py (new)

Request: probe PartDesign::Hole in freecadcmd (`tools/freecad_probe.py`): what it takes (a sketch with circles or
points, depth types, countersink/counterbore, standard sizes, threads modelled or cosmetic), what it saves, how it
behaves under later edits and with Napkin's ops (move, push/pull, arrays, mirrors, Fillet). Then write
`docs/proposals/T311-screw-hole.md`: two or three ways it could fit Napkin (e.g. a Circle variant; a Push/Pull end
option; a tool of its own), each with the gesture, the op, the draft, what's typed, and what it costs; a
recommendation; and questions for William. Don't build the tool. Checks: none (G15).

**Response (Gemini, session `gemini-maple-1209-101945`, branch `gemini/h399-screw-hole-pilot`, commit `b560b616`):**
- Probed `PartDesign::Hole` in FreeCAD 1.1.4 via `tools/freecad_probe.py probes/H399-hole.py`:
  - Profile accepts placed `Sketcher::SketchObject` (`MapMode = Deactivated`) with `Part.Circle`(s) or non-construction `Part.Point`(s), ignores circle radius, and drills along `-sketch_normal` (including bottom and 30° slanted faces).
  - Supports `Dimension` / `ThroughAll` depth (adapts when `Pad.Length` changes), `None` / `Counterbore` / `Countersink` / `Counterdrill` + ISO/DIN fastener-head cuts, and 11 `ThreadType` standards (`ISOMetricProfile`, `UNC`, etc.) with clearance (`Threaded=False`) and tap-drill (`Threaded=True`) diameters.
  - `ModelThread=False` recomputes in 3.6 ms (9 faces) vs `ModelThread=True` in 616.5 ms (M6x1.0) to 1636.6 ms (M1.2).
  - All properties survive `.FCStd` save/reopen; `Sk.Placement` moves, `Body` moves, `App::Link`, `LinearPattern`, `Mirrored`, `Part::Mirroring`, and downstream `PartDesign::Fillet` all recompute cleanly (`valid=True`).
- Wrote `docs/proposals/T311-screw-hole.md` comparing three fits (Option A: Circle variant, Option B: Push/Pull variant, Option C: dedicated Hole tool `H` — recommended) with gesture, op, draft, typed input, cost, and 4 questions for William.

Result: `probes/H399-hole.py` ran cleanly in `freecadcmd` (exit 0); `docs/proposals/T311-screw-hole.md` written; Checks: none (G15).

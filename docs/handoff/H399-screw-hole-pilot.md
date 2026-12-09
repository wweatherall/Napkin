### H399 — Screw hole tool: a pilot study of FreeCAD's Hole and how it fits Napkin (T311)

Author: Claude (integrator) | Date: 2026-12-09 | Status: open | For: medium

Item: T311
Kind: research (pilot; writes one proposal file and probes)
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: William, 2026-12-08: a Screw hole tool that brings in FreeCAD's whole PartDesign Hole (countersink,
counterbore, threads and the rest). William, 2026-12-09: "a coder can do a pilot study and come back with some ideas
of how to implement in a way that fits with existing implementations of features". Today a hole is Circle + Push/Pull
through (+ Chamfer for a countersink); ops live in worker/ (one module per op, contracts in worker/model.py), tools in
viewport/tools/ (Circle's gesture, variants as in H354).

Touches: docs/proposals/T311-screw-hole.md (new), probes/ (new probe scripts)

Request: probe PartDesign::Hole in freecadcmd (`tools/freecad_probe.py`): what it takes (a sketch with circles or
points, depth types, countersink/counterbore, standard sizes, threads modelled or cosmetic), what it saves, how it
behaves under later edits and with Napkin's ops (move, push/pull, arrays, mirrors, Fillet). Then write
`docs/proposals/T311-screw-hole.md`: two or three ways it could fit Napkin (e.g. a Circle variant; a Push/Pull end
option; a tool of its own), each with the gesture, the op, the draft, what's typed, and what it costs; a
recommendation; and questions for William. Don't build the tool. Checks: none (G15).

Why Revolve called the stool leg's filled outline "not closed" (H874, findings 15 and 16 of `../builds/three-legged-stool`).

    python3 tools/freecad_probe.py probes/H874-leg-outline/why_refused.py

It spins the two refused drawings as the build recorded them, and prints how the area's edges join. On main before H874
both are refused; after, both are legs (470771.78 and 470495.64 mm3).

- The area FreeCAD's slice gives is right: 10 edges that share their corners. A corner where a line (single precision)
  meets an arc (rounded to 0.001 mm) is a little wider, as wide as the gap (up to 0.00014 mm here).
- `Part.sortEdges` hands back an edge that runs against the chain as a new edge, with new corners of 0.0000001 mm. If
  the area's first edge is that one, every other edge is remade, and `Part.Wire` stops at the first gap: 3 of 10.
- So it takes both a gap and a line drawn the other way round from the rest. That is why a drawing with a bigger gap
  spun. Drawing the leg's first line from the other end would have worked.
- Next step along, the sketch: only straight sides were put onto an arc's ends. An arc beside a tangent arc or a curve
  (neither is rounded) left a gap there, and FreeCAD "couldn't spin that outline".

Drawn again in the window by the build's own steps and spun as one outline: `outline.png`, `leg.png`. Its saved file
reopens as one solid of 470495.77 mm3.

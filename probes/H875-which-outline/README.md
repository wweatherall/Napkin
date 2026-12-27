Asks which drawing a double-click opens for every face of every board in a saved model, on the window's own mesh (H875; findings in H875's Result).

    F=probes/builds/three-legged-stool/three-legged-stool.FCStd N=60 python3 tools/freecad_probe.py probes/H875-which-outline/which_outline.py

N: ask at every Nth triangle (1 asks at all: minutes on a big model). Each line is a face, its height, its mesh sag and how
many of its points opened which step; `None` is a point that found no step. On the stool, before: the seat's side
None at all 84 points, the leg's taper None at 93 %, the ring at 34 %. After: none, and every cove opens `Groove001`.

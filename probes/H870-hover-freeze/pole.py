"""H870: is it any ball whose pole is inside a board? freecadcmd probes/H870-hover-freeze/pole.py"""
import Part, FreeCAD as App
V = App.Vector
for r, depth in ((10, 3), (100, 30), (1000, 100), (6391.4, 330)):
    w = 4 * (2 * r * depth) ** 0.5
    for label, box in (("flat top, pole inside", Part.makeBox(w, w, 2 * depth, V(-w / 2, -w / 2, -2 * depth))),):
        for name, axis in (("axis z", V(0, 0, 1)), ("axis x", V(1, 0, 0))):
            ball = Part.makeSphere(r, V(0, 0, r - depth), axis)
            print("H870 r", r, label, name, "common %.0f cut-removed %.0f" % (ball.common(box).Volume, box.Volume - box.cut(ball).Volume))

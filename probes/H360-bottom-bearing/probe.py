"""H360: a profile cut on an inside corner, like a router bit with a bearing on its bottom riding the wall.

Builds a 200 x 120 x 24 board with a 24 x 60 wall along its back edge (a floor and a wall, one inside corner at
y=96, z=24), runs worker/profiles.py's profile_cut / profile_add on that edge, and measures the result: valid
solid, the volume removed against the quarter-section expected, whether the wall face is untouched (the wall's
plane has the same area above the floor), where the groove's deepest point lies. Rerun (repo root):
    python3 tools/freecad_probe.py probes/H360-bottom-bearing/probe.py
"""
import math
import os
import sys

import FreeCAD as App

sys.path.insert(0, os.path.join(os.getcwd(), "worker"))
import test_load  # noqa: F401,E402
from model import Model  # noqa: E402

SEQ = [0]


def board(m, wall_ops):
    SEQ[0] += 1
    n = SEQ[0]
    m.apply({"id": f"r{n}", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [200, 120]})
    m.apply({"id": f"nb{n}", "type": "new_board", "target": {"rect": f"r{n}"}, "distance": 24, "body": f"b{n}"})
    for op in wall_ops(f"b{n}", n):
        m.apply(op)
    return f"b{n}"


def wall_straight(bid, n):
    return [{"id": f"wr{n}", "type": "rect", "plane": {"on": {"body": bid, "normal": [0, 0, 1], "point": [0, 96, 24]}}, "size": [200, 24]},
            {"id": f"wp{n}", "type": "push_pull", "target": {"rect": f"wr{n}"}, "distance": 60}]


def vol(m, bid):
    return m.body(bid).Shape.Volume


def run(label, additive, size, edges, face_pt=(100, 50, 24), ref_n=(0, 0, 1), wall=wall_straight, **extra):
    doc = App.newDocument("p")
    m = Model(doc)
    bid = board(m, wall)
    before = vol(m, bid)
    op = {"id": "pf", "type": "profile_add" if additive else "profile_cut",
          "face": {"body": bid, "normal": list(ref_n), "point": list(face_pt)},
          "targets": [{"body": bid, "a": list(a), "b": list(b)} for a, b in edges],
          "profile": {"name": extra.pop("name", "cove")}}
    if size is not None:
        op["size"] = size
    op.update(extra)
    try:
        m.apply(op)
        sh = m.body(bid).Shape
        print(f"{label:46s} OK  dVol={sh.Volume - before:10.1f} valid={sh.isValid()} solids={len(sh.Solids)} bbox_z=[{sh.BoundBox.ZMin:.1f},{sh.BoundBox.ZMax:.1f}]")
        return m, bid
    except Exception as e:
        print(f"{label:46s} REFUSED: {e}")
        return None, bid


def wall_l(bid, n):
    return wall_straight(bid, n) + [
        {"id": f"w2r{n}", "type": "rect", "plane": {"on": {"body": bid, "normal": [0, 0, 1], "point": [176, 0, 24]}}, "size": [24, 96]},
        {"id": f"w2p{n}", "type": "push_pull", "target": {"rect": f"w2r{n}"}, "distance": 60}]


def facts(m, bid):
    sh = m.body(bid).Shape
    area = sum(f.Area for f in sh.Faces if abs(f.normalAt(0, 0).y + 1) < 1e-6 and abs(f.CenterOfMass.y - 96) < 1e-6)
    inside = lambda p: sh.isInside(App.Vector(*p), 1e-6, True)
    print(f"    wall-plane (y=96, normal -y) area {area:.1f} (200 x 60 wall + 200 x 8 groove side = 13600); "
          f"(100,95,23) solid? {inside((100, 95, 23))}; (100,90,17) solid? {inside((100, 90, 17))}; "
          f"wall (100,100,50) solid? {inside((100, 100, 50))}")


if __name__ == "__main__":
    edge = [((0, 96, 24), (200, 96, 24))]
    m, bid = run("bearing cut cove 8 on inside edge", False, 8, edge)
    facts(m, bid)
    for name in ("roundover", "ogee", "bead", "roman ogee"):
        run(f"bearing cut {name} 8 on inside edge", False, 8, edge, name=name)
    run("add cove 8 on inside edge", True, 8, edge)
    run("bearing cut cove 8 x 4 (width, depth)", False, None, edge, width=8, depth=4)
    run("bearing cut cove 30 (deeper than board 24)", False, 30, edge)
    l_edges = [((0, 96, 24), (176, 96, 24)), ((176, 96, 24), (176, 0, 24))]
    m, bid = run("bearing cut cove 8, L-shaped wall (two edges)", False, 8, l_edges, wall=wall_l)
    run("add cove 8, L-shaped wall (two edges)", True, 8, l_edges, wall=wall_l)
    run("outside edge cut with profile_add refused", True, 8, [((0, 0, 24), (200, 0, 24))])


def spline_cases():
    """H360 addendum: a cubic B-spline segment (clamped, degree 3, by poles) in a profile, swept along one
    edge and around a rectangle's outline."""
    S = {"spline": {"poles": [[1, 0], [0.7, 0.05], [0.45, 0.2], [0.2, 0.55], [0.05, 0.8], [0, 1]]}}
    prof = {"name": "curve", "segments": [S]}
    for label, targets in (("one straight edge", [((0, 0, 24), (200, 0, 24))]), ("whole outline", None)):
        doc = App.newDocument("s")
        m = Model(doc)
        bid = board(m, lambda b, n: [])
        before = vol(m, bid)
        op = {"id": "ps", "type": "profile_cut", "face": {"body": bid, "normal": [0, 0, 1], "point": [100, 60, 24]},
              "profile": prof, "size": 8}
        if targets:
            op["targets"] = [{"body": bid, "a": list(a), "b": list(b)} for a, b in targets]
        try:
            m.apply(op)
            sh = m.body(bid).Shape
            print(f"spline profile, {label:20s} OK dVol={sh.Volume - before:10.1f} valid={sh.isValid()} solids={len(sh.Solids)}")
        except Exception as e:
            print(f"spline profile, {label:20s} REFUSED: {e}")


if __name__ == "__main__":
    spline_cases()

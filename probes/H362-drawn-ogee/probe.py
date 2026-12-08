"""H362: does FreeCAD cut an ogee drawn in the editor (three-point arcs, rounded) as it cuts the exact preset?
Rerun (repo root): python3 tools/freecad_probe.py probes/H362-drawn-ogee/probe.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.getcwd(), "worker"))
import test_load  # noqa: F401,E402
import FreeCAD as App  # noqa: E402
from model import Model  # noqa: E402

CASES = {
    "preset ogee": None,
    "exact arcs": [{"arc": {"c": [0.5, 0], "r": 0.5, "a0": 0, "a1": 90}}, {"arc": {"c": [0.5, 1], "r": 0.5, "a0": 180, "a1": 270}}],
    "drawn (9 decimals)": [{"arc": {"a0": 1.397179655, "a1": 88.602819008, "c": [0.487500012, -0.012499987], "r": 0.512652397}},
                           {"arc": {"a0": -178.602807852, "a1": -91.397186001, "c": [0.512500048, 1.012500048], "r": 0.512652457}}],
    "drawn, ends moved to meet": [{"arc": {"a0": 1.397179655, "a1": 88.602819008, "c": [0.4875, -0.0125], "r": 0.51265239}},
                                  {"arc": {"a0": -178.602807852, "a1": -91.397186001, "c": [0.5125, 1.0125], "r": 0.51265239}}],
    "full-precision drawn": [{'arc': {'c': [0.4874999999999997, -0.012500000000000292], 'r': 0.5126524163602473, 'a0': 1.3971810272964083, 'a1': 88.6028189727036}}, {'arc': {'c': [0.5125, 1.0125], 'r': 0.5126524163602469, 'a0': -178.60281897270363, 'a1': -91.39718102729637}}],
    "chamfer lines": [{"line": [[1, 0], [0.5, 0.5]]}, {"line": [[0.5, 0.5], [0, 1]]}],
    "drawn arc 1 + line": [{"arc": {"a0": 1.397179655, "a1": 88.602819008, "c": [0.487500012, -0.012499987], "r": 0.512652397}}, {"line": [[0.5, 0.5], [0, 1]]}],
    "line + drawn arc 2": [{"line": [[1, 0], [0.5, 0.5]]}, {"arc": {"a0": -178.602807852, "a1": -91.397186001, "c": [0.512500048, 1.012500048], "r": 0.512652457}}],
    "exact arc 1 + drawn arc 2": [{"arc": {"c": [0.5, 0], "r": 0.5, "a0": 0, "a1": 90}}, {"arc": {"a0": -178.602807852, "a1": -91.397186001, "c": [0.512500048, 1.012500048], "r": 0.512652457}}],
}
for n, (tag, segs) in enumerate(CASES.items(), 1):
    doc = App.newDocument("probe%d" % n)
    m = Model(doc)
    m.apply({"id": "r", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [600, 400]})
    m.apply({"id": "p", "type": "new_board", "target": {"rect": "r"}, "distance": 18, "body": "b"})
    before = m.body("b").Shape.Volume
    prof = {"name": "ogee"} if segs is None else {"name": "x", "segments": segs}
    try:
        m.apply({"id": "c", "type": "profile_cut", "face": {"body": "b", "normal": [0, 0, 1], "point": [300, 200, 18]},
                 "targets": [{"body": "b", "a": [0, 0, 18], "b": [600, 0, 18]}], "profile": prof, "size": 10})
        print(f"{tag}: removed {before - m.body('b').Shape.Volume:.1f} mm3")
    except Exception as e:
        print(f"{tag}: refused: {e}")

"""H370: what refit does when a live fit's board or target is turned alone (fit_partner's refusal switched off).

Run: python3 tools/freecad_probe.py probes/H370-rotate-fit/refit_after_turn.py (from the Napkin checkout)."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.getcwd(), "worker"))
import test_load  # noqa: F401  (FreeCAD test runtime)
from session import Session
import rotate

rotate.RotateActions.fit_partner = lambda self, touched, moved: None     # let the turn through, to see what refit does


def board(rid, bid, origin, size, depth=18):
    return [{"id": f"{rid}_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": list(origin)}, "size": list(size)},
            {"id": f"{rid}_p", "type": "new_board", "target": {"rect": f"{rid}_r"}, "distance": depth, "body": bid}]


FIT = (board("a", "shelf", (0, 0, 100), (300, 100)) + board("b", "side", (400, 0, 0), (18, 100), 400)
       + [{"id": "f", "type": "fit", "body": "shelf", "target_body": "side", "axis": 0,
           "face": {"normal": [-1, 0, 0], "point": [400, 50, 200]}, "fit_mode": 0}])
folder = tempfile.mkdtemp()
for name, targets, centre, axis, angle in (
        ("target turned 10 about vertical", ["side"], (409, 50, 0), (0, 0, 1), 10),
        ("target turned 10 about red (its face stays square in plan)", ["side"], (409, 50, 0), (1, 0, 0), 10),
        ("target tipped 10 about green (face leans)", ["side"], (409, 50, 0), (0, 1, 0), 10),
        ("fitted board turned 10 about vertical", ["shelf"], (0, 0, 0), (0, 0, 1), 10),
        ("fitted board turned 90 about vertical", ["shelf"], (0, 0, 0), (0, 0, 1), 90)):
    s = Session(os.path.join(folder, "m.FCStd"))
    s.sync(FIT + [{"id": "t", "type": "rotate", "targets": targets, "centre": list(centre), "axis": list(axis),
                   "angle": angle}])
    st = s.applied[-1]
    model = s.model
    shelf = model.world_shape(model.body("shelf"))
    tip = model.definition(model.body("shelf")).Tip
    bb = shelf.BoundBox
    print(f"{name}: status {st['status']} {st.get('message') or ''}")
    print(f"   shelf valid {shelf.isValid()} vol {shelf.Volume:.1f} (was {400 * 100 * 18})"
          f" box x {bb.XMin:.2f}..{bb.XMax:.2f} y {bb.YMin:.2f}..{bb.YMax:.2f}")
    print(f"   fit target '{getattr(tip, 'SSTargetId', '?')}' result '{getattr(tip, 'SSFitResult', '?')}'"
          f" paused {getattr(tip, 'SSFitPaused', False)}  side gap {shelf.distToShape(model.world_shape(model.body('side')))[0]:.3f}")
    s.close()

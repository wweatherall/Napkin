"""Puts features on every kind of board (H496): a cut, a through cut, a pull and a separate piece, inside and outside
the row, then a fillet, a chamfer, and a fit to the board and from it, followed by a move of the fit's target. Run by
compare.py; prints each op that was refused."""
import os
import tempfile

from session import Session

BOARDS = ["b", "b2", "b3", "b4"]
Z = [0, 0, 1]


def board(bid, x, y=0):
    return [{"id": bid + "_r", "type": "rect", "plane": {"normal": Z, "origin": [x, y, 0]}, "size": [40, 20]},
            {"id": bid + "_p", "type": "new_board", "target": {"rect": bid + "_r"}, "distance": 12, "body": bid}]


def move(oid, target, vector, **extra):
    return {"id": oid, "type": "move", "targets": [target], "vector": vector, **extra}


B = board("b", 200)
COMPONENT = B + [{"id": "mc", "type": "make_component", "body": "b", "name": "C"}]
ROW = [move("row", "b", [50, 0, 0], copy=True, count=3, new_ids=BOARDS[1:])]
TURN = [{"id": "row", "type": "rotate", "targets": ["b"], "centre": [0, 0, 0], "axis": Z, "angle": 90,
         "copy": True, "count": 3, "divide": True, "new_ids": BOARDS[1:]}]
PART = board("b", 200) + [
    {"id": "c_r", "type": "rect", "plane": {"on": {"body": "b", "normal": Z, "point": [210, 5, 12]}}, "size": [10, 8]},
    {"id": "c_p", "type": "new_board", "target": {"rect": "c_r"}, "distance": 10, "body": "c", "group": "g1"}]
MIRROR = [{"id": "mi", "type": "mirror", "targets": ["b"], "plane": {"normal": [0, 1, 0], "point": [0, -50, 0]},
           "new_ids": ["m"]}]
# Each kind: what makes it, and the boards to work on.
KINDS = {"body": (B, ["b"]), "mirror": (B + MIRROR, ["m"]), "mirror of a link": (COMPONENT + MIRROR, ["m"]),
         "link": (COMPONENT + [move("k", "b", [0, 100, 0], copy=True, new_ids=["b2"])], ["b", "b2"]),
         "linear": (B + ROW, ["b", "b3"]), "ortho": (COMPONENT + ROW, ["b", "b3"]),
         "point": (B + ROW + [move("off", "b3", [0, 70, 0], detach=True)], ["b", "b3"]),
         "polar": (B + TURN, ["b", "b3"]), "polar_link": (COMPONENT + TURN, ["b", "b3"]),
         "two-board part": (PART, ["b", "c"]),
         "two-board row": (PART + [{"id": "row", "type": "move", "targets": ["b", "c"], "vector": [150, 0, 0],
                                    "copy": True, "count": 2, "groups": {"g1": ["g2", "g3"]},
                                    "new_ids": ["b2", "b3", "c2", "c3"]}], ["b", "b2", "c2"])}


def features(bid, top, a, b):
    """The ops to try on one board: `top` the middle of its top face, a-b one of its edges."""
    up = {"body": bid, "normal": Z, "point": top}
    rect = {"id": "q", "type": "rect", "plane": {"on": up}, "size": [5, 4]}
    cut = {"id": "p", "type": "push_pull", "target": {"rect": "q"}}
    floor = {"normal": Z, "point": [top[0] + 1, top[1] + 1, top[2] - 4]}
    tied = [{"id": "q2", "type": "rect", "plane": {"on": up}, "corner": [5, 0], "size": [3, 4]}]
    piece = {"id": "p", "type": "new_board", "target": {"rect": "q"}, "distance": 6, "body": "piece"}
    out = {}
    for where, extra in (("inside", {}), ("outside", {"outside": True})):
        out[f"{where} cut"] = [rect, {**cut, "distance": -4, **extra}]
        out[f"{where} through"] = [rect, {**cut, "distance": -12, "through": True, **extra}]
        out[f"{where} pull"] = [rect, {**cut, "distance": 5, **extra}]
        out[f"{where} piece"] = [rect, {**piece, **extra}]
        out[f"{where} tied cut"] = [rect, {**cut, "distance": -4, **extra}, *tied,
                                    {"id": "p2", "type": "push_pull", "target": {"rect": "q2"}, "distance": -4,
                                     "to_face": floor, **extra}]
        out[f"{where} face"] = [{"id": "p", "type": "push_pull", "target": {"face": up}, "distance": 3, **extra}]
    out["piece, then cut the piece's row"] = [rect, {**piece, "outside": True}, *tied,
                                              {"id": "p2", "type": "push_pull", "target": {"rect": "q2"},
                                               "distance": -4, "outside": True}]
    out["fillet"] = [{"id": "f", "type": "fillet", "targets": [{"body": bid, "a": a, "b": b}], "radius": 2}]
    out["fillet, then cut"] = out["fillet"] + out["inside cut"]
    out["fillet, then outside cut"] = out["fillet"] + out["outside cut"]
    out["chamfer"] = [{"id": "f", "type": "chamfer", "targets": [{"body": bid, "a": a, "b": b}], "size": 2}]
    out["resize"] = [{"id": "p", "type": "resize_stock", "target": {"face": up}, "distance": 5}]
    # A loose board fitted to this one, then this one fitted to a loose board, then the target moved.
    wall = {"id": "wall_m", "type": "move", "targets": ["w"], "vector": [0, 0, 7]}
    over = board("w", top[0] - 10, top[1] - 5) + [{"id": "w_m", "type": "move", "targets": ["w"], "vector": [0, 0, 60]}]
    out["cut stops at a board"] = board("w", top[0] + 60, top[1]) + [
        rect, {**cut, "distance": -4, "to_face": {"normal": Z, "point": [top[0] + 70, top[1] + 5, 8]}}, wall]
    for mode in (0, 1, 2):
        out[f"fitted to it, mode {mode}"] = board("w", top[0] - 5, top[1] - 5) + [
            {"id": "w_m", "type": "move", "targets": ["w"], "vector": [0, 0, 40]},
            {"id": "ft", "type": "fit", "body": "w", "target_body": bid, "axis": 2, "face": {"normal": Z, "point": top}, "fit_mode": mode,
             "reverse": True}, move("go", bid, [0, 0, 9])]
        out[f"it fitted, mode {mode}"] = over + [
            {"id": "ft", "type": "fit", "body": bid, "target_body": "w", "axis": 2,
             "face": {"normal": [0, 0, -1], "point": [top[0], top[1], 60]}, "fit_mode": mode}, wall]
    return out


def main():
    folder = tempfile.mkdtemp()
    n = 0
    for kind, (setup, targets) in KINDS.items():
        for bid in targets:
            s = Session(os.path.join(folder, f"{n}.FCStd"), fresh=True)
            n += 1
            s.sync(setup)
            assert all(st["status"] == "ok" for st in s.status()), (kind, s.status())
            shape = s.model.board(bid).world_shape()
            face = next(f for f in shape.Faces if abs(f.normalAt(0, 0).z - 1) < 1e-6
                        and abs(f.CenterOfMass.z - shape.BoundBox.ZMax) < 1e-6)
            edge = max(face.Edges, key=lambda e: round(e.Length, 3))
            top = list(face.CenterOfMass)
            ends = [list(v.Point) for v in edge.Vertexes]
            for name, ops in features(bid, top, *ends).items():
                s.sync(setup + ops)
                refused = [(st["id"], st.get("reason") or st.get("error") or st) for st in s.status()
                           if st["status"] != "ok"]
                print(f"CASE {kind} {bid} ({s.model.board(bid).kind if bid in s.model.bodies() else 'gone'}): {name}:"
                      f" {'ok' if not refused else refused}", flush=True)
                s.sync(setup)
            s.close()


if __name__ == "__main__":   # shown_cases.py uses KINDS
    main()

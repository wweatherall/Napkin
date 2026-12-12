"""How every kind of board and row is named, listed and shown (H497). For each model it prints, as one CASE line, the
Properties panel of every board and drawing, the panel of its row, assembly and component, the breadcrumbs, what goes
on a drawing page, each object's Visibility, and a stepped-back board's ghost; then again after renaming and hiding
boards, and after typing into each field the panel lets you edit. Run by compare.py, which compares the CASE lines."""
import hashlib
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from export import drawing_sources, ghost_mesh_file
from feature_cases import B, BOARDS, COMPONENT, KINDS, MIRROR, ROW, TURN, Z, board, move
from naming import ModelNames
from object_properties import inspect
from session import Session

TOP = {"rect": {"body": "b", "normal": Z, "point": [220, 10, 12]}}
CUT = [{"id": "q", "type": "rect", "plane": {"on": TOP["rect"]}, "size": [5, 4]},
       {"id": "p", "type": "push_pull", "target": {"rect": "q"}, "distance": -4}]
PIECE = [CUT[0], {"id": "p", "type": "new_board", "target": {"rect": "q"}, "distance": 6, "body": "piece",
                  "outside": True}]
GROUP = board("z", 2000) + [{"id": "as", "type": "make_assembly", "targets": ["z", *BOARDS], "new_id": "A"}]
DIVIDED = [move("row", "b", [300, 0, 0], copy=True, count=3, divide=True, new_ids=BOARDS[1:])]
TURNED = [{**TURN[0], "divide": False, "angle": 30}]
PAIR = B + [{**MIRROR[0], "group": "pair"}]
GONE = [{"id": "gone", "type": "delete", "targets": ["b3"]}]

MODELS = {name: setup for name, (setup, _) in KINDS.items()}
for name, make in (("linear", B + ROW), ("linear, divided", B + DIVIDED), ("ortho", COMPONENT + ROW),
                   ("ortho, divided", COMPONENT + DIVIDED), ("polar", B + TURN), ("polar, by step", B + TURNED),
                   ("polar_link", COMPONENT + TURN), ("polar_link, by step", COMPONENT + TURNED),
                   ("point", KINDS["point"][0])):
    MODELS |= {name: make, name + ", in an assembly": make + GROUP, name + ", cut outside": make + [CUT[0], {**CUT[1], "outside": True}],
               name + ", piece outside": make + PIECE, name + ", one gone": make + GONE,
               name + ", mirrored": make + MIRROR}
MODELS |= {"cut board": B + CUT, "cut linear": B + ROW + CUT,
           "mirror group": PAIR,
           "row of a mirror group": PAIR + [{"id": "row", "type": "move", "targets": ["b", "m"], "vector": [150, 0, 0],
                                             "copy": True, "count": 2, "groups": {"pair": ["pair2", "pair3"]},
                                             "new_ids": ["b2", "b3", "m2", "m3"]}],
           "drawings": [{"id": "r", "type": "rect", "plane": {"normal": Z, "origin": [0, 0, 0]}, "size": [40, 20]}]}


def attempt(ask):
    try:
        return ask()
    except Exception as e:
        return f"{type(e).__name__}: {e}"


def groups_of(s):
    m, out = s.model, {}
    for row in m.doc.Objects:
        if getattr(row, "SSRole", "") == "array" and getattr(row, "SSSource", "") in m.bodies():
            ids = [b for b, o in m.bodies().items() if b == row.SSSource or m.row_slot(o) == row]
            out[f"row {row.SSSource}"] = (row.SSSource, {"kind": "row", "source": row.SSSource, "members": ids})
    for aid, a in m.assemblies().items():
        ids = [o.BodyId for o in m.assembly_members(a)]
        if ids:
            out[f"assembly {aid}"] = (ids[0], {"kind": "assembly", "source": aid, "members": ids})
    for bid in m.bodies():
        out[f"component {bid}"] = (bid, {"kind": "component", "source": bid, "members": [bid]})
    return out


def panel(m, bid, group, applied):
    """`inspect`, its objects by name: their order differs between two runs of one commit."""
    answer = inspect(m, bid, group, applied=applied)
    answer["objects"].sort(key=lambda o: o["name"])
    return answer


def shown(s, folder):
    m = s.model
    names = ModelNames(m, s.applied)
    ask = {**{bid: (bid, None) for bid in [*names.bodies, *names.drawings]}, **groups_of(s)}
    return {"status": [{k: v for k, v in st.items() if k != "ms"} for st in s.status() if st["status"] != "ok"],
            "kinds": {bid: m.board(o).kind for bid, o in m.bodies().items()},
            "rows": {o.Name: getattr(o, "SSArrayKind", "legacy") for o in m.doc.Objects if getattr(o, "SSRole", "") == "array"},
            "panel": {key: attempt(lambda: panel(m, bid, group, s.applied)) for key, (bid, group) in ask.items()},
            "paths": names.paths(), "drawn": [o.Name for o in drawing_sources(m.doc)],
            "visible": {o.Name: [o.Visibility, list(getattr(o, "VisibilityList", ()))] for o in m.doc.Objects},
            "ghosts": {bid: attempt(lambda: ghost_mesh_file(bid, o, m, folder)) for bid, o in m.bodies().items()}}


def edits(panel):
    """Each field the panel lets a person type in, once: (what asked, its edit, its value)."""
    seen = {}
    for key, answer in panel.items():
        for section in (answer["summary"].get("values") or []) if isinstance(answer, dict) else []:
            for field in section["fields"]:
                if (edit := field.get("edit")) and "property" in edit:
                    seen.setdefault((edit["object"], edit["property"]), (key, edit, field["value"]))
    return seen.values()


def main():
    folder = tempfile.mkdtemp()
    for n, (name, setup) in enumerate(MODELS.items()):
        s = Session(os.path.join(folder, f"{n}.FCStd"), fresh=True)

        def case(what, ops):
            s.sync(setup + ops)
            answer = shown(s, folder)
            text = re.sub(r"0x[0-9a-f]+|[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", "(random)", json.dumps(answer, sort_keys=True, default=str)).replace(folder, "TMP")
            if os.environ.get("SHOWN_FULL"):
                print(f"FULL {name}: {what}: {text}")
            print(f"CASE {name}: {what}: {hashlib.sha1(text.encode()).hexdigest()}"
                  f" rows {sorted(set(answer['rows'].values()))} refused {[st.get('reason') or st for st in answer['status']]}", flush=True)
            return answer

        first = case("as made", [])
        boards = list(first["kinds"])
        for bid in boards[:3]:
            case(f"hide {bid}", [{"id": "h", "type": "hide", "targets": [bid], "hidden": True}])
            case(f"rename {bid}", [{"id": "n", "type": "rename", "kind": "board", "object_id": bid, "label": "Leg"}])
            case(f"step back {bid}", [{"id": "t", "type": "set_board_tip", "body": bid, "step": 1}])
            for path in ("Placement.Yaw", "Placement.Turn"):
                obj = s.model.body(bid)
                case(f"turn {bid} {path}", [{"id": "e", "type": "property_edit", "body": bid, "object": obj.Name,
                                             "property": path, "mode": "value", "value": "10"}])
                s.sync(setup)
        case("hide all", [{"id": "h", "type": "hide", "targets": boards, "hidden": True}])
        if boards:
            case("rename row", [{"id": "n", "type": "rename", "kind": "row", "object_id": boards[0], "label": "Legs"}])
            case("rename component", [{"id": "n", "type": "rename", "kind": "component", "object_id": boards[0], "label": "C2"}])
        for key, edit, value in edits(first["panel"]):
            bid = key.split()[-1] if key.split()[-1] in boards else boards[0]
            typed = edit["template"].replace("{}", str(round(float(value) * 1.1 + 1, 3)))
            case(f"type {edit['object']}.{edit['property']}",
                 [{"id": "e", "type": "property_edit", "body": bid, "object": edit["object"], "property": edit["property"],
                   "mode": "value", "value": typed, "expected": edit["expected"]}])
        s.sync(setup)
        s.close()


if __name__ == "__main__":
    main()

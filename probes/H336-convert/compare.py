"""Compare original old-layout .FCStd files against PartDesign-converted copies (H336)."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "worker"))

import FreeCAD as App
from model import Model
from session import Session


def _cut_count(doc):
    """Count cuts across both old-layout (Part::Cut / cutters compound) and new-layout (PartDesign::Pocket / Part::Cut)."""
    n = 0
    for o in doc.Objects:
        if o.TypeId == "PartDesign::Pocket":
            ops_str = getattr(o, "SSOps", "") or ""
            parts = [p for p in ops_str.split(",") if p.strip()]
            n += len(parts) if parts else 1
        elif o.TypeId == "Part::Cut":
            tool = getattr(o, "Tool", None)
            if tool is not None and getattr(tool, "SSRole", None) == "cutters":
                n += len(getattr(tool, "Links", []))
            else:
                n += 1
    return n


def _inspect_doc(path):
    """Open `path` directly with FreeCAD + Model (works even when a legacy sidecar is present) and return summary."""
    path = Path(path)
    doc = App.openDocument(str(path))
    try:
        doc.recompute()
        model = Model(doc)
        bodies = model.bodies()
        boards = {}
        for bid in sorted(bodies):
            shp = model.world_shape(bodies[bid])
            bb = shp.BoundBox
            boards[bid] = {
                "vol": shp.Volume,
                "box": (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax),
            }
        cuts = _cut_count(doc)
        ops = None
        raw_j = doc.Meta.get("NapkinJournal")
        if raw_j:
            j = json.loads(raw_j)
            ops = j.get("ops")
        else:
            sidecar = path.with_suffix(".napkin.json")
            if sidecar.exists():
                j = json.loads(sidecar.read_text(encoding="utf-8"))
                # Only ops with status == "ok" survive folding into NapkinJournal
                if isinstance(j.get("status"), list) and len(j["status"]) == len(j.get("ops", [])):
                    ops = [op for op, st in zip(j["ops"], j["status"])
                           if isinstance(st, dict) and st.get("status") == "ok"]
                else:
                    ops = j.get("ops")
        return {
            "board_count": len(boards),
            "boards": boards,
            "cut_count": cuts,
            "ops": ops or [],
        }
    finally:
        App.closeDocument(doc.Name)


def _compare_pair(name, orig_path, conv_path):
    orig = _inspect_doc(orig_path)
    # Open converted file via Session to confirm the worker opens it cleanly.
    s = Session(str(conv_path))
    try:
        s_ops = [e["op"] for e in s.applied]
        s_bodies = s.model.bodies()
        conv = {
            "board_count": len(s_bodies),
            "boards": {
                bid: {
                    "vol": s.model.world_shape(s_bodies[bid]).Volume,
                    "box": (
                        s.model.world_shape(s_bodies[bid]).BoundBox.XMin,
                        s.model.world_shape(s_bodies[bid]).BoundBox.YMin,
                        s.model.world_shape(s_bodies[bid]).BoundBox.ZMin,
                        s.model.world_shape(s_bodies[bid]).BoundBox.XMax,
                        s.model.world_shape(s_bodies[bid]).BoundBox.YMax,
                        s.model.world_shape(s_bodies[bid]).BoundBox.ZMax,
                    ),
                }
                for bid in sorted(s_bodies)
            },
            "cut_count": _cut_count(s.doc),
            "ops": s_ops,
        }
    finally:
        s.close()

    ids_match = set(orig["boards"]) == set(conv["boards"])
    max_vol_diff = 0.0
    max_box_diff = 0.0
    vol_ok = ids_match
    box_ok = ids_match
    if ids_match:
        for bid in orig["boards"]:
            ov, cv = orig["boards"][bid]["vol"], conv["boards"][bid]["vol"]
            dv = abs(ov - cv)
            max_vol_diff = max(max_vol_diff, dv)
            if dv > max(1e-2, ov * 1e-4):
                vol_ok = False
            ob, cb = orig["boards"][bid]["box"], conv["boards"][bid]["box"]
            db = max(abs(a - b) for a, b in zip(ob, cb))
            max_box_diff = max(max_box_diff, db)
            if db > 0.05:
                box_ok = False
    cuts_match = orig["cut_count"] == conv["cut_count"]
    ops_match = orig["ops"] == conv["ops"]
    all_ok = ids_match and vol_ok and box_ok and cuts_match and ops_match
    return {
        "name": name,
        "orig_boards": orig["board_count"],
        "conv_boards": conv["board_count"],
        "max_vol_diff": max_vol_diff,
        "max_box_diff": max_box_diff,
        "orig_cuts": orig["cut_count"],
        "conv_cuts": conv["cut_count"],
        "orig_ops": len(orig["ops"]),
        "conv_ops": len(conv["ops"]),
        "ops_match": ops_match,
        "matched": all_ok,
    }


def main():
    pairs_json = os.environ.get("H336_PAIRS")
    if pairs_json:
        pairs = json.loads(pairs_json)
    else:
        pairs = [
            ["Array example.FCStd",
             str(ROOT / "04_Napkin_Drawings/old-layout-backup/Array example.FCStd"),
             str(ROOT / "04_Napkin_Drawings/Array example.FCStd")],
            ["morror array holes.FCStd",
             str(ROOT / "04_Napkin_Drawings/old-layout-backup/morror array holes.FCStd"),
             str(ROOT / "04_Napkin_Drawings/morror array holes.FCStd")],
            ["holed_panel.FCStd",
             str(ROOT / "examples/old-layout-backup/holed_panel.FCStd"),
             str(ROOT / "examples/holed_panel.FCStd")],
        ]
    print("| File | Boards (orig -> conv) | Max vol diff (mm^3) | Max box diff (mm) | Cuts (orig -> conv) | Ops (orig -> conv, exact) | Match |")
    print("|---|---:|---:|---:|---:|---:|---|")
    all_matched = True
    for name, orig_p, conv_p in pairs:
        r = _compare_pair(name, orig_p, conv_p)
        all_matched = all_matched and r["matched"]
        ops_str = f"{r['orig_ops']} -> {r['conv_ops']} ({'yes' if r['ops_match'] else 'NO'})"
        print(f"| {r['name']} | {r['orig_boards']} -> {r['conv_boards']} | {r['max_vol_diff']:.4f} | {r['max_box_diff']:.4f} | {r['orig_cuts']} -> {r['conv_cuts']} | {ops_str} | {'PASS' if r['matched'] else 'FAIL'} |")
    if not all_matched:
        sys.exit(1)


main()

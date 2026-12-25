"""Measure save fingerprint timings and FreeCAD re-save behaviour on William's door and 200 boards (H830)."""
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "worker"))
sys.dont_write_bytecode = True

import FreeCAD as App
import journal_file
import session as sess_mod
from session import Session


def cpu():
    return time.process_time() * 1000.0


def wall():
    return time.perf_counter() * 1000.0


def door_ops():
    data = json.loads((REPO / "tests" / "door" / "william-five-panel-door.json").read_text(encoding="utf-8"))
    return [s["op"] for s in data["steps"]]


def big_ops(units=40):
    fix = json.loads((REPO / "tests" / "scenario_fixture.json").read_text(encoding="utf-8"))["ops"]
    out = []
    for i in range(units):
        dx = 700.0 * i
        sfx = "" if i == 0 else f"_{i}"
        ren = lambda s, sfx=sfx: s + sfx
        for op in json.loads(json.dumps(fix)):
            op["id"] = ren(op["id"])
            if "body" in op:
                op["body"] = ren(op["body"])
            if "target" in op and "rect" in op["target"]:
                op["target"]["rect"] = ren(op["target"]["rect"])
            if "targets" in op:
                op["targets"] = [ren(t) for t in op["targets"]]
            if "new_ids" in op:
                op["new_ids"] = [ren(t) for t in op["new_ids"]]
            if "group" in op:
                op["group"] = ren(op["group"])
            if "cut" in op:
                op["cut"] = {"body": ren(op["cut"]["body"]), "op": ren(op["cut"]["op"])}
            pl = op.get("plane")
            if pl:
                if "origin" in pl:
                    pl["origin"][0] += dx
                if "on" in pl:
                    pl["on"]["body"] = ren(pl["on"]["body"])
                    pl["on"]["point"][0] += dx
                if "point" in pl:
                    pl["point"][0] += dx
            out.append(op)
        out.append({"id": ren("hide_shelf2"), "type": "hide", "targets": [ren("shelf2")], "hidden": True})
    return out


def diff_archives(path_a, path_b):
    """Show why old model_digest differed between two .FCStd files."""
    with zipfile.ZipFile(path_a) as za, zipfile.ZipFile(path_b) as zb:
        ra = ET.fromstring(za.read("Document.xml"))
        rb = ET.fromstring(zb.read("Document.xml"))
        ka = {o.get("name"): o.get("type") for o in ra.findall("./Objects/Object")}
        kb = {o.get("name"): o.get("type") for o in rb.findall("./Objects/Object")}
        oa = {o.get("name"): o for o in ra.findall("./ObjectData/Object")}
        ob = {o.get("name"): o for o in rb.findall("./ObjectData/Object")}
        diffs = []
        for name in sorted(set(oa) | set(ob)):
            kind = ka.get(name) or kb.get(name) or ""
            if kind.startswith("TechDraw::"):
                continue
            if name not in oa or name not in ob:
                diffs.append((name, kind, "missing"))
                continue
            pa = {p.get("name"): p for p in oa[name].findall("./Properties/Property")}
            pb = {p.get("name"): p for p in ob[name].findall("./Properties/Property")}
            for pname in sorted(set(pa) | set(pb)):
                if pname not in pa:
                    diffs.append((name, kind, f"+prop {pname}"))
                elif pname not in pb:
                    diffs.append((name, kind, f"-prop {pname}"))
                else:
                    ea, eb = pa[pname], pb[pname]
                    if ea.attrib != eb.attrib:
                        diffs.append((name, kind, f"prop {pname} attr {ea.attrib} vs {eb.attrib}"))
                    # compare inner xml and file members
                    fa = [(i.tag, i.get("file")) for i in ea.iter() if i.get("file")]
                    fb = [(i.tag, i.get("file")) for i in eb.iter() if i.get("file")]
                    if fa or fb:
                        for (ta, ma), (tb, mb) in zip(fa, fb):
                            ba_bytes = za.read(ma) if ma in za.NameToInfo else b""
                            bb_bytes = zb.read(mb) if mb in zb.NameToInfo else b""
                            if ba_bytes != bb_bytes:
                                # classify bytes diff
                                la = ba_bytes.splitlines()
                                lb = bb_bytes.splitlines()
                                sample = ""
                                for x, y in zip(la, lb):
                                    if x != y:
                                        sample = f"{x[:60]!r} vs {y[:60]!r}"
                                        break
                                diffs.append((name, kind, f"file {pname}:{ma}->{mb} len {len(ba_bytes)} vs {len(bb_bytes)} ({sample})"))
                    else:
                        sa = ET.canonicalize(ET.tostring(ea, encoding="unicode"), strip_text=True)
                        sb = ET.canonicalize(ET.tostring(eb, encoding="unicode"), strip_text=True)
                        if sa != sb:
                            diffs.append((name, kind, f"prop {pname} body {sa[:100]!r} vs {sb[:100]!r}"))
        return diffs


def timed_save(s):
    """Time one Session.save() with fine-grained CPU/wall breakdown."""
    parts = {}
    orig_csha = getattr(sess_mod, "content_sha256", None)
    orig_ssha = getattr(journal_file, "save_sha256", None)
    orig_mdig = getattr(sess_mod, "model_digest", None)
    orig_gui = getattr(sess_mod, "_build_gui_document", None)
    orig_fin = sess_mod.finalize_fcstd

    def wrap(name, fn):
        def inner(*a, **kw):
            c0, w0 = cpu(), wall()
            res = fn(*a, **kw)
            parts.setdefault(name, [0.0, 0.0])
            parts[name][0] += cpu() - c0
            parts[name][1] += wall() - w0
            return res
        return inner

    if orig_csha:
        sess_mod.content_sha256 = wrap("content_sha256", orig_csha)
    if orig_ssha:
        journal_file.save_sha256 = wrap("save_sha256", orig_ssha)
    if orig_mdig:
        sess_mod.model_digest = wrap("model_digest", orig_mdig)
    if orig_gui:
        sess_mod._build_gui_document = wrap("_build_gui_document", orig_gui)
    sess_mod.finalize_fcstd = wrap("finalize_fcstd", orig_fin)
    try:
        c0, w0 = cpu(), wall()
        s.save()
        total = (cpu() - c0, wall() - w0)
    finally:
        if orig_csha:
            sess_mod.content_sha256 = orig_csha
        if orig_ssha:
            journal_file.save_sha256 = orig_ssha
        if orig_mdig:
            sess_mod.model_digest = orig_mdig
        if orig_gui:
            sess_mod._build_gui_document = orig_gui
        sess_mod.finalize_fcstd = orig_fin
    return total, parts


def measure_model(label, ops, with_plans=True, runs=3, show_diffs=True):
    with tempfile.TemporaryDirectory(prefix=f"h830-{label}-") as td:
        path = Path(td) / f"{label}.FCStd"
        s = Session(str(path), fresh=True)
        s.sync(ops)
        bad = [e for e in s.status() if e["status"] != "ok"]
        assert not bad, f"{label} failed ops: {bad[:3]}"
        if with_plans:
            s.prepare_plans()
        s.save()  # warm save (creates file & first restore point)

        # Measure `runs` saves (with no geometry change, just dirty save, like Hide)
        save_totals = []
        breakdowns = []
        for r in range(runs):
            s.dirty = True
            tot, parts = timed_save(s)
            save_totals.append(tot)
            breakdowns.append(parts)

        with zipfile.ZipFile(path) as z:
            doc_xml_size = len(z.read("Document.xml"))
            n_members = len(z.namelist())
        n_boards = len(s.model.bodies())
        n_objs = len(s.doc.Objects)

        # Measure reopen check
        c0, w0 = cpu(), wall()
        s2 = Session(str(path))
        open_ms = (cpu() - c0, wall() - w0)
        opened_external = s2.external
        s2.close()

        # Re-save tests in command-line FreeCAD
        cases = {}
        for case in ("nothing", "move_view", "change_pad", "rename_board"):
            copy_path = Path(td) / f"{label}_{case}.FCStd"
            shutil.copy2(path, copy_path)
            doc = App.openDocument(str(copy_path))
            try:
                if case == "move_view":
                    view = next(o for o in doc.Objects if o.TypeId == "TechDraw::DrawViewPart")
                    view.X = view.X.Value + 25.0
                elif case == "change_pad":
                    pad = next(o for o in doc.Objects if o.TypeId == "PartDesign::Pad")
                    pad.Length = pad.Length.Value + 5.0
                elif case == "rename_board":
                    body = next(o for o in doc.Objects if o.TypeId == "PartDesign::Body" and getattr(o, "BodyId", ""))
                    body.Label = body.Label + " renamed"
                doc.recompute()
                doc.save()
            finally:
                App.closeDocument(doc.Name)

            # Test freecad_save_info on a scratch copy pointed to by session
            saved_orig = path.read_bytes()
            try:
                shutil.copy2(copy_path, path)
                c0, w0 = cpu(), wall()
                info = s.freecad_save_info()
                check_ms = (cpu() - c0, wall() - w0)
                cases[case] = {"info": info, "cpu_ms": round(check_ms[0], 1), "wall_ms": round(check_ms[1], 1)}
                if show_diffs and case == "nothing" and (not info or not info.get("drawings_only")):
                    # restore orig to compare
                    orig_tmp = Path(td) / f"{label}_orig.FCStd"
                    orig_tmp.write_bytes(saved_orig)
                    diffs = diff_archives(orig_tmp, copy_path)
                    cases[case]["diff_count"] = len(diffs)
                    # summarize by diff category
                    by_kind = {}
                    for nm, kd, msg in diffs:
                        tag = msg.split(" ")[0] + " " + (msg.split(" ")[1] if len(msg.split(" ")) > 1 else "")
                        by_kind.setdefault(tag, []).append((nm, kd, msg))
                    cases[case]["diff_summary"] = {k: (len(v), v[0]) for k, v in by_kind.items()}
            finally:
                path.write_bytes(saved_orig)

        s.close()

        def med(vals):
            sv = sorted(vals)
            return sv[len(sv) // 2]

        med_cpu = round(med([t[0] for t in save_totals]), 1)
        med_wall = round(med([t[1] for t in save_totals]), 1)
        med_parts = {}
        all_keys = sorted({k for b in breakdowns for k in b})
        for k in all_keys:
            med_parts[k] = {
                "cpu_ms": round(med([b.get(k, [0.0, 0.0])[0] for b in breakdowns]), 1),
                "wall_ms": round(med([b.get(k, [0.0, 0.0])[1] for b in breakdowns]), 1),
            }

        return {
            "label": label,
            "boards": n_boards,
            "objects": n_objs,
            "members": n_members,
            "doc_xml_kb": round(doc_xml_size / 1024.0, 1),
            "save_median_cpu_ms": med_cpu,
            "save_median_wall_ms": med_wall,
            "save_runs_cpu_ms": [round(t[0], 1) for t in save_totals],
            "parts": med_parts,
            "open_cpu_ms": round(open_ms[0], 1),
            "open_wall_ms": round(open_ms[1], 1),
            "opened_external": opened_external,
            "resave": cases,
        }


def run():
    which = os.environ.get("H830_MODELS", "door,big200").split(",")
    results = {}
    if "door" in which:
        print("=== Measuring William's door (with Plans) ===", flush=True)
        results["door"] = measure_model("door", door_ops(), with_plans=True, runs=3, show_diffs=False)
        print(json.dumps(results["door"], indent=2), flush=True)
    if "big200" in which:
        print("=== Measuring 200 boards (with Plans) ===", flush=True)
        results["big200"] = measure_model("big200", big_ops(40), with_plans=True, runs=3, show_diffs=False)
        print(json.dumps(results["big200"], indent=2), flush=True)
    out = os.environ.get("H830_OUT")
    if out:
        Path(out).write_text(json.dumps(results, indent=2), encoding="utf-8")


run()

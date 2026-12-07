"""H351 baseline measurements on the 200-board fixture (worker side).

Measures:
  1. Undo past 20 steps (with matching autosave vs falling back to floor/from-scratch)
  2. Outside reload (whole reload + phase breakdown: open, marks, floor_bytes, export, mesh tessellation)
  3. Content-named mesh file stability across reopen and rebuild
  5. ID reservation: reserved_ids count, JSON size, id_strings + IdRegistry.accept time per sync
"""
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(os.getcwd())
sys.path.insert(0, str(ROOT / "worker"))
sys.dont_write_bytecode = True

import FreeCAD as App
import export
import session as S
from session import Session, id_strings

SCRATCH = ROOT / "scratch" / "h351"
SCRATCH.mkdir(parents=True, exist_ok=True)


def build_200_ops():
    fix = json.loads((ROOT / "tests" / "scenario_fixture.json").read_text())["ops"]
    out = []
    for i in range(40):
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


def ms(t0):
    return round((time.perf_counter() - t0) * 1000, 1)


def ensure_fixture(ops):
    src = SCRATCH / "source.FCStd"
    if src.exists():
        return src
    t0 = time.perf_counter()
    s = Session(str(src), fresh=True)
    how, sync_ms = s.sync(ops)
    bad = [r for r in s.status() if r["status"] != "ok"]
    assert not bad, bad[:3]
    assert len(s.model.bodies()) == 200, len(s.model.bodies())
    s.save()
    s.close()
    print(f"FIXTURE built: {len(ops)} ops, 200 boards in {ms(t0)} ms (sync {sync_ms} ms)", flush=True)
    return src


def measure_item_3_mesh_names(src, ops):
    print("\n=== Item 3: Mesh file names across reopen & rebuild ===", flush=True)
    tmp = Path(tempfile.mkdtemp(prefix="m3-", dir=SCRATCH))
    try:
        out1 = str(tmp / "out1")
        out2 = str(tmp / "out2")
        s = Session(str(src))
        b1, t1 = s.export(out1, write_boards=False)
        n1 = {b["id"]: b["mesh"] for b in b1}
        s.close()

        s = Session(str(src))
        b2, t2 = s.export(out2, write_boards=False)
        n2 = {b["id"]: b["mesh"] for b in b2}
        s.close()
        kept_reopen = sum(n1[k] == n2.get(k) for k in n1)
        print(f"reopen: {kept_reopen}/{len(n1)} mesh names kept (export1={t1} ms, export2={t2} ms)", flush=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def measure_item_2_reload(src):
    print("\n=== Item 2: Outside reload on 200 boards ===", flush=True)
    tmp = Path(tempfile.mkdtemp(prefix="m2-", dir=SCRATCH))
    try:
        path = tmp / "m.FCStd"
        shutil.copy(src, path)
        out = str(tmp / "out")
        s = Session(str(path))
        prev_boards, t_init = s.export(out, write_boards=False)
        print(f"initial export: {t_init} ms", flush=True)

        # Wrap helpers to time breakdown
        timings = {}
        orig_open = Session._open_document
        orig_marks = Session.board_marks
        orig_floor = Session._capture_floor_bytes
        orig_export = Session.export
        orig_bmf = export.board_mesh_file

        def w_open(p):
            t = time.perf_counter()
            r = orig_open(p)
            timings["open_doc"] = timings.get("open_doc", 0.0) + (time.perf_counter() - t) * 1000
            return r

        def w_marks(self):
            t = time.perf_counter()
            r = orig_marks(self)
            timings["board_marks"] = timings.get("board_marks", 0.0) + (time.perf_counter() - t) * 1000
            return r

        def w_floor(self):
            t = time.perf_counter()
            r = orig_floor(self)
            timings["floor_bytes"] = timings.get("floor_bytes", 0.0) + (time.perf_counter() - t) * 1000
            return r

        def w_export(self, *a, **k):
            t = time.perf_counter()
            r = orig_export(self, *a, **k)
            timings["export"] = timings.get("export", 0.0) + (time.perf_counter() - t) * 1000
            return r

        bmf_calls = [0]
        def w_bmf(*a, **k):
            t = time.perf_counter()
            r = orig_bmf(*a, **k)
            timings["board_mesh_file"] = timings.get("board_mesh_file", 0.0) + (time.perf_counter() - t) * 1000
            bmf_calls[0] += 1
            return r

        Session._open_document = staticmethod(w_open)
        Session.board_marks = w_marks
        Session._capture_floor_bytes = w_floor
        Session.export = w_export
        S.board_mesh_file = w_bmf
        export.board_mesh_file = w_bmf

        try:
            for run in range(3):
                timings.clear()
                bmf_calls[0] = 0
                copy_p = tmp / f"edit{run}.FCStd"
                shutil.copy(path, copy_p)
                d = App.openDocument(str(copy_p))
                pads = [o for o in d.Objects if o.TypeId == "PartDesign::Pad"]
                assert pads, "no PartDesign::Pad found"
                pads[0].Length = float(pads[0].Length.Value) + 3.0
                d.recompute()
                d.save()
                App.closeDocument(d.Name)
                os.replace(copy_p, path)

                t0 = time.perf_counter()
                res = s.reload_outside(out, previous_boards=(prev_boards if run > 0 else None), write_boards=False)
                whole = ms(t0)
                prev_boards = res["boards"]
                bd = {k: round(v, 1) for k, v in timings.items()}
                mode = "with_prev" if run > 0 else "no_prev"
                print(f"reload #{run+1} ({mode}): whole={whole} ms, changed={len(res['changed'])}, breakdown={bd}", flush=True)
        finally:
            Session._open_document = staticmethod(orig_open)
            Session.board_marks = orig_marks
            Session._capture_floor_bytes = orig_floor
            Session.export = orig_export
            S.board_mesh_file = orig_bmf
            export.board_mesh_file = orig_bmf
        s.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def measure_item_1_undo_past_20(src):
    print("\n=== Item 1: Undo past 20 steps on 200 boards ===", flush=True)
    tmp = Path(tempfile.mkdtemp(prefix="m1-", dir=SCRATCH))
    try:
        # Case A: Open saved file, save once (puts initial state in _autosaves), apply 22 hide ops without saving, undo 22
        p_a = tmp / "a.FCStd"
        shutil.copy(src, p_a)
        s = Session(str(p_a))
        base_ops = [e["op"] for e in s.applied]
        s.save()  # _autosaves now has len(base_ops)
        extra = [{"id": f"extra_h_{i}", "type": "hide", "targets": ["shelf"], "hidden": (i % 2 == 0)} for i in range(22)]
        s.sync(base_ops + extra)
        t0 = time.perf_counter()
        how, sync_ms = s.sync(base_ops)
        print(f"Case A (autosave at target): how={how}, sync={sync_ms} ms, wall={ms(t0)} ms, autosaves={len(s._autosaves)}", flush=True)
        s.close()

        # Case B: Open saved file, apply 22 hide ops saving after EVERY op (so _autosaves has last 3: +20, +21, +22), undo 22
        p_b = tmp / "b.FCStd"
        shutil.copy(src, p_b)
        s = Session(str(p_b))
        cur = [e["op"] for e in s.applied]
        for i in range(22):
            cur.append({"id": f"extra_h_{i}", "type": "hide", "targets": ["shelf"], "hidden": (i % 2 == 0)})
            s.sync(cur)
            if i in (19, 20, 21):
                s.save()
        t0 = time.perf_counter()
        how, sync_ms = s.sync(cur[:-22])
        print(f"Case B (autosaves all newer than target, rebuilds from scratch): how={how}, sync={sync_ms} ms, wall={ms(t0)} ms", flush=True)
        s.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def measure_item_5_id_reservation(src):
    print("\n=== Item 5: ID reservation (worker side) ===", flush=True)
    s = Session(str(src))
    ops = [e["op"] for e in s.applied]
    res_list = sorted(s.ids.reserved)
    res_json = json.dumps(res_list)
    print(f"ops={len(ops)}, reserved_ids count={len(res_list)}, json_bytes={len(res_json)}", flush=True)
    print(f"sample non-ID strings in reserved_ids: {[x for x in res_list if x in ('push_pull', 'new_board', 'rect', 'origin', 'normal', 'point', 'white oak', 'width')]}", flush=True)

    t0 = time.perf_counter()
    for _ in range(20):
        id_strings(ops)
    t_ids = (time.perf_counter() - t0) * 1000 / 20

    t0 = time.perf_counter()
    for _ in range(20):
        s.ids.accept(ops, res_list)
    t_acc = (time.perf_counter() - t0) * 1000 / 20
    print(f"id_strings(ops): {t_ids:.2f} ms/call, IdRegistry.accept: {t_acc:.2f} ms/call", flush=True)
    s.close()


def main():
    print(f"Load avg: {os.getloadavg()}", flush=True)
    ops = build_200_ops()
    src = ensure_fixture(ops)
    measure_item_3_mesh_names(src, ops)
    measure_item_2_reload(src)
    measure_item_1_undo_past_20(src)
    measure_item_5_id_reservation(src)


if __name__ == "__main__":
    main()

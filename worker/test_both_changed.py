"""Both-changed merge & conflict detection (H776, T551, A74).

runner: python3
Tests every 'What can fail' case and integrator probe case over the real worker socket with real FreeCAD edits.
For every merged case, verifies:
  (a) the merged model
  (b) the model after ONE Undo (exact Napkin state from before the merge)
  (c) that FreeCAD's branch is still in tree["branches"].
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_link import Checks, Window, board_ops, fresh_model, start_worker, sync

FREECAD_PROBE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "freecad_probe.py")


def _second_board(dx=250.0, size_x=200.0, size_y=100.0, thickness=18.0, bid="b2", rid="r2", pid="pp2"):
    return [
        {"id": rid, "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [dx, 0, 0]}, "size": [size_x, size_y]},
        {"id": pid, "type": "new_board", "target": {"rect": rid}, "distance": thickness, "body": bid},
    ]


def _fc_run(path, body_py):
    """Open `path` in real freecadcmd, run `body_py` with `doc`, recompute, save and close."""
    script = path + ".fc_edit.py"
    with open(script, "w") as f:
        f.write("import os, FreeCAD as App\n"
                "doc = App.openDocument(os.environ['NAPKIN_FC_MODEL'])\n"
                + body_py + "\n"
                "doc.recompute()\n"
                "doc.save()\n"
                "App.closeDocument(doc.Name)\n")
    try:
        env = dict(os.environ, NAPKIN_FC_MODEL=path)
        res = subprocess.run(["python3", FREECAD_PROBE, script], env=env, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"freecad_probe failed ({res.returncode}): {res.stdout}\n{res.stderr}")
    finally:
        if os.path.exists(script):
            os.remove(script)


def _board_box(resp, bid):
    boards = (resp or {}).get("boards")
    if boards is None:
        boards = (resp or {}).get("result", {}).get("boards", [])
    for b in boards or []:
        if b["id"] == bid:
            return [round(v, 2) for v in b["world_bbox"]]
    return None


def _all_boxes(resp):
    boards = (resp or {}).get("boards")
    if boards is None:
        boards = (resp or {}).get("result", {}).get("boards", [])
    return {b["id"]: [round(v, 1) for v in b["world_bbox"]] for b in boards or []}


def _one_undo(w, model, outdir, reload_resp):
    """Undo the single fcmerge-* undo group in one step and return the resulting sync reply."""
    groups = reload_resp.get("tree", {}).get("groups", {})
    mg = {i for i, v in groups.items() if str(v).startswith("fcmerge-")}
    ops_before = [o for o in reload_resp["ops"] if o["id"] not in mg]
    return mg, sync(w, model, ops_before, outdir=outdir)


def _has_fc_branch(resp, branch_id=None):
    branches = (resp or {}).get("tree", {}).get("branches", [])
    if branch_id:
        return any(b["id"] == branch_id for b in branches)
    return any(b["op"].get("type") == "freecad_save" for b in branches)


def _wait_outside(w, model, timeout=8.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        msg = w.wait("outside_save", timeout=max(0.1, deadline - time.monotonic()))
        if msg and msg.get("model") == model:
            return msg
    return None


def main():
    tmp = tempfile.mkdtemp(prefix="napkin-both-changed-")
    checks = Checks("BOTH CHANGED")
    check = checks.check
    worker = start_worker(tmp)
    try:
        base = board_ops(200) + _second_board(dx=400, size_x=200)
        mv = lambda bid, vec, oid="mv1": {"id": oid, "type": "move", "targets": [bid], "vector": vec}
        pad_py = lambda bid, val: (f"b = [o for o in doc.Objects if getattr(o, 'BodyId', '') == '{bid}'][0]\n"
                                   f"pad = [o for o in b.Group if o.TypeId == 'PartDesign::Pad'][0]\n"
                                   f"pad.Length = {val}")
        del_b2_py = ("b = [o for o in doc.Objects if getattr(o, 'BodyId', '') == 'b2'][0]\n"
                     "for c in list(b.Group): doc.removeObject(c.Name)\n"
                     "doc.removeObject(b.Name)")
        face = lambda b, n, p: {"body": b, "normal": n, "point": p}

        # 1. Napkin moves b1, FreeCAD lengthens b2 -> auto-merge, no clash, 1 undo group restores Napkin
        w = Window(worker.port)
        m1 = fresh_model(tmp, "diff_boards")
        o1 = m1 + "-out"
        w.ask({"cmd": "open", "model": m1, "fresh": True}, "open")
        sync(w, m1, base, outdir=o1)
        w.ask({"cmd": "flush", "model": m1}, "flush")
        fc1 = m1 + ".fc1.FCStd"
        shutil.copy2(m1, fc1)
        pre1 = sync(w, m1, base + [mv("b1", [50, 0, 0])], outdir=o1)
        w.ask({"cmd": "flush", "model": m1}, "flush")
        _fc_run(fc1, pad_py("b2", 35.0))
        os.replace(fc1, m1)
        _wait_outside(w, m1)
        r1 = w.ask({"cmd": "reload", "model": m1, "outdir": o1, "branch": True}, "reload")
        mg1, u1 = _one_undo(w, m1, o1, r1)
        check("case 1 (diff boards): auto-merged, 1 undo restores exact Napkin state, branch kept",
              r1["ok"] and r1.get("merge_kind") == "auto_merged"
              and _board_box(r1, "b1") == [50.0, 0.0, 0.0, 250.0, 100.0, 18.0]
              and _board_box(r1, "b2") == [400.0, 0.0, 0.0, 600.0, 100.0, 35.0]
              and len(mg1) >= 1 and _all_boxes(u1) == _all_boxes(pre1) and _has_fc_branch(r1),
              (r1.get("merge_kind"), _all_boxes(r1), _all_boxes(u1), _all_boxes(pre1)))
        w.close()

        # 2. push_vs_length (Return Note 1): Napkin push_pull +6 (18->24) vs FreeCAD Pad.Length=40 -> CLASH!
        w = Window(worker.port)
        m_pvl = fresh_model(tmp, "push_vs_length")
        o_pvl = m_pvl + "-out"
        w.ask({"cmd": "open", "model": m_pvl, "fresh": True}, "open")
        sync(w, m_pvl, base, outdir=o_pvl)
        w.ask({"cmd": "flush", "model": m_pvl}, "flush")
        fc_pvl = m_pvl + ".fc.FCStd"
        shutil.copy2(m_pvl, fc_pvl)
        pre_pvl = sync(w, m_pvl, base + [{"id": "pp9", "type": "push_pull",
                                          "target": {"face": face("b1", [0, 0, 1], [100, 50, 18])},
                                          "distance": 6}], outdir=o_pvl)
        w.ask({"cmd": "flush", "model": m_pvl}, "flush")
        _fc_run(fc_pvl, pad_py("b1", 40.0))
        os.replace(fc_pvl, m_pvl)
        _wait_outside(w, m_pvl)
        r_pvl = w.ask({"cmd": "reload", "model": m_pvl, "outdir": o_pvl, "branch": True}, "reload")
        c_pvl = r_pvl.get("clashes", [])
        check("push_vs_length: clash detected with numeric fc_mm=40, napkin_mm=24",
              r_pvl["ok"] and r_pvl.get("merge_kind") == "clash" and len(c_pvl) == 1
              and c_pvl[0].get("fc_mm") == 40.0 and c_pvl[0].get("napkin_mm") == 24.0
              and c_pvl[0].get("unit_kind") == "length",
              (r_pvl.get("merge_kind"), c_pvl))
        r_pvl_m = w.ask({"cmd": "reload", "model": m_pvl, "outdir": o_pvl, "merge_branch": r_pvl["branch_id"]}, "reload")
        mg_pvl, u_pvl = _one_undo(w, m_pvl, o_pvl, r_pvl_m)
        check("push_vs_length: Merge gives 40 mm, 1 Undo gives 24 mm, branch kept",
              r_pvl_m["ok"] and _board_box(r_pvl_m, "b1")[5] == 40.0
              and len(mg_pvl) >= 1 and _all_boxes(u_pvl) == _all_boxes(pre_pvl)
              and _has_fc_branch(r_pvl_m, r_pvl["branch_id"]),
              (_board_box(r_pvl_m, "b1"), _all_boxes(u_pvl), _all_boxes(pre_pvl)))
        w.close()

        # 2b. The same, whichever way FreeCAD's length went (H785): its number is the whole board's, pulls included.
        def pull(face_n, at, by, oid="pp9"):
            return {"id": oid, "type": "push_pull", "target": {"face": face("b1", face_n, at)}, "distance": by}

        def peg(by):
            return [{"id": "rp", "type": "rect", "plane": {"on": face("b1", [0, 0, 1], [20, 20, 18])}, "size": [30, 30]},
                    {"id": "pp9", "type": "push_pull", "target": {"rect": "rp"}, "distance": by}]

        for cname, nk_ops, fc_code, axis, want in [
            ("pull 6, FreeCAD 60", [pull([0, 0, 1], [100, 50, 18], 6)], pad_py("b1", 60.0), 5, 60.0),
            ("pull 6, FreeCAD shorter, 12", [pull([0, 0, 1], [100, 50, 18], 6)], pad_py("b1", 12.0), 5, 12.0),
            ("peg 5, FreeCAD 40", peg(5), pad_py("b1", 40.0), 5, 40.0),
            ("both 24", [pull([0, 0, 1], [100, 50, 18], 6)], pad_py("b1", 24.0), 5, 24.0),
            ("pull 20, FreeCAD only 10", [pull([0, 0, 1], [100, 50, 18], 20)], pad_py("b1", 10.0), 5, None),
        ]:
            w = Window(worker.port)
            m2 = fresh_model(tmp, "len_" + "".join(ch if ch.isalnum() else "_" for ch in cname))
            o2 = m2 + "-out"
            w.ask({"cmd": "open", "model": m2, "fresh": True}, "open")
            sync(w, m2, base, outdir=o2)
            w.ask({"cmd": "flush", "model": m2}, "flush")
            fc2 = m2 + ".fc.FCStd"
            shutil.copy2(m2, fc2)
            pre2 = sync(w, m2, base + nk_ops, outdir=o2)
            w.ask({"cmd": "flush", "model": m2}, "flush")
            _fc_run(fc2, fc_code)
            os.replace(fc2, m2)
            _wait_outside(w, m2)
            r2 = w.ask({"cmd": "reload", "model": m2, "outdir": o2, "branch": True}, "reload")
            if want is None:
                check(f"{cname}: can't merge, and says why", r2.get("merge_kind") == "cannot_merge"
                      and "already longer" in str(r2), (r2.get("merge_kind"), str(r2)[:600]))
            else:
                r2m = w.ask({"cmd": "reload", "model": m2, "outdir": o2, "merge_branch": r2["branch_id"]}, "reload")
                _, u2 = _one_undo(w, m2, o2, r2m)
                check(f"{cname}: Merge gives {want:g}, one Undo gives Napkin's", r2m["ok"]
                      and _board_box(r2m, "b1")[axis] == want and _all_boxes(u2) == _all_boxes(pre2),
                      (r2.get("merge_kind"), _board_box(r2m, "b1"), _all_boxes(u2), _all_boxes(pre2)))
            w.close()

        # 3. Same-edge fillets, two chamfers, and fillet vs chamfer (Return Note 2)
        fillet_py = lambda r: ("b = [o for o in doc.Objects if getattr(o, 'BodyId', '') == 'b1'][0]\n"
                               "tip = b.Tip\n"
                               "n = [i+1 for i, e in enumerate(tip.Shape.Edges) if abs(e.CenterOfMass.y) < 1e-3 and abs(e.CenterOfMass.z - 18) < 1e-3][0]\n"
                               f"f = b.newObject('PartDesign::Fillet', 'Fillet')\nf.Base = (tip, [f'Edge{{n}}'])\nf.Radius = {r}")
        chamfer_py = lambda s: ("b = [o for o in doc.Objects if getattr(o, 'BodyId', '') == 'b1'][0]\n"
                                "tip = b.Tip\n"
                                "n = [i+1 for i, e in enumerate(tip.Shape.Edges) if abs(e.CenterOfMass.y) < 1e-3 and abs(e.CenterOfMass.z - 18) < 1e-3][0]\n"
                                f"f = b.newObject('PartDesign::Chamfer', 'Chamfer')\nf.Base = (tip, [f'Edge{{n}}'])\nf.Size = {s}")
        edge_t = [{"body": "b1", "a": [0, 0, 18], "b": [200, 0, 18]}]

        for cname, nk_op, fc_code, expect_kind in [
            ("same_edge_fillets", {"id": "fl1", "type": "fillet", "radius": 3, "targets": edge_t}, fillet_py(5), "clash"),
            ("same_edge_chamfers", {"id": "ch1", "type": "chamfer", "size": 3, "targets": edge_t}, chamfer_py(5), "clash"),
            ("fillet_vs_chamfer", {"id": "fl1", "type": "fillet", "radius": 3, "targets": edge_t}, chamfer_py(5), "cannot_merge"),
        ]:
            w = Window(worker.port)
            mf = fresh_model(tmp, cname)
            of = mf + "-out"
            w.ask({"cmd": "open", "model": mf, "fresh": True}, "open")
            sync(w, mf, base, outdir=of)
            w.ask({"cmd": "flush", "model": mf}, "flush")
            fcf = mf + ".fc.FCStd"
            shutil.copy2(mf, fcf)
            pre_f = sync(w, mf, base + [nk_op], outdir=of)
            w.ask({"cmd": "flush", "model": mf}, "flush")
            _fc_run(fcf, fc_code)
            os.replace(fcf, mf)
            _wait_outside(w, mf)
            rf = w.ask({"cmd": "reload", "model": mf, "outdir": of, "branch": True}, "reload")
            if expect_kind == "clash":
                rfm = w.ask({"cmd": "reload", "model": mf, "outdir": of, "merge_branch": rf["branch_id"]}, "reload")
                mgf, uf = _one_undo(w, mf, of, rfm)
                check(f"{cname}: clash detected, Merge applies FreeCAD's 5 mm, 1 Undo restores Napkin, branch kept",
                      rf["ok"] and rf.get("merge_kind") == "clash" and len(rf.get("clashes", [])) == 1
                      and rf["clashes"][0].get("fc_mm") == 5.0 and rf["clashes"][0].get("napkin_mm") == 3.0
                      and rfm["ok"] and rfm.get("merge_kind") == "merged"
                      and len(mgf) == 1 and _all_boxes(uf) == _all_boxes(pre_f) and _has_fc_branch(rfm, rf["branch_id"]),
                      (rf.get("merge_kind"), rf.get("clashes"), rfm.get("merge_kind"), mgf))
            else:
                check(f"{cname}: detected as cannot_merge (Switch/Stay only) and branch kept",
                      rf["ok"] and rf.get("merge_kind") == "cannot_merge" and _has_fc_branch(rf),
                      (rf.get("merge_kind"), rf.get("clash_reason")))
            w.close()

        # 4. clean_delete and clash_delete (Return Note 3): delete appended on top, 1 Undo restores b2!
        for dname, nk_ops, expect_kind in [
            ("clean_delete", [mv("b1", [50, 0, 0])], "auto_merged"),
            ("clash_delete", [mv("b2", [30, 0, 0])], "clash"),
        ]:
            w = Window(worker.port)
            md = fresh_model(tmp, dname)
            od = md + "-out"
            w.ask({"cmd": "open", "model": md, "fresh": True}, "open")
            sync(w, md, base, outdir=od)
            w.ask({"cmd": "flush", "model": md}, "flush")
            fcd = md + ".fc.FCStd"
            shutil.copy2(md, fcd)
            pre_d = sync(w, md, base + nk_ops, outdir=od)
            w.ask({"cmd": "flush", "model": md}, "flush")
            _fc_run(fcd, del_b2_py)
            os.replace(fcd, md)
            _wait_outside(w, md)
            rd = w.ask({"cmd": "reload", "model": md, "outdir": od, "branch": True}, "reload")
            if expect_kind == "clash":
                rdm = w.ask({"cmd": "reload", "model": md, "outdir": od, "merge_branch": rd["branch_id"]}, "reload")
            else:
                rdm = rd
            mgd, ud = _one_undo(w, md, od, rdm)
            check(f"{dname}: {expect_kind}, delete appended in undo group, 1 Undo restores exact Napkin state, branch kept",
                  rd["ok"] and rd.get("merge_kind") == expect_kind and rdm["ok"]
                  and _board_box(rdm, "b2") is None and _board_box(rdm, "b1") is not None
                  and len(mgd) == 1 and _all_boxes(ud) == _all_boxes(pre_d)
                  and [o["id"] for o in rdm["ops"][:len(base) + len(nk_ops)]] == [o["id"] for o in base + nk_ops]
                  and _has_fc_branch(rdm),
                  (rd.get("merge_kind"), mgd, _all_boxes(ud), _all_boxes(pre_d)))
            w.close()

        # 5. napkin_deleted (Return Note 3): Napkin deletes b2, FreeCAD lengthens b2 -> Merge revives on top, 1 Undo re-deletes!
        w = Window(worker.port)
        mnd = fresh_model(tmp, "napkin_deleted")
        ond = mnd + "-out"
        w.ask({"cmd": "open", "model": mnd, "fresh": True}, "open")
        sync(w, mnd, base, outdir=ond)
        w.ask({"cmd": "flush", "model": mnd}, "flush")
        fcnd = mnd + ".fc.FCStd"
        shutil.copy2(mnd, fcnd)
        pre_nd = sync(w, mnd, base + [{"id": "del4", "type": "delete", "targets": ["b2"]}], outdir=ond)
        w.ask({"cmd": "flush", "model": mnd}, "flush")
        _fc_run(fcnd, pad_py("b2", 36.0))
        os.replace(fcnd, mnd)
        _wait_outside(w, mnd)
        rnd = w.ask({"cmd": "reload", "model": mnd, "outdir": ond, "branch": True}, "reload")
        rndm = w.ask({"cmd": "reload", "model": mnd, "outdir": ond, "merge_branch": rnd["branch_id"]}, "reload")
        mgnd, und = _one_undo(w, mnd, ond, rndm)
        revived_z = [round(b["world_bbox"][5] - b["world_bbox"][2], 1) for b in rndm["boards"] if b["id"] != "b1"]
        check("napkin_deleted: clash, Merge revives board at 36 mm without rewriting del4, 1 Undo restores deleted state",
              rnd["ok"] and rnd.get("merge_kind") == "clash"
              and rndm["ok"] and rndm.get("merge_kind") == "merged"
              and revived_z == [36.0] and any(o["id"] == "del4" for o in rndm["ops"])
              and len(mgnd) >= 2 and _all_boxes(und) == _all_boxes(pre_nd) and _has_fc_branch(rndm, rnd["branch_id"]),
              (rnd.get("merge_kind"), revived_z, _all_boxes(und), _all_boxes(pre_nd)))
        w.close()

        # 6. Same board, different things (hole vs length) + both_moved
        w = Window(worker.port)
        msd = fresh_model(tmp, "same_board_hole_vs_len")
        osd = msd + "-out"
        w.ask({"cmd": "open", "model": msd, "fresh": True}, "open")
        sync(w, msd, base, outdir=osd)
        w.ask({"cmd": "flush", "model": msd}, "flush")
        fcsd = msd + ".fc.FCStd"
        shutil.copy2(msd, fcsd)
        pre_sd = sync(w, msd, base + [{"id": "h1", "type": "hole",
                                       "face": face("b1", [0, 0, 1], [100, 50, 18]),
                                       "center": [100, 50, 18], "diameter": 8}], outdir=osd)
        w.ask({"cmd": "flush", "model": msd}, "flush")
        _fc_run(fcsd, pad_py("b1", 40.0))
        os.replace(fcsd, msd)
        _wait_outside(w, msd)
        rsd = w.ask({"cmd": "reload", "model": msd, "outdir": osd, "branch": True}, "reload")
        mgsd, usd = _one_undo(w, msd, osd, rsd)
        check("push_length_and_own_cut: auto-merged (40 mm + hole), 1 Undo restores 18 mm + hole, branch kept",
              rsd["ok"] and rsd.get("merge_kind") == "auto_merged"
              and _board_box(rsd, "b1")[5] == 40.0 and len(mgsd) >= 1
              and _all_boxes(usd) == _all_boxes(pre_sd) and _has_fc_branch(rsd),
              (rsd.get("merge_kind"), _board_box(rsd, "b1"), _all_boxes(usd)))
        w.close()

        w = Window(worker.port)
        mbm = fresh_model(tmp, "both_moved")
        obm = mbm + "-out"
        w.ask({"cmd": "open", "model": mbm, "fresh": True}, "open")
        sync(w, mbm, base, outdir=obm)
        w.ask({"cmd": "flush", "model": mbm}, "flush")
        fcbm = mbm + ".fc.FCStd"
        shutil.copy2(mbm, fcbm)
        pre_bm = sync(w, mbm, base + [mv("b1", [50, 0, 0])], outdir=obm)
        w.ask({"cmd": "flush", "model": mbm}, "flush")
        _fc_run(fcbm, "b = [o for o in doc.Objects if getattr(o, 'BodyId', '') == 'b1'][0]\n"
                      "p = b.Placement; p.Base = App.Vector(0, 70, 0); b.Placement = p")
        os.replace(fcbm, mbm)
        _wait_outside(w, mbm)
        rbm = w.ask({"cmd": "reload", "model": mbm, "outdir": obm, "branch": True}, "reload")
        rbmm = w.ask({"cmd": "reload", "model": mbm, "outdir": obm, "merge_branch": rbm["branch_id"]}, "reload")
        mgbm, ubm = _one_undo(w, mbm, obm, rbmm)
        check("both_moved: clash with unit_kind=point, Merge gives [0,70,0], 1 Undo gives [50,0,0], branch kept",
              rbm["ok"] and rbm.get("merge_kind") == "clash"
              and rbm["clashes"][0].get("unit_kind") == "point"
              and rbmm["ok"] and _board_box(rbmm, "b1") == [0.0, 70.0, 0.0, 200.0, 170.0, 18.0]
              and _all_boxes(ubm) == _all_boxes(pre_bm) and _has_fc_branch(rbmm, rbm["branch_id"]),
              (rbm.get("clashes"), _board_box(rbmm, "b1"), _all_boxes(ubm)))
        w.close()

        # 7. Draw while bar is up + worker dies mid-merge (Return Note 6): neither version lost!
        w = Window(worker.port)
        mdie = fresh_model(tmp, "mid_merge_death")
        odie = mdie + "-out"
        w.ask({"cmd": "open", "model": mdie, "fresh": True}, "open")
        b_one = board_ops(200)
        sync(w, mdie, b_one, outdir=odie)
        w.ask({"cmd": "flush", "model": mdie}, "flush")
        fcdie = mdie + ".fc.FCStd"
        shutil.copy2(mdie, fcdie)
        nk_die = b_one + [{"id": "pr_d", "type": "property_edit", "body": "b1",
                           "object": "Pad", "property": "Length", "value": "24 mm", "mode": "value"}]
        sync(w, mdie, nk_die, outdir=odie)
        w.ask({"cmd": "flush", "model": mdie}, "flush")
        _fc_run(fcdie, pad_py("b1", 40.0))
        os.replace(fcdie, mdie)
        _wait_outside(w, mdie)
        rdie = w.ask({"cmd": "reload", "model": mdie, "outdir": odie, "branch": True}, "reload")
        bid_die = rdie["branch_id"]
        # Draw a new board while bar is up, flush, then start a delayed merge and kill the worker halfway through!
        nk_die2 = nk_die + _second_board(dx=400)
        pre_die = sync(w, mdie, nk_die2, outdir=odie)
        w.ask({"cmd": "flush", "model": mdie}, "flush")
        w.send({"cmd": "reload", "model": mdie, "outdir": odie, "merge_branch": bid_die, "delay_ms": 1500})
        time.sleep(0.2)
        worker.kill()
        worker = worker.restart()
        w = Window(worker.port)
        op_die = w.ask({"cmd": "open", "model": mdie}, "open")
        check("mid-merge worker death: both Napkin's new board and FreeCAD's branch survive on disk",
              op_die["ok"] and _has_fc_branch(op_die, bid_die)
              and any(o.get("body") == "b2" for o in op_die["ops"]),
              (op_die.get("ok"), _has_fc_branch(op_die, bid_die), [o["id"] for o in op_die["ops"]]))
        # Retry merge after restart: succeeds, b1=40, b2 preserved, 1 Undo restores exact Napkin state!
        rm_die = w.ask({"cmd": "reload", "model": mdie, "outdir": odie, "merge_branch": bid_die}, "reload")
        mg_die, u_die = _one_undo(w, mdie, odie, rm_die)
        check("mid-merge recovery: retrying merge gives b1=40 and b2, 1 Undo restores b1=24 and b2",
              rm_die["ok"] and _board_box(rm_die, "b1")[5] == 40.0 and _board_box(rm_die, "b2") is not None
              and _all_boxes(u_die) == _all_boxes(pre_die) and _has_fc_branch(rm_die, bid_die),
              (_board_box(rm_die, "b1"), _board_box(rm_die, "b2"), _all_boxes(u_die), _all_boxes(pre_die)))
        w.close()

        # 8. Fits and ties following a merged board (Return Note 6):
        # `shelf` spans from `left` (x=18) to `right` (x=300) via `to_face` (tied fit).
        # Napkin moves `shelf` up +40 in Z; FreeCAD moves `right` +50 in X (300->350).
        # After auto-merge, `shelf` keeps its +40 Z move AND follows `right` to x=350 (length 332 mm)!
        w = Window(worker.port)
        mtie = fresh_model(tmp, "fit_tie_follows_merge")
        otie = mtie + "-out"
        w.ask({"cmd": "open", "model": mtie, "fresh": True}, "open")
        stack = [
            {"id": "rl", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [18, 200]},
            {"id": "pl", "type": "new_board", "target": {"rect": "rl"}, "distance": 300, "body": "left"},
            {"id": "rr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [300, 0, 0]}, "size": [18, 200]},
            {"id": "pr", "type": "new_board", "target": {"rect": "rr"}, "distance": 300, "body": "right"},
            {"id": "rs", "type": "rect", "plane": {"on": face("left", [1, 0, 0], [18, 10, 100])}, "size": [180, 18]},
            {"id": "ps", "type": "new_board", "target": {"rect": "rs"}, "distance": 282, "body": "shelf",
             "to_face": face("right", [-1, 0, 0], [300, 100, 110])},
        ]
        sync(w, mtie, stack, outdir=otie)
        w.ask({"cmd": "flush", "model": mtie}, "flush")
        fctie = mtie + ".fc.FCStd"
        shutil.copy2(mtie, fctie)
        pre_tie = sync(w, mtie, stack + [mv("shelf", [0, 0, 40])], outdir=otie)
        w.ask({"cmd": "flush", "model": mtie}, "flush")
        _fc_run(fctie, "b = [o for o in doc.Objects if getattr(o, 'BodyId', '') == 'right'][0]\n"
                       "p = b.Placement; p.Base = p.Base + App.Vector(50, 0, 0); b.Placement = p")
        os.replace(fctie, mtie)
        _wait_outside(w, mtie)
        rtie = w.ask({"cmd": "reload", "model": mtie, "outdir": otie, "branch": True}, "reload")
        mgtie, utie = _one_undo(w, mtie, otie, rtie)
        sh_t = _board_box(rtie, "shelf")
        rg_t = _board_box(rtie, "right")
        check("fits/ties following merged board: shelf follows right to x=350 and keeps +40 Z move, 1 Undo restores x=300",
              rtie["ok"] and rtie.get("merge_kind") == "auto_merged"
              and rg_t[0] == 350.0 and sh_t[0] == 18.0 and sh_t[3] == 350.0 and sh_t[2] == 140.0
              and _all_boxes(utie) == _all_boxes(pre_tie) and _has_fc_branch(rtie),
              (rtie.get("merge_kind"), rg_t, sh_t, _all_boxes(utie), _all_boxes(pre_tie)))
        w.close()

        # 9. Thickness + Napkin change -> cannot_merge; Unknown rev -> cannot_merge
        w = Window(worker.port)
        m5 = fresh_model(tmp, "thickness_both")
        o5 = m5 + "-out"
        w.ask({"cmd": "open", "model": m5, "fresh": True}, "open")
        sync(w, m5, b_one, outdir=o5)
        w.ask({"cmd": "flush", "model": m5}, "flush")
        fc5 = m5 + ".fc5.FCStd"
        shutil.copy2(m5, fc5)
        sync(w, m5, b_one + _second_board(dx=400), outdir=o5)
        w.ask({"cmd": "flush", "model": m5}, "flush")
        _fc_run(fc5, "b = [o for o in doc.Objects if o.TypeId == 'PartDesign::Body'][0]\n"
                     "top = max(range(1, len(b.Tip.Shape.Faces) + 1), key=lambda i: b.Tip.Shape.Faces[i - 1].CenterOfMass.z)\n"
                     "th = b.newObject('PartDesign::Thickness', 'Thickness')\n"
                     "th.Base = (b.Tip, [f'Face{top}'])\nth.Value = 3")
        os.replace(fc5, m5)
        _wait_outside(w, m5)
        r5 = w.ask({"cmd": "reload", "model": m5, "outdir": o5, "branch": True}, "reload")
        check("thickness + Napkin change: cannot_merge mentioning Thickness and branch kept",
              r5["ok"] and r5.get("merge_kind") == "cannot_merge"
              and "Thickness" in r5.get("clash_reason", "") and _has_fc_branch(r5),
              (r5.get("merge_kind"), r5.get("clash_reason")))
        w.close()

        w = Window(worker.port)
        m8 = fresh_model(tmp, "unknown_rev")
        o8 = m8 + "-out"
        w.ask({"cmd": "open", "model": m8, "fresh": True}, "open")
        sync(w, m8, b_one, outdir=o8)
        w.ask({"cmd": "flush", "model": m8}, "flush")
        fc8 = m8 + ".fc8.FCStd"
        shutil.copy2(m8, fc8)
        _fc_run(fc8, pad_py("b1", 30.0) + "\nmeta = doc.Meta; meta['NapkinJournal'] = '['; meta.pop('NapkinRev', None); doc.Meta = meta")
        os.replace(fc8, m8)
        _wait_outside(w, m8)
        r8 = w.ask({"cmd": "reload", "model": m8, "outdir": o8, "branch": True}, "reload")
        check("unknown opened revision: cannot_merge saying why and branch kept",
              r8["ok"] and r8.get("merge_kind") == "cannot_merge"
              and "doesn't know which version" in r8.get("clash_reason", "") and _has_fc_branch(r8),
              (r8.get("merge_kind"), r8.get("clash_reason")))
        w.close()

        # H842: a Plans page is Napkin's own: with one in the model, Napkin moves b1 and FreeCAD lengthens b2, and
        # the two merge; saved, closed and reopened, the page is still there.
        w = Window(worker.port)
        m10 = fresh_model(tmp, "plans_merge")
        o10 = m10 + "-out"
        w.ask({"cmd": "open", "model": m10, "fresh": True}, "open")
        sync(w, m10, base, outdir=o10)
        w.ask({"cmd": "export_plans", "model": m10, "outdir": o10}, "export_plans")
        w.ask({"cmd": "flush", "model": m10}, "flush")
        fc10 = m10 + ".fc10.FCStd"
        shutil.copy2(m10, fc10)
        sync(w, m10, base + [mv("b1", [50, 0, 0])], outdir=o10)
        w.ask({"cmd": "flush", "model": m10}, "flush")
        _fc_run(fc10, pad_py("b2", 35.0))
        os.replace(fc10, m10)
        _wait_outside(w, m10)
        r10 = w.ask({"cmd": "reload", "model": m10, "outdir": o10, "branch": True}, "reload")
        check("plans_merge: with a Plans page, both sides' changes merge",
              r10["ok"] and r10.get("merge_kind") == "auto_merged"
              and (_board_box(r10, "b1") or [0])[0] == 50.0 and (_board_box(r10, "b2") or [0] * 6)[5] == 35.0,
              (r10.get("merge_kind"), r10.get("clash_reason"), _all_boxes(r10)))
        w.ask({"cmd": "flush", "model": m10}, "flush")
        w.close()
        w = Window(worker.port)
        w.ask({"cmd": "open", "model": m10}, "open")
        p10 = sync(w, m10, list(r10.get("ops", [])) + [mv("b1", [0, 10, 0], "mv2")], outdir=o10)
        w.ask({"cmd": "flush", "model": m10}, "flush")
        with zipfile.ZipFile(m10) as z:
            pages10 = z.read("Document.xml").decode().count('type="TechDraw::DrawPage"')
        check("plans_merge: saved, closed, reopened and changed again, the model keeps its one Plans page",
              (_board_box(p10, "b1") or [0, 0])[1] == 10.0 and pages10 == 1, (_all_boxes(p10), pages10))
        w.close()

        # H838: with a Plans page, a save asked for before the reload records FreeCAD's file; the reload then still
        # compares the two sides, instead of failing on finding Napkin's own file there.
        w = Window(worker.port)
        m9 = fresh_model(tmp, "plans_flushed")
        o9 = m9 + "-out"
        w.ask({"cmd": "open", "model": m9, "fresh": True}, "open")
        sync(w, m9, base, outdir=o9)
        w.ask({"cmd": "export_plans", "model": m9, "outdir": o9}, "export_plans")
        fc9 = m9 + ".fc9.FCStd"
        shutil.copy2(m9, fc9)
        _fc_run(fc9, pad_py("b2", 35.0))
        os.replace(fc9, m9)
        _wait_outside(w, m9)
        sync(w, m9, base + [mv("b1", [50, 0, 0])], outdir=o9)
        f9 = w.ask({"cmd": "flush", "model": m9}, "flush")
        r9 = w.ask({"cmd": "reload", "model": m9, "outdir": o9, "branch": True}, "reload")
        kept9 = [b for b in r9.get("tree", {}).get("branches", []) if b["op"].get("type") == "freecad_save"]
        check("plans_flushed: FreeCAD's save recorded by a flush is compared by the reload, and both versions are kept",
              f9["ok"] and r9["ok"] and r9.get("merge_kind") and r9.get("branch_id") == kept9[0]["id"] and len(kept9) == 1
              and (_board_box(r9, "b1") or [0])[0] == 50.0 and "mv1" in [o["id"] for o in r9["ops"]],
              (f9, r9.get("error"), r9.get("merge_kind"), r9.get("clash_reason"), kept9))
        w.close()
    finally:
        worker.stop()
        shutil.rmtree(tmp, ignore_errors=True)
    checks.done()


if __name__ == "__main__":
    main()

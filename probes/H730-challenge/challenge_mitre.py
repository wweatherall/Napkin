"""H730 challenger probe (T508): independent stress test of H729 (frame-corner mitres).

Run via:
  python3 tools/freecad_probe.py probes/H730-challenge/challenge_mitre.py
or:
  /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd -u /tmp/fc_u.cfg -s /tmp/fc_s.cfg probes/H730-challenge/challenge_mitre.py
"""
import math
import os
import subprocess
import sys
import tempfile
import traceback
import zipfile
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "worker"))

import FreeCAD as App
import Part
import Sketcher
from session import Session
from feature_stack import shape_chain
import object_properties
from naming import ModelNames
from export import write_step, write_glb


def face(body, normal, point):
    return {"body": body, "normal": list(normal), "point": list(point)}


def make_frame(sx=80, sy=20, sz=400, rx=200, ry=20, rz=60, r_origin=(80, 0, 340),
               s_id="fstile", r_id="frail", prefix="p"):
    return [
        {"id": f"{prefix}_sr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [sx, sy]},
        {"id": f"{prefix}_sp", "type": "new_board", "target": {"rect": f"{prefix}_sr"}, "distance": sz, "body": s_id},
        {"id": f"{prefix}_rr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": list(r_origin)}, "size": [rx, ry]},
        {"id": f"{prefix}_rp", "type": "new_board", "target": {"rect": f"{prefix}_rr"}, "distance": rz, "body": r_id},
    ]


def mitres_in(doc):
    return [o for o in doc.Objects if o.TypeId == "PartDesign::Boolean" and getattr(o, "SSMitre", "")]


def check_health(s):
    issues = []
    for o in s.doc.Objects:
        if "Invalid" in o.State or "Error" in o.State:
            issues.append(f"bad:{o.Name}({o.Label})={o.State}/{o.getStatusString()}")
    for bid, obj in s.model.bodies().items():
        sh = s.model.world_shape(obj)
        if sh.isNull() or not sh.isValid() or len(sh.Solids) != 1 or sh.Volume <= 0:
            issues.append(f"bad_solid:{bid}")
    if App.getActiveTransaction() is not None or s.doc.HasPendingTransaction:
        issues.append("open_transaction")
    return issues


def run_case(name, fn):
    try:
        ok, detail = fn()
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}", flush=True)
        return (name, ok, detail)
    except Exception as exc:
        tb = traceback.format_exc(limit=3).strip().splitlines()[-1]
        print(f"[ERROR] {name}: {exc} ({tb})", flush=True)
        return (name, False, f"EXCEPTION: {exc}")


BASE_FRAME = make_frame()
SC10 = {"id": "sc", "type": "chamfer", "size": 10,
        "targets": [{"body": "fstile", "a": [80, 0, 0], "b": [80, 0, 400]}],
        "stop_end_face": face("frail", [0, 0, -1], [180, 10, 340])}
RC10 = {"id": "rc", "type": "chamfer", "size": 10,
        "targets": [{"body": "frail", "a": [80, 0, 340], "b": [280, 0, 340]}],
        "stop_start_face": face("fstile", [1, 0, 0], [80, 10, 200])}


def c1_two_rails_move_bottom():
    s = Session(None)
    try:
        ops = [
            {"id": "sr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [80, 20]},
            {"id": "sp", "type": "new_board", "target": {"rect": "sr"}, "distance": 400, "body": "stile"},
            {"id": "lrr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [80, 0, 40]}, "size": [200, 20]},
            {"id": "lrp", "type": "new_board", "target": {"rect": "lrr"}, "distance": 60, "body": "rail_lo"},
            {"id": "urr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [80, 0, 300]}, "size": [200, 20]},
            {"id": "urp", "type": "new_board", "target": {"rect": "urr"}, "distance": 60, "body": "rail_hi"},
            {"id": "cs", "type": "chamfer", "size": 6,
             "targets": [{"body": "stile", "a": [80, 0, 0], "b": [80, 0, 400]}],
             "stop_start_face": face("rail_lo", [0, 0, 1], [120, 10, 100]),
             "stop_end_face": face("rail_hi", [0, 0, -1], [120, 10, 300])},
            {"id": "clo", "type": "chamfer", "size": 6,
             "targets": [{"body": "rail_lo", "a": [80, 0, 100], "b": [280, 0, 100]}],
             "stop_start_face": face("stile", [1, 0, 0], [80, 10, 200])},
            {"id": "chi", "type": "chamfer", "size": 6,
             "targets": [{"body": "rail_hi", "a": [80, 0, 300], "b": [280, 0, 300]}],
             "stop_start_face": face("stile", [1, 0, 0], [80, 10, 200])},
        ]
        s.sync(ops)
        v0 = s.model.world_shape(s.model.body("stile")).Volume
        s.sync(ops + [{"id": "mlo", "type": "move", "targets": ["rail_lo"], "vector": [0, 0, 20]}])
        v1 = s.model.world_shape(s.model.body("stile")).Volume
        s.sync(ops + [{"id": "mlo_s", "type": "move", "targets": ["rail_lo"], "vector": [50, 0, 0]}])
        v2, m2 = s.model.world_shape(s.model.body("stile")).Volume, len(mitres_in(s.doc))
        s.sync(ops)
        v3 = s.model.world_shape(s.model.body("stile")).Volume
        w0, w1, w2 = 640000 - 18 * 200 - 144, 640000 - 18 * 180 - 144, 640000 - 18 * 200 - 72
        issues = check_health(s)
        ok = abs(v0 - w0) < 0.1 and abs(v1 - w1) < 0.1 and abs(v2 - w2) < 0.1 and m2 == 1 and abs(v3 - w0) < 0.1 and not issues
        return ok, f"v0={v0:.1f} v1={v1:.1f} v2={v2:.1f}(m={m2}) v3={v3:.1f} issues={issues}"
    finally:
        s.close()


def c2_thickness_and_setback():
    s = Session(None)
    try:
        # Stile 20, rail 30 (front flush y=0, back stepped)
        ops = make_frame(sy=20, ry=30, r_origin=(80, 0, 340))
        sf = {"id": "sf", "type": "chamfer", "size": 10, "targets": [{"body": "fstile", "a": [80, 0, 0], "b": [80, 0, 400]}],
              "stop_end_face": face("frail", [0, 0, -1], [180, 15, 340])}
        rf = {"id": "rf", "type": "chamfer", "size": 10, "targets": [{"body": "frail", "a": [80, 0, 340], "b": [280, 0, 340]}],
              "stop_start_face": face("fstile", [1, 0, 0], [80, 10, 200])}
        sb = {"id": "sb", "type": "chamfer", "size": 6, "targets": [{"body": "fstile", "a": [80, 20, 0], "b": [80, 20, 400]}],
              "stop_end_face": face("frail", [0, 0, -1], [180, 15, 340])}
        s.sync(ops + [sf, rf, sb])
        sv_t, m_t = s.model.world_shape(s.model.body("fstile")).Volume, len(mitres_in(s.doc))
        # Set-back rail moved in Y from flush
        s.sync(BASE_FRAME + [SC10, RC10, {"id": "my", "type": "move", "targets": ["frail"], "vector": [0, 4, 0]}])
        v_sb, m_sb = s.model.world_shape(s.model.body("fstile")).Volume, len(mitres_in(s.doc))
        s.sync(BASE_FRAME + [SC10, RC10])
        v_re, m_re = s.model.world_shape(s.model.body("fstile")).Volume, len(mitres_in(s.doc))
        wt = 640000 - 17000 - 1000 / 3 - 18 * 340
        ok = abs(sv_t - wt) < 0.1 and m_t == 1 and abs(v_sb - 623000) < 0.1 and m_sb == 0 and abs(v_re - (623000 - 1000 / 3)) < 0.1 and m_re == 1
        return ok, f"thick={sv_t:.1f}(m={m_t}) setback={v_sb:.1f}(m={m_sb}) undo={v_re:.1f}(m={m_re})"
    finally:
        s.close()


def c3_unpaired_stops():
    s = Session(None)
    try:
        rpt = {"id": "rp", "type": "chamfer", "size": 10, "targets": [{"body": "frail", "a": [80, 0, 340], "b": [280, 0, 340]}],
               "stop_start": [80, 0, 340], "stop_end": [280, 0, 340]}
        ropp = {"id": "ro", "type": "chamfer", "size": 10, "targets": [{"body": "frail", "a": [80, 20, 340], "b": [280, 20, 340]}],
                "stop_start_face": face("fstile", [1, 0, 0], [80, 10, 200])}
        s.sync(BASE_FRAME + [SC10, rpt])
        v1, m1 = s.model.world_shape(s.model.body("fstile")).Volume, len(mitres_in(s.doc))
        s.sync(BASE_FRAME + [SC10, ropp])
        v2, m2 = s.model.world_shape(s.model.body("fstile")).Volume, len(mitres_in(s.doc))
        ok = abs(v1 - 623000) < 0.1 and m1 == 0 and abs(v2 - 623000) < 0.1 and m2 == 0
        return ok, f"pt={v1:.1f}(m={m1}) opp={v2:.1f}(m={m2})"
    finally:
        s.close()


def c4_save_reopen_and_plain_freecad():
    with tempfile.TemporaryDirectory(prefix="h730_p_") as tmp:
        path = os.path.join(tmp, "mitre.FCStd")
        ops = BASE_FRAME + [SC10, dict(RC10, size=6)]
        s = Session(path, fresh=True)
        try:
            s.sync(ops)
            v0 = s.model.world_shape(s.model.body("fstile")).Volume
            s.save(tmp)
        finally:
            s.close()
        with zipfile.ZipFile(path) as zf:
            g = ET.fromstring(zf.read("GuiDocument.xml"))
            vis = [vp.get("name") for vp in g.iter("ViewProvider")
                   if any(p.get("value") == "true" for p in vp.findall("./Properties/Property[@name='Visibility']/Bool"))]
        s2 = Session(path)
        try:
            v_op = s2.model.world_shape(s2.model.body("fstile")).Volume
            s2.sync(ops + [{"id": "mv", "type": "move", "targets": ["frail"], "vector": [0, 0, -40]}])
            v_mv = s2.model.world_shape(s2.model.body("fstile")).Volume
            s2.sync(ops)
            v_un = s2.model.world_shape(s2.model.body("fstile")).Volume
        finally:
            s2.close()
        scr = os.path.join(tmp, "plain.py")
        open(scr, "w").write(f"""import FreeCAD as App
doc = App.openDocument({path!r})
for o in doc.Objects: o.touch()
doc.recompute()
bad = [(o.Name, list(o.State), o.getStatusString()) for o in doc.Objects if "Invalid" in o.State or "Error" in o.State]
st = [o for o in doc.Objects if getattr(o, "BodyId", "") == "fstile"][0]
print("PLAIN", round(st.Tip.Shape.Volume, 3), len(bad), bad, flush=True)
""")
        p = subprocess.run(["/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd",
                            "-u", os.path.join(tmp, "u.cfg"), "-s", os.path.join(tmp, "s.cfg"), scr],
                           capture_output=True, text=True, timeout=60)
        pl = [ln for ln in p.stdout.splitlines() if ln.startswith("PLAIN ")]
        leaked = [n for n in vis if any(k in n for k in ("MitreProfile", "MitreExtension", "MitreIntersection", "MitreTool", "Extrusion"))]
        ok = (abs(v_op - v0) < 0.01 and abs(v_mv - (640000 - 15000 - 144)) < 0.1 and abs(v_un - v0) < 0.01
              and not leaked and p.returncode == 0 and pl and f" {round(v0, 3)} 0 []" in pl[0])
        return ok, f"reopen={v_op:.2f} moved={v_mv:.2f} leaked_vis={leaked} plain={pl}"


def c5_exact_csg_volumes():
    s = Session(None)
    try:
        def ref_solid(sk, sv, rk, rv):
            box = Part.makeBox(80, 20, 400)
            if sk == "chamfer":
                ws = Part.makePolygon([App.Vector(80, 0, 0), App.Vector(80 - sv, 0, 0), App.Vector(80, sv, 0), App.Vector(80, 0, 0)])
            else:
                ws = Part.Wire([Part.makeLine(App.Vector(80, 0, 0), App.Vector(80 - sv, 0, 0)),
                                Part.ArcOfCircle(Part.Circle(App.Vector(80 - sv, sv, 0), App.Vector(0, 0, 1), sv), -math.pi / 2, 0).toShape(),
                                Part.makeLine(App.Vector(80, sv, 0), App.Vector(80, 0, 0))])
            ps = Part.Face(ws).extrude(App.Vector(0, 0, 400))
            if rk == "chamfer":
                wr = Part.makePolygon([App.Vector(80, 0, 340), App.Vector(80, 0, 340 + rv), App.Vector(80, rv, 340), App.Vector(80, 0, 340)])
            else:
                c = App.Vector(80, rv, 340 + rv)
                wr = Part.Wire([Part.makeLine(App.Vector(80, 0, 340), App.Vector(80, 0, 340 + rv)),
                                Part.Arc(App.Vector(80, 0, 340 + rv), c + App.Vector(0, -rv / math.sqrt(2), -rv / math.sqrt(2)), App.Vector(80, rv, 340)).toShape(),
                                Part.makeLine(App.Vector(80, rv, 340), App.Vector(80, 0, 340))])
            pr = Part.Face(wr).extrude(App.Vector(-80, 0, 0))
            return box.cut(ps.common(Part.makeBox(80, 20, 340))).cut(ps.common(pr))

        diffs = {}
        for tag, sk, sv, rk, rv in (("eq10", "chamfer", 10, "chamfer", 10), ("mix10_6", "chamfer", 10, "chamfer", 6),
                                    ("mix6_10", "chamfer", 6, "chamfer", 10), ("fil10_ch10", "fillet", 10, "chamfer", 10),
                                    ("fil10_fil6", "fillet", 10, "fillet", 6)):
            sop = {"id": f"s_{tag}", "type": sk, ("size" if sk == "chamfer" else "radius"): sv,
                   "targets": SC10["targets"], "stop_end_face": SC10["stop_end_face"]}
            rop = {"id": f"r_{tag}", "type": rk, ("size" if rk == "chamfer" else "radius"): rv,
                   "targets": RC10["targets"], "stop_start_face": RC10["stop_start_face"]}
            s.sync(BASE_FRAME + [sop, rop])
            act = s.model.world_shape(s.model.body("fstile"))
            ref = ref_solid(sk, sv, rk, rv)
            diffs[tag] = round(act.cut(ref).Volume + ref.cut(act).Volume, 5)
        return all(d <= 0.05 for d in diffs.values()), str(diffs)
    finally:
        s.close()


# ---- Known Failure Reproducers (KF1 - KF6) ----

def kf1_later_feature_kills_mitre():
    s = Session(None)
    try:
        base = BASE_FRAME + [SC10, RC10]
        s.sync(base + [{"id": "ext", "type": "push_pull", "target": {"face": face("fstile", [0, 0, 1], [40, 10, 400])}, "distance": 20}])
        m_push = len(mitres_in(s.doc))
        s.sync(base + [{"id": "hl", "type": "hole", "face": face("fstile", [0, -1, 0], [40, 0, 100]), "center": [40, 0, 100], "diameter": 6, "depth_type": "through"}])
        m_hole = len(mitres_in(s.doc))
        s.sync(base + [{"id": "rfl", "type": "fillet", "radius": 3, "targets": [{"body": "frail", "a": [80, 0, 400], "b": [280, 0, 400]}]}])
        m_rfl = len(mitres_in(s.doc))
        return (m_push == 1 and m_hole == 1 and m_rfl == 1), f"mitres after push_stile={m_push}, hole_stile={m_hole}, fillet_rail={m_rfl}"
    finally:
        s.close()


def kf2_fillet_on_stile_after_mitre():
    s = Session(None)
    try:
        s.sync(BASE_FRAME + [SC10, RC10, {"id": "fl", "type": "fillet", "radius": 3,
                                          "targets": [{"body": "fstile", "a": [0, 0, 0], "b": [0, 0, 400]}]}])
        st = s.status()[-1]
        return st["status"] == "ok" and len(mitres_in(s.doc)) == 1, f"status={st['status']} msg={st.get('message','')} m={len(mitres_in(s.doc))}"
    finally:
        s.close()


def kf3_fitted_rail():
    s = Session(None)
    try:
        def run_fit(init_len):
            ops = [
                {"id": "sr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [200, 0, 0]}, "size": [80, 20]},
                {"id": "sp", "type": "new_board", "target": {"rect": "sr"}, "distance": 400, "body": "fstile"},
                {"id": "rr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 340]}, "size": [init_len, 20]},
                {"id": "rp", "type": "new_board", "target": {"rect": "rr"}, "distance": 60, "body": "frail"},
                {"id": "ft", "type": "fit", "body": "frail", "target_body": "fstile", "axis": 0,
                 "face": {"normal": [-1, 0, 0], "point": [200, 10, 370]}, "fit_mode": 0},
                {"id": "sc", "type": "chamfer", "size": 10, "targets": [{"body": "fstile", "a": [200, 0, 0], "b": [200, 0, 400]}],
                 "stop_end_face": face("frail", [0, 0, -1], [100, 10, 340])},
                {"id": "rc", "type": "chamfer", "size": 10, "targets": [{"body": "frail", "a": [0, 0, 340], "b": [200, 0, 340]}],
                 "stop_end_face": face("fstile", [-1, 0, 0], [200, 10, 200])},
            ]
            s.sync(ops)
            return len(mitres_in(s.doc))
        m1, m2 = run_fit(160), run_fit(240)
        return m1 == 1 and m2 == 1, f"stretched(160->200) m={m1}, shrunk(240->200) m={m2}"
    finally:
        s.close()


def kf4_hole_before_mitre():
    s = Session(None)
    try:
        ops = BASE_FRAME + [SC10, {"id": "hl", "type": "hole", "face": face("fstile", [0, -1, 0], [40, 0, 200]),
                                   "center": [40, 0, 200], "diameter": 8, "depth_type": "through"}, RC10]
        s.sync(ops)
        tip = s.model.body("fstile").Tip.TypeId
        s.sync(ops + [{"id": "bk", "type": "bake", "body": "fstile", "of": "hl"}])
        st = s.status()[-1]
        return tip == "PartDesign::Hole" and st["status"] == "ok", f"tip={tip} bake={st['status']}({st.get('message','')})"
    finally:
        s.close()


def kf5_delete_rail_orphan_sketch():
    s = Session(None)
    try:
        s.sync(BASE_FRAME + [SC10, RC10])
        rsk = next(o.Name for o in s.doc.Objects if o.TypeId == "Sketcher::SketchObject"
                   and o.getParentGeoFeatureGroup() is s.model.body("frail") and "Stopped" in o.Label)
        s.sync(BASE_FRAME + [SC10, RC10, {"id": "del", "type": "delete", "targets": ["frail"]}])
        orphan = s.doc.getObject(rsk)
        return orphan is None, f"orphan={orphan.Name}({orphan.Label})" if orphan else "clean"
    finally:
        s.close()


def kf6_linked_copy_rail():
    s = Session(None)
    try:
        ops = [
            {"id": "sr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [80, 20]},
            {"id": "sp", "type": "new_board", "target": {"rect": "sr"}, "distance": 400, "body": "stile_x"},
            {"id": "rr", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [80, 0, 340]}, "size": [200, 20]},
            {"id": "rp", "type": "new_board", "target": {"rect": "rr"}, "distance": 60, "body": "rail_1"},
            {"id": "cp", "type": "move", "targets": ["rail_1"], "vector": [0, 0, -180], "copy": True, "new_ids": ["rail_2"]},
            {"id": "cs", "type": "chamfer", "size": 10, "targets": [{"body": "stile_x", "a": [80, 0, 0], "b": [80, 0, 400]}],
             "stop_end_face": face("rail_2", [0, 0, -1], [180, 10, 160])},
            {"id": "cr", "type": "chamfer", "size": 10, "targets": [{"body": "rail_1", "a": [80, 0, 340], "b": [280, 0, 340]}],
             "stop_start_face": face("stile_x", [1, 0, 0], [80, 10, 200])},
        ]
        s.sync(ops)
        m = len(mitres_in(s.doc))
        vx = s.model.world_shape(s.model.body("stile_x")).Volume
        return m == 1 and abs(vx - (640000 - 50 * 160 - 1000 / 3)) < 0.1, f"m={m} vol={vx:.2f}"
    finally:
        s.close()


results = [
    run_case("C1. Two rails on one stile + move bottom rail + break non-tip mitre", c1_two_rails_move_bottom),
    run_case("C2. Different thicknesses + rail set back / moved in Y + undo", c2_thickness_and_setback),
    run_case("C3. Unpaired stops (point mate, opposite sides) stay square", c3_unpaired_stops),
    run_case("C4. Save/reopen (G09) + plain FreeCAD recompute (G02) + GuiDocument visibility", c4_save_reopen_and_plain_freecad),
    run_case("C5. Exact 3D CSG solid symmetric difference (equal, mixed, reversed, fillet)", c5_exact_csg_volumes),
    run_case("KF1. Later feature on stile or rail preserves mitre", kf1_later_feature_kills_mitre),
    run_case("KF2. Normal Fillet on unrelated stile edge after mitre succeeds", kf2_fillet_on_stile_after_mitre),
    run_case("KF3. Fitted rail (live butt fit to stile) gets mitre", kf3_fitted_rail),
    run_case("KF4. Screw hole on stile before mitre stays Tip (T415) & Bake in", kf4_hole_before_mitre),
    run_case("KF5. Delete rail leaves no orphaned stopped-chamfer Sketch", kf5_delete_rail_orphan_sketch),
    run_case("KF6. Linked copy of rail gets mitre at stile joint", kf6_linked_copy_rail),
]
p = sum(1 for _, ok, _ in results if ok)
f = sum(1 for _, ok, _ in results if not ok)
print(f"\nH730 PROBE SUMMARY: {p} passed, {f} failed", flush=True)
os._exit(0)

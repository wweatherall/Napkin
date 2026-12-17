"""T195: composite scenario model folding unique editing, array, cut-tie, branch-ID, and generation checks."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import tempfile
import uuid
import xml.etree.ElementTree as ET
import zipfile

import FreeCAD as App
import session as S
from common import OpError, board_label
from scenario.context import face, snap
from session import IdRegistry, Session, content_sha256, creations, read_journal, saving_path

requires = ()

REPO_ROOT = Path(__file__).resolve().parents[2]
LEGACY_FIXTURE = REPO_ROOT / "tests" / "legacy_one_file"
OP_CREATIONS_PATH = REPO_ROOT / "tests" / "op_creations.json"


def _g_rect(rid, origin, size):
    return {"id": rid, "type": "rect", "plane": {"normal": [0, 0, 1], "origin": origin}, "size": size}


def _f_rect(rid, body, point, size, normal=(0, 0, 1), corner=None):
    op = {"id": rid, "type": "rect", "plane": {"on": {"body": body, "normal": list(normal), "point": point}},
          "size": size}
    if corner is not None:
        op["corner"] = corner
    return op


def _push(pid, rid, dist, **kw):
    return {"id": pid, "type": "push_pull", "target": {"rect": rid}, "distance": dist, **kw}


def _board(n, w=200):
    return [_g_rect(f"r{n}", [0, n * 300, 0], [w, 100]),
            {"id": f"pp{n}", "type": "new_board", "target": {"rect": f"r{n}"}, "distance": 18, "body": f"b{n}"}]


def _cutter(doc, oid):
    return next((o for o in doc.Objects if getattr(o, "SSOp", "") == oid
                 and o.TypeId in ("PartDesign::Pocket", "Part::Extrusion")), None)


def _len_prop(ext):
    return "Length" if ext is not None and ext.TypeId == "PartDesign::Pocket" else "LengthFwd"


def _len_val(ext):
    return getattr(ext, _len_prop(ext)).Value


def _expr_of(ext):
    prop = _len_prop(ext)
    return [e for e in getattr(ext, "ExpressionEngine", []) if e[0].lstrip(".") == prop]


def _prop_len(oid, body, obj, val):
    name = obj.Name if hasattr(obj, "Name") else obj
    prop = _len_prop(obj) if hasattr(obj, "TypeId") else "Length"
    return {"id": oid, "type": "property_edit", "body": body, "object": name,
            "property": prop, "value": val, "mode": "value"}


def _exported_bodies(sess):
    with tempfile.TemporaryDirectory() as folder:
        sess.export(folder)
        with open(os.path.join(folder, "bodies.json")) as f:
            return {b["id"]: b for b in json.load(f)}


def _combo_snapshot(sess):
    """Everything the viewport is told about each board and group; families as sibling sets, not FreeCAD names."""
    entries = _exported_bodies(sess)
    boards = {}
    for bid, obj in sess.model.bodies().items():
        shape = sess.model.world_shape(obj)
        bb = shape.BoundBox
        e = entries[bid]
        family = tuple(sorted(i for i, x in entries.items() if x["family"] == e["family"])) if e["family"] else ()
        boards[bid] = {"volume": round(shape.Volume, 4),
                       "box": tuple(round(v, 4) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)),
                       "family": family,
                       **{k: e[k] for k in ("material", "grain", "across", "assembly", "array", "row", "mirror_plane")}}
    groups = {k: (getattr(g, "SSKind", ""), tuple(sorted(getattr(o, "BodyId", "") for o in g.Group)))
              for k, g in sess.model.assemblies().items()}
    return boards, groups


def _fresh_combo(ctx, ops):
    with ctx.not_checking():
        s = Session(None)
        try:
            s.sync(ops)
            return _combo_snapshot(s)
        finally:
            s.close()


def _persisted(ctx, name, path, ops):
    """Build, compare with a fresh build, save and reopen; returns the reopened session."""
    s = Session(path, fresh=True)
    s.sync(ops)
    ctx.check(f"{name} accepted", all(x["status"] == "ok" for x in s.status()), s.status())
    expected = _fresh_combo(ctx, ops)
    ctx.check(f"{name} fresh equality", _combo_snapshot(s) == expected)
    s.save()
    s.close()
    s = Session(path)
    ctx.check(f"{name} reopen equals fresh", _combo_snapshot(s) == expected)
    ctx.check(f"{name} no invalid objects", not [o.Name for o in s.doc.Objects if "Invalid" in o.State])
    return s


def _whole_fcstd(p):
    jj = read_journal(p)
    if not (os.path.exists(p) and jj is not None):
        return False
    with zipfile.ZipFile(p) as z:
        root = ET.fromstring(z.read("Document.xml"))
    meta = {i.get("key"): i.get("value") for i in root.findall("./Properties/Property[@name='Meta']/Map/Item")}
    return meta.get("NapkinContentSha256") == content_sha256(p)


def _doc_label(p):
    with zipfile.ZipFile(p) as z:
        root = ET.fromstring(z.read("Document.xml"))
    prop = root.find("./Properties/Property[@name='Label']/String")
    return prop.get("value") if prop is not None else None


def _fcbak_files(folder):
    return [n for n in os.listdir(folder) if ".FCBak" in n]


class _Crash(BaseException):
    pass


def _run_generations(ctx, root_dir):
    from serve import open_reply

    # 1. Normal save, copy-only reopen, crash-before-replace, failed save & retry
    norm_dir = os.path.join(root_dir, "gen-normal")
    os.makedirs(norm_dir, exist_ok=True)
    p = os.path.join(norm_dir, "m.FCStd")
    s = Session(p)
    ops = []
    for n in range(1, 4):
        ops += _board(n)
        s.sync(ops)
        s.save()
    ctx.check("a normal save: only m.FCStd in its folder, whole, rev=3",
              os.listdir(norm_dir) == ["m.FCStd"] and _whole_fcstd(p) and int(read_journal(p)["rev"]) == 3 == s.rev)
    s.close()

    s = Session(p)
    ctx.check("reopening a whole single-file save: not external, rev=3, 6 ops",
              not s.external and s.rev == 3 and len(s.applied) == 6)
    ctx.check("... and the open reply has no recovered field", "recovered" not in open_reply(s, 1))
    s.close()

    copy_dir = os.path.join(root_dir, "gen-copy")
    os.makedirs(copy_dir, exist_ok=True)
    cp_path = os.path.join(copy_dir, "copied.FCStd")
    shutil.copy2(p, cp_path)
    s = Session(cp_path)
    ctx.check("copying only the .FCStd opens cleanly with all ops and bodies",
              not s.external and s.rev == 3 and len(s.applied) == 6 and sorted(s.model.bodies()) == ["b1", "b2", "b3"])
    ops4 = ops + _board(4)
    s.sync(ops4)
    real_replace = os.replace

    def crash_replace(src, dst):
        if os.path.abspath(dst) == os.path.abspath(cp_path):
            raise _Crash()
        real_replace(src, dst)

    S.os.replace = crash_replace
    try:
        s.save()
    except _Crash:
        pass
    finally:
        S.os.replace = real_replace
    s.close()
    ctx.check("crash before replace: .saving.FCStd exists on disk, m.FCStd still rev 3",
              os.path.exists(saving_path(cp_path)) and _whole_fcstd(cp_path) and int(read_journal(cp_path)["rev"]) == 3)

    s = Session(cp_path)
    ctx.check("reopening after crash removes .saving.FCStd and opens rev 3 whole",
              not os.path.exists(saving_path(cp_path)) and not s.external and s.rev == 3 and len(s.applied) == 6
              and sorted(s.model.bodies()) == ["b1", "b2", "b3"])
    s.sync(ops4)

    def fail_replace(src, dst):
        if os.path.abspath(dst) == os.path.abspath(cp_path):
            raise OSError("disk full")
        real_replace(src, dst)

    S.os.replace = fail_replace
    raised = False
    try:
        s.save()
    except OSError:
        raised = True
    finally:
        S.os.replace = real_replace
    ctx.check("a failed save raises, holds the revision back and cleans up .saving.FCStd",
              raised and s.rev == 3 and not os.path.exists(saving_path(cp_path)))
    ctx.check("... the current file is untouched", _whole_fcstd(cp_path) and int(read_journal(cp_path)["rev"]) == 3)
    s.save()
    ctx.check("... and the retry saves it", s.rev == 4 and _whole_fcstd(cp_path) and int(read_journal(cp_path)["rev"]) == 4)
    s.close()

    # 2. An old layout (A44): a .napkin.json beside the model is refused and nothing changes (the updater folds it)
    old_dir = os.path.join(root_dir, "gen-legacy")
    shutil.copytree(LEGACY_FIXTURE, old_dir)
    before_old = {n: Path(old_dir, n).read_bytes() for n in sorted(os.listdir(old_dir))}
    refused = None
    try:
        Session(os.path.join(old_dir, "model.FCStd")).close()
    except OpError as e:
        refused = str(e)
    ctx.check("opening a model with a .napkin.json beside it says to run the updater and changes nothing",
              refused == S.OLD_FILE_MSG
              and {n: Path(old_dir, n).read_bytes() for n in sorted(os.listdir(old_dir))} == before_old)

    # 3. Drawing export, GLB write skipping, and backup preference restoration
    prefs = App.ParamGet("User parameter:BaseApp/Preferences/Document")
    had_pref = "CreateBackupFiles" in prefs.GetBools()
    orig_pref = prefs.GetBool("CreateBackupFiles", True)
    real_write_glb = S.write_glb
    glb_calls = [0]

    def count_glb(m, path):
        glb_calls[0] += 1
        return real_write_glb(m, path)

    try:
        draw_dir = os.path.join(root_dir, "gen-draw")
        out_dir = os.path.join(draw_dir, "out")
        os.makedirs(out_dir, exist_ok=True)
        dp = os.path.join(draw_dir, "m.FCStd")
        prefs.SetBool("CreateBackupFiles", True)
        S.write_glb = count_glb

        s = Session(dp, fresh=True)
        dops = _board(1)
        s.sync(dops)
        s.save(out_dir)
        glb_path = os.path.join(out_dir, "model.glb")
        ctx.check("ordinary autosave sets Document.xml Label to the real model stem and leaves zero .FCBak files",
                  _doc_label(dp) == "m" and _fcbak_files(draw_dir) == [])
        ctx.check("a save leaves the backup preference as it found it (on)",
                  prefs.GetBool("CreateBackupFiles", False) is True and _fcbak_files(draw_dir) == [])
        ctx.check("initial save writes model.glb", glb_calls[0] == 1 and os.path.exists(glb_path))

        s.set_units("in-frac:1/16")
        s.save(out_dir)
        ctx.check("pure set_units save skips rewriting existing model.glb", glb_calls[0] == 1)
        os.remove(glb_path)
        s.set_units("mm:1")
        s.save(out_dir)
        ctx.check("save rewrites model.glb when it is missing", glb_calls[0] == 2 and os.path.exists(glb_path))
        dops = dops + [{"id": "sm1", "type": "set_material", "targets": ["b1"], "material": "white-oak"}]
        s.sync(dops)
        s.save(out_dir)
        ctx.check("save after geometry/material edit rewrites model.glb", glb_calls[0] == 3)
        S.write_glb = real_write_glb

        before_views = (s.rev, hashlib.sha256(Path(dp).read_bytes()).hexdigest(), sorted(os.listdir(draw_dir)))
        s.write_views(out_dir)
        views_path = os.path.join(out_dir, "views.json")
        with zipfile.ZipFile(dp) as z:
            xml_after_draw = z.read("Document.xml").decode()
        ctx.check("write_views writes views.json, embeds no TechDraw in model.FCStd, and leaves the file, revision and folder as they were",
                  os.path.exists(views_path) and "Front" in json.load(open(views_path))
                  and "TechDraw" not in xml_after_draw
                  and (s.rev, hashlib.sha256(Path(dp).read_bytes()).hexdigest(), sorted(os.listdir(draw_dir))) == before_views
                  and not [o for o in s.doc.Objects if o.TypeId.startswith("TechDraw")])
        os.remove(views_path)

        # The drawing's views no longer go through saving (H249): they're written while a save fails
        rev_before = s.rev
        s.sync(dops + [{"id": "sm2", "type": "set_material", "targets": ["b1"], "material": "black-walnut"}])
        S.os.replace = lambda src, dst: (_ for _ in ()).throw(OSError("disk full")) if os.path.abspath(dst) == os.path.abspath(dp) else real_replace(src, dst)
        raised_draw = False
        try:
            try:
                s.save(out_dir)
            except OSError:
                raised_draw = True
            s.write_views(out_dir)
        finally:
            S.os.replace = real_replace
        views_path = os.path.join(out_dir, "views.json")
        with zipfile.ZipFile(dp) as z:
            xml_after = z.read("Document.xml").decode()
        ctx.check("write_views writes views.json while saving fails, embeds no TechDraw in model.FCStd, and leaves the save pending",
                  raised_draw and s.rev == rev_before and s.dirty
                  and os.path.exists(views_path) and "Front" in json.load(open(views_path))
                  and "TechDraw" not in xml_after and _doc_label(dp) == "m"
                  and _fcbak_files(draw_dir) == [] and not os.path.exists(saving_path(dp)))
        s.save(out_dir)
        dops = dops + [{"id": "sm2", "type": "set_material", "targets": ["b1"], "material": "black-walnut"}]
        os.remove(views_path)
        s.sync(dops + _board(2))
        s.save(out_dir)
        ctx.check("subsequent ordinary autosave after drawing export does not re-run TechDraw",
                  not os.path.exists(views_path) and _fcbak_files(draw_dir) == [])
        s.close()

        # Reopening a .FCStd containing a TechDraw page keeps it suspended
        d = App.openDocument(dp)
        S.add_drawing_page(d, [o for o in d.Objects if getattr(o, "SSRole", None) == "body"])
        d.save()
        App.closeDocument(d.Name)
        for n in _fcbak_files(draw_dir):
            os.remove(os.path.join(draw_dir, n))
        s = Session(dp)
        ctx.check("reopening a .FCStd with a TechDraw page keeps it suspended",
                  len(s.doc.findObjects("TechDraw::DrawPage")) == 1 and not s.doc.Drawing.KeepUpdated)
        s.sync(dops + _board(2) + _board(3))
        s.save(out_dir)
        ctx.check("autosave after reopening a TechDraw file writes no views.json and no .FCBak files",
                  not os.path.exists(views_path) and _fcbak_files(draw_dir) == [])
        s.close()

        # Backup preference off & read-only failure restoration
        boff_dir = os.path.join(root_dir, "gen-boff")
        os.makedirs(boff_dir, exist_ok=True)
        prefs.SetBool("CreateBackupFiles", False)
        s = Session(os.path.join(boff_dir, "m.FCStd"), fresh=True)
        s.sync(_board(1))
        s.save()
        ctx.check("a save leaves the backup preference as it found it (off)",
                  "CreateBackupFiles" in prefs.GetBools() and prefs.GetBool("CreateBackupFiles", True) is False)
        prefs.SetBool("CreateBackupFiles", True)
        os.chmod(boff_dir, 0o555)
        raised_ro = False
        try:
            s.save()
        except PermissionError:
            raised_ro = True
        finally:
            os.chmod(boff_dir, 0o755)
        ctx.check("a save that fails still puts the preference back",
                  raised_ro and prefs.GetBool("CreateBackupFiles", False) is True)
        s.close()
        # A second copy of the module, not a reload: other models keep the Session class they imported.
        spec = importlib.util.spec_from_file_location("session_import_probe", S.__file__)
        spec.loader.exec_module(importlib.util.module_from_spec(spec))
        ctx.check("importing session no longer changes the preference",
                  prefs.GetBool("CreateBackupFiles", False) is True)
    finally:
        S.write_glb = real_write_glb
        if had_pref:
            prefs.SetBool("CreateBackupFiles", orig_pref)
        else:
            prefs.RemBool("CreateBackupFiles")


def _run_branch_ids(ctx):
    def fresh(prefix):
        return prefix + uuid.uuid4().hex

    def rejects(name, reg, ops, match=None):
        before = (set(reg.reserved), dict(reg.owners))
        try:
            reg.accept(ops)
            ctx.check(name, False)
        except OpError as e:
            ok = before == (reg.reserved, reg.owners) and (match is None or match in str(e))
            ctx.check(name, ok)

    r = IdRegistry()
    profile, push, body = fresh("r1_"), fresh("pp1_"), fresh("b3_")
    ops = [dict(id=profile, type="rect"), dict(id=push, type="new_board", body=body)]
    r.accept(ops)
    r.accept([])
    other = fresh("pp2_")
    rejects("an abandoned board ID cannot belong to another creation", r, [dict(id=other, type="new_board", body=body)])
    rejects("an op ID cannot become a board ID", r, [dict(id=other, type="new_board", body=profile)])
    rejects("duplicate op IDs in one path are refused before any reservation changes", r, ops + [ops[0]])
    rejects("an op identity cannot change operation kind", r, [dict(id=profile, type="circle")])
    r.accept([dict(id=profile, type="rect", size=[20, 30]), dict(id=push, type="new_board", body=body, distance=40)])
    ctx.check("typed amendments keep the same logical profile, op and board", r.owners[body] == "body:" + push)
    unclaimed = fresh("a8_")
    r.accept([], [unclaimed])
    claimer = fresh("as1_")
    r.accept([dict(id=claimer, type="make_assembly", new_id=unclaimed)])
    ctx.check("an unowned reservation is claimed by the first op that creates it", r.owners.get(unclaimed) == "assembly:" + claimer)
    rejects("a claimed reservation cannot be reassigned to another op", r,
            [dict(id=fresh("as2_"), type="make_assembly", new_id=unclaimed)], "ID collision")
    copy = fresh("mv1_")
    b1, b2 = fresh("b4_"), fresh("b5_")
    r.accept([dict(id=copy, type="move", new_ids=[b1, b2])])
    rejects("array members cannot exchange identities", r, [dict(id=copy, type="move", new_ids=[b2, b1])])
    ctx.check("friendly Board names accept random IDs and preserve old names",
              board_label(body) == "Board 3" and board_label("b3") == "Board 3" and board_label("bottom") == "bottom")
    ctx.check("random identifiers are never rewritten in reservations", body in r.reserved and profile in r.reserved)

    s = Session(None)
    try:
        sr, sp, sb1 = fresh("r10_"), fresh("pp10_"), fresh("b10_")
        sp2, sB = fresh("pp11_"), fresh("b11_")
        r_op = dict(id=sr, type="rect", plane=dict(origin=[0, 0, 0], normal=[0, 0, 1]), size=[100, 60])
        p_op = dict(id=sp, type="new_board", target=dict(rect=sr), distance=20, body=sb1)
        p2_op = dict(id=sp2, type="new_board",
                     target=dict(face=dict(body=sb1, normal=[0, 0, 1], point=[50, 30, 20])), distance=15, body=sB)
        s.sync([r_op, p_op], [sp2, sB])
        ctx.check("unowned reserved board ID stays unowned after sync without its op",
                  sB in s.ids.reserved and sB not in s.ids.owners)
        s.sync([r_op, p_op, p2_op], [sp2, sB])
        ctx.check("first op creating an unowned reserved board ID succeeds and claims it",
                  all(e["status"] == "ok" for e in s.status()) and sB in s.model.bodies() and s.ids.owners.get(sB) == "body:" + sp2)
        s.sync([r_op, p_op, p2_op], [sp2, sB])
        ctx.check("syncing the same op list again succeeds",
                  all(e["status"] == "ok" for e in s.status()) and s.ids.owners.get(sB) == "body:" + sp2)
        for cname, bad_op in (
            ("another push creating the claimed board ID is rejected with ID collision",
             dict(id=fresh("pp12_"), type="new_board",
                  target=dict(face=dict(body=sb1, normal=[0, 0, 1], point=[50, 30, 20])), distance=15, body=sB)),
            ("another op type creating the claimed board ID is rejected with ID collision",
             dict(id=fresh("as3_"), type="make_assembly", targets=[sb1], new_id=sB)),
        ):
            caught = False
            try:
                s.sync([r_op, p_op, bad_op])
            except OpError as e:
                caught = "ID collision" in str(e) and s.ids.owners.get(sB) == "body:" + sp2
            ctx.check(cname, caught)
        dup_b = fresh("b12_")
        s.sync([r_op, p_op], [dup_b])
        d1 = dict(id=fresh("pp13_"), type="new_board",
                  target=dict(face=dict(body=sb1, normal=[0, 0, 1], point=[50, 30, 20])), distance=10, body=dup_b)
        d2 = dict(id=fresh("pp14_"), type="new_board",
                  target=dict(face=dict(body=sb1, normal=[0, 0, 1], point=[50, 30, 20])), distance=12, body=dup_b)
        caught_dup = False
        try:
            s.sync([r_op, p_op, d1, d2])
        except OpError as e:
            caught_dup = "ID collision" in str(e) and dup_b not in s.ids.owners
        ctx.check("unowned reserved ID created twice in one op list is rejected with ID collision", caught_dup)
    finally:
        s.close()

    with open(OP_CREATIONS_PATH) as f:
        for idx, case in enumerate(json.load(f)):
            got = [i for i, _ in creations(case["op"])]
            ctx.check(f"creations matches tests/op_creations.json[{idx}] ({case['op'].get('type')})", got == case["makes"])


def _run_arrays(ctx, root_dir):
    arr_dir = os.path.join(root_dir, "arr")
    os.makedirs(arr_dir, exist_ok=True)
    base = [
        _g_rect("r1", [0, 0, 0], [600, 300]),
        {"id": "pp1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"},
        _f_rect("r2", "b1", [30, 30, 18], [20, 20]),
        _push("pp2", "r2", -18),
    ]
    V0, H = 600 * 300 * 18, 20 * 20 * 18
    arr = {"id": "mv1", "type": "move", "targets": [], "cut": {"body": "b1", "op": "pp2"},
           "vector": [60, 0, 0], "copy": True, "count": 5, "divide": False}
    p = os.path.join(arr_dir, "model.FCStd")
    s = Session(p, fresh=True)
    s.sync(base + [arr])
    ctx.check("array op ok", s.status()[-1]["status"] == "ok")
    ctx.check("6 holes cut (original + 5 copies)", abs(s.model.world_shape(s.model.body("b1")).Volume - (V0 - 6 * H)) < 1e-3)
    s.export(arr_dir)
    cuts = json.load(open(os.path.join(arr_dir, "bodies.json")))[0]["cuts"]
    ctx.check("bodies.json lists 6 cut-outs, all from pp2", len(cuts) == 6 and {c["op"] for c in cuts} == {"pp2"})
    ctx.check("FreeCAD tree has a Draft array",
              any(o.TypeId == "PartDesign::LinearPattern"
                  or getattr(getattr(o, "Proxy", None), "__class__", type(None)).__name__ == "Array"
                  for o in s.doc.Objects))

    s.sync(base + [dict(arr, count=4, divide=True, vector=[240, 0, 0])])
    ctx.check("retyped as /4 over 240 mm: 5 holes", abs(s.model.world_shape(s.model.body("b1")).Volume - (V0 - 5 * H)) < 1e-3)
    how, _ = s.sync(base)
    ctx.check("undo the array uses FreeCAD undo", how.startswith("undid 1"))
    ctx.check("back to one hole", abs(s.model.world_shape(s.model.body("b1")).Volume - (V0 - H)) < 1e-3)

    mv = {"id": "mv2", "type": "move", "targets": [], "cut": {"body": "b1", "op": "pp2"}, "vector": [100, 50, 0], "copy": False}
    s.sync(base + [mv])
    s.export(arr_dir)
    c1 = json.load(open(os.path.join(arr_dir, "bodies.json")))[0]["cuts"]
    ctx.check("moved hole now at x 130..150, y 80..100",
              s.status()[-1]["status"] == "ok" and [round(v) for v in c1[0]["lo"][:2]] == [130, 80])
    off = {"id": "mv3", "type": "move", "targets": [], "cut": {"body": "b1", "op": "pp2"}, "vector": [5000, 0, 0], "copy": False}
    s.sync(base + [mv, off])
    ctx.check("moving a hole off the board is rejected", s.status()[-1]["status"] == "failed")

    s.sync(base + [arr])
    s.save(arr_dir)
    s.close()
    d = App.openDocument(p)
    a = [o for o in d.Objects if o.Label.startswith("mv1 array")][0]
    if a.TypeId == "PartDesign::LinearPattern":
        a.Occurrences = 9
    else:
        a.NumberX = 9
    d.recompute()
    d.save()
    App.closeDocument(d.Name)
    s = Session(p)
    ctx.check("count changed in FreeCAD (9) shows on reopen",
              abs(s.model.world_shape(s.model.body("b1")).Volume - (V0 - 9 * H)) < 1e-3)
    s.close()

    # Component row: detach, native undo/redo, FreeCAD spacing edit, make_unique on original
    row_p = os.path.join(arr_dir, "component-row.FCStd")
    row = base[:2] + [{"id": "row", "type": "move", "targets": ["b1"], "vector": [700, 0, 0],
                       "copy": True, "count": 5, "new_ids": ["b2", "b3", "b4", "b5", "b6"]}]
    moved = row + [{"id": "move_copy", "type": "move", "targets": ["b2"], "vector": [0, 60, 0],
                    "detach": True, "selection": True}]

    def placements(sess):
        return {bid: tuple(obj.Placement.Base) for bid, obj in sess.model.bodies().items()}

    s = Session(row_p, fresh=True)
    s.sync(row)
    originals = placements(s)
    s.sync(moved)
    b2 = s.model.body("b2")
    after = placements(s)
    ctx.check("inside Move converts Ortho array to Point link array and keeps the same linked definition",
              bool(b2.SSArray) and s.model.is_point_row(s.model.row_slot(b2))
              and b2.LinkedObject == s.model.body("b1").LinkedObject
              and after["b2"] == (700, 60, 0) and all(after[b] == at for b, at in originals.items() if b != "b2"))
    how, _ = s.sync(row)
    ctx.check("one native undo restores the LinearPattern row and original placements",
              how.startswith("undid 1") and placements(s) == originals
              and s.model.is_linear_row(s.model.row_slot(s.model.body("b2"))))
    s.sync(moved)
    ctx.check("redo restores the Point link array and moved station",
              placements(s) == after and s.model.is_point_row(s.model.row_slot(s.model.body("b2")))
              and bool(s.model.body("b3").SSArray))
    with ctx.affects("b1", "b2", "b3", "b4", "b5", "b6"):
        cut = [_f_rect("drill", "b3", [1430, 30, 18], [20, 20]), _push("hole", "drill", -18)]
        s.sync(moved + cut)
        ctx.check("the moved station still receives the hole cut through another instance",
                  all(abs(s.model.world_shape(obj).Volume - (V0 - H)) < 1e-3 for obj in s.model.bodies().values()))
        s.sync(moved)
    s.save()
    s.close()

    doc = App.openDocument(row_p)
    holder = next(obj for obj in doc.Objects if getattr(obj, "SSRole", "") == "array")
    spacing = getattr(holder, "SSSpacing", None) or holder
    spacing.IntervalX = App.Vector(800, 0, 0)
    doc.recompute()
    doc.save()
    App.closeDocument(doc.Name)
    s = Session(row_p)
    ctx.check("after reopening with a FreeCAD IntervalX edit on a Point row, the moved station keeps its place and regular stations follow",
              placements(s)["b2"] == (700, 60, 0) and placements(s)["b3"] == (1600, 0, 0)
              and bool(s.model.body("b2").SSArray) and bool(s.model.body("b3").SSArray))
    s.close()

    s = Session(None)
    try:
        with ctx.affects("b1", "b2", "b3", "b4", "b5", "b6"):
            unique = row + [{"id": "unique_original", "type": "make_unique", "targets": ["b1"]}]
            s.sync(unique)
            src = s.model.body("b2")
            h = s.model.arrays_of(src)[0]
            ctx.check("making the original unique promotes the first linked copy and preserves all six positions",
                      h.SSSource == src.BodyId and src.LinkedObject.BodyId == src.BodyId
                      and not s.model.body("b1").SSArray and placements(s) == originals)
            s.sync(unique + [{"id": "move_promoted_row", "type": "move", "targets": ["b3"], "vector": [0, 40, 0]}])
            ctx.check("a row with a promoted source moves its five positions once",
                      all(at[1] == originals[b][1] + (0 if b == "b1" else 40)
                          and at[0] == originals[b][0] for b, at in placements(s).items())
                      and len(placements(s)) == 6)
            s.sync(row)
            ctx.check("undo of original Make Unique restores the holder and family source",
                      s.model.arrays_of(s.model.body("b2"))[0].SSSource == "b1"
                      and s.model.body("b2").LinkedObject == s.model.body("b1").LinkedObject and placements(s) == originals)
    finally:
        s.close()


def _run_combos(ctx, root_dir):
    cmb_dir = os.path.join(root_dir, "cmb")
    os.makedirs(cmb_dir, exist_ok=True)
    s = Session(None)
    try:
        s.sync(_board(1)[:1])  # a rectangle only: no mesh write to make the folder for it
        new_dir = os.path.join(cmb_dir, "not-yet", "out")
        s.export(new_dir)
        ctx.check("export before the first board creates its output folder", os.path.exists(os.path.join(new_dir, "bodies.json")))
    finally:
        s.close()
    base = [_g_rect("r1", [0, 0, 0], [100, 100]),
            {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"}]
    array_ops = base + [{"id": "array", "type": "move", "targets": ["b1"], "vector": [150, 0, 0],
                         "copy": True, "count": 2, "new_ids": ["b2", "b3"]}]
    mirror_g = {"id": "mirror", "type": "mirror", "targets": ["b2"],
                "plane": {"point": [400, 0, 0], "normal": [1, 0, 0]}, "new_ids": ["b4"], "group": "g1"}
    mirror_u = {"id": "mirror", "type": "mirror", "targets": ["b2"],
                "plane": {"point": [400, 0, 0], "normal": [1, 0, 0]}, "new_ids": ["b4"]}

    # 1. Undo/redo assembly (live + persisted)
    u_ops = array_ops + [mirror_u, {"id": "assembly", "type": "make_assembly", "targets": ["b1", "b2", "b3", "b4"], "new_id": "a1"},
                         {"id": "move_group", "type": "move", "targets": ["a1"], "vector": [0, 0, 80]}]
    u_fresh = {len(p): _fresh_combo(ctx, p) for p in (u_ops[:4], u_ops[:3], u_ops[:2], u_ops)}
    s = Session(None)
    try:
        with ctx.affects("b1", "b2", "b3", "b4"):
            s.sync(u_ops)
            for prefix in (u_ops[:4], u_ops[:3], u_ops[:2], u_ops):
                s.sync(prefix)
                ctx.check(f"live undo/redo assembly equals fresh at {len(prefix)}", _combo_snapshot(s) == u_fresh[len(prefix)])
    finally:
        s.close()
    with ctx.affects("b1", "b2", "b3", "b4"):
        s = _persisted(ctx, "undo_assembly", os.path.join(cmb_dir, "undo_asm.FCStd"), u_ops)
        try:
            for prefix in (u_ops[:4], u_ops[:3], u_ops[:2], u_ops):
                s.sync(prefix)
                ctx.check(f"undo/redo assembly equals fresh at {len(prefix)}", _combo_snapshot(s) == u_fresh[len(prefix)])
        finally:
            s.close()

    # 2. Mirrored array + detach + unique + materials + mirror grain
    m_ops = array_ops + [mirror_g,
                         {"id": "move_group", "type": "move", "targets": ["g1"], "vector": [0, 0, 80]},
                         {"id": "detach_move", "type": "move", "targets": ["b2"], "vector": [0, 20, 0], "detach": True},
                         {"id": "unique", "type": "make_unique", "targets": ["b3"]}]
    with ctx.affects("b1", "b2", "b3", "b4"):
        s = _persisted(ctx, "mirrored_array", os.path.join(cmb_dir, "mirrored_arr.FCStd"), m_ops)
    try:
        e = _exported_bodies(s)
        ctx.check("moved station retains linked family in Point link array",
                  bool(e["b2"]["array"]) and s.model.is_point_row(s.model.row_slot(s.model.body("b2")))
                  and e["b2"]["family"] == e["b1"]["family"] != "")
        ctx.check("unique member retains array but leaves family", bool(e["b3"]["array"]) and not e["b3"]["family"])
        a = s.model.world_shape(s.model.body("b2")).BoundBox
        b = s.model.world_shape(s.model.body("b4")).BoundBox
        ctx.check("mirror after detach reflects source", abs(a.XMin + b.XMax - 800) < 1e-6 and abs(a.YMin - b.YMin) < 1e-6)
    finally:
        s.close()

    mat_ops = array_ops + [mirror_g,
                           {"id": "paint", "type": "set_material", "targets": ["b2"], "material": "white-oak"},
                           {"id": "unique", "type": "make_unique", "targets": ["b3"]},
                           {"id": "repaint", "type": "set_material", "targets": ["b3"], "material": "black-walnut"},
                           {"id": "grain_instance", "type": "turn_grain", "targets": ["b2"]}]
    with ctx.affects("b1", "b2", "b3", "b4"):
        s = _persisted(ctx, "materials_instance", os.path.join(cmb_dir, "materials.FCStd"), mat_ops)
    try:
        e = _exported_bodies(s)
        ctx.check("paint unique leaves family oak",
                  all(e[k]["material"] == "white-oak" for k in ("b1", "b2", "b4")) and e["b3"]["material"] == "black-walnut")
        ctx.check("instance grain shared, unique independent",
                  e["b1"]["grain"] == e["b2"]["grain"] == e["b4"]["grain"] == [0, 1, 0] and e["b3"]["grain"] == [1, 0, 0])
        # H464: export's entry cache and the level-path memo, in one session (a fresh one always misses). A Turn
        # Grain changes no shape, and a rename changes no op the paths were built from but itself.
        paths = s.level_paths()
        s.sync(mat_ops)
        ctx.check("an unchanged sync reuses the level paths", s.level_paths() is paths)
        with ctx.affects("b1", "b2", "b3", "b4"):
            s.sync(mat_ops + [{"id": "grain_mirror", "type": "turn_grain", "targets": ["b4"]},
                              {"id": "repaint_back", "type": "set_material", "targets": ["b3"], "material": "white-oak"}])
        e3 = _exported_bodies(s)
        ctx.check("a grain turned and a board repainted after an export reach the next export",
                  e3["b1"]["grain"] == e3["b2"]["grain"] == [1, 0, 0] and e3["b4"]["grain"] == [-1, 0, 0]
                  and e3["b3"]["material"] == "white-oak")
        s.sync(mat_ops + [{"id": "grain_mirror", "type": "turn_grain", "targets": ["b4"]},
                          {"id": "repaint_back", "type": "set_material", "targets": ["b3"], "material": "white-oak"},
                          {"id": "name_b3", "type": "rename", "kind": "board", "object_id": "b3",
                           "label": "Walnut shelf"}])
        ctx.check("a renamed board shows in the level paths after they were cached",
                  s.level_paths()["b3"][-1]["label"] == "Walnut shelf")
        # H478: a sync that changes ops reuses the paths of boards the ops didn't touch, and every answer equals a full walk.
        from naming import ModelNames
        done = mat_ops + [{"id": "grain_mirror", "type": "turn_grain", "targets": ["b4"]},
                          {"id": "repaint_back", "type": "set_material", "targets": ["b3"], "material": "white-oak"},
                          {"id": "name_b3", "type": "rename", "kind": "board", "object_id": "b3",
                           "label": "Walnut shelf"}]

        def same_as_walk(what):
            ctx.check(f"level paths equal a full walk after {what}", s.level_paths() == ModelNames(s.model, s.applied).paths())

        top = lambda bid, x: {"body": bid, "normal": [0, 0, 1], "point": [x, 50, 18]}
        # b3 and b4 sit in b1's row and mirror group, whose names read b1's, so they are recomputed on purpose: a loose
        # board b9 is what a pull on b1 must leave alone.
        done = done + _board(9)
        with ctx.affects("b1", "b2", "b3", "b4", "b9"):
            s.sync(done)
        before = s.level_paths()
        with ctx.affects("b1", "b2", "b3", "b4"):
            s.sync(done + [{"id": "pull_b1", "type": "push_pull", "distance": 6, "target": {"face": top("b1", 50)}}])
        same_as_walk("a pull")
        after = s.level_paths()
        ctx.check("a pull keeps the paths of boards it did not touch", after["b9"] is before["b9"] and after["r9"] is before["r9"])
        ctx.check("a pull renames the boards sharing its definition",
                  after["b2"][-1]["label"] == ModelNames(s.model, s.applied).paths()["b2"][-1]["label"])
        with ctx.affects("b1", "b2", "b3", "b4"):
            s.sync(done)
        same_as_walk("taking the pull back")
        with ctx.affects("b1", "b2", "b3", "b4"):
            s.sync(done + [{"id": "paint_b1", "type": "set_material", "targets": ["b1"], "material": "white-oak"}])
        same_as_walk("a paint")
        with ctx.affects("b1", "b2", "b3", "b4"):
            s.sync(done + [{"id": "name_b1", "type": "rename", "kind": "board", "object_id": "b1", "label": "Leg"},
                           {"id": "pull_b3", "type": "push_pull", "distance": 6, "target": {"face": top("b3", 350)}}])
        same_as_walk("a rename then a pull")
        ctx.check("a renamed board shows after a pull that changed ops", s.level_paths()["b1"][-1]["label"] == "Leg")
        with ctx.affects("b1", "b2", "b3", "b4"):
            s.sync(done + [{"id": "name_b1", "type": "rename", "kind": "board", "object_id": "b1", "label": "Leg"},
                           {"id": "move_b3", "type": "move", "targets": ["b3"], "vector": [0, 0, 40]}])
        same_as_walk("a move")
        with ctx.affects("b1", "b2", "b3", "b4"):
            s.sync(done[:-3])
        same_as_walk("taking back a rename and a board")
        with ctx.affects("b1", "b2", "b3", "b4"):
            s.sync(done[:-3] + [{"id": "del_b3", "type": "delete", "targets": ["b3"]}])
        same_as_walk("a delete")
        with ctx.affects("b1", "b2", "b3", "b4"):
            s.sync(done[:-3])
        same_as_walk("taking the delete back")
        # H478: sync keeps the ties it collected when only paint, grain, hide or rename changed, and collects once
        # otherwise: after each of these syncs they equal a full collection, with a pocket tied to a floor among them.
    finally:
        s.close()
    tie_base = [_g_rect("rt", [0, 0, 0], [100, 100]),
                {"id": "pt", "type": "new_board", "target": {"rect": "rt"}, "distance": 18, "body": "bt"},
                {"id": "ra", "type": "rect", "plane": {"on": {"body": "bt", "normal": [0, 0, 1], "point": [50, 50, 18]}},
                 "corner": [-40, 10], "size": [30, 30]},
                _push("pa", "ra", -6)]
    tie_b = [{"id": "rb", "type": "rect", "plane": {"on": {"body": "bt", "normal": [0, 0, 1], "point": [50, 50, 18]}},
              "corner": [-30, 20], "size": [50, 30]},
             {"id": "pb", "type": "push_pull", "target": {"rect": "rb"}, "distance": -6,
              "to_face": {"normal": [0, 0, 1], "point": [20, 70, 12]}}]
    s = Session(None)
    try:
        def ties_equal(what):
            ties = s._live_ties
            full = s._collect_ties()
            ctx.check(f"ties equal a full collection after {what}", ties == full)
            return full

        with ctx.affects("bt"):
            s.sync(tie_base + tie_b)
        full = ties_equal("a push that ends on a pocket floor")
        ctx.check("the pocket is tied to the floor it ended on", any(t["kind"] in ("pocket_floor", "pocket_face") for v in full.values() for t in v))
        for what, extra in (("a paint", {"id": "tp", "type": "set_material", "targets": ["bt"], "material": "white-oak"}),
                            ("a rename", {"id": "tn", "type": "rename", "kind": "board", "object_id": "bt", "label": "Top"}),
                            ("a hide", {"id": "th", "type": "hide", "targets": ["bt"], "hidden": False}),
                            ("a deeper pull on the first pocket", {"id": "tq", "type": "push_pull", "target": {"face": {
                                "body": "bt", "normal": [0, 0, 1], "point": [25, 70, 12]}}, "distance": -2})):
            with ctx.affects("bt"):
                s.sync(tie_base + tie_b + [extra])
            ties_equal(what)
        with ctx.affects("bt"):
            s.sync(tie_base)
        ties_equal("taking the tied pocket back")
    finally:
        s.close()
    with ctx.affects("b1", "b2", "b3", "b4"):
        s = _persisted(ctx, "materials_mirror", os.path.join(cmb_dir, "materials_mirror.FCStd"),
                       mat_ops + [{"id": "grain_mirror", "type": "turn_grain", "targets": ["b4"]}])
    try:
        e2 = _exported_bodies(s)
        ctx.check("mirror grain reflected into world frame",
                  e2["b1"]["grain"] == e2["b2"]["grain"] == [1, 0, 0] and e2["b4"]["grain"] == [-1, 0, 0])
        ctx.check("across independent from grain",
                  all(abs(sum(x * y for x, y in zip(v["grain"], v["across"]))) < 1e-6 for v in e2.values()))
    finally:
        s.close()

    # 3. Interleaved sessions with identical IDs
    ia = array_ops + [_f_rect("hole", "b1", [10, 10, 18], [5, 5]), _push("cut", "hole", -18),
                      {"id": "hole_array", "type": "move", "targets": [], "cut": {"body": "b1", "op": "cut"},
                       "vector": [15, 0, 0], "copy": True, "count": 2}]
    ib = [_g_rect("r1", [0, 0, 0], [250, 100]),
          {"id": "p1", "type": "new_board", "target": {"rect": "r1"}, "distance": 18, "body": "b1"},
          {"id": "array", "type": "move", "targets": ["b1"], "vector": [0, 100, 0], "copy": True, "count": 2, "new_ids": ["b2", "b3"]},
          {"id": "paint", "type": "set_material", "targets": ["b1"], "material": "black-walnut"}]
    ia_fresh = {n: _fresh_combo(ctx, ia[:n]) for n in range(1, max(len(ia), len(ib)) + 1)}
    ib_fresh = {n: _fresh_combo(ctx, ib[:n]) for n in range(1, max(len(ia), len(ib)) + 1)}
    sa = Session(os.path.join(cmb_dir, "int_a.FCStd"), fresh=True)
    sb = Session(os.path.join(cmb_dir, "int_b.FCStd"), fresh=True)
    try:
        with ctx.affects("b1", "b2", "b3"):
            for n in range(1, max(len(ia), len(ib)) + 1):
                for sess, ops, fdict in ((sa, ia, ia_fresh), (sb, ib, ib_fresh)):
                    sess.sync(ops[:n])
                    ctx.check(f"interleaved {'A' if sess is sa else 'B'} prefix {n}", _combo_snapshot(sess) == fdict[n])
        for sess, ops, fdict in ((sa, ia, ia_fresh), (sb, ib, ib_fresh)):
            ctx.check("interleaved ops accepted", all(x["status"] == "ok" for x in sess.status()))
            expected = fdict[len(ops)]
            sess.save()
            sp = sess.path
            sess.close()
            reopened = Session(sp)
            try:
                ctx.check("interleaved reopen", _combo_snapshot(reopened) == expected)
            finally:
                reopened.close()
    finally:
        for sess in (sa, sb):
            if sess.doc and sess.doc.Name in App.listDocuments():
                sess.close()

    # 4. Rejected grouping leaves valid group untouched
    for group_mirror in (False, True):
        gbase = base + [dict(mirror_g, targets=["b1"])] if group_mirror else array_ops + [{"id": "assembly", "type": "make_assembly", "targets": ["b1", "b2", "b3"], "new_id": "a1"}]
        gbase_snap = _fresh_combo(ctx, gbase)
        bad = {"id": "bad_group", "type": "make_assembly", "targets": ["b1"], "new_id": "bad"}
        dep = {"id": "dependent", "type": "move", "targets": ["bad"], "vector": [0, 0, 50]}
        s = Session(None)
        try:
            s.sync(gbase + [bad, dep])
            ctx.check(f"rejection statuses {group_mirror}", [x["status"] for x in s.status()[-2:]] == ["failed", "failed"])
            ctx.check(f"rejected grouping leaves valid group {group_mirror}", _combo_snapshot(s) == gbase_snap)
            s.sync(gbase)
            ctx.check(f"after rejected ops pruned {group_mirror}", _combo_snapshot(s) == gbase_snap)
        finally:
            s.close()
        with ctx.affects("b1", "b2", "b3", "b4"):
            _persisted(ctx, f"rejection_{group_mirror}", os.path.join(cmb_dir, f"rejection_{group_mirror}.FCStd"),
                       gbase).close()


def _run_cut_ties(ctx):
    # 1. Boss start plane, shallower/deeper, push floor up detach & undo
    s = Session(None)
    try:
        ops = [
            _g_rect("r0", [0, 0, 0], [300, 200]),
            {"id": "p0", "type": "new_board", "target": {"rect": "r0"}, "distance": 20, "body": "b1"},
            _f_rect("ra", "b1", [20, 20, 20], [100, 100]), _push("pa", "ra", -6),
            _f_rect("rboss", "b1", [160, 70, 20], [100, 60], corner=[-60, -30]), _push("pboss", "rboss", 6),
            _f_rect("rb", "b1", [110, 50, 26], [60, 40]),
            _push("pb", "rb", -3, to_face={"normal": [0, 0, 1], "point": [115, 70, 14]}),
        ]
        s.sync(ops)
        ea, eb = _cutter(s.doc, "pa"), _cutter(s.doc, "pb")
        ctx.check("boss start plane: accepted and tied to A",
                  all(e["status"] == "ok" for e in s.status()) and eb is not None and eb.SSTiedTo == "pa" and bool(_expr_of(eb)))
        ctx.check("boss start plane: expression drives depth (12 mm, ignoring op distance -3)", abs(_len_val(eb) - 12.0) < 1e-4)
        s.sync(ops + [_prop_len("ea10", "b1", ea, "10mm")])
        ctx.check("boss start plane: A=10 -> B=16", abs(_len_val(eb) - 16.0) < 1e-4)
        s.sync(ops + [_prop_len("ea4", "b1", ea, "4mm")])
        ctx.check("boss start plane: A=4 (shallower) -> B=10", abs(_len_val(eb) - 10.0) < 1e-4)
        s.sync(ops)
        s.sync(ops + [{"id": "pup", "type": "push_pull",
                       "target": {"face": face("b1", [0, 0, 1], [150, 70, 14])}, "distance": 2}])
        ctx.check("push floor up detaches tie and keeps LengthFwd 12",
                  s.status()[-1]["status"] == "ok" and not _expr_of(eb) and eb.SSTiedTo == "" and abs(_len_val(eb) - 12.0) < 1e-4)
        s.sync(ops)
        ctx.check("undo push floor up restores tie", bool(_expr_of(eb)) and eb.SSTiedTo == "pa")
    finally:
        s.close()

    # 2. +Z from bottom face & +X vertical cut ties + wrong normal
    s = Session(None)
    try:
        ops = [
            _g_rect("r0", [0, 0, 0], [200, 200]),
            {"id": "p0", "type": "new_board", "target": {"rect": "r0"}, "distance": 30, "body": "b1"},
            _f_rect("rza", "b1", [20, 100, 0], [80, 80], normal=(0, 0, -1)), _push("pza", "rza", -6),
            _f_rect("rzboss", "b1", [140, 60, 0], [80, 60], normal=(0, 0, -1), corner=[-60, -30]), _push("pzboss", "rzboss", 4),
            _f_rect("rzb", "b1", [90, 80, -4], [50, 40], normal=(0, 0, -1)),
            _push("pzb", "rzb", -10, to_face={"normal": [0, 0, -1], "point": [95, 60, 6]}),
            _f_rect("rxa", "b1", [0, 160, 5], [40, 20], normal=(-1, 0, 0)), _push("pxa", "rxa", -6),
            _f_rect("rxb", "b1", [0, 180, 5], [40, 20], normal=(-1, 0, 0)),
            _push("pxb", "rxb", -6, to_face={"normal": [-1, 0, 0], "point": [6, 150, 15]}),
        ]
        s.sync(ops)
        eza, ezb = _cutter(s.doc, "pza"), _cutter(s.doc, "pzb")
        exa, exb = _cutter(s.doc, "pxa"), _cutter(s.doc, "pxb")
        ctx.check("+Z cut tie: tied and depth 10 from z=-4 boss",
                  all(e["status"] == "ok" for e in s.status()) and ezb is not None and ezb.SSTiedTo == "pza" and abs(_len_val(ezb) - 10.0) < 1e-4)
        ctx.check("+X vertical cut tie: tied and depth 6",
                  exb is not None and exb.SSTiedTo == "pxa" and abs(_len_val(exb) - 6.0) < 1e-4)
        s.sync(ops + [_prop_len("eza9", "b1", eza, "9mm"), _prop_len("exa11", "b1", exa, "11mm")])
        ctx.check("+Z and +X ties follow deeper floor edits",
                  abs(_len_val(ezb) - 13.0) < 1e-4 and abs(_len_val(exb) - 11.0) < 1e-4)
        s.sync(ops + [_f_rect("rbadn", "b1", [20, 180, 0], [30, 30], normal=(0, 0, -1)),
                      _push("pbadn", "rbadn", -6, to_face={"normal": [0, 0, 1], "point": [50, 50, 6]})])
        ebadn = _cutter(s.doc, "pbadn")
        ctx.check("wrong to_face normal makes plain untied cut",
                  s.status()[-1]["status"] == "ok" and ebadn is not None and ebadn.SSTiedTo == "" and not _expr_of(ebadn))
    finally:
        s.close()

    # 3. Linked component instances & mirrored board + detach on mirrored copy
    s = Session(None)
    try:
        ops = [
            _g_rect("r0", [0, 0, 0], [200, 100]),
            {"id": "p0", "type": "new_board", "target": {"rect": "r0"}, "distance": 20, "body": "b1"},
            {"id": "c1", "type": "make_component", "body": "b1", "name": "Panel"},
            {"id": "cp1", "type": "move", "targets": ["b1"], "vector": [0, 0, 100], "copy": True, "new_ids": ["b2"]},
            {"id": "m1", "type": "mirror", "targets": ["b1"], "plane": {"point": [250, 0, 0], "normal": [1, 0, 0]}, "new_ids": ["b3"]},
            _f_rect("ra", "b1", [20, 20, 20], [80, 60]), _push("pa", "ra", -6),
            _f_rect("rb", "b2", [130, 50, 120], [80, 40], corner=[-60, -20]),
            _push("pb", "rb", -6, to_face={"normal": [0, 0, 1], "point": [85, 50, 114]}),
            _f_rect("rc", "b3", [330, 40, 20], [50, 30]),
            _push("pc", "rc", -6, to_face={"normal": [0, 0, 1], "point": [365, 55, 14]}),
        ]
        with ctx.affects("b1", "b2", "b3"):
            s.sync(ops)
            ea, eb, ec = _cutter(s.doc, "pa"), _cutter(s.doc, "pb"), _cutter(s.doc, "pc")
            ctx.check("linked instance and mirror: B tied to A, C tied to B",
                      all(e["status"] == "ok" for e in s.status()) and eb is not None and ec is not None
                      and eb.SSTiedTo == "pa" and ec.SSTiedTo == "pb")
            s.sync(ops + [_prop_len("ea10", "b1", ea, "10mm")])
            vols = {bid: s.model.world_shape(s.model.body(bid)).Volume for bid in ("b1", "b2", "b3")}
            ctx.check("linked instance and mirror: A=10 updates B, C, and all three boards match",
                      abs(_len_val(eb) - 10.0) < 1e-4 and abs(_len_val(ec) - 10.0) < 1e-4
                      and abs(vols["b1"] - vols["b2"]) < 0.1 and abs(vols["b1"] - vols["b3"]) < 0.1)
            s.sync(ops)
            s.sync(ops + [{"id": "det_c", "type": "push_pull",
                           "target": {"face": face("b3", [0, 0, 1], [340, 55, 14])}, "distance": -2}])
            ctx.check("detach on mirrored copy clears C's tie",
                      s.status()[-1]["status"] == "ok" and ec.SSTiedTo == "" and not _expr_of(ec))
    finally:
        s.close()

    # 4. Arrayed cutter, SSThrough, Group-order, LengthRev exclusion, region push, invalid to_face
    s = Session(None)
    try:
        ops = [
            _g_rect("r0", [0, 0, 0], [400, 200]),
            {"id": "p0", "type": "new_board", "target": {"rect": "r0"}, "distance": 20, "body": "b1"},
            _f_rect("ra", "b1", [20, 20, 20], [40, 40]), _push("pa", "ra", -6),
            {"id": "arr_a", "type": "move", "targets": [], "cut": {"body": "b1", "op": "pa"},
             "vector": [80, 0, 0], "copy": True, "count": 1},
            {"id": "cb", "type": "circle", "plane": {"on": face("b1", [0, 0, 1], [145, 40, 20])}, "radius": 20},
            _push("pb", "cb", -6, to_face={"normal": [0, 0, 1], "point": [135, 40, 14]}),
            _f_rect("rthr", "b1", [200, 20, 20], [40, 40]), _push("pthr", "rthr", -20, through=True),
            _f_rect("rnt", "b1", [260, 40, 20], [40, 40], corner=[-30, -20]),
            _push("pnt", "rnt", -10, to_face={"normal": [0, 0, 1], "point": [235, 40, -1]}),
            _f_rect("ra1", "b1", [20, 110, 20], [60, 60]), _push("pa1", "ra1", -6),
            _f_rect("ra2", "b1", [100, 140, 20], [60, 60], corner=[-50, -30]), _push("pa2", "ra2", -6),
            _f_rect("rovl", "b1", [115, 150, 20], [60, 40], corner=[-55, -20]),
            _push("povl", "rovl", -6, to_face={"normal": [0, 0, 1], "point": [65, 140, 14]}),
        ]
        s.sync(ops)
        ea, eb, ent, eovl = _cutter(s.doc, "pa"), _cutter(s.doc, "pb"), _cutter(s.doc, "pnt"), _cutter(s.doc, "povl")
        ctx.check("arrayed pocket + circular tied pocket: tied to array's Base extrusion",
                  all(e["status"] == "ok" for e in s.status()) and eb is not None and eb.SSTiedTo == "pa" and bool(_expr_of(eb)))
        s.sync(ops + [_prop_len("ea9", "b1", ea, "9mm")])
        ctx.check("arrayed pocket: A=9 takes circular pocket B to 9", abs(_len_val(eb) - 9.0) < 1e-4)
        ctx.check("SSThrough cutter is never tied to", ent is not None and ent.SSTiedTo == "" and not _expr_of(ent))
        ctx.check("overlapping cutters tie to first in Group order (pa1)", eovl is not None and eovl.SSTiedTo == "pa1")

        s.sync(ops)
        ea1 = _cutter(s.doc, "pa1")
        s.sync(ops + [
            ({"id": "lrev", "type": "property_edit", "body": "b1", "object": ea1.Name,
              "property": "Type", "value": "ThroughAll", "mode": "value"}
             if ea1.TypeId == "PartDesign::Pocket" else
             {"id": "lrev", "type": "property_edit", "body": "b1", "object": ea1.Name,
              "property": "LengthRev", "value": "1mm", "mode": "expression"}),
            _f_rect("rovl2", "b1", [130, 140, 20], [80, 20], corner=[-70, -10]),
            _push("povl2", "rovl2", -6, to_face={"normal": [0, 0, 1], "point": [65, 140, 14]}),
        ])
        eovl2 = _cutter(s.doc, "povl2")
        ctx.check("cutter with LengthRev expression is skipped (ties to pa2 instead of pa1)",
                  eovl2 is not None and eovl2.SSTiedTo == "pa2")

        # Region push on tied floor keeps B tied, and invalid to_face placements reject
        s.sync(ops)
        s.sync(ops + [
            {"id": "l1", "type": "line", "plane": {"on": face("b1", [0, 0, 1], [90, 130, 14])}, "end": [90, 170, 14]},
            {"id": "preg", "type": "push_pull",
             "target": {"face": face("b1", [0, 0, 1], [105, 150, 14]),
                        "region": {"outline": [[90, 130, 14], [120, 130, 14], [120, 170, 14], [90, 170, 14]],
                                   "holes": [], "normal": [0, 0, 1], "lines": ["l1"]}},
             "distance": -2},
        ])
        ctx.check("region push on tied floor keeps B tied",
                  all(e["status"] == "ok" for e in s.status()) and eovl.SSTiedTo == "pa1" and bool(_expr_of(eovl)))

        tf = {"normal": [0, 0, 1], "point": [50, 50, 14]}
        # A pull may end on a face since H600 (T334); with nothing on that plane it is a plain measurement.
        s.sync(ops + [_f_rect("rp", "b1", [10, 10, 20], [40, 40]), _push("pp", "rp", 10, to_face=tf)])
        ctx.check("to_face on a pull with no face there is a plain pull", s.status()[-1]["status"] == "ok", s.status()[-1])
        s.sync(ops + [_f_rect("rt", "b1", [10, 10, 20], [40, 40]), _push("pt", "rt", -20, through=True, to_face=tf)])
        last = s.status()[-1]
        ctx.check("reject to_face (with through=True)", last["status"] == "failed" and last.get("message") == "to_face is only for a pull or a blind cut")
        s.sync(ops + [{"id": "prs", "type": "resize_stock",
                       "target": {"face": face("b1", [1, 0, 0], [400, 50, 10])}, "distance": -10, "to_face": tf}])
        last = s.status()[-1]
        ctx.check("reject to_face (on resize_stock)", last["status"] == "failed" and "unknown field to_face" in last.get("message", ""))
    finally:
        s.close()


def run(ctx):
    root_dir = os.path.join(ctx.TESTDIR, "edit-composite")
    shutil.rmtree(root_dir, ignore_errors=True)
    os.makedirs(root_dir, exist_ok=True)
    _run_branch_ids(ctx)
    _run_generations(ctx, root_dir)
    _run_arrays(ctx, root_dir)
    _run_combos(ctx, root_dir)
    _run_cut_ties(ctx)

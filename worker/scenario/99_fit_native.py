"""T196: test_native.py's checks under their own names: the native feature tree, op by op and undo walks equal to
fresh builds, save/reopen, edits made in FreeCAD, rejections, mesh and view files, copies, arrays, groups,
materials and grain. The invariant checker is off: these steps change boards their ops don't name."""
import json
import math
import os
import random
import struct
import tempfile
import xml.etree.ElementTree as ET
import zipfile

import FreeCAD as App
from common import OpError, V
from export import write_glb
from session import Session
from test_native_common import (
    HOPS,
    OPS,
    V1,
    bodies_of,
    diff,
    face_rect,
    fresh,
    ground_rect,
    hole,
    push,
    statuses,
    vol,
)

requires = ()


def run(ctx):
    check = ctx.check
    tmp = tempfile.mkdtemp(prefix="fit-native-", dir=ctx.TESTDIR)
    model_path = os.path.join(tmp, "model.FCStd")
    with ctx.not_checking():
        # ---------- A. the whole log, fresh ----------
        s = Session(model_path, fresh=True)
        s.sync(OPS)
        ref_bodies, ref_status = bodies_of(s), statuses(s)
        st = dict(ref_status)
        check("all ops ok except the miss", [k for k, v in ref_status if v != "ok"] == ["p6"], ref_status)
        b = ref_bodies
        check("notch on instance + bump on mirrored copy land on the shared definition",
              b["b1"][0] == b["b2"][0] == b["b3"][0] == 100000 - 2000 + 1500, (b["b1"][0], b["b2"][0], b["b3"][0]))
        check("mirrored copy sits across the plane", b["b3"][1][0] == 200 and b["b3"][1][3] == 300, b["b3"][1])
        check("flipped board moved", b["b2"][1][1] == 300 and b["b2"][1][4] == 350, b["b2"][1])
        check("material set through a mirror reaches the component", b["b1"][2] == b["b2"][2] == "white oak", b)
        check("copies of a board are linked (A22c): a cut on b4 shows on its copy b6",
              b["b4"][0] == b["b6"][0] == 75000 - 1000 + 30 * 30 * 12, (b["b4"][0], b["b6"][0]))
        check("overhanging merge on a copy adds the whole rectangle, on every copy", round(b["b5"][0]) == 75000 - 1000 + 30 * 30 * 12, b["b5"][0])
        types = {o.TypeId for o in s.doc.Objects}
        check("native feature tree", {"PartDesign::Body", "Sketcher::SketchObject", "PartDesign::Pad", "PartDesign::Pocket",
                                      "App::Link", "Part::Mirroring", "PartDesign::LinearPattern"} <= types and "Part::Feature" not in types, types)
        check("one FreeCAD undo step per ok op", s.doc.UndoCount == sum(1 for _, v in ref_status if v == "ok"),
              (s.doc.UndoCount, len(ref_status)))

        if os.environ.get("ORACLE"):
            old = {x["id"]: x for x in json.load(open(os.path.join(os.environ["ORACLE"], "bodies.json")))}
            bad = [k for k in old if k not in b or abs(old[k]["volume_mm3"] - b[k][0]) > 0.1
                   or any(abs(x - y) > 1e-3 for x, y in zip(old[k]["world_bbox"], b[k][1]))
                   or old[k]["component"] != b[k][3] or (old[k]["material"] or "") != b[k][2]]
            check("matches the v0.1 replay worker on every board", not bad and sorted(old) == sorted(b), bad)
        s.close()

        # ---------- B. op by op == fresh ----------
        s = Session(None)
        for k in range(1, len(OPS) + 1):
            s.sync(OPS[:k])
        check("op by op == all at once", bodies_of(s) == ref_bodies and statuses(s) == ref_status, diff(bodies_of(s), ref_bodies))

        # ---------- C. random undo / amend walk ----------
        rng = random.Random(7)
        cur = list(OPS)
        ok_all = True
        hows = set()
        built = {json.dumps(OPS): (ref_bodies, ref_status)}  # a walk revisits op lists: build each fresh once
        for step in range(25):
            r = rng.random()
            if r < 0.5:
                cur = list(OPS[:rng.randint(0, len(OPS))])          # undo back some way, or redo forward
            elif r < 0.8 and cur:
                i = max(i for i, o in enumerate(cur) if o["type"] in ("push_pull", "move")) if any(
                    o["type"] in ("push_pull", "move") for o in cur) else None
                if i is not None:                                   # amend: retype the last distance / vector
                    o = json.loads(json.dumps(cur[i]))
                    if o["type"] == "push_pull":
                        o["distance"] = o["distance"] * rng.choice([0.5, 1.5, 2])
                    else:
                        o["vector"] = [v * rng.choice([0.5, 2]) for v in o["vector"]]
                    cur = cur[:i] + [o] + cur[i + 1:]
            else:
                cur = list(OPS)
            how, _ = s.sync(cur)
            hows.add(how.split(",")[0].split(" ")[0])
            key = json.dumps(cur)
            if key not in built:
                built[key] = fresh(cur)
            fb, fs = built[key]
            if bodies_of(s) != fb or statuses(s) != fs:
                ok_all = False
                print("   walk step", step, how, diff(bodies_of(s), fb), flush=True)
                break
        check("25-step undo/amend walk always equals a fresh build", ok_all)
        check("walk used FreeCAD undo, not rebuilds", "undid" in hows and "rebuilt" not in hows, hows)
        s.close()

        # ---------- D. autosave, reopen, undo past the session start ----------
        s = Session(model_path, fresh=True)
        s.sync(OPS)
        n_undo = s.doc.UndoCount
        s.save(tmp)
        check("saving doesn't touch the undo history", s.doc.UndoCount == n_undo, (s.doc.UndoCount, n_undo))
        rev = s.rev
        s.close()
        s = Session(model_path)
        check("reopen adopts the journal (failed ops dropped)",
              [e["op"]["id"] for e in s.applied] == [o["id"] for o in OPS if o["id"] != "p6"], [e["id"] for e in s.applied])
        check("reopen: same revision, no outside edits", s.rev == rev and not s.external and s.undo_floor == 0,
              (s.rev, rev, s.external, s.undo_floor))
        check("reopened document == built one", bodies_of(s) == ref_bodies, diff(bodies_of(s), ref_bodies))
        adopted = [e["op"] for e in s.applied]
        how, _ = s.sync(adopted + [ground_rect("r9", [0, 900, 0], [40, 40]), push("p9", "r9", 10, "b9")])
        check("new ops after reopen apply as transactions", how.startswith("undid 0") and "b9" in bodies_of(s), how)
        how, _ = s.sync(adopted)
        check("undo of this session's ops uses FreeCAD undo", how.startswith("undid 2"), how)
        how, _ = s.sync(adopted[:4])
        check("undo past the session start rebuilds from the journal", how == "rebuilt" and bodies_of(s) == fresh(adopted[:4])[0],
              how)
        s.sync(adopted)
        s.save(tmp)
        s.close()

        # ---------- E. an edit made in FreeCAD ----------
        d = App.openDocument(model_path)
        ext = [o for o in d.Objects if getattr(o, "SSOp", "") == "p1" and o.TypeId in ("PartDesign::Pad", "Part::Extrusion")][0]
        if ext.TypeId == "PartDesign::Pad":
            ext.Length = 40                  # the shelf is now 40 thick, edited in FreeCAD
        else:
            ext.LengthFwd = 40
        d.recompute()
        d.save()
        App.closeDocument(d.Name)
        s = Session(model_path)
        b = bodies_of(s)
        check("FreeCAD's edit shows on reopen, on every instance and mirror",
              b["b1"][1][5] == 40 and b["b2"][1][5] == 40 and b["b3"][1][5] == 40, (b["b1"][1], b["b3"][1]))
        check("reopen notices the outside edit", s.external and s.undo_floor == len(s.applied), (s.external, s.undo_floor))
        try:
            s.sync(adopted[:-2])
            refused = False
        except OpError:
            refused = True
        check("won't undo past an outside edit (no silent loss; merge is stage 2)", refused)
        how, _ = s.sync(adopted + [ground_rect("r9", [0, 900, 0], [40, 40]), push("p9", "r9", 10, "b9")])
        b = bodies_of(s)
        check("new work on top keeps FreeCAD's edit", "b9" in b and b["b1"][1][5] == 40, how)
        s.save(tmp)
        s.close()
        s = Session(model_path)
        check("after our save the file is ours again", not s.external and bodies_of(s)["b1"][1][5] == 40)
        s.close()

        # ---------- F. mirrors of a component instance that sits away from its definition ----------
        # Released FreeCAD 1.1 mirrors an App::Link without its placement, so instances are mirrored through a compound.
        MOPS = [
            ground_rect("r1", [0, 0, 0], [100, 50]), push("p1", "r1", 20, "b1"),
            {"id": "c1", "type": "make_component", "body": "b1", "name": "Shelf"},
            {"id": "mv1", "type": "move", "targets": ["b1"], "vector": [0, 200, 0], "copy": True, "new_ids": ["b2"]},
            {"id": "m1", "type": "mirror", "targets": ["b2"], "plane": {"point": [150, 0, 0], "normal": [1, 0, 0]},
             "new_ids": ["b3"]},
        ]
        s = Session(None)
        s.sync(MOPS)
        b = bodies_of(s)
        check("mirrored copy of a moved instance sits across the plane", b["b3"][1] == (200, 200, 0, 300, 250, 20), b["b3"][1])
        more = MOPS + [{"id": "mv2", "type": "move", "targets": ["b2"], "vector": [0, 100, 30]}]
        s.sync(more)
        b = bodies_of(s)
        check("the mirrored copy follows when its instance moves",
              b["b2"][1] == (0, 300, 30, 100, 350, 50) and b["b3"][1] == (200, 300, 30, 300, 350, 50), (b["b2"][1], b["b3"][1]))
        more = more + [face_rect("r2", "b3", [280, 310, 50], [10, 10]), push("p2", "r2", 15),
                       {"id": "m2", "type": "mirror", "targets": ["b3"], "plane": {"point": [0, 400, 0], "normal": [0, 1, 0]},
                        "new_ids": ["b4"]}]
        s.sync(more)
        b = bodies_of(s)
        check("a bump drawn on it lands on the shared definition",
              statuses(s)[-2:] == [("p2", "ok"), ("m2", "ok")] and all(b[k][0] == 101500 for k in ("b1", "b2", "b3", "b4"))
              and b["b1"][1][5] == 35 and b["b3"][1][5] == 65, (statuses(s)[-3:], b["b1"], b["b3"]))
        check("a mirror of that mirror lands across its plane", b["b4"][1] == (200, 450, 30, 300, 500, 65), b["b4"][1])
        how, _ = s.sync(MOPS)
        check("undo brings the mirrored copy back", how.startswith("undid") and bodies_of(s)["b3"][1] == (200, 200, 0, 300, 250, 20),
              (how, bodies_of(s)["b3"][1]))
        s.close()

        # ---------- G. rejections (I08) leave nothing behind ----------
        GOPS = [ground_rect("r1", [0, 0, 0], [100, 50]), push("p1", "r1", 20, "b1")]
        REJECTS = [
            ("cut that misses the board", [{"id": "rg1", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1],
                                           "point": [10, 10, 20]}}, "corner": [300, 0], "size": [20, 20]},
                                           push("pg1", "rg1", -5)], "doesn't reach"),
            ("cut through the whole board", [{"id": "rg2", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1],
                                             "point": [10, 10, 20]}}, "corner": [-20, -20], "size": [200, 100]},
                                             push("pg2", "rg2", -30)], "whole body"),
            ("merge that doesn't touch the board", [{"id": "rg3", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1],
                                                    "point": [10, 10, 20]}}, "corner": [300, 0], "size": [20, 20]},
                                                    push("pg3", "rg3", 5)], "doesn't touch"),
        ]
        s = Session(None)
        s.sync(GOPS)
        ref = bodies_of(s)
        n_undo = s.doc.UndoCount
        for name, extra, words in REJECTS:
            s.sync(GOPS + extra)
            st = s.status()[-1]
            check(f"rejected: {name}", st["status"] == "failed" and words in st.get("message", ""), st)
            check(f"rejected: {name} leaves the board and undo history as they were",
                  bodies_of(s) == ref and s.doc.UndoCount == n_undo + 1, (bodies_of(s), s.doc.UndoCount))   # +1: the rect
            s.sync(GOPS)
        s.close()

        # (H. runs of cuts and merges: worker/test_runs.py, run beside this one, T49)

        # ---------- I. undoing past FreeCAD's 20-step history rebuilds, one Ctrl+Z at a time ----------
        IOPS = [ground_rect("r1", [0, 0, 0], [600, 300]), push("p1", "r1", 18, "b1")]
        for k in range(11):  # enough ops to undo past 20 steps and once more
            IOPS += hole(k, 30 + (k % 6) * 90, 30 + (k // 6) * 120)
        s = Session(None)
        s.sync(IOPS)
        hows, vols_ok = [], True
        for n in range(len(IOPS) - 1, 1, -1):
            how, _ = s.sync(IOPS[:n])
            hows.append(how)
            holes_left = sum(1 for o in IOPS[:n] if o["type"] == "push_pull")
            vols_ok &= vol(s) == V1 - holes_left * 7200
        check("FreeCAD keeps 20 undo steps; the 21st Ctrl+Z in a row rebuilds, then undo works again",
              hows[:20] == ["undid 1, applied 0"] * 20 and hows[20] == "rebuilt" and all(h.startswith("undid 1") for h in hows[21:]), hows)
        check("the model is right after every one of those undos", vols_ok)
        s.close()

        # ---------- J. a cut to the opposite face stays through when the board changes in FreeCAD (I24) ----------
        JOPS = [ground_rect("r1", [0, 0, 0], [300, 200]), push("p1", "r1", 18, "b1"),
                face_rect("rj1", "b1", [50, 50, 18], [20, 20]), dict(push("pj1", "rj1", -18), through=True),
                face_rect("rj2", "b1", [150, 50, 18], [20, 20]), push("pj2", "rj2", -10)]
        jpath = os.path.join(tmp, "through.FCStd")
        if os.path.exists(jpath):
            os.remove(jpath)
        s = Session(jpath, fresh=True)
        s.sync(JOPS)
        check("through-hole and a 10 mm blind hole", vol(s) == 300 * 200 * 18 - 7200 - 4000, vol(s))
        s.export(tmp)
        thru = [c for c in json.load(open(os.path.join(tmp, "bodies.json")))[0]["cuts"] if c["op"] == "pj1"][0]
        check("the through-hole's outline stays inside the board", thru["lo"][2] >= -1e-6 and thru["hi"][2] <= 18 + 1e-6, thru)
        s.save(tmp)
        s.close()


        def set_thickness(t):
            d = App.openDocument(jpath)
            feat = [o for o in d.Objects if o.TypeId in ("PartDesign::Pad", "Part::Extrusion") and getattr(o, "SSOp", "") == "p1"][0]
            if feat.TypeId == "PartDesign::Pad":
                feat.Length = t
            else:
                feat.LengthFwd = t
            d.recompute()
            d.save()
            App.closeDocument(d.Name)


        set_thickness(30)
        s = Session(jpath)
        check("board made 30 mm thick in FreeCAD: the through-hole still goes through (the blind one doesn't)",
              vol(s) == 300 * 200 * 30 - 20 * 20 * 30 - 4000, vol(s))
        s.close()
        set_thickness(12)
        s = Session(jpath)
        check("...and at 12 mm thick, still through (the blind one, drawn at 18 mm, now only reaches 8..12 mm)",
              vol(s) == 300 * 200 * 12 - 20 * 20 * 12 - 20 * 20 * 4, vol(s))
        s.close()

        # ---------- K. one mesh file per board, rewritten only when that board changes (T3) ----------
        kdir = os.path.join(tmp, "meshes_test")
        KOPS = [ground_rect("r1", [0, 0, 0], [300, 200]), push("p1", "r1", 18, "b1"),
                ground_rect("r2", [400, 0, 0], [100, 100]), push("p2", "r2", 30, "b2")]
        s = Session(None)
        s.sync(KOPS)
        s.export(kdir)
        first = {b["id"]: b["mesh"] for b in json.load(open(os.path.join(kdir, "bodies.json")))}
        files0 = sorted(os.listdir(os.path.join(kdir, "meshes")))
        check("a mesh file per board", sorted(first.values()) == files0 and len(files0) == 2, (first, files0))
        s.sync(KOPS + hole("k", 50, 50))
        s.export(kdir)
        second = {b["id"]: b["mesh"] for b in json.load(open(os.path.join(kdir, "bodies.json")))}
        files1 = sorted(os.listdir(os.path.join(kdir, "meshes")))
        check("a hole in b1 rewrites b1's file only, and the old one is gone",
              second["b2"] == first["b2"] and second["b1"] != first["b1"] and files1 == sorted(second.values()), (first, second, files1))
        def mesh_arrays(name):
            """A board's mesh file as [(Godot type, values)]: four vector arrays, then the face and edge runs (T282)."""
            raw, out, off = open(os.path.join(kdir, "meshes", name), "rb").read(), [], 0
            while off < len(raw):
                t, n = struct.unpack_from("<II", raw, off)
                size = 12 if t == 36 else 4
                out.append((t, struct.unpack_from(f"<{n * size // 4}{'f' if t == 36 else 'i'}", raw, off + 8)))
                off += 8 + n * size
            return out, off == len(raw)


        arrays, whole = mesh_arrays(second["b1"])
        kinds = [t for t, _ in arrays]
        counts = [len(v) // 3 if t == 36 else len(v) for t, v in arrays]
        check("the file is four Godot vector arrays (triangles, normals, edges in pairs, corners) and two int arrays",
              whole and kinds == [36] * 4 + [30] * 2 and counts[0] == counts[1] and counts[0] % 3 == 0
              and counts[2] == 2 * 24 and counts[3] == 16, counts)        # a box (12 edges) + a through-hole (12)
        b1 = s.model.world_shape(s.model.body("b1"))
        check("the face runs count each FreeCAD face's triangles, in order, and add up to the mesh (T282)",
              len(arrays[4][1]) == len(b1.Faces) == 10 and sum(arrays[4][1]) == counts[0] // 3, arrays[4][1])
        check("the edge runs count each FreeCAD edge's segments, and add up to the edges (T282)",
              list(arrays[5][1]) == [1] * 24 and sum(arrays[5][1]) == counts[2] // 2, arrays[5][1])
        s.sync(KOPS + [{"id": "dr", "type": "hole", "face": {"body": "b1", "normal": [0, 0, 1], "point": [150, 100, 18]},
                        "center": [150, 100, 18], "diameter": 20, "depth_type": "through", "cut_type": "plain", "preset": ""}])
        s.export(kdir)
        third = {b["id"]: b["mesh"] for b in json.load(open(os.path.join(kdir, "bodies.json")))}
        arrays, whole = mesh_arrays(third["b1"])
        b1 = s.model.world_shape(s.model.body("b1"))
        wall = [i for i, f in enumerate(b1.Faces) if f.Surface.__class__.__name__ == "Cylinder"]
        rims = [i for i, e in enumerate(b1.Edges) if e.Curve.__class__.__name__ == "Circle"]
        check("a round hole: its wall is whole FreeCAD faces, each one run of many triangles (T282)",
              whole and wall and all(arrays[4][1][i] > 4 for i in wall) and sum(arrays[4][1]) == len(arrays[0][1]) // 9,
              (wall, list(arrays[4][1])))
        starts = [sum(arrays[4][1][:i]) for i in range(len(arrays[4][1]))]
        off_wall = []
        for i in wall:
            for t in range(starts[i], starts[i] + arrays[4][1][i]):
                xs = arrays[0][1][t * 9:t * 9 + 9]
                cx, cy = sum(xs[0::3]) / 3, sum(xs[1::3]) / 3
                off_wall.append(abs(math.hypot(cx - 150, cy - 100) - 10))
        check("a round hole: the wall's run is the wall's own triangles, so the runs follow FreeCAD's face order (T282)",
              off_wall and max(off_wall) < 0.15, max(off_wall or [None]))
        check("a round hole: each rim circle is one run of many segments (T282)",
              len(rims) >= 2 and all(arrays[5][1][i] > 4 for i in rims) and sum(arrays[5][1]) == len(arrays[2][1]) // 6,
              (rims, list(arrays[5][1])))
        s.close()

        # ---------- L. the saved file shows the right things when opened in FreeCAD (T29) ----------
        lpath = os.path.join(tmp, "shown.FCStd")
        if os.path.exists(lpath):
            os.remove(lpath)
        s = Session(lpath, fresh=True)
        s.sync(HOPS[:6])                      # a board with two holes: a Cut over the board's extrusion
        s.save(tmp)
        names = {o.Name: o.TypeId for o in s.doc.Objects}
        s.close()


        def gui_visibility(path):
            with zipfile.ZipFile(path) as z:
                g = ET.fromstring(z.read("GuiDocument.xml"))
            out = {}
            for vp in g.iter("ViewProvider"):
                for p in vp.iter("Property"):
                    if p.get("name") == "Visibility":
                        out[vp.get("name")] = p.find("Bool").get("value") == "true"
            return out, g


        vis, _ = gui_visibility(lpath)
        tips = [n for n, t in names.items() if t in ("PartDesign::Pocket", "Part::Cut")]
        steps = [n for n, t in names.items() if t in ("PartDesign::Pad", "Sketcher::SketchObject", "Part::Extrusion", "Part::Compound")]
        origins = [n for n, t in names.items() if t in ("App::Origin", "App::Line", "App::Plane")]
        check("saved file has FreeCAD's view part: the board's solid shown, its steps and axes hidden",
              set(vis) == set(names) and all(vis[n] for n in tips) and not any(vis[n] for n in steps + origins), (tips, steps, vis))
        # FreeCAD's own view settings survive the next Napkin save
        with zipfile.ZipFile(lpath) as z:
            entries = {n: z.read(n) for n in z.namelist()}
        g = ET.fromstring(entries["GuiDocument.xml"])
        for vp in g.iter("ViewProvider"):
            if vp.get("name") == tips[0]:
                props = vp.find("Properties")
                c = ET.SubElement(props, "Property", name="LineWidth", type="App::PropertyFloat", status="1")
                ET.SubElement(c, "Float", value="4.0")
        for old_cam in g.findall("Camera"):
            g.remove(old_cam)
        ET.SubElement(g, "Camera", settings="OrthographicCamera { height 123 }")
        entries["GuiDocument.xml"] = ET.tostring(g)
        with zipfile.ZipFile(lpath, "w", zipfile.ZIP_DEFLATED) as z:
            for n, b in entries.items():
                z.writestr(n, b)
        s = Session(lpath)
        s.sync([e["op"] for e in s.applied] + hole(50, 400, 100))
        s.save(tmp)
        s.close()
        vis2, g2 = gui_visibility(lpath)
        kept = [p for vp in g2.iter("ViewProvider") if vp.get("name") == tips[0] for p in vp.iter("Property") if p.get("name") == "LineWidth"]
        check("FreeCAD's own view settings (a line width, the camera) survive Napkin's next save",
              bool(kept) and g2.find("Camera") is not None and "123" in g2.find("Camera").get("settings") and vis2.get(tips[0]), (kept, vis2.get(tips[0])))

        def camera_frame(path):
            camera = gui_visibility(path)[1].find("Camera")
            settings = camera.get("settings") if camera is not None else ""
            fields = {key: values for key, *values in (line.split() for line in settings.splitlines() if line.strip())}
            required = {"position", "orientation", "focalDistance", "height"}
            if not settings.startswith("OrthographicCamera") or not required <= fields.keys():
                return None, 0, settings
            position = V(*map(float, fields["position"]))
            ax, ay, az, angle = map(float, fields["orientation"])
            back = App.Rotation(V(ax, ay, az), math.degrees(angle)).multVec(V(0, 0, 1))
            focus = position - back * float(fields["focalDistance"][0])
            return tuple(focus), float(fields["height"][0]), settings


        # the camera: a model with no camera of its own opens framed on its visible boards, isometric (H306)
        cpath = os.path.join(tmp, "framed.FCStd")
        if os.path.exists(cpath):
            os.remove(cpath)
        s = Session(cpath, fresh=True)
        s.sync([ground_rect("r1", [5000, 4000, 0], [100, 50]), push("p1", "r1", 20, "b1"),
                ground_rect("r2", [7000, 6000, 0], [100, 50]), push("p2", "r2", 20, "b2")])
        s.save(tmp)
        s.close()
        focus, height, settings = camera_frame(cpath)
        lo, hi = (5000, 4000, 0), (7100, 6050, 20)
        check("a new model's camera looks into the box of two far-off boards and takes in all of it",
              focus is not None and all(a <= f <= b for a, f, b in zip(lo, focus, hi))
              and height >= math.dist(lo, hi), settings)
        # saved again after the boards moved far away: Napkin's own camera is refitted, not kept (H306 return)
        s = Session(cpath)
        s.sync([e["op"] for e in s.applied] + [{"id": "mvf", "type": "move", "targets": ["b1", "b2"], "vector": [50000, 0, 0]}])
        s.save(tmp)
        focus, _, settings = camera_frame(cpath)
        check("after the model moves 50 m, the next save's camera frames the new place",
              focus is not None and 55000 <= focus[0] <= 57100, settings)

        base = [e["op"] for e in s.applied] + [{"id": "hide-b2", "type": "hide", "targets": ["b2"]}]
        s.sync(base + [{"id": "copy-b1", "type": "move", "targets": ["b1"], "vector": [0, 2000, 0],
                        "copy": True, "new_ids": ["b3"]}])
        undo = tuple(s.doc.UndoNames)
        s.save()  # neither GLB nor bodies.json is needed for the camera
        focus, height, settings = camera_frame(cpath)
        check("the camera includes the linked copy at its placement and excludes the hidden board",
              focus is not None and math.dist(focus, (55050, 5025, 10)) < 1
              and height >= math.dist((55000, 4000, 0), (55100, 6050, 20)), settings)
        same_undo = tuple(s.doc.UndoNames) == undo
        how, _ = s.sync(base)
        ids = sorted(o.BodyId for o in s.doc.Objects if getattr(o, "SSRole", "") == "body")
        check("fitting the saved camera leaves the linked copy's undo intact",
              same_undo and how == "undid 1, applied 0" and ids == ["b1", "b2"], (same_undo, how, ids))
        s.close()
        epath = os.path.join(tmp, "unframed.FCStd")
        if os.path.exists(epath):
            os.remove(epath)
        s = Session(epath, fresh=True)
        s.save(tmp)
        s.close()
        check("an empty model gets no camera (FreeCAD's default)", gui_visibility(epath)[1].find("Camera") is None)

        # ---------- M. linked copies, arrays, Make unique, Detach from array (T12: A22c, I25, I28, Q29) ----------
        def bx(sess, bid):
            return tuple(round(v, 3) for v in bodies_of(sess)[bid][1][:3])


        MO = [ground_rect("r1", [0, 0, 0], [100, 50]), push("p1", "r1", 18, "b1"),
              {"id": "mv1", "type": "move", "targets": ["b1"], "vector": [0, 100, 0], "copy": True, "new_ids": ["b2"]}]
        s = Session(None)
        s.sync(MO)
        check("a copy of a plain board: both become links to one definition",
              s.model.is_instance(s.model.body("b1")) and s.model.is_instance(s.model.body("b2"))
              and s.model.body("b1").LinkedObject is s.model.body("b2").LinkedObject)
        MO += [face_rect("rm1", "b2", [50, 125, 18], [20, 20]), push("pm1", "rm1", -18)]
        s.sync(MO)
        check("a hole drawn on the copy is in the original too", bodies_of(s)["b1"][0] == bodies_of(s)["b2"][0] == 100 * 50 * 18 - 20 * 20 * 18,
              (bodies_of(s)["b1"][0], bodies_of(s)["b2"][0]))
        MO += [{"id": "mv2", "type": "move", "targets": ["b1"], "vector": [150, 0, 0], "copy": True, "count": 3, "new_ids": ["b3", "b4", "b5"]},
               {"id": "mv3", "type": "move", "targets": ["b1"], "vector": [0, 0, 300], "copy": True, "count": 3, "divide": True,
                "new_ids": ["b6", "b7", "b8"]}]
        s.sync(MO)
        check("3x array at 150 mm and a /3 array over 300 mm", [bx(s, b)[0] for b in ("b3", "b4", "b5")] == [150, 300, 450]
              and [bx(s, b)[2] for b in ("b6", "b7", "b8")] == [100, 200, 300], [bx(s, b) for b in ("b3", "b4", "b5", "b6", "b7", "b8")])
        arr3 = [o for o in s.doc.Objects if getattr(o, "SSRole", "") == "array" and o.SSOp == "mv3"][0]
        arr3.Span = V(0, 0, 600)                          # as if edited in FreeCAD
        s.doc.recompute()
        check("the /3 array re-spreads when its span changes (I25)", [bx(s, b)[2] for b in ("b6", "b7", "b8")] == [200, 400, 600],
              [bx(s, b) for b in ("b6", "b7", "b8")])
        arr3.Span = V(0, 0, 300)
        s.doc.recompute()
        MO += [{"id": "mv4", "type": "move", "targets": ["b4"], "vector": [0, 0, 1000]}]
        s.sync(MO)
        check("moving one copy moves its whole row, original included", bx(s, "b4")[2] == 1000 and bx(s, "b1")[2] == 1000
              and bx(s, "b3")[2] == 1000 and bx(s, "b7")[2] == 1200, [bx(s, b) for b in ("b1", "b3", "b4", "b7")])
        MO += [{"id": "dt1", "type": "detach", "targets": ["b7"]}, {"id": "mu1", "type": "make_unique", "targets": ["b8"]}]
        s.sync(MO)
        arr3 = [o for o in s.doc.Objects if getattr(o, "SSRole", "") == "array" and o.SSOp == "mv3"][0]
        arr3.Span = V(0, 0, 900)
        s.doc.recompute()
        check("a detached copy stays put when the row changes; a unique one still follows it (Q29)",
              bx(s, "b7")[2] == 1200 and bx(s, "b8")[2] == 1900 and bx(s, "b6")[2] == 1300, [bx(s, b) for b in ("b6", "b7", "b8")])
        arr3.Span = V(0, 0, 300)
        s.doc.recompute()
        MO += [face_rect("rm2", "b1", [80, 10, 1018], [10, 10]), push("pm2", "rm2", -18)]
        s.sync(MO)
        check("after Make unique, editing the others leaves it alone (I28)",
              bodies_of(s)["b1"][0] == bodies_of(s)["b7"][0] == 100 * 50 * 18 - 500 * 18 and bodies_of(s)["b8"][0] == 100 * 50 * 18 - 400 * 18,
              (bodies_of(s)["b1"][0], bodies_of(s)["b7"][0], bodies_of(s)["b8"][0]))
        check("statuses all ok", all(st == "ok" for _, st in statuses(s)), [x for x in statuses(s) if x[1] != "ok"])
        s.export(os.path.join(tmp, "m_out"))
        fam = {e["id"]: e.get("family", "") for e in json.load(open(os.path.join(tmp, "m_out", "bodies.json")))}
        check("bodies.json says which boards are linked (family) for the viewport's tint", fam["b1"] == fam["b3"] != "" and fam["b8"] == "", fam)
        how, _ = s.sync(MO[:3])
        check("undo it all back to the first copy", how.startswith("undid") and len(bodies_of(s)) == 2, (how, sorted(bodies_of(s))))
        s.close()

        # ---------- N. assemblies (T20) ----------
        NO = [ground_rect("r1", [0, 0, 0], [100, 50]), push("p1", "r1", 18, "b1"),
              ground_rect("r2", [0, 100, 0], [100, 50]), push("p2", "r2", 18, "b2"),
              ground_rect("r3", [300, 0, 0], [100, 50]), push("p3", "r3", 18, "b3"),
              {"id": "as1", "type": "make_assembly", "targets": ["b1", "b2"], "new_id": "a1", "name": "Drawer"}]
        s = Session(None)
        s.sync(NO)
        a1 = s.model.assemblies().get("a1")
        check("two boards grouped into an assembly", a1 is not None and sorted(o.BodyId for o in a1.Group) == ["b1", "b2"],
              a1 and [o.Label for o in a1.Group])
        NO += [{"id": "mva", "type": "move", "targets": ["a1"], "vector": [0, 0, 200]}]
        s.sync(NO)
        check("moving the assembly moves both boards, not the third", bx(s, "b1")[2] == 200 and bx(s, "b2")[2] == 200 and bx(s, "b3")[2] == 0,
              [bx(s, b) for b in ("b1", "b2", "b3")])
        NO += [face_rect("rn1", "b1", [50, 25, 218], [20, 20]), push("pn1", "rn1", -18)]
        s.sync(NO)
        check("a hole drawn inside the moved assembly lands on its board", bodies_of(s)["b1"][0] == 100 * 50 * 18 - 20 * 20 * 18, bodies_of(s)["b1"][0])
        NO += [{"id": "mvc", "type": "move", "targets": ["b1"], "vector": [500, 0, 0], "copy": True, "count": 2, "new_ids": ["b4", "b5"]},
               {"id": "mvd", "type": "move", "targets": ["b5"], "vector": [0, 300, 0], "detach": True}]
        s.sync(NO)
        check("A55 inside an entered array, an off-axis move converts to Point link array",
              bx(s, "b5")[:2] == (1000, 300) and bx(s, "b4")[:2] == (500, 0)
              and s.model.is_point_row(s.model.row_slot(s.model.body("b5"))), [bx(s, b) for b in ("b4", "b5")])
        s.export(os.path.join(tmp, "n_out"))
        asm = {e["id"]: e.get("assembly", "") for e in json.load(open(os.path.join(tmp, "n_out", "bodies.json")))}
        check("bodies.json says which assembly each board is in (copies made of a member join it)",
              asm["b1"] == asm["b2"] == asm["b4"] == asm["b5"] == "a1" and asm["b3"] == "", asm)
        check("statuses all ok", all(st == "ok" for _, st in statuses(s)), [x for x in statuses(s) if x[1] != "ok"])
        how, _ = s.sync(NO[:6])
        check("undo back to before the assembly", how.startswith("undid") and not s.model.assemblies(), how)
        s.close()

        # ---------- O. mirror groups (T26, A11b) ----------
        NG = [ground_rect("r1", [0, 0, 0], [100, 50]), push("p1", "r1", 18, "b1"),
              {"id": "m1", "type": "mirror", "targets": ["b1"], "plane": {"point": [200, 0, 0], "normal": [1, 0, 0]},
               "new_ids": ["b2"], "group": "a1"}]
        s = Session(None)
        s.sync(NG)
        g = s.model.assemblies().get("a1")
        check("a mirrored copy and its original make a mirror group", g is not None and g.SSKind == "mirror"
              and sorted(o.BodyId for o in g.Group) == ["b1", "b2"], g and [o.Label for o in g.Group])
        check("the copy sits across the plane", bx(s, "b2")[:3] == (300, 0, 0), bx(s, "b2"))
        NG += [{"id": "mv1", "type": "move", "targets": ["b2"], "vector": [50, 20, 0]}]
        s.sync(NG)
        check("moving the copy moves the original the mirrored way (x reflected, y the same)",
              bx(s, "b1")[:2] == (-50, 20) and bx(s, "b2")[:2] == (350, 20), [bx(s, "b1"), bx(s, "b2")])
        NG += [{"id": "mv2", "type": "move", "targets": ["b1"], "vector": [10, 0, 0]}]
        s.sync(NG)
        check("moving the original: the copy reflects it", bx(s, "b1")[0] == -40 and bx(s, "b2")[0] == 340, [bx(s, "b1"), bx(s, "b2")])
        NG += [{"id": "mv3", "type": "move", "targets": ["a1"], "vector": [0, 0, 100]}]
        s.sync(NG)
        check("moving the group moves both and its plane", bx(s, "b1")[2] == 100 and bx(s, "b2")[2] == 100 and bx(s, "b2")[0] == 340,
              [bx(s, "b1"), bx(s, "b2")])
        NG += [{"id": "mv4", "type": "move", "targets": ["a1"], "vector": [100, 0, 0]}]
        s.sync(NG)
        check("moving the group sideways keeps the pair mirrored", bx(s, "b1")[0] == 60 and bx(s, "b2")[0] == 440, [bx(s, "b1"), bx(s, "b2")])
        NG += [{"id": "m2", "type": "mirror", "targets": ["b1"], "plane": {"point": [0, 0, 0], "normal": [1, 0, 0]}, "replace": True},
               {"id": "mv5", "type": "move", "targets": ["a1"], "vector": [0, 0, 100]}]
        s.sync(NG)
        check("a board flipped in place stays in its group, and moves with it", s.model.assembly_of(s.model.body("b1")) is g
              and bx(s, "b1")[2] == 200 and bx(s, "b2")[2] == 200, [bx(s, "b1"), bx(s, "b2")])
        NG += [{"id": "m3", "type": "mirror", "targets": ["b2"], "plane": {"point": [500, 0, 0], "normal": [0.7071068, 0.7071068, 0]},
                "new_ids": ["b4"]}]
        s.sync(NG)
        v2, v4 = bodies_of(s)["b2"][0], bodies_of(s).get("b4", [0])[0]
        check("a mirror across a sloped plane (a face at 45 degrees) keeps the volume", abs(v2 - v4) < 1e-3 and v4 > 0, [v2, v4])
        s.export(os.path.join(tmp, "o_out"))
        ent = {e["id"]: e for e in json.load(open(os.path.join(tmp, "o_out", "bodies.json")))}
        check("bodies.json gives the copy's mirror plane", ent["b2"]["mirror_plane"] and abs(ent["b2"]["mirror_plane"][0][0] - 300) < 1e-6,
              ent["b2"].get("mirror_plane"))
        check("statuses all ok", all(st == "ok" for _, st in statuses(s)), [x for x in statuses(s) if x[1] != "ok"])
        s.close()

        # ---------- P. materials and grain (T15, M03) ----------
        NP = [ground_rect("r1", [0, 0, 0], [600, 90]), push("p1", "r1", 19, "b1"),
              {"id": "sm1", "type": "set_material", "targets": ["b1"], "material": "white-oak"}]
        s = Session(None)
        s.sync(NP)
        tip = s.model.body("b1").Tip
        check("painting puts FreeCAD's White Oak card on the board's solid", tip.ShapeMaterial.Name == "White Oak", tip.ShapeMaterial.Name)
        NP += [face_rect("rp1", "b1", [300, 45, 19], [20, 20]), push("pp1", "rp1", -19)]
        s.sync(NP)
        tip2 = s.model.body("b1").Tip
        check("the material moves on to the new solid after a cut", tip2 is not tip and tip2.ShapeMaterial.Name == "White Oak",
              (tip2.Name, tip2.ShapeMaterial.Name))
        s.export(os.path.join(tmp, "p_out"))
        ent = {e["id"]: e for e in json.load(open(os.path.join(tmp, "p_out", "bodies.json")))}
        check("bodies.json: material, its colour, grain along the longest edge",
              ent["b1"]["material"] == "white-oak" and abs(ent["b1"]["color"][0] - 0.809) < 1e-6 and ent["b1"]["grain"] == [1, 0, 0],
              {k: ent["b1"][k] for k in ("material", "color", "grain")})
        lib = json.load(open(os.path.join(tmp, "p_out", "materials.json")))
        check("materials.json lists the 12 woods with face and end textures", len(lib) == 12 and all(
              os.path.exists(os.path.join(os.path.dirname(__file__), "..", "..", "materials", "textures", x[f])) for x in lib for f in ("texture", "end_texture")),
              [x["key"] for x in lib])
        NP += [{"id": "tg1", "type": "turn_grain", "targets": ["b1"]}]
        s.sync(NP)
        s.export(os.path.join(tmp, "p_out"))
        ent = {e["id"]: e for e in json.load(open(os.path.join(tmp, "p_out", "bodies.json")))}
        check("turning the grain puts it across the board (its middle edge)", ent["b1"]["grain"] == [0, 1, 0], ent["b1"]["grain"])
        NP += [{"id": "mvp", "type": "move", "targets": ["b1"], "vector": [0, 200, 0], "copy": True, "count": 1, "new_ids": ["b2"]},
               {"id": "sm2", "type": "set_material", "targets": ["b2"], "material": "black-walnut"}]
        s.sync(NP)
        s.export(os.path.join(tmp, "p_out"))
        ent = {e["id"]: e for e in json.load(open(os.path.join(tmp, "p_out", "bodies.json")))}
        check("painting a linked copy paints the family", ent["b1"]["material"] == ent["b2"]["material"] == "black-walnut",
              [ent["b1"]["material"], ent["b2"]["material"]])
        glb_path = os.path.join(tmp, "p_out", "model.glb")
        write_glb(s.model, glb_path)
        gj = json.loads(open(glb_path, "rb").read()[20:20 + struct.unpack("<I", open(glb_path, "rb").read()[12:16])[0]])
        wm = [mm for mm in gj["materials"] if mm.get("extras", {}).get("wood") == "Black Walnut"]
        check("model.glb (for Blender) carries the wood's textures and each board's grain",
              len(wm) == 1 and os.path.exists(wm[0]["extras"]["end_texture"]) and all("grain_zup" in nd["extras"] for nd in gj["nodes"]),
              [wm, [nd["extras"] for nd in gj["nodes"]]])
        check("statuses all ok", all(st == "ok" for _, st in statuses(s)), [x for x in statuses(s) if x[1] != "ok"])
        s.close()

        # ---------- Q. reopening a file saved with a drawing page (crashed FreeCAD 1.1.4: bus error) ----------
        qp = os.path.join(tmp, "q_drawing.FCStd")
        NQ = [ground_rect("r1", [0, 0, 0], [300, 90]), push("p1", "r1", 19, "b1")]
        s = Session(qp, fresh=True)
        s.sync(NQ)
        s.save()
        s.close()
        from export import add_drawing_page
        qd = App.openDocument(qp)
        add_drawing_page(qd, [o for o in qd.Objects if getattr(o, "SSRole", None) == "body"])
        qd.save()
        App.closeDocument(qd.Name)
        check("the fixture file has a FreeCAD TechDraw page", "TechDraw" in zipfile.ZipFile(qp).read("Document.xml").decode(), qp)
        s = Session(qp)
        check("it opens again (the page is kept with live updates off)",
              len(s.doc.findObjects("TechDraw::DrawPage")) == 1 and not s.doc.Drawing.KeepUpdated
              and "b1" in s.model.bodies(), qp)
        s.close()

        # ---------- R. rotated rectangle (H129, T84) ----------
        import plane_fit
        NR = [{"id": "r1", "type": "rect", "plane": {"origin": [10, 20, 0], "normal": [0, 0, 1]},
               "corner": [0, -50], "size": [100, 50], "x": [0.6, 0.8, 0]},
              push("p1", "r1", 19, "b1")]
        s = Session(None)
        s.sync(NR)
        r1_obj = s.model.rect_obj("r1")
        r1_verts = sorted((round(v.X, 3), round(v.Y, 3), round(v.Z, 3)) for v in r1_obj.Shape.transformed(s.model.body("b1").Placement.toMatrix()).Vertexes)  # in the world (A47)
        expected_verts = sorted([(50.0, -10.0, 0.0), (110.0, 70.0, 0.0), (70.0, 100.0, 0.0), (10.0, 20.0, 0.0)])
        check("rotated rect creates Part::Plane at rotated corners",
              r1_obj.TypeId in ("Part::Plane", "Sketcher::SketchObject") and r1_verts == expected_verts, (r1_obj.TypeId, r1_verts))
        rf = plane_fit.stock(s.model.body("b1"))
        check("extruded rotated rect produces rectangular stock",
              rf is not None and sorted(round(d, 3) for d in rf[3]) == [19.0, 50.0, 100.0], rf)
        for bad_x in ([0, 0, 0], [0, 0, 1]):
            raised = False
            try:
                s.model.op_rect({"id": "r_bad", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]},
                                 "corner": [0, 0], "size": [10, 10], "x": bad_x})
            except OpError:
                raised = True
            check(f"degenerate rect x={bad_x} raises OpError", raised)
        s.close()

"""H939 (T683, I174): Push/Pull along a chosen world axis on angled faces.

Covers:
- `axis_push_vertices`: all vertices and boolean solid differences vs independent `face.extrude(travel)` on a 45° face
  (both signs, joined Pad, separate attached Body, inward Pocket with guard material outside the slanted sweep where a
  projected/normal pocket would overcut, reversed normal, whole-face rotated stock sweep, compound angle, near-tangent,
  and clean rejections leaving zero history/geometry/file change).
- `axis_push_round_trip`: rotated Body, changed Length, changed support (both separate attachment and joined later_steps),
  save/reload, undo/redo across sessions, old files without `direction`, `come_back` without flattening, and mirror flip.

  freecadcmd worker/test_axis_push.py        (TESTDIR=<folder> for its files)"""
import math
import os
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_native_common import R, check
import FreeCAD as App
import Part
from session import Session
from project_files import _same_solid
from test_freecad_edits import body_of, edit_in_freecad

V = App.Vector
S2 = math.sqrt(0.5)

tmp = os.environ.get("TESTDIR")
if tmp is None:
    scratch = Path(__file__).resolve().parents[1] / "scratch"
    scratch.mkdir(exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="napkin-axis-push-", dir=scratch)
    (Path(tmp) / ".metadata_never_index").touch()
os.makedirs(tmp, exist_ok=True)


def _solid_mismatch(a, b):
    return a.cut(b).Volume + b.cut(a).Volume


def _verts_match(a, b, tol=1e-3):
    va = [v.Point for v in a.Vertexes]
    vb = [v.Point for v in b.Vertexes]
    if len(va) != len(vb):
        return False, f"vertex count {len(va)} != {len(vb)}"
    for p in va:
        if min((p - q).Length for q in vb) > tol:
            return False, f"missing vertex {p}"
    for q in vb:
        if min((p - q).Length for p in va) > tol:
            return False, f"extra vertex {q}"
    return True, ""


def _make_diagonal_block_ops():
    """Upright 45°-rotated rectangular block (80 x 40 x 30 mm) with its +Y_local face facing (+S2, +S2, 0)."""
    # Rect on ground with x along (S2, -S2, 0), so y = n x x = (S2, S2, 0).
    # Origin at (-40*S2 - 20*S2, 40*S2 - 20*S2, 0) puts centre near (0, 0, 15).
    xdir = [S2, -S2, 0.0]
    ydir = [S2, S2, 0.0]
    origin = [-40 * xdir[0] - 20 * ydir[0], -40 * xdir[1] - 20 * ydir[1], 0.0]
    return [
        {"id": "r_base", "type": "rect", "plane": {"origin": origin, "normal": [0, 0, 1]},
         "x": xdir, "size": [80.0, 40.0]},
        {"id": "nb_base", "type": "new_board", "target": {"rect": "r_base"}, "distance": 30.0, "body": "b1"},
    ]


def _diag_face_origin(offset_u=-10.0, offset_v=8.0, face_sign=1.0):
    """Point on the +ydir (face_sign=+1) or -ydir (face_sign=-1) 45° face of the diagonal block."""
    # Face centre is at face_sign * 20 * (S2, S2, 0) + (0, 0, 15); local u along (S2, -S2, 0), v along (0, 0, 1).
    fc = V(face_sign * 20 * S2, face_sign * 20 * S2, 0.0)
    u = V(S2, -S2, 0.0)
    return fc + u * offset_u + V(0, 0, offset_v)


def _face_from_rect(origin, x, y, w, h):
    p0, ex, ey = V(*origin), V(*x) * w, V(*y) * h
    return Part.Face(Part.makePolygon([p0, p0 + ex, p0 + ex + ey, p0 + ey, p0]))


def axis_push_vertices():
    # 1. Joined outward pull along Red (+X) and Green (+Y) on upright 45° face
    s = Session(None)
    base_ops = _make_diagonal_block_ops()
    p0 = _diag_face_origin(-10.0, 7.0, 1.0)
    # On face n=(S2, S2, 0), plane_from uses x = Z x n = (-S2, S2, 0), y = (0, 0, 1)
    fx = [-S2, S2, 0.0]
    fy = [0.0, 0.0, 1.0]
    fn = [S2, S2, 0.0]
    rect_op = {"id": "r_patch", "type": "rect",
               "plane": {"on": {"body": "b1", "normal": fn, "point": list(p0)}},
               "x": fx, "size": [16.0, 12.0]}
    s.sync(base_ops + [rect_op])
    base_shape = s.model.world_shape(s.model.body("b1")).copy()
    patch_face = _face_from_rect(p0, fx, fy, 16.0, 12.0)

    for axis_name, axis_vec in (("red", [1.0, 0.0, 0.0]), ("green", [0.0, 1.0, 0.0])):
        s.sync(base_ops + [rect_op, {
            "id": f"pp_join_{axis_name}", "type": "push_pull", "target": {"rect": "r_patch"},
            "distance": 10.0, "direction": axis_vec,
        }])
        actual = s.model.world_shape(s.model.body("b1"))
        expected = base_shape.fuse(patch_face.extrude(V(*axis_vec) * 10.0)).removeSplitter()
        err = _solid_mismatch(expected, actual)
        vm, vd = _verts_match(expected, actual)
        feat = s.model.body("b1").Tip
        check(f"axis_push_vertices: joined +{axis_name} matches vector sweep (vol & verts)",
              err < 1e-4 and vm and feat.UseCustomVector and not feat.AlongSketchNormal and abs(feat.Length.Value - 10.0) < 1e-6,
              (err, vd, feat.UseCustomVector, feat.AlongSketchNormal, feat.Length.Value))

    # 2. Separate piece attached to 45° face along Red (+X)
    s.sync(base_ops + [rect_op, {
        "id": "nb_sep", "type": "new_board", "target": {"rect": "r_patch"},
        "distance": 10.0, "body": "b_sep", "support": "b1", "direction": [1.0, 0.0, 0.0],
    }])
    sep_obj = s.model.body("b_sep")
    sep_shape = s.model.world_shape(sep_obj)
    exp_sep = patch_face.extrude(V(10.0, 0.0, 0.0))
    err = _solid_mismatch(exp_sep, sep_shape)
    vm, vd = _verts_match(exp_sep, sep_shape)
    import plane_fit
    snap = plane_fit.snapshot(sep_obj)
    check("axis_push_vertices: separate piece matches vector sweep, stays attached, non-rectangular stock",
          err < 1e-4 and vm and sep_obj.MapMode == "FlatFace" and bool(sep_obj.AttachmentSupport)
          and sep_obj.Tip.UseCustomVector and not sep_obj.Tip.AlongSketchNormal
          and not snap.get("rectangular", True),
          (err, vd, sep_obj.MapMode, snap.get("rectangular")))

    # 3. Inward pocket along Red (-X) with guard material behind along -normal where a normal/projected pocket would overcut
    # Patch sits at p0 on the 45° face; a normal pocket of depth 10*S2 goes along (-S2, -S2, 0), whereas our -X pocket
    # goes along (-1, 0, 0). A probe point behind the sketch along -normal (e.g. near the high-X corner moved along -n
    # then slightly +X) lies INSIDE a normal pocket but OUTSIDE the -X slanted pocket!
    s.sync(base_ops + [rect_op, {
        "id": "pp_pock", "type": "push_pull", "target": {"rect": "r_patch"},
        "distance": -18.0, "direction": [1.0, 0.0, 0.0],
    }])
    pock_shape = s.model.world_shape(s.model.body("b1"))
    cut_prism = patch_face.extrude(V(-18.0, 0.0, 0.0))
    exp_pock = base_shape.cut(cut_prism).removeSplitter()
    err = _solid_mismatch(exp_pock, pock_shape)
    vm, vd = _verts_match(exp_pock, pock_shape)
    # Guard point: start at p0 (the max-X corner of patch_face since fx=(-S2, +S2, 0)), step along -normal by 10 mm
    # and along +fx by 2 mm, +fy by 6 mm: well inside the normal projection of patch_face, outside the -X sweep!
    # Check: along -n=(-S2,-S2,0) by 10 mm -> dx=-7.07, dy=-7.07; at y = p0.y - 7.07 + 1.41 = p0.y - 5.66, the -X sweep
    # only covers y in [p0.y, p0.y + 16*S2], so y < p0.y is strictly OUTSIDE the -X sweep!
    guard_pt = p0 + V(*fx) * 2.0 + V(*fy) * 6.0 - V(*fn) * 10.0
    in_normal_cut = patch_face.extrude(V(*fn) * -18.0).isInside(guard_pt, 1e-6, True)
    in_slanted_cut = cut_prism.isInside(guard_pt, 1e-6, True)
    guard_preserved = pock_shape.isInside(guard_pt, 1e-6, True)
    pock_feat = s.model.body("b1").Tip
    check("axis_push_vertices: pocket matches slanted vector sweep and spares material outside sweep",
          err < 1e-4 and vm and in_normal_cut and not in_slanted_cut and guard_preserved
          and pock_feat.UseCustomVector and not pock_feat.AlongSketchNormal and abs(pock_feat.Length.Value - 18.0) < 1e-6,
          (err, vd, in_normal_cut, in_slanted_cut, guard_preserved))

    # 4. Both signs on a free tilted profile (new_board +10 and -10 along Red)
    for tag, dist in (("pos", 10.0), ("neg", -10.0)):
        s.sync([
            {"id": f"r_free_{tag}", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": fn},
             "x": fx, "size": [16.0, 12.0]},
            {"id": f"nb_free_{tag}", "type": "new_board", "target": {"rect": f"r_free_{tag}"},
             "distance": dist, "body": f"b_free_{tag}", "direction": [1.0, 0.0, 0.0]},
        ])
        got = s.model.world_shape(s.model.body(f"b_free_{tag}"))
        exp = _face_from_rect([0, 0, 0], fx, fy, 16.0, 12.0).extrude(V(dist, 0.0, 0.0))
        err = _solid_mismatch(exp, got)
        vm, vd = _verts_match(exp, got)
        check(f"axis_push_vertices: free tilted new_board ({tag}) matches vector sweep",
              err < 1e-4 and vm, (err, vd))

    # 5. Reversed normal face: n = (-S2, -S2, 0), outward Red is [-1, 0, 0]
    p_back = _diag_face_origin(-6.0, 7.0, -1.0)
    fn_back = [-S2, -S2, 0.0]
    fx_back = [S2, -S2, 0.0]
    rect_back = {"id": "r_back", "type": "rect",
                 "plane": {"on": {"body": "b1", "normal": fn_back, "point": list(p_back)}},
                 "x": fx_back, "size": [14.0, 10.0]}
    back_face = _face_from_rect(p_back, fx_back, fy, 14.0, 10.0)
    for tag, dist in (("join", 10.0), ("pocket", -10.0)):
        s.sync(base_ops + [rect_back, {
            "id": f"pp_back_{tag}", "type": "push_pull", "target": {"rect": "r_back"},
            "distance": dist, "direction": [-1.0, 0.0, 0.0],
        }])
        got = s.model.world_shape(s.model.body("b1"))
        sweep = back_face.extrude(V(-dist, 0.0, 0.0))
        exp = (base_shape.fuse(sweep) if dist > 0 else base_shape.cut(sweep)).removeSplitter()
        err = _solid_mismatch(exp, got)
        vm, vd = _verts_match(exp, got)
        check(f"axis_push_vertices: reversed-normal face {tag} matches vector sweep",
              err < 1e-4 and vm, (err, vd))

    # 6. Whole face on rotated rectangular stock sweeps instead of resizing stock
    face_pt = list(_diag_face_origin(0.0, 15.0, 1.0))
    s.sync(base_ops)
    _, whole_face, _ = s.model.resolve_face({"body": "b1", "normal": fn, "point": face_pt})
    for tag, dist in (("grow", 12.0), ("shrink", -12.0)):
        s.sync(base_ops + [{
            "id": f"pp_whole_{tag}", "type": "push_pull",
            "target": {"face": {"body": "b1", "normal": fn, "point": face_pt}},
            "distance": dist, "direction": [1.0, 0.0, 0.0],
        }])
        got = s.model.world_shape(s.model.body("b1"))
        sweep = whole_face.extrude(V(dist, 0.0, 0.0))
        exp = (base_shape.fuse(sweep) if dist > 0 else base_shape.cut(sweep)).removeSplitter()
        err = _solid_mismatch(exp, got)
        vm, vd = _verts_match(exp, got)
        check(f"axis_push_vertices: whole-face rotated stock {tag} sweeps along Red",
              err < 1e-4 and vm and s.model.body("b1").Tip.UseCustomVector, (err, vd))

    # 7. Compound-angle face: all three world axes succeed and match vector sweeps
    cn = [1.0 / math.sqrt(3.0)] * 3
    cx_v = V(0, 0, 1).cross(V(*cn)).normalize()
    cy_v = V(*cn).cross(cx_v).normalize()
    for ax_name, ax_v in (("red", [1, 0, 0]), ("green", [0, 1, 0]), ("blue", [0, 0, 1])):
        s.sync([
            {"id": f"r_cmp_{ax_name}", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": cn},
             "x": list(cx_v), "size": [20.0, 15.0]},
            {"id": f"nb_cmp_{ax_name}", "type": "new_board", "target": {"rect": f"r_cmp_{ax_name}"},
             "distance": 12.0, "body": f"b_cmp_{ax_name}", "direction": ax_v},
        ])
        got = s.model.world_shape(s.model.body(f"b_cmp_{ax_name}"))
        exp = _face_from_rect([0, 0, 0], list(cx_v), list(cy_v), 20.0, 15.0).extrude(V(*ax_v) * 12.0)
        err = _solid_mismatch(exp, got)
        vm, vd = _verts_match(exp, got)
        check(f"axis_push_vertices: compound-angle face along {ax_name} matches vector sweep",
              err < 1e-4 and vm, (err, vd))

    # 8. Near-tangent accepted (0.5 deg), tangent / near-zero (0.02 deg) rejected
    deg_ok = math.radians(0.5)
    n_ok = [math.cos(deg_ok), 0.0, math.sin(deg_ok)]
    s.sync([
        {"id": "r_near_ok", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": n_ok}, "size": [20.0, 15.0]},
        {"id": "nb_near_ok", "type": "new_board", "target": {"rect": "r_near_ok"},
         "distance": 10.0, "body": "b_near_ok", "direction": [0.0, 0.0, 1.0]},
    ])
    check("axis_push_vertices: 0.5 deg off-tangent axis succeeds",
          all(e["status"] == "ok" for e in s.applied) and len(s.model.world_shape(s.model.body("b_near_ok")).Solids) == 1,
          s.applied)

    # 9. Clean rejections: leave zero history, geometry or file change
    rej_path = os.path.join(tmp, "rejections", "Model.FCStd")
    sr = Session(rej_path, fresh=True)
    sr.sync(base_ops + [rect_op])
    sr.save()
    file_before = Path(rej_path).read_bytes()
    objs_before = [o.Name for o in sr.doc.Objects]
    vol_before = sr.model.world_shape(sr.model.body("b1")).Volume

    deg_tiny = math.radians(0.02)
    bad_ops = [
        ("tangent blue", {"id": "bad_tan", "type": "push_pull", "target": {"rect": "r_patch"},
                          "distance": 10.0, "direction": [0.0, 0.0, 1.0]}),
        ("near-tangent 0.02 deg", {"id": "bad_near", "type": "push_pull", "target": {"rect": "r_patch"},
                                   "distance": 10.0, "direction": [math.sin(deg_tiny), 0.0, math.cos(deg_tiny)]}),
        ("inward direction sign", {"id": "bad_sign", "type": "push_pull", "target": {"rect": "r_patch"},
                                   "distance": 10.0, "direction": [-1.0, 0.0, 0.0]}),
        ("zero travel", {"id": "bad_zero", "type": "push_pull", "target": {"rect": "r_patch"},
                         "distance": 0.0, "direction": [1.0, 0.0, 0.0]}),
        ("push_pull to_face+direction", {"id": "bad_toface", "type": "push_pull", "target": {"rect": "r_patch"},
                                         "distance": -10.0, "direction": [1.0, 0.0, 0.0],
                                         "to_face": {"normal": fn, "point": list(p0)}}),
        ("new_board fit+direction", {"id": "bad_fit", "type": "new_board", "target": {"rect": "r_patch"},
                                     "distance": 10.0, "body": "b_bad_fit", "direction": [1.0, 0.0, 0.0],
                                     "fit": {"target_body": "b1", "face": {"normal": fn, "point": list(p0)}, "fit_mode": 0}}),
        ("new_board to_face+direction", {"id": "bad_nb_tf", "type": "new_board", "target": {"rect": "r_patch"},
                                         "distance": 10.0, "body": "b_bad_tf", "direction": [1.0, 0.0, 0.0],
                                         "to_face": {"body": "b1", "normal": fn, "point": list(p0)}}),
    ]
    for label, bad_op in bad_ops:
        sr.sync(base_ops + [rect_op, bad_op])
        last = sr.applied[-1]
        objs_after = [o.Name for o in sr.doc.Objects]
        vol_after = sr.model.world_shape(sr.model.body("b1")).Volume
        check(f"axis_push_vertices: rejects {label} cleanly with no partial feature or file change",
              last["status"] == "failed" and objs_after == objs_before
              and abs(vol_after - vol_before) < 1e-6 and Path(rej_path).read_bytes() == file_before,
              (last, len(objs_after), len(objs_before), vol_after, vol_before))
    sr.close()
    s.close()


def axis_push_round_trip():
    path = os.path.join(tmp, "round_trip", "Model.FCStd")
    base_ops = _make_diagonal_block_ops()
    p0 = _diag_face_origin(-12.0, 7.0, 1.0)
    p_sep = _diag_face_origin(12.0, 7.0, 1.0)
    fx = [-S2, S2, 0.0]
    fy = [0.0, 0.0, 1.0]
    fn = [S2, S2, 0.0]

    ops = base_ops + [
        {"id": "r_join", "type": "rect", "plane": {"on": {"body": "b1", "normal": fn, "point": list(p0)}},
         "x": fx, "size": [12.0, 12.0]},
        {"id": "pp_join", "type": "push_pull", "target": {"rect": "r_join"},
         "distance": 10.0, "direction": [1.0, 0.0, 0.0]},
        {"id": "r_sep", "type": "rect", "plane": {"on": {"body": "b1", "normal": fn, "point": list(p_sep)}},
         "x": fx, "size": [10.0, 10.0]},
        {"id": "nb_sep", "type": "new_board", "target": {"rect": "r_sep"},
         "distance": 10.0, "body": "b_sep", "support": "b1", "direction": [1.0, 0.0, 0.0]},
    ]
    s = Session(path, fresh=True)
    s.sync(ops)
    s.save()
    b1_init = s.model.world_shape(s.model.body("b1")).copy()
    sep_init = s.model.world_shape(s.model.body("b_sep")).copy()
    s.close()

    # 1. Save / reload preserves direction and exact solids
    s2 = Session(path)
    check("axis_push_round_trip: reopened file preserves joined & separate solids and UseCustomVector",
          _same_solid(s2.model.world_shape(s2.model.body("b1")), b1_init)
          and _same_solid(s2.model.world_shape(s2.model.body("b_sep")), sep_init)
          and s2.model.body("b1").Tip.UseCustomVector and not s2.model.body("b1").Tip.AlongSketchNormal
          and s2.model.body("b_sep").Tip.UseCustomVector and not s2.model.body("b_sep").Tip.AlongSketchNormal,
          (s2.model.body("b1").Tip.UseCustomVector, s2.model.body("b_sep").Tip.UseCustomVector))

    # 2. Undo / redo across sessions
    s2.sync(ops[:-1])
    check("axis_push_round_trip: undo across session removes separate piece cleanly",
          "b_sep" not in s2.model.bodies() and _same_solid(s2.model.world_shape(s2.model.body("b1")), b1_init))
    s2.sync(ops)
    check("axis_push_round_trip: redo across session restores exact directional separate piece",
          _same_solid(s2.model.world_shape(s2.model.body("b_sep")), sep_init))

    # 3. Changed Length via property_edit preserves direction
    pad_name = s2.model.body("b1").Tip.Name
    sep_pad_name = s2.model.body("b_sep").Tip.Name
    edit_len_ops = ops + [
        {"id": "pe_len1", "type": "property_edit", "body": "b1", "object": pad_name,
         "property": "Length", "value": "15 mm", "mode": "value"},
        {"id": "pe_len2", "type": "property_edit", "body": "b_sep", "object": sep_pad_name,
         "property": "Length", "value": "15 mm", "mode": "value"},
    ]
    s2.sync(edit_len_ops)
    exp_sep_15 = _face_from_rect(p_sep, fx, fy, 10.0, 10.0).extrude(V(15.0, 0.0, 0.0))
    check("axis_push_round_trip: Length property_edit extends along custom direction",
          _solid_mismatch(exp_sep_15, s2.model.world_shape(s2.model.body("b_sep"))) < 1e-4
          and s2.model.body("b1").Tip.UseCustomVector and abs(s2.model.body("b1").Tip.Length.Value - 15.0) < 1e-6)

    # 4. Changed support (widen b1's Width from 40 to 46 -> 45° face shifts by +6 along ydir=(S2,S2,0)):
    #    both the attached separate piece AND the joined directional Pad sketch must ride the support face!
    base_sk_name = s2.model.body("b1").Group[1].Name if s2.model.body("b1").Group[1].TypeId == "Sketcher::SketchObject" else next(
        o.Name for o in s2.model.body("b1").Group if o.TypeId == "Sketcher::SketchObject")
    edit_sup_ops = edit_len_ops + [
        {"id": "pe_sup", "type": "property_edit", "body": "b1", "object": base_sk_name,
         "property": "Constraints.Width", "value": "46 mm", "mode": "value"},
    ]
    s2.sync(edit_sup_ops)
    shift = V(S2, S2, 0.0) * 6.0
    exp_sep_shifted = _face_from_rect(p_sep + shift, fx, fy, 10.0, 10.0).extrude(V(15.0, 0.0, 0.0))
    err_sup = _solid_mismatch(exp_sep_shifted, s2.model.world_shape(s2.model.body("b_sep")))
    check("axis_push_round_trip: support edit moves attached directional separate piece and keeps direction",
          err_sup < 1e-4 and s2.model.body("b_sep").Tip.UseCustomVector, err_sup)

    # 5. Rotated Body (rotate b1 + b_sep by 90 deg around Z): body-local Direction rotates with the Body!
    rot_ops = edit_sup_ops + [
        {"id": "rt_90", "type": "rotate", "targets": ["b1"], "centre": [0, 0, 0], "axis": [0, 0, 1], "angle": 90.0},
    ]
    before_rot_b1 = s2.model.world_shape(s2.model.body("b1")).copy()
    before_rot_sep = s2.model.world_shape(s2.model.body("b_sep")).copy()
    s2.sync(rot_ops)
    rot_m = App.Placement(V(), App.Rotation(V(0, 0, 1), 90.0)).toMatrix()
    exp_rot_b1 = before_rot_b1.copy()
    exp_rot_b1.transformShape(rot_m, True)
    exp_rot_sep = before_rot_sep.copy()
    exp_rot_sep.transformShape(rot_m, True)
    check("axis_push_round_trip: rotating Body preserves body-local direction on both joined and attached pieces",
          _solid_mismatch(exp_rot_b1, s2.model.world_shape(s2.model.body("b1"))) < 1e-4
          and _solid_mismatch(exp_rot_sep, s2.model.world_shape(s2.model.body("b_sep"))) < 1e-4,
          (_solid_mismatch(exp_rot_b1, s2.model.world_shape(s2.model.body("b1"))),
           _solid_mismatch(exp_rot_sep, s2.model.world_shape(s2.model.body("b_sep")))))
    s2.close()

    # 6. Old file (no `direction` field) keeps ordinary perpendicular Pad/Pocket
    old_path = os.path.join(tmp, "old_file", "Model.FCStd")
    so = Session(old_path, fresh=True)
    old_ops = base_ops + [
        {"id": "r_old", "type": "rect", "plane": {"on": {"body": "b1", "normal": fn, "point": list(p0)}},
         "x": fx, "size": [12.0, 12.0]},
        {"id": "pp_old", "type": "push_pull", "target": {"rect": "r_old"}, "distance": 10.0},
    ]
    so.sync(old_ops)
    so.save()
    old_shape = so.model.world_shape(so.model.body("b1")).copy()
    so.close()
    so2 = Session(old_path)
    check("axis_push_round_trip: old file without direction keeps perpendicular UseCustomVector=False",
          not so2.model.body("b1").Tip.UseCustomVector
          and _same_solid(so2.model.world_shape(so2.model.body("b1")), old_shape))
    so2.close()

    # 7. FreeCAD come_back:
    # 7a. Editing Length of an existing directional Pad in FreeCAD preserves direction (never flattened)
    cb_path = os.path.join(tmp, "come_back_len", "Model.FCStd")
    sc = Session(cb_path, fresh=True)
    sc.sync(ops[:4])   # base + joined directional Pad
    sc.save()

    def edit_len(doc):
        b = body_of(doc, "b1")
        b.Tip.Length = 16.0

    fc_shapes = edit_in_freecad(cb_path, edit_len)
    info = sc.reload_outside()
    check("axis_push_round_trip: come_back Length edit preserves custom direction and exact solid",
          bool(info.get("in_freecad")) and sc.undo_floor == 0
          and sc.model.body("b1").Tip.UseCustomVector and not sc.model.body("b1").Tip.AlongSketchNormal
          and _same_solid(sc.model.world_shape(sc.model.body("b1")), fc_shapes["b1"]),
          (info.get("in_freecad"), sc.undo_floor, sc.model.body("b1").Tip.UseCustomVector))
    sc.close()

    # 7b. Adding a new directional Pocket in FreeCAD (UseCustomVector=True, AlongSketchNormal=False) reads back cleanly
    cb_add_path = os.path.join(tmp, "come_back_add", "Model.FCStd")
    sc2 = Session(cb_add_path, fresh=True)
    sc2.sync(base_ops)
    sc2.save()

    def add_dir_pocket(doc):
        b = body_of(doc, "b1")
        sk = b.newObject("Sketcher::SketchObject", "FCDirSketch")
        # Place on the +ydir 45° face in body-local coords (body's local Y = 40, normal = (0, 1, 0))
        # Sketch X = (-1, 0, 0), Sketch Y = (0, 0, 1), Sketch Z = (0, 1, 0)
        sk.Placement = App.Placement(V(50, 40, 8), App.Rotation(V(-1, 0, 0), V(0, 0, 1), V(0, 1, 0), "ZXY"))
        pts = [V(0, 0, 0), V(14, 0, 0), V(14, 12, 0), V(0, 12, 0)]
        for i in range(4):
            sk.addGeometry(Part.LineSegment(pts[i], pts[(i + 1) % 4]), False)
        doc.recompute()
        pock = b.newObject("PartDesign::Pocket", "FCDirPocket")
        pock.Profile = sk
        pock.UseCustomVector = True
        pock.AlongSketchNormal = False
        # World -X in b1's local frame (b1 X_axis=(S2,-S2,0), Y_axis=(S2,S2,0)): (-1,0,0) = (-S2, -S2, 0) local
        pock.Direction = V(-S2, -S2, 0.0)
        pock.Length = 12.0

    fc_add_shapes = edit_in_freecad(cb_add_path, add_dir_pocket)
    info2 = sc2.reload_outside()
    added_pps = [e["op"] for e in sc2.applied if e["type"] == "push_pull"]
    check("axis_push_round_trip: come_back reads added directional Pocket with direction and exact solid",
          bool(info2.get("in_freecad")) and sc2.undo_floor == 0
          and len(added_pps) == 1 and "direction" in added_pps[0]
          and sc2.model.body("b1").Tip.UseCustomVector and not sc2.model.body("b1").Tip.AlongSketchNormal
          and _same_solid(sc2.model.world_shape(sc2.model.body("b1")), fc_add_shapes["b1"]),
          (info2.get("in_freecad"), sc2.undo_floor, added_pps))
    sc2.close()

    # 7c. Unsupported native edit (AlongSketchNormal=True) stays safely as FreeCAD floor (never flattened)
    cb_unsup_path = os.path.join(tmp, "come_back_unsup", "Model.FCStd")
    sc3 = Session(cb_unsup_path, fresh=True)
    sc3.sync(base_ops)
    sc3.save()

    def add_along_normal_pad(doc):
        b = body_of(doc, "b1")
        sk = b.newObject("Sketcher::SketchObject", "FCAlongSketch")
        sk.Placement = App.Placement(V(50, 40, 8), App.Rotation(V(-1, 0, 0), V(0, 0, 1), V(0, 1, 0), "ZXY"))
        pts = [V(0, 0, 0), V(14, 0, 0), V(14, 12, 0), V(0, 12, 0)]
        for i in range(4):
            sk.addGeometry(Part.LineSegment(pts[i], pts[(i + 1) % 4]), False)
        doc.recompute()
        pad = b.newObject("PartDesign::Pad", "FCAlongPad")
        pad.Profile = sk
        pad.UseCustomVector = True
        pad.AlongSketchNormal = True
        pad.Direction = V(S2, S2, 0.0)
        pad.Length = 10.0

    fc_unsup_shapes = edit_in_freecad(cb_unsup_path, add_along_normal_pad)
    info3 = sc3.reload_outside()
    check("axis_push_round_trip: come_back keeps AlongSketchNormal=True safely as FreeCAD floor",
          info3.get("in_freecad") is None and sc3.undo_floor == len(sc3.applied)
          and _same_solid(sc3.model.world_shape(sc3.model.body("b1")), fc_unsup_shapes["b1"]),
          (info3.get("in_freecad"), sc3.undo_floor, len(sc3.applied)))
    sc3.close()

    # 7d. Changing Direction on an existing directional Pad in FreeCAD stays safely as FreeCAD floor (never flattened)
    cb_dirchg_path = os.path.join(tmp, "come_back_dirchg", "Model.FCStd")
    sc4 = Session(cb_dirchg_path, fresh=True)
    sc4.sync(ops[:4])
    sc4.save()

    def change_dir(doc):
        b = body_of(doc, "b1")
        b.Tip.Direction = V(-S2, S2, 0.0)

    fc_dirchg_shapes = edit_in_freecad(cb_dirchg_path, change_dir)
    info4 = sc4.reload_outside()
    check("axis_push_round_trip: come_back keeps Direction edit safely as FreeCAD floor",
          info4.get("in_freecad") is None and sc4.undo_floor == len(sc4.applied)
          and _same_solid(sc4.model.world_shape(sc4.model.body("b1")), fc_dirchg_shapes["b1"]),
          (info4.get("in_freecad"), sc4.undo_floor, len(sc4.applied)))
    sc4.close()

    # 8. Mirror + make_unique (flip.py) preserves directional Pad
    sf = Session(None)
    sf.sync(ops[:4] + [
        {"id": "mr1", "type": "mirror", "targets": ["b1"], "plane": {"point": [100, 0, 0], "normal": [1, 0, 0]},
         "new_ids": ["b1_m"]},
        {"id": "mu1", "type": "make_unique", "targets": ["b1_m"]},
    ])
    orig_sh = sf.model.world_shape(sf.model.body("b1"))
    exp_mir = orig_sh.mirror(V(100, 0, 0), V(1, 0, 0))
    got_mir = sf.model.world_shape(sf.model.body("b1_m"))
    check("axis_push_round_trip: make_unique on mirrored directional board matches mirrored solid",
          _solid_mismatch(exp_mir, got_mir) < 1e-4 and sf.model.body("b1_m").Tip.UseCustomVector,
          _solid_mismatch(exp_mir, got_mir))
    sf.close()


def axis_push_side_followers():
    """I147: side and end drawings/features on a directional pad follow grow and shrink along its custom vector,
    while full-span side drawings stay unchanged and true rotations keep their turn Placement."""
    import later_steps

    p = V(10.0 * S2, 30.0 * S2, 7.0)
    fn = [S2, S2, 0.0]
    fx = [-S2, S2, 0.0]
    base_ops = [
        {"id": "base", "type": "rect", "plane": {"origin": [-60.0 * S2, 20.0 * S2, 0.0], "normal": [0.0, 0.0, 1.0]},
         "x": [S2, -S2, 0.0], "size": [80.0, 40.0]},
        {"id": "board", "type": "new_board", "target": {"rect": "base"}, "distance": 30.0, "body": "b1"},
        {"id": "r1", "type": "rect", "plane": {"on": {"body": "b1", "normal": fn, "point": list(p)}},
         "x": fx, "size": [16.0, 12.0]},
        {"id": "p1", "type": "push_pull", "target": {"rect": "r1"}, "distance": 10.0, "direction": [1.0, 0.0, 0.0]},
    ]
    s = Session(None)
    s.sync(base_ops)
    pad = s.model.body("b1").Tip
    corner = p + V(10.0, 0.0, 3.0)
    # Short 3x4 side rect anchored at the moving end (follows)
    r_short = {"id": "r_short", "type": "rect",
               "plane": {"on": {"body": "b1", "normal": [0.0, -1.0, 0.0], "point": list(corner)}},
               "x": [-1.0, 0.0, 0.0], "size": [3.0, 4.0]}
    # Full-span 10x4 side rect reaching the fixed 45 deg start face (unchanged by I147 full-span exception)
    r_full = {"id": "r_full", "type": "rect",
              "plane": {"on": {"body": "b1", "normal": [0.0, -1.0, 0.0], "point": list(corner + V(0.0, 0.0, 5.0))}},
              "x": [-1.0, 0.0, 0.0], "size": [10.0, 3.0]}
    # Drawing standing on the moving 45 deg end face itself (follows exact +X vector, not perpendicular normal)
    end_pt = p + V(10.0, 0.0, 2.0) + V(*fx) * 4.0
    r_end = {"id": "r_end", "type": "rect",
             "plane": {"on": {"body": "b1", "normal": fn, "point": list(end_pt)}},
             "x": fx, "size": [6.0, 6.0]}
    ops = base_ops + [r_short, r_full, r_end]
    s.sync(ops)
    c_short0 = s.model.rect_obj("r_short").Shape.BoundBox.Center
    c_full0 = s.model.rect_obj("r_full").Shape.BoundBox.Center
    c_end0 = s.model.rect_obj("r_end").Shape.BoundBox.Center

    # 1. Grow 10 -> 15 mm along Red (+5 in X)
    ops_grow = ops + [
        {"id": "pe_grow", "type": "property_edit", "body": "b1", "object": pad.Name,
         "property": "Length", "value": "15 mm", "mode": "value"},
    ]
    s.sync(ops_grow)
    c_short_g = s.model.rect_obj("r_short").Shape.BoundBox.Center
    c_full_g = s.model.rect_obj("r_full").Shape.BoundBox.Center
    c_end_g = s.model.rect_obj("r_end").Shape.BoundBox.Center
    check("axis_push_side_followers: grow 10->15 moves end-anchored side rect by +5 X",
          (c_short_g - c_short0 - V(5.0, 0.0, 0.0)).Length < 1e-3, (c_short0, c_short_g))
    check("axis_push_side_followers: grow 10->15 leaves full-span side rect unchanged",
          (c_full_g - c_full0).Length < 1e-3, (c_full0, c_full_g))
    check("axis_push_side_followers: grow 10->15 moves end-face drawing along +5 X (not normal)",
          (c_end_g - c_end0 - V(5.0, 0.0, 0.0)).Length < 1e-3, (c_end0, c_end_g))

    # 2. Shrink 15 -> 7 mm along Red (-8 in X from 15, i.e. -3 in X from 10)
    ops_shrink = ops_grow + [
        {"id": "pe_shrink", "type": "property_edit", "body": "b1", "object": pad.Name,
         "property": "Length", "value": "7 mm", "mode": "value"},
    ]
    s.sync(ops_shrink)
    c_short_s = s.model.rect_obj("r_short").Shape.BoundBox.Center
    c_full_s = s.model.rect_obj("r_full").Shape.BoundBox.Center
    c_end_s = s.model.rect_obj("r_end").Shape.BoundBox.Center
    check("axis_push_side_followers: shrink 15->7 moves end-anchored side rect to -3 X from initial",
          (c_short_s - c_short0 - V(-3.0, 0.0, 0.0)).Length < 1e-3, (c_short0, c_short_s))
    check("axis_push_side_followers: shrink 15->7 keeps full-span side rect unchanged",
          (c_full_s - c_full0).Length < 1e-3, (c_full0, c_full_s))
    check("axis_push_side_followers: shrink 15->7 moves end-face drawing to -3 X from initial",
          (c_end_s - c_end0 - V(-3.0, 0.0, 0.0)).Length < 1e-3, (c_end0, c_end_s))

    # 3. Pulled side feature (end-anchored side pocket) follows grow and shrink on directional pad
    s2 = Session(None)
    ops_feat = base_ops + [
        r_short,
        {"id": "p_side", "type": "push_pull", "target": {"rect": "r_short"}, "distance": 4.0},
    ]
    s2.sync(ops_feat)
    pad2 = s2.model.body("b1").Group[3] if s2.model.body("b1").Group[3].TypeId == "PartDesign::Pad" else next(
        f for f in s2.model.body("b1").Group if f.TypeId == "PartDesign::Pad" and getattr(f, "UseCustomVector", False))
    side_pad = s2.model.body("b1").Tip
    side_sk = side_pad.Profile[0]
    sk0 = side_sk.Shape.BoundBox.Center
    s2.sync(ops_feat + [
        {"id": "pe_fgrow", "type": "property_edit", "body": "b1", "object": pad2.Name,
         "property": "Length", "value": "15 mm", "mode": "value"},
    ])
    sk_g = side_sk.Shape.BoundBox.Center
    s2.sync(ops_feat + [
        {"id": "pe_fgrow", "type": "property_edit", "body": "b1", "object": pad2.Name,
         "property": "Length", "value": "15 mm", "mode": "value"},
        {"id": "pe_fshrink", "type": "property_edit", "body": "b1", "object": pad2.Name,
         "property": "Length", "value": "7 mm", "mode": "value"},
    ])
    sk_s = side_sk.Shape.BoundBox.Center
    # Compare world coordinates (sketch lives in b1's local frame)
    frame2 = s2.model.edit_frame(s2.model.body("b1"))[1].back()
    check("axis_push_side_followers: pulled side feature follows directional pad grow (+5 X) and shrink (-3 X)",
          (frame2.pt(sk_g) - frame2.pt(sk0) - V(5.0, 0.0, 0.0)).Length < 1e-3
          and (frame2.pt(sk_s) - frame2.pt(sk0) - V(-3.0, 0.0, 0.0)).Length < 1e-3,
          (frame2.pt(sk0), frame2.pt(sk_g), frame2.pt(sk_s)))
    s2.close()

    # 4. True rotation preserved: Moved with turn Placement has translation() == None and is skipped by side follower
    body = s.model.body("b1")
    sk_short = s.model.rect_obj("r_short")
    frame = s.model.edit_frame(body)[1]
    outline = frame.shape(sk_short.Shape)
    sn = frame.dir(sk_short.Placement.Rotation.multVec(V(0, 0, 1)))
    place = App.Placement(frame.pt(sk_short.Placement.Base), App.Rotation(V(0, 0, 1), sn))
    end_face = next(f for f in body.Tip.Shape.Faces if abs(f.normalAt(0, 0).dot(V(0, 1, 0)) - 1.0) < 1e-5
                    and f.BoundBox.YMax > 44.0)
    side_faces = [f for f in body.Tip.Shape.Faces if f is not end_face]
    rot_turn = App.Placement(V(), App.Rotation(V(0, 0, 1), 30.0))
    m_rot = later_steps.Moved(end_face, V(0, 1, 0), turn=rot_turn, sides=side_faces, start=40.0, inside=False)
    ride_rot = later_steps._ride(outline, place, [m_rot], body.Tip.Shape)
    check("axis_push_side_followers: true rotation Moved has no pure translation and does not trigger side follower",
          m_rot.translation() is None and m_rot.motion().Rotation.isSame(rot_turn.Rotation, 1e-9) and ride_rot is None,
          (m_rot.translation(), ride_rot))
    s.close()


axis_push_vertices()
axis_push_round_trip()
axis_push_side_followers()
print(f"AXIS PUSH TESTS: {R[0]} passed, {R[1]} failed", flush=True)
sys.exit(1 if R[1] else 0)

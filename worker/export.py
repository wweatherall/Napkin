"""Outputs for the viewport and renders: board entries, mesh files, model.glb, the TechDraw page.

`board_mesh_file` writes `meshes/<board>-<key>.bin`, the key a hash of the contents (packed pos, normal, edges,
corners, face runs, edge runs; change with `board_view.gd:_build_board`). `write_glb` skips hidden boards and writes
PBR base-colour materials plus custom material/node extras (`grain_zup`, `across_zup`) for Blender (tools/render.py, H509).
Entry points: write_web_model (H508), mesh_of, board_mesh_file, ghost_mesh_file (T312), write_glb, write_step, cuts_of, fillets_of, centre_line_of, add_drawing_page, drawing_sources."""
import FreeCAD as App
import Part
import hashlib
import json
import math
import os
import re
import stat
import struct
import weakref
import materials as wood
from outside import is_outside_edit
from board_kinds import BoardRef, is_board, is_outside_feature, is_row_host, repeated_by, row_answers
from common import HERE, MESH_SAG, OpError, V, edge_sag, exact_box, is_flat, is_line, mesh_sag, unit
from naming import rolled_back
from scale_base import factors_of, scale_step


def to_world(model, obj, shape):
    """A shape in a board's own frame, as it appears for this body (instance / mirrored copy)."""
    ref = model.board(obj)
    if ref.is_mirror:
        return to_world(model, ref.mirror_source, shape).mirror(*ref.mirror_plane)
    s = shape.copy()
    s.transformShape(obj.Placement.toMatrix())
    return s


def _vec_to_world(model, obj, v):
    """A direction vector in a board's own frame, transformed to world space (handles mirrors)."""
    ref = model.board(obj)
    if ref.is_mirror:
        w = _vec_to_world(model, ref.mirror_source, v)
        _, n = ref.mirror_plane
        return w - n * (2.0 * w.dot(n))
    return obj.Placement.Rotation.multVec(v)


def centre_line_of(model, obj):
    """A spun board's centre line, right through it: {object: its step, a, b} in world mm, or None (H864)."""
    body, frame = model.board(obj).definition_frame()
    group = getattr(body, "Group", ())
    scaled = next((f for f in group if scale_step(f) is not None), None)     # stretched by FreeCAD's Scale: the spin is under it
    if scaled is not None:
        group = getattr(scale_step(scaled).Base, "Group", ())
    spin = next((f for f in group if f.TypeId == "PartDesign::Revolution"), None)
    if spin is None or spin.BaseFeature is not None or getattr(spin, "SSRevolveKind", "") != "profile":
        return None
    place, box = spin.Profile[0].Placement, exact_box(spin.Shape)
    if not box.isValid():
        return None
    along = place.Rotation.multVec(V(1, 0, 0))
    ends = [(box.getPoint(i) - place.Base).dot(along) for i in range(8)]
    a, b = (place.Base + along * t for t in (min(ends), max(ends)))
    if scaled is not None:
        k, at = factors_of(scale_step(scaled)), scaled.Placement.Base
        a, b = (V(*(k[i] * p[i] + at[i] for i in range(3))) for p in (a, b))
    past = unit(b - a) * (0.06 * (b - a).Length + 2.0)
    back = frame.back()
    a, b = back.pt(a - past), back.pt(b + past)
    return {"object": (scaled or spin).Name, "a": [round(c, 4) for c in a], "b": [round(c, 4) for c in b]}


def fillets_of(model, obj):
    """Each live fillet, chamfer and profile edge on a board, in world mm (H393): what a second pick there resizes.
    Reads each edge from its feature's Base[0] shape so the viewport has the exact pre-fillet edge geometry,
    adjacent face normals/widths, and current radius/size even after moves, property_edit, or FreeCAD edits."""
    dfn = model.definition(obj)
    out = []
    later = {f.Name for f in rolled_back(dfn)}     # rolled back (T312): a later step isn't on the board now
    # A copy's own, made from outside its row or component (worker/outside.py), then the ones in the shared board
    own = [(f, model.outside_edit_frame(f)) for f in model.outside_edits_on(obj)]
    shared = [(f, None) for f in getattr(dfn, "Group", []) if not is_outside_edit(f)]
    for f, frame in shared + own:
        if f.Name in later:
            continue
        shown = model.edge_cuts_shown(f, obj)
        if shown is None and not f.TypeId.endswith(("::Fillet", "::Chamfer")):
            continue
        base = getattr(f, "Base", None)
        if shown:
            base = (f, shown[2])
        elif f.TypeId.startswith("Part::"):
            base = (base, [f"Edge{e[0]}" for e in f.Edges])
        if not base or not base[0] or Part.getShape(base[0]).isNull():
            continue
        bshape = shown[1] if shown else base[0].Shape if f.TypeId.startswith("PartDesign::") else Part.getShape(base[0])
        is_fillet = f.TypeId.endswith("::Fillet")
        if shown:
            meta = {"feature": f.Name, **shown[0]}
        elif f.TypeId.startswith("Part::"):
            _, d1, d2 = f.Edges[0]
            meta = {"feature": f.Name, "kind": "fillet", "radius": round(d1, 4)} if is_fillet else {
                "feature": f.Name, "kind": "chamfer", "size": round(d1, 4), "chamfer_kind": "equal", "flip": False}
            if not is_fillet and abs(d1 - d2) > 1e-9:
                meta.update(chamfer_kind="distances", size2=round(d2, 4))
        elif is_fillet:
            meta = {"feature": f.Name, "kind": "fillet", "radius": round(float(f.Radius.Value), 4)}
        else:
            ctype = str(getattr(f, "ChamferType", "Equal distance"))
            ckind = {"Two distances": "distances", "Distance and Angle": "angle"}.get(ctype, "equal")
            meta = {"feature": f.Name, "kind": "chamfer", "size": round(float(f.Size.Value), 4),
                    "chamfer_kind": ckind, "flip": bool(getattr(f, "FlipDirection", False))}
            if ckind == "distances":
                meta["size2"] = round(float(f.Size2.Value), 4)
            elif ckind == "angle":
                meta["size2"] = round(float(f.Angle.Value), 4)
        if frame is not None:
            meta["outside"] = True
        def world(shape):
            if frame is None:
                return to_world(model, obj, shape)
            placed = shape.copy()
            placed.transformShape(frame.toMatrix())
            return placed

        def world_dir(v):
            return _vec_to_world(model, obj, v) if frame is None else frame.Rotation.multVec(v)
        if "ride" in meta:
            ride = world_dir(meta["ride"])
            meta["ride"] = [round(x / ride.Length, 6) for x in ride]
        for en in base[1]:
            stretch = None
            if not isinstance(en, str):                 # a stopped cut's stretch of its edge
                stretch, en = en, next(iter(model._resolve_local_edges(bshape, [en])), "")
            try:
                edge = bshape.getElement(en)
            except Exception:
                continue
            we = world(edge if stretch is None else Part.makeLine(*stretch))
            if len(we.Vertexes) >= 2:
                pa, pb = we.Vertexes[0].Point, we.Vertexes[-1].Point
            else:
                pa = we.valueAt(we.FirstParameter)
                pb = we.valueAt((we.FirstParameter + we.LastParameter) * 0.5)
            entry = dict(meta, a=[round(pa.x, 4), round(pa.y, 4), round(pa.z, 4)],
                         b=[round(pb.x, 4), round(pb.y, 4), round(pb.z, 4)])
            if is_line(edge) and len(edge.Vertexes) >= 2:
                p0, p1 = edge.Vertexes[0].Point, edge.Vertexes[-1].Point
                along = p1 - p0
                if along.Length > 1e-6:
                    along.normalize()
                    finfo = []
                    for fc in bshape.ancestorsOfType(edge, Part.Face):
                        if not is_flat(fc):
                            finfo = []
                            break
                        n = fc.normalAt(0, 0)
                        into = n.cross(along)
                        if into.Length < 1e-6:
                            continue
                        into.normalize()
                        if (fc.CenterOfMass - p0).dot(into) < 0:
                            into = into * -1
                        spans = [(v.Point - p0).dot(into) for v in fc.Vertexes]
                        width = max(spans) - min(spans)
                        wn = world_dir(n)
                        wi = world_dir(into)
                        finfo.append({"normal": [round(wn.x, 6), round(wn.y, 6), round(wn.z, 6)],
                                      "into": [round(wi.x, 6), round(wi.y, 6), round(wi.z, 6)],
                                      "width": round(float(width), 4)})
                    if len(finfo) == 2:
                        entry["faces"] = finfo
            out.append(entry)
    return out


def _corner(*xyz):
    """A cut's corner in mm without the last bits, which differ between processors and between two reads of a file."""
    return [round(x, 9) for x in xyz]


def cuts_of(model, obj):
    """Each cut-out / added piece on a board, one entry per solid (an array gives one per copy)."""
    dfn = model.definition(obj)
    out = []
    board_bb = None
    patterns = {}
    for f in getattr(dfn, "Group", []):
        if f.TypeId == "PartDesign::LinearPattern":
            for orig in getattr(f, "Originals", []):
                patterns[orig.Name] = f
    later = {f.Name for f in rolled_back(dfn)}
    for f in getattr(dfn, "Group", []):
        if f.TypeId == "PartDesign::Pocket" and getattr(f, "SSOp", "") and f.Name not in later:
            if getattr(f, "SSOutsideTarget", ""):
                continue  # The outside pocket belongs to the row, not to the repeated board definition.
            prof = getattr(f, "Profile", None)
            sk = prof[0] if prof else None
            if sk is None or getattr(sk, "SSRole", "") not in ("rect-profile", "run-profile"):
                continue
            if sk.Shape is None or sk.Shape.isNull():
                continue
            if board_bb is None:
                board_bb = model.world_shape(obj).BoundBox
            sz = sk.Placement.Rotation.multVec(V(0, 0, 1))
            cut_dir = (unit(V(f.Direction)) * (-1 if f.Reversed else 1)
                       if getattr(f, "UseCustomVector", False) else (sz if f.Reversed else sz * -1))
            depth = f.Length.Value if getattr(f, "Type", "") != "ThroughAll" else max(board_bb.DiagonalLength, 100.0)
            lp = patterns.get(f.Name)
            offsets = [V()]
            if lp is not None and int(getattr(lp, "Occurrences", 1)) > 1:
                step = getattr(lp, "SSCutStep", V())
                offsets = [step * k for k in range(int(lp.Occurrences))]
            ranges = json.loads(sk.SSOpRanges) if getattr(sk, "SSOpRanges", "") else {}
            if ranges:
                for key, span in ranges.items():
                    if key.endswith(":copies"):
                        op_id = key[:-len(":copies")]
                        spans = span
                    else:
                        op_id = key
                        spans = [span]
                    for s0, s1 in spans:
                        edges = [sk.Geometry[i].toShape() for i in range(s0, s1) if i < len(sk.Geometry) and not sk.getConstruction(i)]
                        if not edges:
                            continue
                        try:
                            face = Part.Face(Part.Wire(Part.__sortEdges__(edges)))
                            face.Placement = sk.Placement
                            ext_shape = face.extrude(cut_dir * depth)
                        except Exception:
                            continue
                        bb = to_world(model, obj, ext_shape).BoundBox
                        if bb.intersect(board_bb):
                            bb = bb.intersected(board_bb)
                        out.append({"op": op_id, "kind": "cut",
                                    "lo": _corner(bb.XMin, bb.YMin, bb.ZMin), "hi": _corner(bb.XMax, bb.YMax, bb.ZMax)})
                continue
            for w in sk.Shape.Wires:
                if not w.isClosed():
                    continue
                try:
                    face = Part.Face(w)
                    ext_shape = face.extrude(cut_dir * depth)
                except Exception:
                    continue
                for off in offsets:
                    shifted = ext_shape.translated(off) if off.Length > 0 else ext_shape
                    bb = to_world(model, obj, shifted).BoundBox
                    if bb.intersect(board_bb):
                        bb = bb.intersected(board_bb)
                    out.append({"op": f.SSOp, "kind": "cut",
                                "lo": _corner(bb.XMin, bb.YMin, bb.ZMin), "hi": _corner(bb.XMax, bb.YMax, bb.ZMax)})
            continue
    return out


def material_of(model, obj):
    return getattr(model.definition(obj), "SSMaterial", "") or ""


def component_of(model, obj):
    ref = model.board(obj)
    if ref.is_mirror:
        base = component_of(model, ref.mirror_source)
        return f"{base} (mirrored)" if base else None
    return (getattr(repeated_by(obj), "ComponentName", "") or None) if ref.is_instance else None


# ---------- glTF writer (pure python, flat-shaded, mm -> m, Z-up -> Y-up) ----------
PALETTE = {
    "white oak": (0.78, 0.64, 0.45),
    "western red cedar": (0.66, 0.38, 0.24),
    "": (0.82, 0.80, 0.76),
}


def material_color(key):
    if key in wood.SPECIES:
        return wood.SPECIES[key][10]
    return PALETTE.get(key, (0.7, 0.7, 0.7) if key else PALETTE[""])


_MESH_CACHE = {}
_BREP_FLAG_RE = re.compile(r"(?m)^[01]{7}$")
_NEG_ZERO_RE = re.compile(r"(?<!\S)-0(?=\s|$)")


def shape_fingerprint(ws):
    """Geometry fingerprint of a world shape that survives a document reopen/reload (unlike Shape.hashCode()).

    Uses OCCT's exact B-Rep serialization with transient TShape flags and signed -0 normalized so identical
    reopened/rebuilt geometry hits cache without re-tessellating (H351).
    """
    if ws is None or ws.isNull():
        return None
    try:
        brep = ws.exportBrepToString()
    except Exception:
        return None
    norm = _NEG_ZERO_RE.sub("0", _BREP_FLAG_RE.sub("", brep))
    return hashlib.sha1(norm.encode("ascii", "ignore")).hexdigest()


def shape_key(obj):
    """Identity of a board's world geometry, from FreeCAD's own shape handles: it changes exactly
    when a feature recomputes or a placement moves (about 10 us, versus ms for any geometric check)."""
    return BoardRef(None, obj).shape_key()


def export_key(model, signature):
    """A recycled handle in a new Model must go through the B-Rep fingerprint check.
    Session replaces Model on every document swap, including rebuild and staged reload. A weak
    reference distinguishes even concurrent models without keeping a closed document alive."""
    return weakref.ref(model), signature


_ENTRY_CACHE = {}


def tessellated(ws):
    """(shape, its points, its triangles), its big curved faces coarser, as `mesh_sag` allows (H855).

    Two passes. The faces that stay at MESH_SAG go first, together; then the whole shape at the finest sag of the rest:
    FreeCAD keeps the first ones' mesh, and the others take their shared edges from it. (Face by face, each at its own
    sag, two curved neighbours cut their shared edge differently and leave gaps.) With a coarse face it is a copy that
    is meshed, since FreeCAD measures a shape's BoundBox by the mesh it holds (H325)."""
    sags = [mesh_sag(f) for f in ws.Faces]
    coarse = min((sag for sag in sags if sag > MESH_SAG), default=MESH_SAG)
    if coarse > MESH_SAG:
        ws = ws.copy()
        fine = [face for sag, face in zip(sags, ws.Faces) if sag == MESH_SAG]
        if fine:
            Part.Compound(fine).tessellate(MESH_SAG)
    return (ws, *ws.tessellate(coarse))


def mesh_of(bid, obj, model):
    """Tessellate a board only when its world shape changed since the last export."""
    sig = export_key(model, shape_key(obj))
    hit = _MESH_CACHE.get(bid)
    if hit and hit[0] == sig:
        return hit[1]
    ws = model.world_shape(obj)
    fp = shape_fingerprint(ws)
    if hit and len(hit) == 3 and fp is not None and hit[2] == fp:
        _MESH_CACHE[bid] = (sig, hit[1], fp)
        return hit[1]
    _, verts, tris = tessellated(ws)
    pos, nor = [], []
    for a, b, c in tris:
        pa, pb, pc = verts[a], verts[b], verts[c]
        n = (pb - pa).cross(pc - pa)
        n = n.normalize() if n.Length > 1e-12 else V(0, 0, 1)
        for p in (pa, pb, pc):
            pos += [p.x / 1000, p.z / 1000, -p.y / 1000]
            nor += [n.x, n.z, -n.y]
    packed = None
    if pos:
        xs, ys, zs = pos[0::3], pos[1::3], pos[2::3]
        packed = (struct.pack(f"<{len(pos)}f", *pos), struct.pack(f"<{len(nor)}f", *nor), len(pos) // 3,
                  [min(xs), min(ys), min(zs)], [max(xs), max(ys), max(zs)])
    _MESH_CACHE[bid] = (sig, packed, fp)
    return packed


# ---------- per-board mesh files for the viewport (T3) ----------
_MESH_FILES = {}    # (outdir, board id) -> (export_key, the shape it was read from, the file's name, brep fingerprint)

OPEN_INDEX = "open_index.json"
OPEN_INDEX_FORMAT = "napkin-open-index/1"
ENTRY_CORE_KEYS = ("id", "material", "component", "grain", "across", "world_bbox", "size", "volume_mm3", "cuts", "fillets", "scale", "centre_line")
_INDEX_BOARD_KEYS = ENTRY_CORE_KEYS + ("stock_frame", "mesh", "ghost", "color", "family", "array", "assembly",
                                       "assembly_kind", "row", "station", "empty_slots", "hidden", "mirror_plane", "ties")


def worker_version():
    """The worker's hash (serve.worker_identity): an open index from another worker build is ignored."""
    try:
        from serve import worker_identity
        return worker_identity()
    except Exception:
        return None


def _valid_mesh_name(meshes_dir, name):
    if not isinstance(name, str) or not name or os.path.basename(name) != name:
        return False
    try:
        st = os.stat(os.path.join(meshes_dir, name))
        return stat.S_ISREG(st.st_mode) and st.st_size > 0
    except OSError:
        return False


def write_open_index(outdir, file_sha, boards, *, worker_ver=None):
    """Write `outdir/open_index.json` atomically for a saved model: file sha256, worker version, and board list (H831)."""
    ver = worker_ver or worker_version()
    if not outdir or not file_sha or not ver:
        return False
    payload = {"format": OPEN_INDEX_FORMAT, "file_sha256": file_sha, "worker": ver,
               "boards": [dict(b, broken_ties=[]) for b in boards]}
    path = os.path.join(outdir, OPEN_INDEX)
    tmp = path + ".tmp"
    try:
        os.makedirs(outdir, exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, separators=(",", ":"))
        os.replace(tmp, path)
        return True
    except OSError:
        _remove(outdir, os.path.basename(tmp))
        return False


def load_open_index(model, outdir, file_sha, doc_bodies, frame_cache, *, worker_ver=None):
    """Validate `outdir/open_index.json` against `file_sha`, this worker, `doc_bodies`, and every referenced mesh/ghost
    file. On a match, seed _ENTRY_CACHE, _MESH_FILES, ghost caches, and `frame_cache` and return the board list;
    in any doubt return None without touching any cache (H831)."""
    ver = worker_ver or worker_version()
    if not outdir or not file_sha or not ver:
        return None
    try:
        with open(os.path.join(outdir, OPEN_INDEX), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    if (not isinstance(data, dict) or data.get("format") != OPEN_INDEX_FORMAT
            or data.get("file_sha256") != file_sha or data.get("worker") != ver):
        return None
    boards = data.get("boards")
    if not isinstance(boards, list) or len(boards) != len(doc_bodies):
        return None
    meshes_dir = os.path.join(outdir, "meshes")
    out = []
    for b, expected_bid in zip(boards, doc_bodies):
        if (not isinstance(b, dict) or b.get("id") != expected_bid
                or not all(k in b for k in _INDEX_BOARD_KEYS)
                or not _valid_mesh_name(meshes_dir, b["mesh"])
                or not isinstance(b["ties"], list)
                or (b["stock_frame"] is not None and not isinstance(b["stock_frame"], dict))):
            return None
        ghost = b["ghost"]
        if not isinstance(ghost, str) or (ghost and not _valid_mesh_name(meshes_dir, ghost)):
            return None
        out.append(dict(b, broken_ties=[]))
    from plane_fit import snapshot_key
    for b in out:
        bid = b["id"]
        obj = doc_bodies[bid]
        ref = model.board(obj)
        sk = ref.shape_key()
        sig = export_key(model, sk)
        _ENTRY_CACHE[bid] = ((sig, material_of(model, obj), component_of(model, obj), model.grain_key(obj)),
                             {k: b[k] for k in ENTRY_CORE_KEYS})
        _MESH_FILES[(outdir, bid)] = (sig, ref.held_shape(), b["mesh"], None)
        fkey, fshapes = snapshot_key(obj, ref=ref, sk=sk)
        frame_cache[obj.Name] = (fkey, fshapes, b["stock_frame"])
        if ref.shown.steps_back:
            ck = (outdir, bid)
            dfn = ref.definition
            if not b["ghost"]:
                _GHOST_FILES.pop(ck, None)
                _GHOST_EMPTY[ck] = _ghost_state_key(model, dfn)
            else:
                later = [f for f in rolled_back(dfn) if f.isValid() and not f.Shape.isNull()]
                if later:
                    _GHOST_EMPTY.pop(ck, None)
                    _GHOST_FILES[ck] = (export_key(model, (later[-1].Shape.hashCode(), str(ref.definition_frame()[1].steps))), b["ghost"])
    return out


def _pv3(points):
    """Points as a Godot PackedVector3Array in Godot's own binary format (var_to_bytes): the viewport reads
    it with one native call. Type 36, count, then float32 x y z."""
    flat = []
    for p in points:
        flat += (p[0], p[1], p[2])
    return struct.pack("<II", 36, len(points)) + struct.pack(f"<{len(flat)}f", *flat)


def _pi32(values):
    """Integers as a Godot PackedInt32Array in Godot's binary format (var_to_bytes): type 30, count, then int32s."""
    return struct.pack("<II", 30, len(values)) + struct.pack(f"<{len(values)}i", *values)


def edge_preview(model, op, outdir):
    """The step's input mesh and one segment of each picked edge, in the same world frame."""
    board, _, _, feat = model.edge_step(op)
    _, base, names = model._edge_link(feat)
    ws = to_world(model, board, base.Shape)
    picked = []
    data = _mesh_bytes(ws, marks=(set(names), picked))
    if not picked or len(picked) != len(set(names)):
        raise OpError("Some of this step’s edges could not be shown. Check the step in FreeCAD.")
    mesh = _write_mesh(os.path.join(outdir, "meshes"), "edge-edit", data)
    return dict(mesh=mesh, picked=picked)


def _mesh_bytes(ws, *, corners=True, marks=None):
    """Triangles, normals, edge segments and corners (model mm). A board's file (`corners`) then says which FreeCAD
    face and edge each piece belongs to (T282), so a click on a curved face or edge can pick all of it: face runs
    (how many triangles each face has, in triangle order) and edge runs (how many segments each edge has, in segment
    order). Shape.tessellate lists triangles face by face in `ws.Faces` order, and a face's own triangulation (made
    by that call) counts its triangles without meshing again. Where FreeCAD dropped a degenerate triangle at a pole
    the faces' own tessellations count them instead; if that still doesn't add up, the face runs are left empty
    and the viewport groups that board's triangles itself (as before T282)."""
    ws, verts, tris = tessellated(ws)
    pos, nor = [], []
    for a, b, c in tris:
        pa, pb, pc = verts[a], verts[b], verts[c]
        n = (pb - pa).cross(pc - pa)
        n = n.normalize() if n.Length > 1e-12 else V(0, 0, 1)
        pos += (pa, pc, pb)
        nor += (n, n, n)
    edges, edge_runs = [], []
    # A seam (where a round face's surface meets itself: down a dowel, a hole's wall, round a ball) is FreeCAD's
    # bookkeeping, not an edge of the wood: it isn't drawn (H848). It keeps its place in the runs with no segments.
    seams = {e.hashCode() for f in ws.Faces if not is_flat(f)
             for e in f.Edges if e.isSeam(f)}
    for index, e in enumerate(ws.Edges, 1):
        if e.Degenerated or e.hashCode() in seams:
            # A fillet's corner where it closes to a point (three rounded edges meeting) has an edge with no 3D curve:
            # discretize() makes up points for it, far from the board, which the window drew as stray dots (H647).
            pts = []
        elif is_line(e) and len(e.Vertexes) == 2:
            pts = [e.Vertexes[0].Point, e.Vertexes[1].Point]
        else:
            pts = e.discretize(Deflection=edge_sag(e))
        for i in range(len(pts) - 1):
            edges += (pts[i], pts[i + 1])
        if marks and len(pts) >= 2 and f"Edge{index}" in marks[0]:
            marks[1].append([list(pts[0]), list(pts[1])])
        edge_runs.append(max(len(pts) - 1, 0))
    data = _pv3(pos) + _pv3(nor) + _pv3(edges) + _pv3([v.Point for v in ws.Vertexes] if corners else [])
    if not corners:
        return data                         # a ghost: drawn, never picked
    faces = ws.Faces
    face_runs = [f.countTriangles() for f in faces]
    if sum(face_runs) != len(tris):         # degenerate triangles dropped at a pole (spheres, revolved ends)
        face_runs = [len(f.tessellate(mesh_sag(f))[1]) for f in faces]
        if sum(face_runs) != len(tris):
            face_runs = []
    return data + _pi32(face_runs) + _pi32(edge_runs)


def _write_mesh(folder, stem, data):
    name = f"{stem}-{hashlib.sha1(data).hexdigest()[:16]}.bin"
    path = os.path.join(folder, name)
    if not os.path.exists(path):
        os.makedirs(folder, exist_ok=True)
        with open(path + ".tmp", "wb") as f:
            f.write(data)
        os.replace(path + ".tmp", path)
    return name


def _remove(folder, name):
    try:
        os.remove(os.path.join(folder, name))
    except OSError:
        pass


_GHOST_FILES = {}   # (outdir, board id) -> (the later step's shape key and placement, the file's name)
_GHOST_EMPTY = {}   # (outdir, board id) -> state key when the board has no rolled-back steps (H738)


def _ghost_state_key(model, dfn):
    """Everything ghost_mesh_file needs to know whether a board has any rolled-back step (H738)."""
    tip = getattr(dfn, "Tip", None)
    names = []
    end = ""
    for f in getattr(dfn, "Group", ()):
        names.append(f.Name)
        if row_answers(f).on_host:
            h = getattr(f, "SSHistoryEnd", None)
            end = h.Name if h is not None else ""
            bf = getattr(f, "BaseFeature", None)
            if bf is not None:
                tip = bf
    return (
        weakref.ref(model),
        tip.Name if tip is not None else "",
        tip.Shape.hashCode() if tip is not None and not tip.Shape.isNull() else 0,
        end,
        tuple(names),
    )


def ghost_mesh_file(bid, obj, model, outdir, *, ref=None):
    """A rolled-back board's finished shape (T312): the last later step FreeCAD could build, which keeps its Shape
    in the Body while Tip is earlier (probes/H405-board-history.py), in the world, written like a board's file but
    with no corners (nothing snaps to a ghost). "" when the board is at its last step."""
    if ref is None:
        ref = model.board(obj)
    if not ref.shown.steps_back:
        return ""
    dfn = ref.definition
    cache_key = (outdir, bid)
    state_key = _ghost_state_key(model, dfn)
    if _GHOST_EMPTY.get(cache_key) == state_key and cache_key not in _GHOST_FILES:
        return ""
    later = [f for f in rolled_back(dfn) if f.isValid() and not f.Shape.isNull()]
    folder = os.path.join(outdir, "meshes")
    old = _GHOST_FILES.get(cache_key)
    if not later:
        if old:
            _GHOST_FILES.pop(cache_key, None)
            _remove(folder, old[1])
        _GHOST_EMPTY[cache_key] = state_key
        return ""
    _GHOST_EMPTY.pop(cache_key, None)
    last = later[-1]
    sig = export_key(model, (last.Shape.hashCode(), str(ref.definition_frame()[1].steps)))
    if old and old[0] == sig and os.path.exists(os.path.join(folder, old[1])):
        return old[1]
    name = _write_mesh(folder, f"{bid}-ghost", _mesh_bytes(to_world(model, obj, last.Shape), corners=False))
    if old and old[1] != name:
        _remove(folder, old[1])
    _GHOST_FILES[cache_key] = (sig, name)
    return name


def board_mesh_file(bid, obj, model, outdir, *, ws=None, fp=None, sk=None, ref=None):
    """The board's file: triangles and normals (model mm, Z-up; listed clockwise from outside, as Godot draws front
    faces), then FreeCAD's own edges and corners for snapping.

    Named from its contents (H266), so a board keeps its name across a reopen or a rebuild and the viewport keeps it
    on screen. `export_key` is the fast path within one document; across a reopen/reload/rebuild, `shape_fingerprint`
    recognises unchanged geometry without re-tessellating (H351). The shape is kept with the key so a freed handle
    can't come back as another shape's."""
    if ref is None:
        ref = model.board(obj)
    if sk is None:
        sk = ref.shape_key()
    sig = export_key(model, sk)
    folder = os.path.join(outdir, "meshes")
    old = _MESH_FILES.get((outdir, bid))
    if old and old[0] == sig and os.path.exists(os.path.join(folder, old[2])):
        return old[2]
    if ws is None:
        ws = model.world_shape(obj)
    if fp is None:
        fp = shape_fingerprint(ws)
    if old and len(old) == 4 and fp is not None and old[3] == fp and os.path.exists(os.path.join(folder, old[2])):
        _MESH_FILES[(outdir, bid)] = (sig, ref.held_shape(), old[2], fp)
        return old[2]
    name = _write_mesh(folder, bid, _mesh_bytes(ws))
    if old and old[2] != name:
        try:
            os.remove(os.path.join(folder, old[2]))
        except OSError:
            pass
    _MESH_FILES[(outdir, bid)] = (sig, ref.held_shape(), name, fp)
    return name


def write_glb(model, path, progress=None):
    """Every shown board to a glb, whole or not at all. Returns how many boards are in it. `progress(done, total)` is
    called after each board is meshed (H521)."""
    total = sum(1 for o in model.bodies().values() if not getattr(o, "SSHidden", False))
    done = 0
    bin_parts, accessors, views, meshes, nodes, mats = [], [], [], [], [], []
    mat_index = {}
    offset = 0

    def add_view(data, target):
        nonlocal offset
        pad = (-len(data)) % 4
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(data), "target": target})
        bin_parts.append(data + b"\x00" * pad)
        offset += len(data) + pad
        return len(views) - 1

    for bid, obj in model.bodies().items():
        if getattr(obj, "SSHidden", False):
            continue                                  # hidden boards stay out of renders (T28, I37)
        mesh = mesh_of(bid, obj, model)
        done += 1
        if progress:
            progress(done, total)
        if mesh is None:
            continue
        pdata, ndata, count, lo, hi = mesh
        pv = add_view(pdata, 34962)
        accessors.append({"bufferView": pv, "componentType": 5126, "count": count, "type": "VEC3",
                          "min": lo, "max": hi})
        pa_i = len(accessors) - 1
        nv = add_view(ndata, 34962)
        accessors.append({"bufferView": nv, "componentType": 5126, "count": count, "type": "VEC3"})
        na_i = len(accessors) - 1
        m = material_of(model, obj)
        if m not in mat_index:
            r, g, b = material_color(m)
            mat = {"name": m or "unassigned",
                   "pbrMetallicRoughness": {"baseColorFactor": [r, g, b, 1], "metallicFactor": 0, "roughnessFactor": 0.8}}
            if m in wood.SPECIES:                     # for Blender (tools/render.py): the textures and their real size (T15)
                sp = wood.SPECIES[m]
                tdir = os.path.normpath(os.path.join(HERE, "..", "materials", "textures"))
                mat["extras"] = {"wood": sp[0], "texture": os.path.join(tdir, sp[7] + ".jpg"),
                                 "texture_grain_along": sp[8], "texture_size_mm": sp[9],
                                 "end_texture": os.path.join(tdir, m + "_end.jpg"), "end_size_mm": wood.END_SIZE_MM}
            mats.append(mat)
            mat_index[m] = len(mats) - 1
        meshes.append({"name": bid, "primitives": [{"attributes": {"POSITION": pa_i, "NORMAL": na_i},
                                                    "material": mat_index[m]}]})
        nodes.append({"name": bid, "mesh": len(meshes) - 1,
                      "extras": {"body_id": bid, "material": m, "component": component_of(model, obj),
                                 "grain_zup": list(model.grain_world(obj)), "across_zup": list(model.grain_world(obj, "across")),
                                 "state": "confirmed"}})

    tmp = path + ".tmp"
    if not nodes:  # nothing solid yet (e.g. only rectangles): valid, empty glTF
        js = json.dumps({"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": []}]}).encode()
        js += b" " * ((-len(js)) % 4)
        with open(tmp, "wb") as f:
            f.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js)))
            f.write(struct.pack("<I4s", len(js), b"JSON")); f.write(js)
        os.replace(tmp, path)
        return 0
    gltf = {"asset": {"version": "2.0", "generator": "Napkin worker 0.2"},
            "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}],
            "nodes": nodes, "meshes": meshes, "materials": mats,
            "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": offset}]}
    js = json.dumps(gltf).encode()
    js += b" " * ((-len(js)) % 4)
    binblob = b"".join(bin_parts)
    total = 12 + 8 + len(js) + 8 + len(binblob)
    with open(tmp, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total))
        f.write(struct.pack("<I4s", len(js), b"JSON")); f.write(js)
        f.write(struct.pack("<I4s", len(binblob), b"BIN\x00")); f.write(binblob)
    os.replace(tmp, path)
    return len(nodes)


# ---------- STEP export (evaluated world shapes, H314/H317) ----------
def write_step(model, path):
    """Export all visible boards as evaluated world-space solids to STEP (H314/H317).
    FreeCAD's assembly STEP export drops a Draft Link Array's world Placement, so we export
    the evaluated world shapes directly so every member keeps its exact world bounds."""
    solids = []
    for obj in model.bodies().values():
        if getattr(obj, "SSHidden", False):
            continue
        ws = model.world_shape(obj)
        if ws is not None and not ws.isNull():
            solids.extend(ws.Solids)
    if not solids:
        return 0
    compound = Part.makeCompound(solids)
    base, ext = os.path.splitext(str(path))
    tmp = f"{base}.tmp{ext or '.step'}"
    compound.exportStep(tmp)
    os.replace(tmp, str(path))
    return len(solids)


# ---------- 3MF export for a slicer (H507) ----------
PRINT_LINEAR_MM = 0.01       # FreeCAD's mesher at a fine tolerance: a curve is off by at most this much
PRINT_ANGULAR_RAD = 0.1


def print_file_name(model_path, outdir):
    """The 3MF's path (H520): an 8.3 name (letters, digits, underscores; at most 8 before .3mf) that older printers and FAT
    drives read: "wall mount" -> wall_mou.3mf. A different model that shortens to the same 8 characters gets a digit
    (wall_mo1.3mf); outdir/.print_names.json remembers which model owns which name."""
    stem = re.sub(r"[^A-Za-z0-9_]", "", os.path.splitext(os.path.basename(model_path))[0].replace(" ", "_")) or "model"
    stem = stem[:8]
    book_path = os.path.join(outdir, ".print_names.json")
    try:
        book = json.load(open(book_path))
    except (OSError, ValueError):
        book = {}
    me = os.path.abspath(model_path)
    name = stem
    n = 0
    while book.get(name, me) != me:
        n += 1
        name = stem[:8 - len(str(n))] + str(n)
    book[name] = me
    os.makedirs(outdir, exist_ok=True)
    with open(book_path, "w") as f:
        json.dump(book, f)
    return os.path.join(outdir, name + ".3mf")


def write_3mf(model, path, targets=None, progress=None):
    """The boards' world solids as a 3MF in millimetres, each board its own object (H507). `targets` are board IDs
    (None or empty: every board that isn't hidden). Meshes live in a throwaway document, so the model, its history
    and its save state stay as they were. The model sits on the bed's centre: its footprint centred on the origin at X and Y,
    its lowest point at Z = 0, the boards' relative positions unchanged (H520). `progress(done, total)` is called after each board (H521). Returns [{"body", "volume_mm3" (the solid's), "mesh_mm3"}]."""
    import Mesh
    import MeshPart
    wanted = list(targets or [])
    bodies = model.bodies()
    chosen = [(bid, bodies[bid]) for bid in wanted if bid in bodies] if wanted else \
        [(bid, o) for bid, o in bodies.items() if not getattr(o, "SSHidden", False)]
    scratch = App.newDocument("NapkinPrint")
    made = []
    try:
        feats = []
        for n, (bid, obj) in enumerate(chosen, 1):
            if progress:
                progress(n - 1, len(chosen))
            ws = model.world_shape(obj)
            if ws is None or ws.isNull() or not ws.Solids:
                continue
            mesh = MeshPart.meshFromShape(Shape=ws, LinearDeflection=PRINT_LINEAR_MM, AngularDeflection=PRINT_ANGULAR_RAD)
            f = scratch.addObject("Mesh::Feature", re.sub(r"\W", "_", bid) or "board")
            f.Label = bid
            f.Mesh = mesh
            feats.append(f)
            made.append({"body": bid, "volume_mm3": ws.Volume, "mesh_mm3": mesh.Volume})
        if not feats:
            raise ValueError("no boards to print")
        boxes = [f.Mesh.BoundBox for f in feats]
        dx = -(min(b.XMin for b in boxes) + max(b.XMax for b in boxes)) / 2
        dy = -(min(b.YMin for b in boxes) + max(b.YMax for b in boxes)) / 2
        dz = -min(b.ZMin for b in boxes)
        for f in feats:
            mesh = f.Mesh.copy()
            mesh.translate(dx, dy, dz)
            f.Mesh = mesh
        tmp = os.path.join(os.path.dirname(path) or ".", "." + os.path.basename(path).replace(".3mf", "") + ".tmp.3mf")
        Mesh.export(feats, tmp)
        os.replace(tmp, path)
    finally:
        App.closeDocument(scratch.Name)
    return made


# ---------- a 3D model a browser can open (H508) ----------
WEB_VIEWER = os.path.join(HERE, "web_viewer", "model-viewer.min.js")    # Google's <model-viewer> (Apache-2.0), kept in the repo


def write_web_model(model, folder, title, progress=None):
    """A folder with model.glb (write_glb: the boards, their wood colours) and an index.html that shows it: orbit, zoom.
    Works offline from file://: Chrome refuses module scripts and fetches from file://, so index.html carries the viewer's
    script and the model inline; model.glb stays beside it for anything else. Returns the number of boards in the glb."""
    import base64
    import html
    os.makedirs(folder, exist_ok=True)
    glb = os.path.join(folder, "model.glb")
    count = write_glb(model, glb, progress)
    if not count:
        raise ValueError("no boards to show")
    data = open(glb, "rb").read()
    script = open(WEB_VIEWER, encoding="utf-8").read().replace("</script", "<\\/script")
    page = _WEB_PAGE.replace("{title}", html.escape(title)).replace("{count}", "%d board%s" % (count, "" if count == 1 else "s")) \
        .replace("{glb}", base64.b64encode(data).decode()).replace("{script}", script)
    tmp = os.path.join(folder, ".index.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(page)
    os.replace(tmp, os.path.join(folder, "index.html"))
    import shutil
    shutil.copy(os.path.join(HERE, "web_viewer", "LICENSE-model-viewer.txt"), folder)
    return count


_WEB_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>html,body{margin:0;height:100%;background:#eceae4;font:14px -apple-system,sans-serif;color:#2d3037}
model-viewer{width:100%;height:100%;--poster-color:transparent}
p{position:fixed;left:12px;bottom:10px;margin:0;opacity:.7}
#wait{position:fixed;inset:0;display:flex;align-items:center;justify-content:center;font-size:18px;color:#b87300;pointer-events:none}</style></head><body>
<model-viewer id="m" alt="{title}" camera-controls touch-action="pan-y" shadow-intensity="1" exposure="1"
  environment-image="neutral" interaction-prompt="none"></model-viewer>
<div id="wait">Loading…</div>
<p>{title}: {count}. Drag to orbit, scroll to zoom, shift-drag to pan.</p>
<script type="module">{script}</script>
<script type="module">
const b = Uint8Array.from(atob("{glb}"), c => c.charCodeAt(0));
document.getElementById("m").src = URL.createObjectURL(new Blob([b], {type: "model/gltf-binary"}));
document.getElementById("m").addEventListener("load", () => document.getElementById("wait").remove());
</script></body></html>
"""


# ---------- TechDraw page ----------
def drawing_sources(doc):
    """Visible document objects to project on a TechDraw page (standalone bodies + LinearPattern hosts + Draft Link Arrays)."""
    out = []
    for o in doc.Objects:
        if not getattr(o, "Visibility", True):
            continue
        if is_board(o):
            if not getattr(o, "SSHidden", False) and BoardRef(None, o).outside_tip is None:
                out.append(o)
        elif is_outside_feature(o) or is_row_host(o) or row_answers(o).is_link_array:
            out.append(o)
    return out


def add_drawing_page(doc, objs, *, plans_box=None):
    import TechDraw  # noqa: F401  (registers types)
    import glob
    page = doc.addObject("TechDraw::DrawPage", "Plans" if plans_box else "Drawing")
    scale = 1.0
    if plans_box:
        width, depth, height = [plans_box[i + 3] - plans_box[i] for i in range(3)]
        # Four 210 x 148.5 mm cells, with gutters for the overall dimensions.
        iso_width = (width + depth) / math.sqrt(2)
        iso_height = (width + depth + 2 * height) / math.sqrt(6)
        needed = max(width / 166, depth / 166, iso_width / 166,
                     height / 104, depth / 104, iso_height / 104, 1)
        decade = 10 ** math.floor(math.log10(needed))
        scale = 1 / next(d * decade for d in (1, 2, 5, 10) if d * decade >= needed)
        page.ProjectionType = "Third angle"
        page.Scale = scale
    tpl = doc.addObject("TechDraw::DrawSVGTemplate", "Template")
    cands = glob.glob(os.path.join(App.getResourceDir(), "Mod/TechDraw/Templates/**/A3_Landscape_blank.svg"),
                      recursive=True)
    if cands:
        tpl.Template = cands[0]
    page.Template = tpl
    views = {}
    for name, direction, xdir, pos in [
        ("Front", V(0, -1, 0), V(1, 0, 0), (150, 190)),
        ("Top", V(0, 0, 1), V(1, 0, 0), (150, 90)),
        ("Right", V(1, 0, 0), V(0, 1, 0), (330, 190)),
        ("Iso", V(1, -1, 1), V(1, 1, 0), (330, 90)),
    ]:
        v = doc.addObject("TechDraw::DrawViewPart", name)
        page.addView(v)
        v.Source = objs
        v.Direction = direction
        v.XDirection = xdir
        if plans_box:
            v.ScaleType = "Page"
            pos = (105 if name in ("Front", "Top") else 315, 222 if name in ("Top", "Iso") else 75)
        else:
            v.Scale = 1.0
        v.X, v.Y = pos
        views[name] = v
    doc.recompute()
    if plans_box:
        for label, view, axis, x, y in [
            ("Width", views["Front"], 0, 0, -height * scale / 2 - 9),
            ("Height", views["Front"], 1, -width * scale / 2 - 10, 0),
            ("Depth", views["Top"], 1, -width * scale / 2 - 10, 0),
        ]:
            dim = doc.addObject("TechDraw::DrawViewDimExtent", label)
            dim.Type = "DistanceY" if axis else "DistanceX"
            dim.DirExtent = axis
            dim.Source = [(view, "")]
            dim.References2D = [(view, "")]
            page.addView(dim)
            dim.Label = label
            dim.X, dim.Y = x, y
        doc.recompute()
        page.addProperty("App::PropertyLinkList", "NapkinViews", "Plans")
        page.NapkinViews = list(views.values())
    return page, views


def _board_local_shape(shape):
    """Transform a copy of `shape` into its canonical right-handed principal frame:
    X = Length (0..L), Y = Width (0..W), Z = Thickness (0..T) with L >= W >= T."""
    # Pick dominant planar face normals weighted by area so rotated boards align to their own faces.
    normal_weights = []
    for f in getattr(shape, "Faces", ()):
        try:
            if not is_flat(f):
                continue
            n = f.normalAt(0.5, 0.5)
            if n.Length < 1e-6:
                continue
            n = App.Vector(n.x, n.y, n.z)
            n.normalize()
            # Canonicalize sign so opposing parallel faces merge into one axis.
            if (n.x < -1e-6) or (abs(n.x) <= 1e-6 and n.y < -1e-6) or (abs(n.x) <= 1e-6 and abs(n.y) <= 1e-6 and n.z < 0):
                n = n * -1.0
            merged = False
            for idx, (ax, wt) in enumerate(normal_weights):
                if abs(ax.dot(n)) > 0.999:
                    normal_weights[idx] = (ax, wt + f.Area)
                    merged = True
                    break
            if not merged:
                normal_weights.append((n, f.Area))
        except Exception:
            continue
    normal_weights.sort(key=lambda item: -item[1])
    basis = []
    for ax, _ in normal_weights:
        if all(abs(ax.dot(b)) < 1e-3 for b in basis):
            basis.append(ax)
            if len(basis) == 3:
                break
    for fallback in (V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)):
        if len(basis) == 3:
            break
        if all(abs(fallback.dot(b)) < 0.9 for b in basis):
            # Gram-Schmidt orthogonalize
            vec = App.Vector(fallback)
            for b in basis:
                vec = vec - b * vec.dot(b)
            if vec.Length > 1e-6:
                vec.normalize()
                basis.append(vec)
    if len(basis) < 3:
        basis = [V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)]

    # The shape's own extent along each basis axis, sorted L >= W >= T. Read from the shape turned square to the axes,
    # not from its corners: a ball has only its two poles and a dowel two points on its seam (H848).
    turned = shape.copy()
    turned.transformShape(App.Matrix(*basis[0], 0.0, *basis[1], 0.0, *basis[2], 0.0, 0.0, 0.0, 0.0, 1.0))
    bb = exact_box(turned)
    if not bb.isValid():
        return shape.copy(), 1.0, 1.0, 1.0
    extents = [(bb.XLength, bb.XMin, bb.XMax, basis[0]), (bb.YLength, bb.YMin, bb.YMax, basis[1]),
               (bb.ZLength, bb.ZMin, bb.ZMax, basis[2])]
    extents.sort(key=lambda item: -item[0])
    L, u0, _, u = extents[0]
    W, v0, _, v = extents[1]
    T, w0, w1, w = extents[2]
    # Enforce right-handed frame (u x v == w).
    if u.cross(v).dot(w) < 0:
        w = w * -1.0
        w0 = -w1
    # Transform world point p -> (dot(p, u) - u0, dot(p, v) - v0, dot(p, w) - w0).
    m = App.Matrix(
        u.x, u.y, u.z, -u0,
        v.x, v.y, v.z, -v0,
        w.x, w.y, w.z, -w0,
        0.0, 0.0, 0.0, 1.0,
    )
    local = shape.copy()
    local.transformShape(m)
    return local, L, W, T


def part_shape_signature(local_shape, L, W, T):
    """Proper-rotation (SE(3)) shape signature in the part's own frame.

    Copies placed or rotated differently produce the same digest; a board with a mortise, tenon, dado, hole or
    chamfer produces a different digest; an asymmetric mirrored pair produces two distinct digests."""
    vol = round(float(local_shape.Volume), 0)
    n_faces = len(local_shape.Faces)
    areas = tuple(sorted(round(float(f.Area), 0) for f in local_shape.Faces))
    cx, cy, cz = L / 2.0, W / 2.0, T / 2.0
    pts = [(v.Point.x - cx, v.Point.y - cy, v.Point.z - cz) for v in local_shape.Vertexes]
    # Proper rotations mapping the canonical box onto itself (determinant +1).
    rotations = [
        lambda x, y, z: (x, y, z),
        lambda x, y, z: (x, -y, -z),
        lambda x, y, z: (-x, y, -z),
        lambda x, y, z: (-x, -y, z),
    ]
    if abs(L - W) < 0.2:
        rotations.extend([
            lambda x, y, z: (y, -x, z), lambda x, y, z: (-y, x, z),
            lambda x, y, z: (y, x, -z), lambda x, y, z: (-y, -x, -z),
        ])
    if abs(W - T) < 0.2:
        rotations.extend([
            lambda x, y, z: (x, z, -y), lambda x, y, z: (x, -z, y),
            lambda x, y, z: (-x, z, y), lambda x, y, z: (-x, -z, -y),
        ])
    if abs(L - T) < 0.2:
        rotations.extend([
            lambda x, y, z: (z, y, -x), lambda x, y, z: (-z, y, x),
            lambda x, y, z: (z, -y, x), lambda x, y, z: (-z, -y, -x),
        ])
    # Snap coordinates with a small positive bias so exact .x5 midpoints don't flip on 1e-6 pattern float noise.
    snap = lambda val: round(val + 1e-3, 1)
    best_verts = None
    for rot in rotations:
        cloud = tuple(sorted((snap(rx), snap(ry), snap(rz)) for rx, ry, rz in (rot(*p) for p in pts)))
        if best_verts is None or cloud < best_verts:
            best_verts = cloud
    payload = json.dumps([vol, n_faces, areas, best_verts], separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]


def _face_normal_axis(f, tol=1e-2):
    """Return dominant unit axis normal (nx, ny, nz) if planar and axis-aligned, else None."""
    try:
        if not is_flat(f):
            return None
        n = f.normalAt(0.5, 0.5)
        if n.Length < 1e-6:
            return None
        ax = (n.x / n.Length, n.y / n.Length, n.z / n.Length)
        for i in range(3):
            if abs(ax[i]) > 1.0 - tol:
                out = [0, 0, 0]
                out[i] = 1 if ax[i] > 0 else -1
                return tuple(out)
    except Exception:
        pass
    return None


def _is_non_planar_face(f):
    try:
        return not is_flat(f)
    except Exception:
        return True


def _is_outer_face(f, L, W, T, tol=0.25):
    bb = f.BoundBox
    return ((bb.XLength < tol and (abs(bb.XMin) < tol or abs(bb.XMax - L) < tol))
            or (bb.YLength < tol and (abs(bb.YMin) < tol or abs(bb.YMax - W) < tol))
            or (bb.ZLength < tol and (abs(bb.ZMin) < tol or abs(bb.ZMax - T) < tol)))


def _face_vkeys(f):
    return {(round(v.Point.x, 1), round(v.Point.y, 1), round(v.Point.z, 1)) for v in f.Vertexes}


def _connected_face_groups(faces):
    if not faces:
        return []
    vkeys = [_face_vkeys(f) for f in faces]
    seen = set()
    groups = []
    for i in range(len(faces)):
        if i in seen:
            continue
        comp = [i]
        seen.add(i)
        queue = [i]
        while queue:
            cur = queue.pop()
            for j in range(len(faces)):
                if j not in seen and (vkeys[cur] & vkeys[j]):
                    seen.add(j)
                    comp.append(j)
                    queue.append(j)
        groups.append(comp)
    return groups


def _detect_part_joints(local_shape, L, W, T):
    """Detect woodworking joinery in the part's canonical local frame (0..L, 0..W, 0..T).

    Distinguishes individual tenons, haunches, grooves, mortises (including mortises that intersect a groove),
    and bevels/mouldings (tilted planar or curved faces)."""
    tol = 0.25
    joints = []
    all_faces = list(local_shape.Faces)
    outer_flags = [_is_outer_face(f, L, W, T, tol=tol) for f in all_faces]
    interior = [f for f, is_out in zip(all_faces, outer_flags) if not is_out]
    used_interior = set()

    # 1. Bevels (tilted planar interior faces) and mouldings (curved interior faces).
    shaped_idx = [i for i, f in enumerate(interior) if _face_normal_axis(f) is None]
    has_perimeter_bevel = False
    if shaped_idx:
        shaped_faces = [interior[i] for i in shaped_idx]
        for comp in _connected_face_groups(shaped_faces):
            g_indices = [shaped_idx[k] for k in comp]
            g_faces = [interior[i] for i in g_indices]
            bbs = [f.BoundBox for f in g_faces]
            x0, x1 = min(b.XMin for b in bbs), max(b.XMax for b in bbs)
            y0, y1 = min(b.YMin for b in bbs), max(b.YMax for b in bbs)
            z0, z1 = min(b.ZMin for b in bbs), max(b.ZMax for b in bbs)
            is_moulding = any(_is_non_planar_face(f) for f in g_faces)
            # Determine bevel/moulding run width and depth from outer face.
            run_candidates = [min(b.XLength, b.YLength) for b in bbs if min(b.XLength, b.YLength) > tol]
            bw = round(min(run_candidates), 4) if run_candidates else round(min(x1 - x0, y1 - y0), 4)
            # Depth measured from the nearest Z face if it lies on front/back, else dz.
            if z0 < T - z1:
                face_name = "back face"
                bd = round(z1, 4)
            else:
                face_name = "front face"
                bd = round(T - z0, 4)
            if (x1 - x0) > L * 0.7 and (y1 - y0) > W * 0.7:
                has_perimeter_bevel = True
            used_interior.update(g_indices)
            joints.append({
                "kind": "moulding" if is_moulding else "bevel",
                "x0": round(x0, 4), "x1": round(x1, 4),
                "y0": round(y0, 4), "y1": round(y1, 4),
                "z0": round(z0, 4), "z1": round(z1, 4),
                "width": bw,
                "depth": bd,
                "face": face_name,
            })
        # Also ignore step walls and flat tongue faces adjacent to a perimeter bevel/moulding.
        if has_perimeter_bevel:
            for i, f in enumerate(interior):
                if i in used_interior:
                    continue
                bb = f.BoundBox
                if bb.ZLength < tol and (bb.ZMin < T * 0.45 or bb.ZMax > T * 0.55):
                    used_interior.add(i)
                elif bb.ZLength < 3.0 and (bb.ZMin < tol or bb.ZMax > T - tol):
                    used_interior.add(i)

    # 2. Tenons and haunches at either end (x=0 or x=L).
    body_x0, body_x1 = 0.0, L
    tenon_spans = []
    x_planes = []
    for i, f in enumerate(interior):
        if i in used_interior:
            continue
        bb = f.BoundBox
        if bb.XLength < tol and tol < bb.XMin < L - tol:
            x_planes.append((i, bb.XMin, bb, _face_normal_axis(f)))

    for end_name, at_end in (
        ("left", lambda bb: bb.XLength < tol and abs(bb.XMin) < tol),
        ("right", lambda bb: bb.XLength < tol and abs(bb.XMax - L) < tol),
    ):
        end_faces = [f for f, is_out in zip(all_faces, outer_flags) if is_out and at_end(f.BoundBox)]
        if not end_faces:
            continue
        end_area = sum(f.Area for f in end_faces)
        if end_area >= 0.96 * W * T:
            continue
        ey0_all = min(f.BoundBox.YMin for f in end_faces)
        ey1_all = max(f.BoundBox.YMax for f in end_faces)
        ez0_all = min(f.BoundBox.ZMin for f in end_faces)
        ez1_all = max(f.BoundBox.ZMax for f in end_faces)
        # Skip raised-panel tongues / bevelled edges that span the full width of the board.
        if has_perimeter_bevel and (ey1_all - ey0_all) >= W - tol:
            continue
        if (ey1_all - ey0_all) >= W - tol and (ez1_all - ez0_all) >= T - tol:
            continue

        # Find main shoulder plane: prefer an X-plane that reaches an outer Z face (cheek shoulder).
        in_half = (lambda x: x < L * 0.48) if end_name == "left" else (lambda x: (L - x) < L * 0.48)
        want_nx = -1 if end_name == "left" else 1
        outer_shoulders = [
            x for _, x, bb, n in x_planes
            if in_half(x) and (n is None or n[0] == want_nx)
            and (bb.ZMin < tol or bb.ZMax > T - tol or bb.YMin < tol or bb.YMax > W - tol)
            and bb.YLength * bb.ZLength > 0.1 * W * T
        ]
        # Prefer the innermost shoulder touching z=0 or z=T (full rail cheek shoulder vs haunch step).
        z_shoulders = [
            x for _, x, bb, n in x_planes
            if in_half(x) and (n is None or n[0] == want_nx)
            and (bb.ZMin < tol or bb.ZMax > T - tol)
            and bb.YLength * bb.ZLength > 0.1 * W * T
        ]
        cand_xs = z_shoulders or outer_shoulders or [x for _, x, _, _ in x_planes if in_half(x)]
        if not cand_xs:
            continue
        x_sh = max(cand_xs) if end_name == "left" else min(cand_xs)
        tx0, tx1 = (0.0, x_sh) if end_name == "left" else (x_sh, L)
        if tx1 - tx0 < 0.5:
            continue

        if end_name == "left":
            body_x0 = max(body_x0, x_sh)
        else:
            body_x1 = min(body_x1, x_sh)
        tenon_spans.append((tx0 - tol, tx1 + tol))

        # Group touching end faces into separate tenon islands.
        for comp in _connected_face_groups(end_faces):
            bbs = [end_faces[k].BoundBox for k in comp]
            y0, y1 = min(b.YMin for b in bbs), max(b.YMax for b in bbs)
            z0, z1 = min(b.ZMin for b in bbs), max(b.ZMax for b in bbs)
            if (y1 - y0) < 0.5 or (z1 - z0) < 0.5:
                continue
            joints.append({
                "kind": "tenon",
                "end": end_name,
                "x0": round(tx0, 4), "x1": round(tx1, 4),
                "y0": round(y0, 4), "y1": round(y1, 4),
                "z0": round(z0, 4), "z1": round(z1, 4),
            })

        # Haunches: outward-facing X-planes strictly between the tenon end and the main shoulder,
        # lying inside the tenon thickness band (0 < z0 and z1 < T).
        for idx_i, hx, bb, n in x_planes:
            if n is not None and n[0] != want_nx:
                continue
            between = (tol < hx < x_sh - tol) if end_name == "left" else (x_sh + tol < hx < L - tol)
            if not between:
                continue
            if bb.ZMin > tol and bb.ZMax < T - tol and bb.YLength > 0.5 and bb.ZLength > 0.5:
                hx0, hx1 = (hx, x_sh) if end_name == "left" else (x_sh, hx)
                if hx1 - hx0 >= 0.5:
                    used_interior.add(idx_i)
                    joints.append({
                        "kind": "haunch",
                        "end": end_name,
                        "x0": round(hx0, 4), "x1": round(hx1, 4),
                        "y0": round(bb.YMin, 4), "y1": round(bb.YMax, 4),
                        "z0": round(bb.ZMin, 4), "z1": round(bb.ZMax, 4),
                    })

    # Mark interior faces strictly inside tenon/shoulder regions as used so they aren't misread as grooves/mortises.
    for i, f in enumerate(interior):
        if i in used_interior:
            continue
        bb = f.BoundBox
        if any(bb.XMin >= tx0 and bb.XMax <= tx1 for tx0, tx1 in tenon_spans):
            # Keep longitudinal groove floors that merely extend slightly into a tenon cheek (handled below).
            n = _face_normal_axis(f)
            if n is not None and n[0] == 0:
                continue
            used_interior.add(i)

    # 3. Grooves: longitudinal slots running along X on a side edge (y=0, y=W, z=0, or z=T).
    # Group candidate floor faces by (normal, depth-plane, cross-lo, cross-hi).
    body_len = max(body_x1 - body_x0, 1.0)
    groove_buckets = {}

    def _opens(bb, axis, sign):
        """Whether the board is cut away all the way from this floor out to the side it faces. A groove's own side
        wall also faces a side, with wood in between."""
        p = [(bb.XMin + bb.XMax) / 2, (bb.YMin + bb.YMax) / 2, (bb.ZMin + bb.ZMax) / 2]
        p[axis] = (W, T)[axis - 1] - 0.05 if sign > 0 else 0.05
        return not local_shape.isInside(V(*p), 1e-3, True)

    for i, f in enumerate(interior):
        if i in used_interior:
            continue
        n = _face_normal_axis(f)
        if n is None or n[0] != 0:
            continue
        bb = f.BoundBox
        if n[1] != 0:
            plane_c = bb.YMin
            # Ignore faces that sit on an outer face.
            if abs(plane_c) < tol or abs(plane_c - W) < tol:
                continue
            # Opening edge matches the floor normal direction (+Y opens at y=W, -Y opens at y=0).
            if n[1] > 0:
                depth = W - plane_c
                gy0, gy1 = plane_c, W
                edge_name = "top edge"
            else:
                depth = plane_c
                gy0, gy1 = 0.0, plane_c
                edge_name = "bottom edge"
            if depth <= tol or depth >= W * 0.45 or not _opens(bb, 1, n[1]):
                continue
            gz0, gz1 = bb.ZMin, bb.ZMax
            width = gz1 - gz0
            if width <= tol or width >= T - tol:
                continue
            key = ("y", n[1], round(plane_c, 1), round(gz0, 1), round(gz1, 1))
            groove_buckets.setdefault(key, {
                "indices": [], "xs": [], "y0": gy0, "y1": gy1, "z0": gz0, "z1": gz1,
                "depth": depth, "width": width, "face": edge_name, "axis": "y", "plane": plane_c,
            })
        else:
            plane_c = bb.ZMin
            if abs(plane_c) < tol or abs(plane_c - T) < tol:
                continue
            if n[2] > 0:
                depth = T - plane_c
                gz0, gz1 = plane_c, T
                edge_name = "front face"
            else:
                depth = plane_c
                gz0, gz1 = 0.0, plane_c
                edge_name = "back face"
            if depth <= tol or depth >= T * 0.45 or not _opens(bb, 2, n[2]):
                continue
            gy0, gy1 = bb.YMin, bb.YMax
            width = gy1 - gy0
            if width <= tol or width >= W - tol:
                continue
            key = ("z", n[2], round(plane_c, 1), round(gy0, 1), round(gy1, 1))
            groove_buckets.setdefault(key, {
                "indices": [], "xs": [], "y0": gy0, "y1": gy1, "z0": gz0, "z1": gz1,
                "depth": depth, "width": width, "face": edge_name, "axis": "z", "plane": plane_c,
            })
        groove_buckets[key]["indices"].append(i)
        groove_buckets[key]["xs"].append((bb.XMin, bb.XMax))

    grooves = []
    for gb in groove_buckets.values():
        total_len = sum(max(0.0, min(b, body_x1) - max(a, body_x0)) for a, b in gb["xs"])
        gx0 = max(body_x0, min(a for a, _ in gb["xs"]))
        gx1 = min(body_x1, max(b for _, b in gb["xs"]))
        span_len = gx1 - gx0
        if span_len <= 0.5:
            continue
        # A groove runs along a substantial part of the board (or at least 4x its width and >= 150 mm).
        if span_len >= 0.45 * body_len and total_len >= 0.30 * body_len:
            pass
        elif span_len >= 150.0 and span_len >= 4.0 * gb["width"] and total_len >= 0.50 * span_len:
            pass
        else:
            continue
        used_interior.update(gb["indices"])
        g_entry = {
            "kind": "groove",
            "x0": round(gx0, 4), "x1": round(gx1, 4),
            "y0": round(gb["y0"], 4), "y1": round(gb["y1"], 4),
            "z0": round(gb["z0"], 4), "z1": round(gb["z1"], 4),
            "depth": round(gb["depth"], 4),
            "width": round(gb["width"], 4),
            "face": gb["face"],
        }
        grooves.append((gb, g_entry))
        joints.append(g_entry)

    # 4. Mortises: separate pockets (even when a groove runs straight into them).
    # First, find mortises that are cut deeper past a groove floor using paired X-end walls.
    def _overlaps(a0, a1, b0, b1):
        return min(a1, b1) - max(a0, b0) > 0.5

    def _opening_face(y0, y1, z0, z1):
        if abs(y0) < tol and abs(y1 - W) < tol:
            return "through edge"
        if abs(z0) < tol and abs(z1 - T) < tol:
            return "through face"
        if abs(y0) < tol:
            return "bottom edge"
        if abs(y1 - W) < tol:
            return "top edge"
        if abs(z0) < tol:
            return "back face"
        if abs(z1 - T) < tol:
            return "front face"
        return ""

    if grooves:
        # Pair interior +X end walls (left side of pocket) with -X end walls (right side of pocket)
        # that extend strictly past a groove's floor.
        left_walls = []
        right_walls = []
        for i, f in enumerate(interior):
            if i in used_interior:
                continue
            n = _face_normal_axis(f)
            if n is None or n[0] == 0:
                continue
            bb = f.BoundBox
            if bb.XMin <= body_x0 + tol or bb.XMax >= body_x1 - tol:
                continue
            # Check if this X-wall actually meets and crosses past a groove's floor (belongs to a mortise intersecting that groove).
            for gb, g_entry in grooves:
                if gb["axis"] == "y":
                    same_band = _overlaps(bb.ZMin, bb.ZMax, gb["z0"], gb["z1"])
                    if gb["y1"] >= W - tol:
                        meets_floor = bb.YMin < gb["plane"] - tol and bb.YMax >= gb["plane"] - tol
                    else:
                        meets_floor = bb.YMax > gb["plane"] + tol and bb.YMin <= gb["plane"] + tol
                else:
                    same_band = _overlaps(bb.YMin, bb.YMax, gb["y0"], gb["y1"])
                    if gb["z1"] >= T - tol:
                        meets_floor = bb.ZMin < gb["plane"] - tol and bb.ZMax >= gb["plane"] - tol
                    else:
                        meets_floor = bb.ZMax > gb["plane"] + tol and bb.ZMin <= gb["plane"] + tol
                if same_band and meets_floor and bb.XMin >= g_entry["x0"] - tol and bb.XMax <= g_entry["x1"] + tol:
                    if n[0] > 0:
                        left_walls.append((i, bb.XMin, bb, gb))
                    else:
                        right_walls.append((i, bb.XMin, bb, gb))
                    break

        left_walls.sort(key=lambda item: item[1])
        right_walls.sort(key=lambda item: item[1])
        paired_rights = set()
        for li, lx, lbb, lgb in left_walls:
            match = None
            for r_pos, (ri, rx, rbb, rgb) in enumerate(right_walls):
                if r_pos in paired_rights or rgb is not lgb or rx <= lx + 0.5:
                    continue
                if (_overlaps(lbb.YMin, lbb.YMax, rbb.YMin, rbb.YMax)
                        and _overlaps(lbb.ZMin, lbb.ZMax, rbb.ZMin, rbb.ZMax)):
                    match = (r_pos, ri, rx, rbb)
                    break
            if match is None:
                continue
            r_pos, ri, rx, rbb = match
            paired_rights.add(r_pos)
            used_interior.add(li)
            used_interior.add(ri)
            my0 = min(lbb.YMin, rbb.YMin, lgb["y0"])
            my1 = max(lbb.YMax, rbb.YMax, lgb["y1"])
            mz0 = min(lbb.ZMin, rbb.ZMin, lgb["z0"])
            mz1 = max(lbb.ZMax, rbb.ZMax, lgb["z1"])
            through_y = abs(my0) < tol and abs(my1 - W) < tol
            through_z = abs(mz0) < tol and abs(mz1 - T) < tol
            joints.append({
                "kind": "mortise",
                "x0": round(lx, 4), "x1": round(rx, 4),
                "y0": round(my0, 4), "y1": round(my1, 4),
                "z0": round(mz0, 4), "z1": round(mz1, 4),
                "through": bool(through_y or through_z),
                "face": lgb["face"] if not (through_y or through_z) else ("top edge" if through_y else "front face"),
            })

        # Any remaining standalone floor/cheek faces that belonged solely to the groove-merged mortises
        # (e.g. giant shared cheek faces spanning the entire board) should not emit a bogus combined mortise.
        rem_no_groove_wall = []
        for i, f in enumerate(interior):
            if i in used_interior:
                continue
            bb = f.BoundBox
            n = _face_normal_axis(f)
            if n is not None and n[0] == 0:
                spanned_groove = any(
                    _overlaps(bb.XMin, bb.XMax, g_entry["x0"], g_entry["x1"])
                    and bb.XLength > 0.7 * (g_entry["x1"] - g_entry["x0"])
                    for _, g_entry in grooves
                )
                if spanned_groove:
                    used_interior.add(i)
                    continue
            rem_no_groove_wall.append(i)
        remaining_indices = [
            i for i in rem_no_groove_wall
            if not any(interior[i].BoundBox.XMin >= tx0 and interior[i].BoundBox.XMax <= tx1 for tx0, tx1 in tenon_spans)
        ]
    else:
        remaining_indices = [
            i for i in range(len(interior))
            if i not in used_interior
            and not any(interior[i].BoundBox.XMin >= tx0 and interior[i].BoundBox.XMax <= tx1 for tx0, tx1 in tenon_spans)
        ]

    # Second, standalone mortises (connected components of remaining interior faces).
    if remaining_indices:
        rem_faces = [interior[i] for i in remaining_indices]
        for comp in _connected_face_groups(rem_faces):
            bbs = [rem_faces[k].BoundBox for k in comp]
            x0, x1 = min(b.XMin for b in bbs), max(b.XMax for b in bbs)
            y0, y1 = min(b.YMin for b in bbs), max(b.YMax for b in bbs)
            z0, z1 = min(b.ZMin for b in bbs), max(b.ZMax for b in bbs)
            dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
            if max(dx, dy, dz) < 0.5:
                continue
            # Ignore full-length corner chamfers and full-board envelope components.
            if dx > L - 1.0 and ((dy < T and dz < T) or (dy > W - 1.0 and dz > T - 1.0)):
                continue
            # Require at least 3 faces (a recess / mortise / dado) to avoid stray split-plane edges.
            if len(comp) < 3:
                continue
            through_y = abs(y0) < tol and abs(y1 - W) < tol
            through_z = abs(z0) < tol and abs(z1 - T) < tol
            joints.append({
                "kind": "mortise",
                "x0": round(x0, 4), "x1": round(x1, 4),
                "y0": round(y0, 4), "y1": round(y1, 4),
                "z0": round(z0, 4), "z1": round(z1, 4),
                "through": bool(through_y or through_z),
                "face": _opening_face(y0, y1, z0, z1),
            })

    order = {"tenon": 0, "haunch": 1, "groove": 2, "mortise": 3, "bevel": 4, "moulding": 5}
    joints.sort(key=lambda j: (order.get(j["kind"], 9), j["x0"], j["y0"], j["z0"]))
    return joints


def add_part_views(doc, page, progress=None):
    """Real FreeCAD TechDraw views (Front, Top, End, Iso, with hidden lines) + shape signature + joinery metadata
    for every visible board (including pattern hosts, row members, links and mirrors), deduplicated by shape.
    `progress(done, total)` is called before each shape is drawn and once after the last (H793).

    Up on the paper is Direction x XDirection. Front has the part's top edge (+Y) up; third angle puts the top view
    above it (front face down, next to it) and the right end beside it (front face left, next to it)."""
    import TechDraw
    from model import Model

    model = Model(doc)
    short_re = re.compile(r"^([a-z]+[0-9]+)_[0-9a-f]{32}$")
    shapes = {}                 # shape signature -> the board's shape in its own frame, and its sizes
    board_sigs = {}
    board_labels = {}

    for bid_full, obj in model.bodies().items():
        bid = short_re.sub(r"\1", bid_full)
        if not bid or bid in board_sigs:
            continue
        try:
            ws = model.world_shape(obj)
        except Exception:
            continue
        if ws is None or ws.isNull() or ws.Volume <= 0:
            continue
        local, L, W, T = _board_local_shape(ws)
        sig = part_shape_signature(local, L, W, T)
        board_sigs[bid] = sig
        board_labels[bid] = str(getattr(obj, "Label", "") or "").strip()
        shapes.setdefault(sig, (local, L, W, T))

    rendered_by_sig = {}
    for feat_idx, (sig, (local, L, W, T)) in enumerate(shapes.items(), 1):
        if progress:
            progress(feat_idx - 1, len(shapes))
        feat = doc.addObject("Part::Feature", f"PartLocal_{feat_idx}")
        feat.Shape = local
        views = {}
        for vname, direction, xdir, hidden in (
            ("front", V(0, 0, 1), V(1, 0, 0), True),
            ("top", V(0, 1, 0), V(1, 0, 0), True),
            ("end", V(1, 0, 0), V(0, 0, -1), True),
            ("iso", V(1, 1, 1), V(1, 0, -1), False),     # the same three sides: front face, top edge, right end
        ):
            v = doc.addObject("TechDraw::DrawViewPart", f"Part_{feat_idx}_{vname}")
            page.addView(v)
            v.Source = [feat]
            v.Direction = direction
            v.XDirection = xdir
            v.Scale = 1.0
            if hidden:
                v.HardHidden = True
                v.SmoothHidden = True
            views[vname] = v
        doc.recompute()         # one shape at a time, so the drawing's bar can count them
        rendered_by_sig[sig] = {
            **{vname: TechDraw.viewPartAsSvg(v) for vname, v in views.items()},
            "size": [round(T, 3), round(W, 3), round(L, 3)],
            "shape_sig": sig,
            "joints": _detect_part_joints(local, L, W, T),
        }
    if progress and shapes:
        progress(len(shapes), len(shapes))

    return {
        bid: dict(rendered_by_sig[sig], label=board_labels[bid]) if board_labels[bid] else rendered_by_sig[sig]
        for bid, sig in board_sigs.items()
    }


def drawing_pages(doc):
    """The document's drawing pages, found by looking: findObjects("TechDraw::DrawPage") fails in a FreeCAD built without
    TechDraw (Napkin's web page)."""
    return [o for o in doc.Objects if o.TypeId.startswith("TechDraw::DrawPage")]


def drawing_content(doc):
    """Native property streams include template resources, annotations and links by internal name."""
    return [(o.TypeId, o.Name, o.dumpContent()) for o in doc.Objects if o.TypeId.startswith("TechDraw::")]


def restore_drawings(doc, content):
    """Restore the complete drawing graph against the boards of a rebuilt document."""
    remove_drawing_pages(doc)
    for kind, name, _ in content:
        if doc.getObject(name):
            raise ValueError(f"Cannot restore drawing object {name}: its name is in use")
        doc.addObject(kind, name)
    for kind, name, data in sorted(content, key=lambda item: item[0] == "TechDraw::DrawPage"):
        doc.getObject(name).restoreContent(data)
    for page in drawing_pages(doc):
        page.KeepUpdated = False
    refresh_plan_sources(doc)


def refresh_plan_sources(doc):
    for page in drawing_pages(doc):
        if "NapkinViews" in page.PropertiesList:
            sources = drawing_sources(doc)
            for view in page.NapkinViews:
                if view and view.Source != sources:
                    view.Source = sources


def remove_drawing_pages(doc):
    """Clear drawing objects before replacing the complete graph on a rebuild."""
    # Views first, then templates, then pages, by name, skipping any already gone: FreeCAD 1.1.4 deletes a page's
    # views and template along with it, and removing an object that's already deleted crashes FreeCAD (bus error).
    rank = lambda o: 2 if o.TypeId == "TechDraw::DrawPage" else 1 if "Template" in o.TypeId else 0
    doomed = [o.Name for o in sorted((o for o in doc.Objects if o.TypeId.startswith("TechDraw::")), key=rank)]
    for name in doomed:
        if doc.getObject(name) is None:
            continue
        try:
            doc.removeObject(name)
        except Exception:
            pass
    return bool(doomed)


def plans_macro(folder, model_path, page_name):
    """FreeCAD runs this one-use macro. A receipt reports when the page window is actually open."""
    import tempfile
    from pathlib import Path
    job = Path(tempfile.mkdtemp(prefix="open-plans-", dir=folder))
    receipt = job / "result"
    macro = job / "Plans.FCMacro"
    macro.write_text(f"""import FreeCAD as App
import FreeCADGui as Gui
from pathlib import Path
from PySide import QtCore, QtWidgets
receipt = Path({str(receipt)!r})
try:
    doc = App.openDocument({model_path!r})
    page = doc.getObject({page_name!r})
    page.KeepUpdated = True
    for view in page.Views:
        view.touch()
    doc.recompute()
    Gui.activateWorkbench("TechDrawWorkbench")
    Gui.activeDocument().getObject(page.Name).show()
    Gui.updateGui()
    mdi = Gui.getMainWindow().findChild(QtWidgets.QMdiArea)
    # FreeCAD's Start page can open over it meanwhile: find the page's own window, and bring it back to the front.
    window = next((w for w in mdi.subWindowList() if w.windowTitle().replace("[*]", "") == page.Label
                   and w.findChild(QtWidgets.QGraphicsView)), None)
    if window is None:
        raise RuntimeError("FreeCAD could not show the Plans page")
    canvas = window.findChild(QtWidgets.QGraphicsView)
    def fit_page():
        mdi.setActiveSubWindow(window)
        canvas.fitInView(canvas.scene().itemsBoundingRect(), QtCore.Qt.KeepAspectRatio)
    fit_page()
    QtCore.QTimer.singleShot(250, fit_page)
    receipt.write_text("ok")
except Exception as exc:
    receipt.write_text(str(exc))
""", encoding="utf-8")
    return str(macro), str(receipt)

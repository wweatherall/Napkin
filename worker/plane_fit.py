"""Board-local face references for Napkin stock and extruded/cut boards.

`snapshot()` exports `fitted_end` on fitted boards and `rectangular: False` + `planar_faces` on non-rectangular/cut
boards. `_resolve_face()` stores target plane in target local frame (`SSTargetNormal`, `SSTargetPoint`) and rewrites
`SSFace`. `refit_inputs()` / `refit_changed()` propagate through chains and component families in one pass.
Entry points: snapshot, fitted_face, fitted_end, face_plane, _underlying_plane_fit, _recompute_chain, refit_inputs,
refit_changed, family_bodies."""
import json
import math
import FreeCAD as App
import Part
from board_kinds import BoardRef, is_board, is_folder, is_kept_source, parent_placement as _parent_placement
from common import OpError, TOL, add_props
from feature_stack import walk

V = App.Vector
FACES = ('Left', 'Right', 'Front', 'Back', 'Bottom', 'Top')
MODES = ('Butt to plane', 'Slice at plane', 'Fully reach plane')
FIT_PAUSE_DEG = 2.0  # tunable: Degrees within 90 where a fit to a rotating rectangular target pauses instead of jumping to the opposite face (I76)


def _unwrap_mirror(board):
    """Step through Part::Mirroring (and mirror-input compounds) to the underlying Part/Link."""
    return BoardRef(None, board).mirror_root.obj


def _def(board):
    """Return (definition PartDesign::Body, world placement) for a plain board, component instance, or mirror, else (None, None)."""
    return BoardRef(None, board).placed_definition


def _target_frame(board):
    """common.Frame mapping world -> target's definition-local frame (through mirrors and component links)."""
    return BoardRef(None, board).definition_frame()[1]


def _frame_to_world(fr, pt, n):
    """Invert `fr` (definition-local -> world) for a point and unit normal."""
    p = V(pt)
    d = V(n)
    for step in reversed(fr.steps):
        if step[0] == 'mirror':
            p = p - step[2] * (2 * (p - step[1]).dot(step[2]))
            d = d - step[2] * (2 * d.dot(step[2]))
        else:
            inv_p = step[1].inverse()
            p = inv_p.multVec(p)
            d = inv_p.Rotation.multVec(d)
    if d.Length > 1e-12:
        d.normalize()
    return p, d


def _family_bodies(model, dfn, bodies=None):
    """All live body BodyIds whose definition is `dfn`."""
    if dfn is None:
        return []
    if bodies is None:
        bodies = model.bodies()
    if is_board(dfn) and dfn.BodyId:
        return [dfn.BodyId] if dfn.BodyId in bodies else []
    return [bid for bid, obj in bodies.items() if _def(obj)[0] == dfn]


def family_bodies(model, board):
    """All live body BodyIds sharing `board`'s definition."""
    dfn, _ = _def(board)
    return _family_bodies(model, dfn)


def _driving_body(model, dfn, tip, bodies, promote=False):
    if is_board(dfn) and dfn.BodyId in bodies:
        return dfn
    fam = _family_bodies(model, dfn, bodies)
    if not fam:
        return None
    non_mirror = [bid for bid in fam if not BoardRef(None, bodies[bid]).is_mirror_image]
    if not non_mirror:
        return dfn if is_kept_source(dfn) else None
    src_id = getattr(tip, 'SSSourceBodyId', '')
    if src_id in non_mirror:
        return bodies[src_id]
    src = bodies[non_mirror[0]]
    if promote:
        if 'SSSourceBodyId' not in tip.PropertiesList:
            tip.addProperty('App::PropertyString', 'SSSourceBodyId')
        tip.SSSourceBodyId = src.BodyId
    return src


def _dependent_bodies(dfn, bodies):
    """Live body BodyIds whose feature graph depends on `dfn` (e.g. a flip or mirror of a source/deleted board)."""
    seen = set()
    stack = [dfn]
    out = []
    while stack:
        cur = stack.pop()
        if cur.Name in seen:
            continue
        seen.add(cur.Name)
        for parent in getattr(cur, 'InList', ()):
            if is_board(parent) and parent.BodyId in bodies:
                out.append(parent.BodyId)
            elif not is_folder(parent):
                stack.append(parent)
    return out


def _active_tips(model, bodies, promote=False):
    """All live PlaneFit tips as (tip, dfn, driving_board, family_ids)."""
    out = []
    for tip in model.doc.Objects:
        if not hasattr(tip, 'SSFitResult') or not tip.SSTargetId:
            continue
        dfn = tip.getParentGeoFeatureGroup()
        if dfn is None:
            continue
        fam = _family_bodies(model, dfn, bodies)
        if not fam:
            if is_kept_source(dfn):
                dep_fam = _dependent_bodies(dfn, bodies)
                if dep_fam:
                    out.append((tip, dfn, dfn, dep_fam))
                    continue
            if promote:
                tip.SSTargetId = ''
                if hasattr(tip, 'SSSourceBodyId'):
                    tip.SSSourceBodyId = ''
            continue
        src = _driving_body(model, dfn, tip, bodies, promote=promote)
        if src is not None:
            out.append((tip, dfn, src, fam))
    return out


def _sketch_rect_dims(sk):
    if sk is None or getattr(sk, 'TypeId', '') != 'Sketcher::SketchObject':
        return None
    by_name = {c.Name: c.Value for c in getattr(sk, 'Constraints', []) if c.Name in ('Length', 'Width')}
    if 'Length' in by_name and 'Width' in by_name:
        return float(by_name['Length']), float(by_name['Width'])
    return None


def _is_straight_pad(pad):
    return (getattr(pad, 'TypeId', '') == 'PartDesign::Pad'
            and getattr(pad, 'Type', '') == 'Length'
            and not getattr(pad, 'Midplane', False)
            and not getattr(pad, 'TaperAngle', 0.0)
            and bool(getattr(pad, 'Profile', None))
            and pad.Profile[0] is not None)


def _underlying_extrusion(obj):
    """Walk down Base/Shapes/BaseFeature from a tip or boolean feature to its underlying Part::Extrusion or straight PartDesign::Pad, or None."""
    for cur in walk(obj):
        if cur.TypeId == 'Part::Extrusion':
            return cur
        if cur.TypeId == 'PartDesign::Pad':
            if hasattr(cur, 'SSStock'):
                return cur.SSStock
            if _is_straight_pad(cur) or cur.BaseFeature is None:
                return cur
    return None


def _underlying_plane_fit(obj):
    """Find the fit driving this solid, through mirrors as well as later features."""
    return next((cur for cur in walk(obj, mirrors=True) if hasattr(cur, 'SSStock')), None)


def _is_straight_extrusion(ext):
    return (getattr(ext, 'TypeId', '') == 'Part::Extrusion'
            and getattr(ext, 'Base', None) is not None
            and not ext.LengthRev.Value and ext.Solid and not ext.Symmetric
            and not ext.TaperAngle.Value and not ext.TaperAngleRev.Value)


def _ortho_axes(direction):
    ref = V(1, 0, 0) if abs(direction.x) < 0.9 else V(0, 1, 0)
    u = direction.cross(ref)
    u.normalize()
    v = direction.cross(u)
    v.normalize()
    return u, v


def stock(board, feature=None):
    if BoardRef(None, board).is_mirror_image:
        return
    dfn, placement = _def(board)
    if dfn is None:
        return
    tip = feature or getattr(dfn, 'Tip', None)
    ext = getattr(tip, 'SSStock', tip)
    if feature is None and _is_straight_pad(ext) and ext.BaseFeature is not None:
        return                  # the last pull on a board isn't the board (H785); ask for it by name to measure it
    if _is_straight_pad(ext):
        sk = ext.Profile[0]
        dims = _sketch_rect_dims(sk)
        if dims is None:
            return
        pose = placement.multiply(sk.Placement)
        axes = [pose.Rotation.multVec(v) for v in (V(1, 0, 0), V(0, 1, 0), V(0, 0, 1))]
        if ext.Reversed:
            axes[2] = axes[2] * -1
        return ext, pose.Base, axes, [dims[0], dims[1], ext.Length.Value]
    if not _is_straight_extrusion(ext) or ext.Base.TypeId != 'Part::Plane':
        return
    base = ext.Base
    pose = placement.multiply(ext.Placement).multiply(base.Placement)
    axes = [pose.Rotation.multVec(v) for v in (V(1,0,0), V(0,1,0), V(0,0,1))]
    direction = placement.Rotation.multVec(ext.Placement.Rotation.multVec(ext.Dir))
    direction.normalize()
    if abs(direction.dot(axes[2])) < 0.999999:
        return
    axes[2] = direction
    return ext, pose.Base, axes, [base.Length.Value, base.Width.Value, ext.LengthFwd.Value]


def fit_stock(board, feature=None):
    """`stock()` for a fit: only a board whose stock Pad has nothing under it. A Pad on top of earlier steps (a pull, a
    join) is not the stock: its box alone would be rebuilt as the whole board and drop them (H510)."""
    tip = feature or getattr(_def(board)[0], 'Tip', None)
    ext = getattr(tip, 'SSStock', tip)
    if _is_straight_pad(ext) and getattr(ext, 'BaseFeature', None) is not None:
        return None
    return stock(board, feature)


def _source_frame_and_profile(board, feature=None):
    """Return ((ext, origin, axes, sizes), profile) for plain rectangular stock OR any board with a reachable Part::Extrusion or PartDesign::Pad."""
    rect = fit_stock(board, feature)
    if rect is not None:
        return rect, None
    dfn, placement = _def(board)
    if dfn is None:
        return None, None
    tip = feature or getattr(dfn, 'Tip', None)
    base_tip = getattr(tip, 'SSStock', tip)
    ext = _underlying_extrusion(base_tip)
    if _is_straight_pad(ext):
        base = ext.Profile[0]
        pose = placement.multiply(base.Placement)
        u_ax = pose.Rotation.multVec(V(1, 0, 0))
        v_ax = pose.Rotation.multVec(V(0, 1, 0))
        direction = pose.Rotation.multVec(V(0, 0, 1)) * (-1 if ext.Reversed else 1)
        dims = _sketch_rect_dims(base)
        if dims is not None:
            return (ext, pose.Base, [u_ax, v_ax, direction], [dims[0], dims[1], ext.Length.Value]), None
        if len(getattr(base, 'Geometry', [])) == 1 and base.Geometry[0].TypeId == 'Part::GeomCircle':
            g = base.Geometry[0]
            r = g.Radius
            center = pose.multVec(g.Center)
            origin = center - u_ax * r - v_ax * r
            frame = (ext, origin, [u_ax, v_ax, direction], [2 * r, 2 * r, ext.Length.Value])
            return frame, ('circle', center, u_ax, v_ax, r)
        shape = getattr(base, 'Shape', None)
        if shape is None or shape.isNull() or not shape.Edges:
            return None, None
        pts = [placement.multVec(p) for edge in shape.Edges for p in edge.discretize(Deflection=0.25)]
        if not pts:
            return None, None
        us = [p.dot(u_ax) for p in pts]
        vs = [p.dot(v_ax) for p in pts]
        ws = [p.dot(direction) for p in pts]
        origin = u_ax * min(us) + v_ax * min(vs) + direction * min(ws)
        sizes = [max(max(us) - min(us), 1e-3), max(max(vs) - min(vs), 1e-3), ext.Length.Value]
        return (ext, origin, [u_ax, v_ax, direction], sizes), ('points', pts)
    if not _is_straight_extrusion(ext):
        return None, None
    ext_pose = placement.multiply(ext.Placement)
    direction = ext_pose.Rotation.multVec(ext.Dir)
    direction.normalize()
    base = ext.Base
    if base.TypeId == 'Part::Plane':
        pose = ext_pose.multiply(base.Placement)
        axes = [pose.Rotation.multVec(v) for v in (V(1, 0, 0), V(0, 1, 0))] + [direction]
        if abs(direction.dot(axes[0].cross(axes[1]))) < 0.999999:
            return None, None
        return (ext, pose.Base, axes, [base.Length.Value, base.Width.Value, ext.LengthFwd.Value]), None
    if base.TypeId == 'Sketcher::SketchObject':
        pose = ext_pose.multiply(base.Placement)
        u_ax = pose.Rotation.multVec(V(1, 0, 0))
        v_ax = pose.Rotation.multVec(V(0, 1, 0))
        u_sketch, v_sketch = u_ax, v_ax
        if abs(direction.dot(u_ax.cross(v_ax))) < 0.999:
            u_ax, v_ax = _ortho_axes(direction)
        if len(getattr(base, 'Geometry', [])) == 1 and base.Geometry[0].TypeId == 'Part::GeomCircle':
            g = base.Geometry[0]
            r = g.Radius
            center = pose.multVec(g.Center)
            origin = center - u_ax * r - v_ax * r
            frame = (ext, origin, [u_ax, v_ax, direction], [2 * r, 2 * r, ext.LengthFwd.Value])
            return frame, ('circle', center, u_sketch, v_sketch, r)
    else:
        u_ax, v_ax = _ortho_axes(direction)
    shape = getattr(base, 'Shape', None)
    if shape is None or shape.isNull() or not shape.Edges:
        return None, None
    pts = []
    for edge in shape.Edges:
        for p in edge.discretize(Deflection=0.25):
            pts.append(ext_pose.multVec(p))
    if not pts:
        return None, None
    us = [p.dot(u_ax) for p in pts]
    vs = [p.dot(v_ax) for p in pts]
    ws = [p.dot(direction) for p in pts]
    origin = u_ax * min(us) + v_ax * min(vs) + direction * min(ws)
    sizes = [max(max(us) - min(us), 1e-3), max(max(vs) - min(vs), 1e-3), ext.LengthFwd.Value]
    return (ext, origin, [u_ax, v_ax, direction], sizes), ('points', pts)


def source_frame(board, feature=None):
    """Return (ext, origin, axes, sizes) for plain rectangular stock OR any board with a reachable Part::Extrusion."""
    return _source_frame_and_profile(board, feature)[0]


def fitted_face(board):
    """The face index (0..5) of a fitted board's fitted end, or None."""
    dfn, _ = _def(board)
    tip = getattr(dfn, 'Tip', None)
    if not hasattr(tip, 'SSStock'):
        return None
    return 2 * tip.SSAxis + (0 if getattr(tip, 'SSReverse', False) else 1)


def planar_faces(target):
    """List of world (point, outward_normal) for planar faces of `target`.
    For plain rectangular stock, returns the 6 canonical faces (0..5).
    For non-rectangular or cut boards, returns deduplicated planar faces sorted in definition-local space."""
    frame = stock(target)
    if frame is not None:
        _, origin, axes, sizes = frame
        fe_idx = fitted_face(target)
        fe = fitted_end(target) if fe_idx is not None else None
        out = []
        for face in range(6):
            if fe_idx == face and fe is not None:
                out.append((fe[1], fe[0]))
            else:
                index, positive = divmod(face, 2)
                normal = axes[index]
                point = origin + normal * sizes[index] if positive else origin
                outward = normal if positive else -normal
                out.append((point, outward))
        return out
    if BoardRef(None, target).is_mirror:
        shape = getattr(target, 'Shape', None)
        placement = _parent_placement(target)
    elif BoardRef(None, target).is_mirror_image:
        shape, placement = _world_shape(target), App.Placement()
    else:
        dfn, placement = _def(target)
        tip = getattr(dfn, 'Tip', None)
        shape = getattr(tip, 'Shape', None)
        if dfn is None:
            return []
    if shape is None or shape.isNull():
        return []
    entries = []
    for f in shape.Faces:
        if getattr(f.Surface, 'TypeId', '') != 'Part::GeomPlane':
            continue
        u0, u1, v0, v1 = f.ParameterRange
        um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        n_loc = f.normalAt(um, vm)
        n_loc.normalize()
        pt_loc = f.valueAt(um, vm)
        if any(n_loc.dot(en) > 0.9999 and abs((pt_loc - ept).dot(n_loc)) < 1e-4 for _, ept, en in entries):
            continue
        key = (round(n_loc.x, 4), round(n_loc.y, 4), round(n_loc.z, 4), round(pt_loc.dot(n_loc), 4))
        entries.append((key, pt_loc, n_loc))
    entries.sort(key=lambda item: item[0])
    return [(placement.multVec(pt), placement.Rotation.multVec(n).normalize()) for _, pt, n in entries]


def face_plane(target, face):
    """World (point, outward_normal) for `face` of `target`, or None."""
    faces = planar_faces(target)
    if 0 <= face < len(faces):
        return faces[face]
    return None


def _target_local_plane(target, world_point, world_normal):
    """Convert a world (point, normal) to `target`'s definition-local frame."""
    fr = _target_frame(target)
    n_local = fr.dir(world_normal)
    if n_local.Length > 1e-12:
        n_local.normalize()
    return fr.pt(world_point), n_local


def _is_rect_target(target):
    """True if `target` is plain rectangular stock (or a mirror of plain rectangular stock)."""
    if stock(target) is not None:
        return True
    if BoardRef(None, target).is_mirror_image:
        dfn, _ = _def(target)
        return dfn is not None and stock(dfn) is not None
    return False


def _along_dir(board, tip):
    """Unit world direction along the fitted board's fitted axis, from start toward fitted end."""
    src, _ = _source_frame_and_profile(board, tip)
    if not src:
        return None
    along = src[2][tip.SSAxis]
    return -along if getattr(tip, 'SSReverse', False) else along


def _target_backing_planes(target):
    """Planes defined by the target's native stock and fit, in definition-local coordinates."""
    dfn, _ = _def(target)
    if dfn is None:
        return
    inv = dfn.Placement.inverse()
    fit = _underlying_plane_fit(getattr(dfn, 'Tip', None))
    if fit is not None:
        end = fitted_end(dfn, fit)
        if end is not None:
            normal, point = end
            yield 'fit', inv.multVec(point), inv.Rotation.multVec(normal)
    frame = source_frame(dfn, fit)
    if frame is not None:
        _, origin, axes, sizes = frame
        for normal, size in zip(axes, sizes):
            local_n = inv.Rotation.multVec(normal)
            yield 'stock', inv.multVec(origin), -local_n
            yield 'stock', inv.multVec(origin + normal * size), local_n


def _target_reference(target, tip, along):
    """Capture the live plane before FreeCAD changes it, and which feature drives its position.
    The plane is in world space: a cut or other edit can give the target a new definition (and so a new local
    frame), and a plane kept in the old frame would be read in the new one (H685)."""
    if target is None:
        return None
    normal = getattr(tip, 'SSTargetNormal', None)
    if _is_rect_target(target) or normal is None or normal.Length <= 1e-6:
        _, plane, state = _resolve_face(target, tip, along)
        if state != 'live':
            return None
        point, normal = _target_local_plane(target, *plane)
    else:
        point = tip.SSTargetPoint
    for kind, backing_point, backing_normal in _target_backing_planes(target):
        if backing_normal.dot(normal) > 0.9999 and abs((point - backing_point).dot(normal)) <= TOL:
            return (kind, *_frame_to_world(_target_frame(target), point, normal))
    return (None, *_frame_to_world(_target_frame(target), point, normal))


def _resolve_face(target, tip, along=None, reference=None):
    """Return (face_index, (world_point, world_normal), state) where state is 'live', 'paused', or 'detached'."""
    if target is None:
        return None, None, 'detached'
    faces = planar_faces(target)
    if not faces:
        return None, None, 'detached'
    rectangular = _is_rect_target(target)
    n_local = getattr(tip, 'SSTargetNormal', None)
    pt_local = getattr(tip, 'SSTargetPoint', None)
    if reference is not None and not rectangular:
        kind, ref_point, ref_normal = reference
        pt_local, n_local = _target_local_plane(target, ref_point, ref_normal)
        if kind is not None:
            for backing_kind, point, normal in _target_backing_planes(target):
                if backing_kind == kind and (kind == 'fit' or normal.dot(n_local) > 0.9999):
                    pt_local, n_local = point, normal
                    break
    if n_local is None or n_local.Length <= 1e-6:
        face = int(getattr(tip, 'SSFace', -1))
        if 0 <= face < len(faces):
            return face, faces[face], 'live'
        return None, None, 'detached'
    want_pt, want_n = _frame_to_world(_target_frame(target), pt_local, n_local)
    if rectangular and along is not None:
        dot = along.dot(want_n)
        if abs(dot) <= math.sin(math.radians(FIT_PAUSE_DEG)):
            return None, None, 'paused'
        if dot * getattr(tip, 'SSTargetSign', 0) < 0:
            want_n = -want_n
    matches = [(i, p) for i, p in enumerate(faces) if p[1].dot(want_n) > 0.9999]
    if not matches:
        if any(getattr(f.Surface, 'TypeId', '') != 'Part::GeomPlane' for f in _world_shape(target).Faces):
            return -1, (want_pt, want_n), 'live'
        return None, None, 'detached'
    idx, plane = min(matches, key=lambda item: abs((item[1][0] - want_pt).dot(want_n)))
    if not rectangular and abs((plane[0] - want_pt).dot(want_n)) > TOL:
        return None, None, 'detached'
    return idx, plane, 'live'


def snapshot(board):
    frame = stock(board)
    dfn, _ = _def(board)
    if dfn is None:
        return
    tip = getattr(dfn, 'Tip', None)
    if frame:
        ext, origin, axes, sizes = frame
        out = dict(label=board.Label, origin=list(origin), axes=[list(v) for v in axes], sizes=sizes,
                   plane=(ext.Profile[0].Name if getattr(ext, 'Profile', None) else ext.Base.Name), extrusion=ext.Name, fitted=hasattr(tip,'SSStock'),
                   reverse=getattr(tip,'SSReverse',False), linked_axis=getattr(tip,'SSAxis',-1),
                   result=getattr(tip,'SSFitResult',''), rectangular=True)
    else:
        faces = planar_faces(board)
        src = source_frame(board)
        if not faces and not src:
            return
        out = dict(label=board.Label, rectangular=False,
                   planar_faces=[{'point': list(pt), 'normal': list(n)} for pt, n in faces],
                   fitted=hasattr(tip, 'SSStock'), reverse=getattr(tip, 'SSReverse', False),
                   linked_axis=getattr(tip, 'SSAxis', -1), result=getattr(tip, 'SSFitResult', ''),
                   extrusion='')
        if src is not None:
            ext, origin, axes, sizes = src
            out['origin'] = list(origin)
            out['axes'] = [list(v) for v in axes]
            out['sizes'] = sizes
            out['extrusion'] = ext.Name
    if out['fitted']:
        if not getattr(tip, 'SSTargetId', ''):
            out['fit_state'] = 'detached'
        elif getattr(tip, 'SSFitPaused', False):
            out['fit_state'] = 'paused'
        else:
            out['fit_state'] = 'live'
        end = fitted_end(board)
        if end is not None:
            n, pt = end
            if frame:
                fe_face = fitted_face(board)
            else:
                fe_face = next(
                    (i for i, (fpt, fn) in enumerate(faces)
                     if fn.dot(n) > 0.9999 and abs((fpt - pt).dot(n)) < 1e-4),
                    None,
                )
            if fe_face is not None:
                out['fitted_end'] = {'face': fe_face, 'normal': list(n), 'point': list(pt)}
    return out


def _held_shape(obj):
    """The shape whose hashCode shape_key reads for `obj` (a Link's is its definition's tip)."""
    return BoardRef(None, obj).held_shape()


def snapshot_key(board, *, ref=None, sk=None):
    """Everything `snapshot` reads, cheaply (~20 us): (key, shapes to keep alive).

    Geometry: `shape_key` of the board (its solid's handle and placement; for a mirror the mirror's own shape) and
    of the Part or Link a mirror unwraps to (whose extrusion and placement `source_frame` reads). Every input of
    the extrusion, plane, sketch or cuts reaches the tip's solid, so a change to any of them recomputes it and
    gives it a new handle. Not geometry: the board's Label, the tip's name, and the fit fields on the tip
    (SSStock present, SSReverse, SSAxis, SSFitResult, SSTargetId, SSFitPaused, SSFitCorners). A handle is an
    address, so the caller keeps the shapes alive with the cached answer: a freed solid's address can't come
    back as a different solid's while its key is stored."""
    if ref is None:
        ref = BoardRef(None, board)
    if sk is None:
        sk = ref.shape_key()
    src = ref.mirror_root.obj if ref.is_mirror else board
    dfn = ref.definition
    tip = getattr(dfn, 'Tip', None)
    fit = (hasattr(tip, 'SSStock'), getattr(tip, 'SSReverse', None), getattr(tip, 'SSAxis', None),
           getattr(tip, 'SSFitResult', None), getattr(tip, 'SSTargetId', None), getattr(tip, 'SSFitPaused', None),
           str(getattr(tip, 'SSFitCorners', None)))
    src_ref = None if (src is board or src is None) else BoardRef(None, src)
    key = (sk, src_ref.shape_key() if src_ref is not None else None,
           board.Label, getattr(tip, 'Name', None), fit)
    return key, (ref.held_shape(), src_ref.held_shape() if src_ref is not None else None)


def cached_snapshot(board, cache, *, ref=None, sk=None):
    """`snapshot(board)` from `cache` (board Name -> (key, shapes, answer)) when nothing it reads has changed.
    Cut and mirrored boards' planar faces cost 1 to 3 ms each; the key ~20 us (H262, H265)."""
    key, shapes = snapshot_key(board, ref=ref, sk=sk)
    hit = cache.get(board.Name)
    if hit is not None and hit[0] == key:
        return hit[2]
    out = snapshot(board)
    cache[board.Name] = (key, shapes, out)
    return out


def _world_shape(obj):
    if BoardRef(None, obj).is_mirror:
        return getattr(obj, 'Shape', None) or Part.Shape()
    if BoardRef(None, obj).is_mirror_image:
        return BoardRef(None, obj).upstream_shape()
    dfn, placement = _def(obj)
    if dfn is None:
        return getattr(obj, 'Shape', None) or Part.Shape()
    tip = getattr(dfn, 'Tip', None)
    sh = getattr(tip, 'Shape', None)
    if sh is None or sh.isNull():
        return Part.Shape()
    out = sh.copy()
    out.Placement = placement.multiply(out.Placement)
    return out


def _curved_geometry(target, src, axis, mode, reverse=False, profile=None, far=False):
    _, origin, axes, sizes = src
    along = axes[axis]
    shift = along * sizes[axis] if reverse else V()
    if reverse:
        origin = origin + shift
        along = -along
    u, v = (axis + 1) % 3, (axis + 2) % 3
    dx, dy = axes[u] * sizes[u], axes[v] * sizes[v]
    corners = [origin, origin + dx, origin + dx + dy, origin + dy]
    if profile is not None and profile[0] == 'circle':
        _, center, _, _, r = profile
        face = Part.Face(Part.Wire([Part.makeCircle(r, center + shift, along)]))
    else:
        face = Part.Face(Part.makePolygon(corners + corners[:1]))
    target_shape = _world_shape(target)
    if target_shape.isNull():
        raise ValueError('Target has no solid shape')
    bb = target_shape.BoundBox
    bb_pts = [V(x, y, z) for x in (bb.XMin, bb.XMax) for y in (bb.YMin, bb.YMax) for z in (bb.ZMin, bb.ZMax)]
    span = max((p - origin).dot(along) for p in bb_pts) + 10.0
    if span <= 1e-6:
        raise ValueError('The entire target surface must be ahead of the starting end')
    sweep = face.extrude(along * span)
    common = sweep.common(target_shape)
    if common.isNull() or common.Volume <= 1e-6:
        raise ValueError('Target does not intersect the pulled shape')
    bounds = _projected_bounds(common, origin, along)
    d_min, d_max = bounds.ZMin, bounds.ZMax
    if d_min <= 1e-6:
        raise ValueError('The entire target surface must be ahead of the starting end')
    if mode != 1:
        d = d_min if mode == 0 else d_max
        return corners, [c + along * d for c in corners], [d] * 4, None
    rest = sweep.cut(target_shape)
    if not rest.Solids:
        raise ValueError('Could not conform to the curved surface')
    before = min(rest.Solids, key=lambda s: _projected_bounds(s, origin, along).ZMin)
    shape = before.fuse(common) if far else before
    return corners, [c + along * (d_max if far else d_min) for c in corners], [d_min, d_max], shape


def geometry(source, target, axis, face, mode, reverse=False, target_plane=None, profile=None):
    _, origin, axes, sizes = source
    if target_plane is not None:
        point, normal = target_plane
    else:
        _, point, target_axes, target_sizes = target
        index, positive = divmod(face, 2)
        normal = target_axes[index]
        if positive:
            point = point + normal * target_sizes[index]
    along = axes[axis]
    shift = along * sizes[axis] if reverse else V()
    if reverse:
        origin = origin + shift
        along = -along
    denom = along.dot(normal)
    if abs(denom) < 1e-8:
        raise ValueError('Target plane is parallel to this dimension')
    u, v = (axis + 1) % 3, (axis + 2) % 3
    dx, dy = axes[u]*sizes[u], axes[v]*sizes[v]
    corners = [origin, origin+dx, origin+dx+dy, origin+dy]
    if mode != 1 and profile is not None:
        if profile[0] == 'circle':
            _, center, u_ax, v_ax, r = profile
            d_center = (point - (center + shift)).dot(normal) / denom
            slope = math.hypot(u_ax.dot(normal), v_ax.dot(normal)) / abs(denom)
            depths = [d_center - r * slope, d_center + r * slope]
        else:
            depths = [(point - (p + shift)).dot(normal) / denom for p in profile[1]]
    else:
        depths = [(point-c).dot(normal)/denom for c in corners]
    if min(depths) <= 1e-6:
        raise ValueError('The entire target plane must be ahead of the starting end')
    if mode != 1:
        depths = [min(depths) if mode == 0 else max(depths)] * 4
    ends = [c + along*d for c,d in zip(corners,depths)]
    return corners, ends, depths


def mm(x):
    """A length for the result line: 1050 mm, 302.5 mm (0.1 mm, like the viewport's format_length)."""
    text = '%.1f' % x
    return (text[:-2] if text.endswith('.0') else text) + ' mm'


def _target_key(tip):
    normal = getattr(tip, 'SSTargetNormal', V())
    if normal.Length <= 1e-6:
        return tip.SSTargetId, tip.SSFace  # Legacy fits can still have only an index.
    return tip.SSTargetId, tuple(normal), tuple(tip.SSTargetPoint)


def _inputs(board, tip, bodies):
    """Comparable fit inputs, including values resolved by FreeCAD expressions and fitted target ends.

    Do not use handler `changed`: native property edits conservatively return every board,
    and expressions can move stock outside the edited board. Shapes need no tessellation here.
    """
    def src_key(obj, feature):
        data = source_frame(obj, feature)
        if not data:
            return None
        dfn, _ = _def(obj)
        ext, origin, axes, sizes = data
        return (obj.Label, ext.Name, tuple(origin), tuple(tuple(v) for v in axes), tuple(sizes),
                getattr(getattr(dfn, 'Tip', None), 'Name', None))

    def dst_key(obj, fit_tip, along):
        if obj is None:
            return None
        if stock(obj) is None:
            from export import shape_key
            return ('shape', obj.Label, shape_key(obj))
        _, plane, state = _resolve_face(obj, fit_tip, along=along)
        p_key = (tuple(plane[0]), tuple(plane[1])) if plane is not None else state
        return ('rect', obj.Label, p_key)

    target = bodies.get(tip.SSTargetId)
    along = _along_dir(board, tip)
    return (_target_key(tip), tip.SSAxis, tip.SSFace, tip.SSMode, getattr(tip, 'SSReverse', False),
            src_key(board, tip), dst_key(target, tip, along))


def refit_inputs(model):
    """Transient pre-op input values; nothing cached across undo, rebuild or reopen."""
    bodies = model.bodies()
    return {
        tip.Name: (_inputs(src, tip, bodies),
                   _target_reference(bodies.get(tip.SSTargetId), tip, _along_dir(src, tip)))
        for tip, _, src, _ in _active_tips(model, bodies, promote=False)
    }


def _recompute_chain(target, recomputed):
    """Recompute `target`'s feature chain from its PlaneFit (or Mirroring) up to its Tip, once per pass."""
    dfn, _ = _def(target)
    root = dfn if dfn is not None else target
    if root is None or root.Name in recomputed:
        return
    recomputed.add(root.Name)
    tip = getattr(dfn, 'Tip', None) if dfn is not None else target
    if tip is None:
        return
    chain = []
    for cur in walk(tip):
        if hasattr(cur, 'SSStock'):
            if cur.TypeId == 'PartDesign::Pad':
                chain.extend(feature for feature in (cur, cur.SSFitDatum, cur.SSFitProfile) if feature is not None)
            break
        chain.append(cur)
        if cur.TypeId == 'Part::Mirroring' and cur.Source is not None:
            _recompute_chain(cur.Source, recomputed)
            break
    for obj in reversed(chain):
        obj.recompute()


def _recompute_base_chain(obj):
    touched = False
    for feature in reversed(list(walk(obj))):
        if touched or 'Touched' in feature.State:
            feature.recompute()
            touched = True
    return touched


class FitRefusal(ValueError):
    """A fit that can't reach its face: still a ValueError for every caller that treats it as one, but its text is
    already in plain words, so the op's status shows it as it is (`plain`, session._apply)."""
    plain = True


def _fit_refusal(model, board, tip, exc):
    """The edit would leave `board` unable to reach the face it is fitted to: name both boards (H685)."""
    target = model.bodies().get(tip.SSTargetId)
    name = target.Label if target is not None else "its target"
    return FitRefusal(f"{board.Label} can't stay fitted to {name}: {exc}")


def refit_changed(model, before):
    """Update affected fits in topological order, rippling through chains (A <- B <- C) in one pass.

    Updates read stock frames and SSFitCorners rather than recomputed shapes, so the caller can
    recompute the batch once. A fit that can't reach its face lets go for every op (H714, I77): the board keeps
    its length and the edit goes on.
    """
    bodies = model.bodies()
    unvisited = _active_tips(model, bodies, promote=True)
    affected = set()
    recomputed = set()
    changed = []
    while unvisited:
        unvisited_ids = {bid for _, _, _, fam in unvisited for bid in fam}
        ready = [item for item in unvisited if item[0].SSTargetId not in unvisited_ids]
        if not ready:
            for tip, _, _, _ in unvisited:
                tip.SSFitResult = 'Reference unavailable · last geometry retained'
            break  # Defensive cycle guard.
        remaining = [item for item in unvisited if item[0].SSTargetId in unvisited_ids]
        for tip, _, src, fam in ready:
            if tip.SSTargetId in affected:
                target = bodies.get(tip.SSTargetId)
                if target is not None:
                    _recompute_chain(target, recomputed)
            previous, reference = before.get(tip.Name, (None, None))
            if tip.SSTargetId in affected or previous != _inputs(src, tip, bodies) or (tip.TypeId != 'PartDesign::Pad' and any(bid in affected for bid in fam)):
                if previous is not None and previous[0] != _target_key(tip):
                    reference = None  # An explicit refit picked a new plane.
                target = bodies.get(tip.SSTargetId)
                try:
                    update(model, src, tip, reference)
                except ValueError as exc:
                    # H714 (I77, I125): a fit that can't reach its face lets go, keeps its shape, and the edit goes on
                    let_go_of_fit(tip)
                    model.add_status_note(f"{src.Label}'s end let go of {target.Label if target is not None else 'its face'}")
                affected.update(fam)
                changed.extend(fam)
        unvisited = remaining
    return changed


def _sliced_shape(board, base_shape, pt_world, n_world, start_local):
    """Intersect `base_shape` (in board-local coords) with the kept half-space bounded by (pt_world, n_world)."""
    inv = board.Placement.inverse()
    pt_l = inv.multVec(pt_world)
    n_l = inv.Rotation.multVec(n_world)
    n_l.normalize()
    keep_n = n_l if (start_local - pt_l).dot(n_l) >= 0 else -n_l
    u, v = _ortho_axes(keep_n)
    span = max(base_shape.BoundBox.DiagonalLength, 1000.0) * 4.0
    box = Part.makeBox(span, span, span)
    box.Placement = App.Placement(pt_l - u * (span * 0.5) - v * (span * 0.5), App.Rotation(u, v, keep_n, 'ZXY'))
    return base_shape.common(box)


def _native_fit(board, feature, axis, reverse):
    """A standalone Pad can be re-extruded without fusing it to the unfitted stock."""
    return (_is_straight_pad(feature) and feature.BaseFeature is None
            and ((axis == 2 and not reverse) or stock(board, feature) is not None))


def _fit_stop_bound(target, point, normal):
    """Use a native world bound when the resolved plane is an axis-aligned stock end."""
    if not BoardRef(None, target).can_fit_native_bound:
        return None
    axis = next((i for i in range(3) if abs(normal[i]) > 1 - 1e-9), None)
    if axis is None or stock(target) is None:
        return None
    edge = 'XYZ'[axis] + ('Max' if normal[axis] > 0 else 'Min')
    if abs(getattr(target.Shape.BoundBox, edge) - point[axis]) > TOL:
        return None
    # A hidden reference updates with the stock and does not pull the target into a deep Make Unique copy.
    return axis, f'href({target.Name}.Shape.BoundBox.{edge}) * 1 mm'


def parallel_length_expression(board, target, plane, start, along):
    point, normal = plane
    if abs(normal.dot(along)) < 1 - 1e-9:
        return None
    bound = _fit_stop_bound(target, point, normal)
    if bound is not None:
        index, stop = bound
        axis = 'xyz'[index]
        origin = f'{start[index]!r} mm'
        if BoardRef(None, board).can_fit_native_bound:
            origin += f' + href({board.Name}.Placement.Base.{axis}) - {board.Placement.Base[index]!r} mm'
        return f'(({stop}) - ({origin})) * ({along[index]!r})'
    if stock(target) is None:
        return None
    changes = _plane_motion(board, target, plane)
    return _projected_expression((point - start).dot(along), along, changes)


def _fit_length(tip, depth, expression=None):
    if expression is not None:
        tip.setExpression('Length', expression)
    else:
        tip.setExpression('Length', None)
        tip.Length = depth


def freeze_native_fit(tip):
    """Keep the last resolved stop while its geometric reference is paused or gone."""
    if tip.TypeId != 'PartDesign::Pad' or not hasattr(tip, 'SSFitDatum'):
        return
    if tip.Type == 'Length' and len(tip.SSFitCorners) == 8:
        _fit_length(tip, (tip.SSFitCorners[4] - tip.SSFitCorners[0]).Length)
    datum = tip.SSFitDatum
    if datum is not None:
        for axis in 'xyz':
            datum.setExpression(f'Placement.Base.{axis}', None)


def let_go_of_fit(tip):
    """A fit stops following its face and keeps the shape it has (I77, H714, Untie)."""
    freeze_native_fit(tip)
    tip.SSTargetId = ''
    tip.SSFitResult = 'Detached · shape kept'
    if hasattr(tip, 'SSSourceBodyId'):
        tip.SSSourceBodyId = ''


def _plane_motion(board, target, plane):
    """World displacements of a resolved plane relative to the fitting profile."""
    point, normal = plane
    for obj, sign in ((target, 1), (board, -1)):
        if not BoardRef(None, obj).placement_drives:
            continue
        for j, axis in enumerate('xyz'):
            basis = V(*(sign if i == j else 0 for i in range(3)))
            yield basis, f'href({obj.Name}.Placement.Base.{axis}) - {obj.Placement.Base[j]!r} mm'
    if (frame := stock(target)) is not None:
        ext, origin, axes, sizes = frame
        if ext.TypeId != 'PartDesign::Pad':
            return
        for i, axis in enumerate(axes):
            if axis.dot(normal) > 1 - 1e-9 and abs((point - origin).dot(axis) - sizes[i]) <= TOL:
                profile = ext.Profile[0]
                path = (f'{profile.Name}.Constraints.Length', f'{profile.Name}.Constraints.Width', f'{ext.Name}.Length')[i]
                yield axis, f'href({path}) - {sizes[i]!r} mm'
                break


def _projected_expression(value, direction, changes):
    terms = []
    for axis, change in changes:
        projection = axis.dot(direction)
        if abs(projection) > 1e-9:
            terms.append(f'({projection!r}) * ({change})')
    return ' + '.join([f'{value!r} mm', *terms]) if terms else None


def _datum_offset(board, target, plane, local_point, placement):
    changes = list(_plane_motion(board, target, plane))
    for i, axis in enumerate('xyz'):
        direction = placement.Rotation.multVec(V(*(1 if j == i else 0 for j in range(3))))
        yield f'Placement.Base.{axis}', _projected_expression(local_point[i], direction, changes)


def _update_native_fit(model, board, target, tip, src, plane, corners, depths, local):
    body, placement = _def(board)
    original = tip.SSStock.Profile[0]
    if tip.SSAxis == 2 and not tip.SSReverse:
        tip.Profile = original
        tip.Reversed = tip.SSStock.Reversed
    else:
        p0, p1, _, p3 = local[:4]
        ex, ey = p1 - p0, p3 - p0
        along = local[4] - p0
        if ex.cross(ey).dot(along) < 0:
            ex, ey = ey, ex
        sketch = tip.SSFitProfile
        if sketch is None:
            sketch = model.pd_rect_sketch(body, p0, ex, ey, 'Fit profile')
            tip.SSFitProfile = sketch
        else:
            sketch.Placement = App.Placement(p0, App.Rotation(ex, ey, ex.cross(ey), 'ZXY'))
            for name, size in (('Length', ex.Length), ('Width', ey.Length)):
                if abs(sketch.getDatum(name).Value - size) > 1e-8:
                    sketch.setDatum(name, App.Units.Quantity(f'{size} mm'))
        tip.Profile = sketch
        tip.Reversed = False
    tip.Profile[0].Visibility = False
    point, normal = plane
    along = src[2][tip.SSAxis] * (-1 if tip.SSReverse else 1)
    parallel = abs(normal.dot(along)) > 1 - 1e-9
    use_target = not hasattr(target, 'OutListRecursive') or body not in target.OutListRecursive
    if tip.SSMode == 1 and not parallel:
        datum = tip.SSFitDatum
        if datum is None:
            datum = body.newObject('PartDesign::Plane', 'FitPlane')
            datum.Label = 'Fit stop plane'
            tip.SSFitDatum = datum
        local_normal = placement.Rotation.inverted().multVec(normal)
        for coordinate in 'xyz':
            datum.setExpression(f'Placement.Base.{coordinate}', None)
        datum.Placement = App.Placement(local[4], App.Rotation(V(0, 0, 1), local_normal))
        if use_target:
            for path, expression in _datum_offset(board, target, plane, local[4], placement):
                if expression:
                    datum.setExpression(path, expression)
        datum.Visibility = False
        _fit_length(tip, max(depths))
        tip.Type = 'UpToFace'
        tip.UpToFace = (datum, [''])
    else:
        tip.Type = 'Length'
        tip.UpToFace = None
        expression = None
        if parallel and use_target:
            expression = parallel_length_expression(board, target, plane, corners[0], along)
        if expression is not None:
            expression = f'max(0.000001 mm; {expression})'
        _fit_length(tip, depths[0], expression)
    tip.SSFitCorners = local


def update(model, board, tip, reference=None):
    if not tip.SSTargetId:          # detached (or its target is gone): the shape stays as it is
        return
    target = model.bodies().get(tip.SSTargetId)
    src, profile = _source_frame_and_profile(board, tip)
    along = None
    if src:
        along = src[2][tip.SSAxis]
        if getattr(tip, 'SSReverse', False):
            along = -along
    face_idx, plane, state = _resolve_face(target, tip, along=along, reference=reference)
    if state == 'paused':
        freeze_native_fit(tip)
        if 'SSFitPaused' not in tip.PropertiesList:
            tip.addProperty('App::PropertyBool', 'SSFitPaused')
        tip.SSFitPaused = True
        tip.SSFitResult = '%s → paused' % target.Label
        return
    if not src or plane is None:
        freeze_native_fit(tip)
        tip.SSTargetId = ''
        tip.SSFitResult = ''
        if 'SSFitPaused' in tip.PropertiesList:
            tip.SSFitPaused = False
        return
    if 'SSFitPaused' in tip.PropertiesList:
        tip.SSFitPaused = False
    n_local = getattr(tip, 'SSTargetNormal', None)
    pt_l, n_l = _target_local_plane(target, *plane)
    # A cut target keeps the face that was live just before the cut. For rectangular targets,
    # retain the original normal and sign so future rotations can still switch between opposite faces.
    rectangular = _is_rect_target(target)
    if not rectangular or n_local is None or n_local.Length <= 1e-6:
        if 'SSTargetNormal' not in tip.PropertiesList:
            tip.addProperty('App::PropertyVector', 'SSTargetNormal')
        if 'SSTargetPoint' not in tip.PropertiesList:
            tip.addProperty('App::PropertyVector', 'SSTargetPoint')
        tip.SSTargetNormal = n_l
        tip.SSTargetPoint = pt_l
    elif n_l.dot(n_local) > 0.9999:
        tip.SSTargetPoint = pt_l
    if 'SSTargetSign' not in tip.PropertiesList:
        tip.addProperty('App::PropertyInteger', 'SSTargetSign')
    if along is not None and (not rectangular or tip.SSTargetSign == 0):
        tip.SSTargetSign = 1 if along.dot(plane[1]) > 0 else -1
    tip.SSFace = face_idx
    dst = stock(target)
    reverse = getattr(tip, "SSReverse", False)
    is_rect = fit_stock(board, tip) is not None
    if reverse and not is_rect:
        ext = _underlying_extrusion(tip.SSStock)
        if ext is not None and ext.TypeId == 'PartDesign::Pad' and getattr(ext, 'BaseFeature', None) is not None:
            # A chained Pad (BaseFeature != None) is anchored at its sketch end; refit from
            # the sketch so trimming and extending past the free end both stay attached.
            reverse = False
            tip.SSReverse = False
            if getattr(tip, 'SSTargetSign', 0) != 0:
                tip.SSTargetSign = 1 if src[2][tip.SSAxis].dot(plane[1]) > 0 else -1
    curved = face_idx == -1
    if curved:
        far = along is not None and along.dot(plane[1]) > 0
        corners, ends, depths, curved_shape = _curved_geometry(target, src, tip.SSAxis, tip.SSMode,
                                                               reverse, profile=profile, far=far)
    else:
        curved_shape = None
        corners, ends, depths = geometry(src, dst, tip.SSAxis, tip.SSFace, tip.SSMode,
                                         reverse, target_plane=plane, profile=profile)
    _, placement = _def(board)
    native = tip.TypeId == 'PartDesign::Pad'
    inv = (placement if native else board.Placement).inverse()
    local = [inv.multVec(p) for p in corners + ends]
    previous = tip.SSFitCorners
    if native:
        _update_native_fit(model, board, target, tip, src, plane, corners, depths, local)
    else:
        corners_changed = len(previous) != 8 or any((a - b).Length > 1e-8 for a, b in zip(previous, local))
        shape = None
        if curved_shape is not None:
            shape = curved_shape.copy()
            shape.transformShape(inv.toMatrix(), True)
        elif is_rect:
            if corners_changed:
                def wire(points):
                    return Part.makePolygon(points + points[:1])
                shape = Part.makeLoft([wire(local[:4]), wire(local[4:])], True, True)
        else:
            base_tip = tip.SSStock
            ext = _underlying_extrusion(base_tip)
            if corners_changed:
                target_len = min(depths) if tip.SSMode == 0 else max(depths)
                if ext.TypeId == 'PartDesign::Pad':
                    if getattr(tip, 'SSReverse', False):
                        shift_world = src[2][2] * (src[3][2] - target_len)
                        sk = ext.Profile[0]
                        pose = sk.Placement
                        pose.Base = pose.Base + board.Placement.Rotation.inverted().multVec(shift_world)
                        sk.Placement = pose
                    ext.Length = target_len
                else:
                    if getattr(tip, 'SSReverse', False):
                        shift_world = src[2][2] * (src[3][2] - target_len)
                        pose = ext.Placement
                        pose.Base = pose.Base + board.Placement.Rotation.inverted().multVec(shift_world)
                        ext.Placement = pose
                    ext.LengthFwd = target_len
                if ext != base_tip and 'Touched' in ext.State:
                    ext.recompute()
            if _recompute_base_chain(base_tip) or corners_changed:
                shape = base_tip.Shape if tip.SSMode != 1 else _sliced_shape(board, base_tip.Shape, plane[0], plane[1], local[0])
        if shape is not None:
            if not shape.isValid() or len(shape.Solids) != 1:
                raise ValueError('Could not make a solid for this fit')
            tip.Shape = shape
            tip.SSFitCorners = local
    dimension = mm(min(depths)) if max(depths)-min(depths)<1e-6 else '%s–%s' % (mm(min(depths)), mm(max(depths)))
    # Face frame: outward Z, deterministic in-plane X, relative to stock drawing axes.
    outward = plane[1]
    if curved:
        face_name = 'curved surface'
        ref_x, _ = _ortho_axes(outward)
    elif dst is not None:
        i, _ = divmod(tip.SSFace, 2)
        ref_x = dst[2][(i + 1) % 3]
        if abs(ref_x.dot(outward)) > 0.999:
            ref_x = dst[2][(i + 2) % 3]
        face_name = FACES[tip.SSFace]
    else:
        ref_x, _ = _ortho_axes(outward)
        face_name = 'Face %d' % (tip.SSFace + 1)
    face_rot = App.Rotation(ref_x, V(), outward, 'ZXY')
    source_rot = App.Rotation(src[2][0],V(),src[2][2],'ZXY')
    yaw,pitch,roll = source_rot.inverted().multiply(face_rot).getYawPitchRoll()
    tip.SSFitResult = '%s → %s face · %s\n%s · X %.1f°  Y %.1f°  Z %.1f°' % (target.Label,face_name,MODES[tip.SSMode],dimension,roll,pitch,yaw)


def _resolve_face_spec(target, face_spec):
    """Resolve a {normal, point} face dict against `target`'s planar_faces."""
    if not isinstance(face_spec, dict) or 'normal' not in face_spec or 'point' not in face_spec:
        raise ValueError('fit face must be {normal, point}')
    want_n = V(face_spec['normal'])
    if want_n.Length <= 1e-9:
        return None, None
    want_n.normalize()
    want_pt = V(face_spec['point'])
    faces = planar_faces(target)
    matches = [(i, p) for i, p in enumerate(faces) if p[1].dot(want_n) > 0.9999]
    if not matches:
        if any(getattr(f.Surface, 'TypeId', '') != 'Part::GeomPlane' for f in _world_shape(target).Faces):
            return -1, (want_pt, want_n)
        return None, None
    idx, pl = min(matches, key=lambda item: abs((item[1][0] - want_pt).dot(want_n)))
    if abs((pl[0] - want_pt).dot(want_n)) > 0.05:
        return None, None
    return idx, pl


def dependency_reaches(target, definition, bodies):
    """Test fit and depth-stop dependencies in the same graph, including shared definitions."""
    pending, seen = [target], set()
    while pending:
        current, _ = _def(pending.pop())
        if current is None or current.Name in seen:
            continue
        if current == definition:
            return True
        seen.add(current.Name)
        fit = _underlying_plane_fit(getattr(current, 'Tip', None))
        if fit is not None:
            pending.append(bodies.get(fit.SSTargetId))
        pending.extend(bodies.get(o.SSTiedBoard) for o in current.Group if getattr(o, 'SSTiedBoard', ''))
    return False


def apply(model, op):
    board, target = model.body(op['body']), model.body(op['target_body'])
    if model.board(board).is_pattern_station:
        raise OpError("Make this row copy unique before fitting it to another board", about=[board.BodyId])
    axis, face, mode = (op[k] for k in ('axis','face','fit_mode'))
    board_dfn, _ = _def(board)
    target_dfn, _ = _def(target)
    src, profile = _source_frame_and_profile(board)
    face_idx, t_plane = _resolve_face_spec(target, face)
    if board == target or board_dfn is None or target_dfn is None or board_dfn == target_dfn or not src or t_plane is None:
        raise ValueError('Pick a planar face on a different board')
    is_rect = fit_stock(board) is not None
    if (axis not in range(3) if is_rect else axis != 2) or mode not in range(3):
        raise ValueError('Unknown plane fit')
    bodies = model.bodies()
    if dependency_reaches(target, board_dfn, bodies):
        raise ValueError('This fit would create a cycle')
    if face_idx == -1:
        along = -src[2][axis] if op.get("reverse", False) else src[2][axis]
        _curved_geometry(target, src, axis, mode, op.get("reverse", False),
                         profile=profile, far=(along.dot(t_plane[1]) > 0))
    else:
        geometry(src, stock(target), axis, face_idx, mode, op.get("reverse", False), target_plane=t_plane, profile=profile)
    old_tip = board_dfn.Tip
    tip = old_tip
    if not hasattr(tip,'SSStock'):
        native = face_idx != -1 and _native_fit(board, old_tip, axis, op.get('reverse', False))
        if native:
            profile = old_tip.Profile[0]
            tip = board_dfn.newObject('PartDesign::Pad', 'PlaneFit')
            tip.BaseFeature = None
            tip.Profile = profile
            tip.Length = old_tip.Length
            tip.Reversed = old_tip.Reversed
            tip.addProperty('App::PropertyLink', 'SSFitProfile', 'Napkin')
            tip.addProperty('App::PropertyLink', 'SSFitDatum', 'Napkin')
        elif BoardRef(None, board_dfn).is_body:
            tip = board_dfn.newObject('PartDesign::FeaturePython', 'PlaneFit')
        else:
            tip = model.doc.addObject('Part::Feature','PlaneFit')
        tip.Label = 'Fit to plane'
        tip.addProperty('App::PropertyLink','SSStock')
        tip.SSStock = old_tip
        for name,typ in [('SSTargetId','String'),('SSAxis','Integer'),('SSFace','Integer'),('SSMode','Integer'),('SSFitResult','String'),('SSFitCorners','VectorList'),('SSSourceBodyId','String'),('SSTargetNormal','Vector'),('SSTargetPoint','Vector')]:
            tip.addProperty('App::Property'+typ,name)
        board_dfn.Tip = old_tip
        model.set_tip(board_dfn, tip)
    if "SSReverse" not in tip.PropertiesList:
        tip.addProperty("App::PropertyBool","SSReverse")
    if "SSSourceBodyId" not in tip.PropertiesList:
        tip.addProperty("App::PropertyString","SSSourceBodyId")
    if "SSTargetNormal" not in tip.PropertiesList:
        tip.addProperty("App::PropertyVector","SSTargetNormal")
    if "SSTargetPoint" not in tip.PropertiesList:
        tip.addProperty("App::PropertyVector","SSTargetPoint")
    if "SSTargetSign" not in tip.PropertiesList:
        tip.addProperty("App::PropertyInteger","SSTargetSign")
    if "SSFitPaused" not in tip.PropertiesList:
        tip.addProperty("App::PropertyBool","SSFitPaused")
    pt_l, n_l = _target_local_plane(target, t_plane[0], t_plane[1])
    tip.SSTargetPoint = pt_l
    tip.SSTargetNormal = n_l
    along = -src[2][axis] if op.get("reverse", False) else src[2][axis]
    tip.SSTargetSign = 1 if along.dot(t_plane[1]) > 0 else -1
    tip.SSFitPaused = False
    tip.SSReverse = op.get("reverse",False)
    tip.SSSourceBodyId = board.BodyId if board_dfn is not board else ''
    tip.SSTargetId,tip.SSAxis,tip.SSFace,tip.SSMode = target.BodyId,axis,face_idx,mode
    return _family_bodies(model, board_dfn, bodies)


def _is_end_of(ext, board, face, normal):
    """Whether a picked face (world) lies on one of the faces this pull made itself."""
    own = getattr(ext, 'AddSubShape', None) if ext.TypeId == 'PartDesign::Pad' else ext.Shape
    if own is None or own.isNull():
        return False
    fr = _target_frame(board)
    face, normal = fr.shape(face), fr.dir(normal)
    centre = face.CenterOfMass
    return any(n.dot(normal) > 0.999999 and abs((centre - f.CenterOfMass).dot(normal)) <= 0.01
               and face.common(f).Area >= face.Area * (1 - 1e-6) for f, n in _planar_world_faces(own))


def resize_face(model, board, normal, distance, face=None):
    """Move a complete end of ordinary stock (or extrusion end of a non-rectangular/cut board), keeping its opposite end
    fixed. `face`: the one picked. The pull resized is the board's last, so a rail's shoulder isn't its business when that
    was a tenon: False, and the shoulder is pulled as a face of its own (H788)."""
    dfn, placement = _def(board)
    frame = stock(board, getattr(dfn, 'Tip', None))      # the last pull's own end too
    is_rect = frame is not None
    if not frame:
        frame = source_frame(board)
    if not frame or hasattr(dfn.Tip, 'SSStock'):
        return False
    ext, _, axes, sizes = frame
    if face is not None and not _is_end_of(ext, board, face, normal):
        return False
    axis = next((i for i,v in enumerate(axes) if abs(v.dot(normal)) > 0.999999), None)
    if axis is None or (not is_rect and axis != 2):
        return False
    length = sizes[axis] + distance
    if length <= 1e-6:
        raise ValueError('The board dimension must stay positive')
    if ext.TypeId == 'PartDesign::Pad':
        sk = ext.Profile[0]
        if axis == 2:
            if any(path.lstrip('.') == 'Length' for path, _ in ext.ExpressionEngine):
                return False
            if axes[axis].dot(normal) < 0:
                pose = sk.Placement
                pose.Base = pose.Base + placement.Rotation.inverted().multVec(normal * distance)
                sk.Placement = pose
            ext.Length = length
            return True
        cname = 'Length' if axis == 0 else 'Width'
        if any(path.lstrip('.') in (f'Constraints.{cname}', cname) for path, _ in sk.ExpressionEngine):
            return False
        if axes[axis].dot(normal) < 0:
            pose = sk.Placement
            pose.Base = pose.Base + placement.Rotation.inverted().multVec(normal * distance)
            sk.Placement = pose
        sk.setDatum(cname, App.Units.Quantity(f'{length} mm'))
        return True
    obj, prop = [(ext.Base,'Length'), (ext.Base,'Width'), (ext,'LengthFwd')][axis]
    # Keep an existing expression in the feature tree when adding material to driven stock.
    if any(path.lstrip('.') == prop for path,_ in obj.ExpressionEngine):
        return False
    if axes[axis].dot(normal) < 0:
        pose = ext.Placement
        pose.Base = pose.Base + placement.Rotation.inverted().multVec(normal * distance)
        ext.Placement = pose
    setattr(obj, prop, length)
    return True


def replace(model, op):
    """Typing a new length explicitly detaches the current fitted end (I26b)."""
    from length_input import evaluate
    board = model.body(op['body'])
    dfn, _ = _def(board)
    tip = getattr(dfn, 'Tip', None)
    if not hasattr(tip, 'SSStock') or op['axis'] != tip.SSAxis:
        raise ValueError('Fit changed. Refresh the properties.')
    length = evaluate(str(op['value']), op.get('default_unit') or 'mm')   # the model's units
    if length <= 1e-6:
        raise ValueError('Enter a positive dimension')
    _restore(model, board, length)
    return _family_bodies(model, dfn)


def fitted_end(board, tip=None):
    """The fitted end face of a board, in world coordinates: (outward normal, a point on it), or None."""
    dfn, placement = _def(board)
    tip = tip or getattr(dfn, 'Tip', None)
    if not hasattr(tip, 'SSStock') or len(tip.SSFitCorners) != 8:
        return None
    pts = [placement.multVec(p) for p in tip.SSFitCorners]
    start, end = pts[:4], pts[4:]
    n = (end[1] - end[0]).cross(end[3] - end[0])
    if n.Length < 1e-9:
        return None
    n.normalize()
    middle = lambda ps: sum(ps, V()) * 0.25
    if n.dot(middle(end) - middle(start)) < 0:
        n = -n
    return n, end[0]


def _r3(v):
    return [round(float(v.x), 6) + 0.0, round(float(v.y), 6) + 0.0, round(float(v.z), 6) + 0.0]


def fit_id(bid, tip):
    return f"fit:{bid}:{int(getattr(tip, 'SSAxis', -1))}:{1 if getattr(tip, 'SSReverse', False) else 0}"


def live_ties(model, bodies=None):
    """All live plane-fit and face-following Pad ties in world coordinates (H343, T63)."""
    bodies = model.bodies() if bodies is None else bodies
    out = []
    for tip, _, src, _ in _active_tips(model, bodies, promote=False):
        bid = getattr(src, 'BodyId', '')
        if not bid or bid not in bodies:
            continue
        target_id = getattr(tip, 'SSTargetId', '')
        target = bodies.get(target_id)
        if target is None or len(getattr(tip, 'SSFitCorners', ())) != 8:
            continue
        _, placement = _def(src)
        pts = [placement.multVec(p) for p in tip.SSFitCorners]
        start, end = pts[:4], pts[4:]
        center = sum(end, V()) * 0.25
        n = (end[1] - end[0]).cross(end[3] - end[0])
        if n.Length < 1e-9:
            along = _along_dir(src, tip)
            if along is None or along.Length < 1e-9:
                continue
            n = along.normalize() if hasattr(along, 'normalize') else along
        else:
            n.normalize()
            if n.dot(center - sum(start, V()) * 0.25) < 0:
                n = -n
        along = _along_dir(src, tip)
        _, plane, _ = _resolve_face(target, tip, along=along)
        if plane is not None:
            t_pt, t_n = plane
        else:
            n_local = getattr(tip, 'SSTargetNormal', None)
            pt_local = getattr(tip, 'SSTargetPoint', None)
            if n_local is None or n_local.Length <= 1e-6:
                continue
            t_pt, t_n = _frame_to_world(_target_frame(target), pt_local, n_local)
            if t_n.Length <= 1e-9:
                continue
            t_n = V(t_n)
            t_n.normalize()
        joint_on_target = center - t_n * (center - t_pt).dot(t_n)
        has_len_expr = tip.TypeId == 'PartDesign::Pad' and any(
            p.lstrip('.') == 'Length' for p, _ in getattr(tip, 'ExpressionEngine', ())
        )
        out.append({
            'id': fit_id(bid, tip),
            'kind': 'pad' if has_len_expr else 'fit',
            'board': bid,
            'label': target.Label,
            'point': _r3(center),
            'normal': _r3(n),
            'target_board': target_id,
            'target_face': {'point': _r3(joint_on_target), 'normal': _r3(t_n)},
        })
    return out + board_ties(model, bodies=bodies)


def push_fitted_end(model, board, normal, point, distance):
    """Pushing a board's tied end again detaches it (I26b, I40). A square end (Butt / Fully reach) goes back to
    plain stock at its current length and then takes the push, so its dimensions stay editable: True. A sloped end
    (Slice) keeps its shape untied and the push is an ordinary one: False. None: this isn't the tied end."""
    end = fitted_end(board)
    if end is None or end[0].dot(normal) < 0.9999 or abs((point - end[1]).dot(end[0])) > 0.01:
        return None
    dfn, _ = _def(board)
    tip = dfn.Tip
    if tip.SSMode == 1:
        let_go_of_fit(tip)
        return False
    local = tip.SSFitCorners
    _restore(model, board, (local[4] - local[0]).Length)
    if not resize_face(model, board, normal, distance):
        raise ValueError('Could not push the detached end')
    return True


def _restore(model, board, length):
    """Put the board's plain extrusion (or cut tip) back as its tip with this length along the fitted axis, keeping the
    unfitted end where it is."""
    dfn, placement = _def(board)
    tip = dfn.Tip
    axis = tip.SSAxis
    base_tip = tip.SSStock
    ext = _underlying_extrusion(base_tip)
    if ext.TypeId == 'PartDesign::Pad':
        sk = ext.Profile[0]
        if getattr(tip, 'SSReverse', False):
            _, _, axes, sizes = source_frame(board)
            shift_world = axes[axis] * (sizes[axis] - length)
            pose = sk.Placement
            pose.Base = pose.Base + placement.Rotation.inverted().multVec(shift_world)
            sk.Placement = pose
        dfn.Tip = base_tip
        base_tip.Visibility = True
        for feature in (getattr(tip, 'SSFitDatum', None), getattr(tip, 'SSFitProfile', None)):
            if feature is not None:
                model.doc.removeObject(feature.Name)
        model.doc.removeObject(tip.Name)
        if axis == 2:
            ext.setExpression('Length', None)
            ext.Length = length
        else:
            cname = 'Length' if axis == 0 else 'Width'
            sk.setExpression(f'Constraints.{cname}', None)
            sk.setDatum(cname, App.Units.Quantity(f'{length} mm'))
        return
    obj, prop = [(ext.Base,'Length'), (ext.Base,'Width'), (ext,'LengthFwd')][axis]
    if getattr(tip, 'SSReverse', False):
        _, _, axes, sizes = source_frame(board)
        shift_world = axes[axis] * (sizes[axis] - length)
        pose = ext.Placement
        pose.Base = pose.Base + placement.Rotation.inverted().multVec(shift_world)
        ext.Placement = pose
    dfn.Tip = base_tip
    base_tip.Visibility = True
    model.doc.removeObject(tip.Name)
    obj.setExpression(prop, None)
    setattr(obj, prop, length)


def _planar_shape_faces(shape):
    """Read oriented planes from the world solid rather than from the fit properties."""
    for face in shape.Faces:
        if getattr(face.Surface, "TypeId", "") == "Part::GeomPlane":
            u0, u1, v0, v1 = face.ParameterRange
            yield face, face.normalAt((u0 + u1) / 2, (v0 + v1) / 2)


def _projected_bounds(shape, point, normal):
    rotation = App.Rotation(normal, V(0, 0, 1))
    projected = shape.copy()
    projected.transformShape(App.Placement(rotation.multVec(-point), rotation).toMatrix())
    return projected.optimalBoundingBox()


def check_fitted_end(op, before, after):
    """Check the fitted solid against the actual plane picked before the operation."""
    spec = op.get("fit", op)
    bid, target = op["body"], spec["target_body"]
    mode = MODES[int(spec.get("fit_mode", 0))]
    picked = spec["face"]
    requested_normal = V(picked["normal"]).normalize()
    requested_point = V(picked["point"])
    target_shape = before["shapes"][target]
    planes = [(face, n) for face, n in _planar_shape_faces(target_shape) if n.dot(requested_normal) > 0.9999]
    if not planes:
        if any(getattr(f.Surface, 'TypeId', '') != 'Part::GeomPlane' for f in target_shape.Faces):
            fitted = after["shapes"][bid]
            common = fitted.common(target_shape)
            direction = before["fit_axis"] if op["type"] == "fit" else after["fit_axis"]
            if spec.get("reverse"):
                direction = -direction
            if mode == "Butt to plane" or (mode == "Slice at plane" and requested_normal.dot(direction) < 0):
                return common.Volume <= 1e-2, f"{mode}: curved fit overlaps target by {common.Volume:.6g} mm³"
            return common.Volume > 1e-3, f"{mode}: curved fit does not enter target"
        return False, f"{target}: picked face has no matching world plane"
    face, normal = min(planes, key=lambda item: abs((item[0].CenterOfMass - requested_point).dot(item[1])))
    point = face.CenterOfMass
    direction = before["fit_axis"] if op["type"] == "fit" else after["fit_axis"]
    if direction is None or bid not in after["shapes"]:
        return False, f"{bid}: missing fitted solid or stock axis"
    if spec.get("reverse"):
        direction = -direction
    # Orient the target plane toward the stock, even when fitting to its back face.
    if normal.dot(direction) > 0:
        normal = -normal

    fitted = after["shapes"][bid]
    if mode == "Slice at plane":
        caps = (_projected_bounds(face, point, normal) for face, n in _planar_shape_faces(fitted)
                if n.dot(-normal) > 1 - 1e-7)
        error = min((max(abs(cap.ZMin), abs(cap.ZMax)) for cap in caps), default=math.inf)
        return error <= TOL, f"{mode}: fitted face is {error:.6g} mm from the plane"

    caps = [face for face, n in _planar_shape_faces(fitted) if n.dot(direction) > 1 - 1e-7]
    if not caps:
        return False, f"{mode}: missing square end"
    end = max(caps, key=lambda face: face.CenterOfMass.dot(direction))
    bounds = _projected_bounds(end, point, normal)
    if mode == "Butt to plane":
        clearance = _projected_bounds(fitted, point, normal).ZMin
        if clearance < -TOL:
            return False, f"{mode}: solid crosses the plane by {-clearance:.6g} mm"
        error = bounds.ZMin
    else:
        error = bounds.ZMax
    return abs(error) <= TOL, f"{mode}: end support is {error:.6g} mm from the plane"


# ---------- board ties (I125, H699): a board drawn against other boards follows their faces ----------
# One mechanism for every kind of tie the drawing makes without asking: a tie holds one end of a board (an axis of its
# stock rectangle, start or end) to a face of another board. `stretch` keeps that end on the face and the other end
# where it is (a rail between two stiles has a stretch tie at each end); `follow` moves the whole board with the face
# (a corner snapped to another board's corner). The ties live on the board's Body as JSON (`SSTies`); like a face tie on
# a cut board (links.refresh_face_ties), Napkin sets the plain values after each edit (`refresh_board_ties`), so every
# tool that pushes, turns or moves a board still writes ordinary numbers. A tie whose face is gone, cut away or turned
# out of line lets go and keeps the board's size (I77); the window plays the crumble when it leaves the live ties.
# Each tie keeps the switches it was made under (preferences "ties": move_unties, property_edit_unties, copies_tie),
# so a switch changes what new actions do and never a tie already made.
TIE_SWITCHES = {             # the preferences file's "ties" section (viewport/preferences.gd keeps the same defaults)
    "between_faces": True, "corner": True, "drawn_on_face": True, "trim_follows_cutter": True,
    "copies_tie": True, "move_unties": True, "property_edit_unties": True, "move_snap_ties": True,
}
TIE_TOUCH = 0.05             # mm: how far a board's end may sit from a face, or a corner from a corner, and still meet it


def tie_switches(op):
    """The switches an action was made under ({} for an op from before H699: it makes no new ties)."""
    sent = op.get("ties")
    if not isinstance(sent, dict):
        return {}
    return {k: bool(sent.get(k, v)) for k, v in TIE_SWITCHES.items()}


def _base_pad(dfn):
    """The straight Pad a Body's solid starts from (BaseFeature None), or None."""
    base = None
    for cur in walk(getattr(dfn, 'Tip', None)):
        if hasattr(cur, 'SSStock') and getattr(cur, 'SSAxis', 2) != 2:
            return None            # a fit across the rectangle redraws it from its own profile: leave its ends to the fit
        if cur.TypeId == 'PartDesign::Pad' and cur.BaseFeature is None:
            base = cur
    return base if base is not None and _is_straight_pad(base) else None


def _has_expr(obj, path):
    return any(p.lstrip('.') == path for p, _ in getattr(obj, 'ExpressionEngine', ()))


def tie_frame(board):
    """(body, pad, sketch, origin, axes, sizes) for a board whose ends can be tied: a plain Body (not a row copy, a
    mirror or a component part) whose first solid is a straight Pad of a Length × Width rectangle, with nothing else
    (an expression, a tape link) already setting what a tie sets. Else None."""
    ref = BoardRef(None, board)
    if not ref.is_body or ref.is_station or not _parent_placement(board).isIdentity(1e-9):
        return None
    pad = _base_pad(board)
    if pad is None:
        return None
    sk = pad.Profile[0]
    if _sketch_rect_dims(sk) is None or any(p.startswith('.Placement') or p.startswith('Placement')
                                            for p, _ in sk.ExpressionEngine):
        return None
    frame = stock(board, pad)
    if frame is None:
        return None
    _, origin, axes, sizes = frame
    return board, pad, sk, origin, axes, sizes


def _tie_data(board):
    try:
        data = json.loads(getattr(board, 'SSTies', '') or '{}')
    except ValueError:
        data = {}
    data.setdefault('ties', [])
    return data


def _end_face(origin, axes, sizes, axis, side, at=None):
    """The board's end face (a Part.Face) across `axis` at `side` (-1 start, 1 end), or moved onto plane `at`."""
    u, v = (axis + 1) % 3, (axis + 2) % 3
    p0 = origin + (axes[axis] * sizes[axis] if side > 0 else V())
    du, dv = axes[u] * sizes[u], axes[v] * sizes[v]
    pts = [p0, p0 + du, p0 + du + dv, p0 + dv]
    if at is not None:
        point, normal = at
        pts = [p - normal * (p - point).dot(normal) for p in pts]
    return Part.Face(Part.makePolygon(pts + pts[:1]))


def _planar_world_faces(shape):
    return _planar_shape_faces(shape)      # normalAt is already outward (it follows the face's orientation)


def _touching(face, other):
    common = face.common(other)
    return not common.isNull() and common.Area > TOL * TOL


def find_board_ties(model, board, switches, skip=(), moved=False, bodies=None):
    """The ties a board just drawn (or just snapped by Move, `move_snap_ties`) makes with the boards it meets, as
    [{axis, side, kind, how, target, point, normal}] (world plane of the target's face). Between two facing faces
    (`between_faces`): both ends of that axis stretch. A corner on another board's corner (`corner`): each end at the
    corner follows the face of the other board it lies in. Only the drawing's two directions (axes 0 and 1) tie.
    `moved` (a Move, H743): a face snapped flat onto another's ties whatever `between_faces` says, on any of the three
    directions, and one tied end carries the whole board; the thickness is never stretched."""
    frame = tie_frame(board)
    faces_tie = moved or switches.get('between_faces')
    if frame is None or not (faces_tie or switches.get('corner')):
        return []
    bodies = model.bodies() if bodies is None else bodies
    _, _, _, origin, axes, sizes = frame
    box = model.world_shape(board).BoundBox
    box.enlarge(TIE_TOUCH)
    corners = [origin + axes[0] * (sizes[0] * i) + axes[1] * (sizes[1] * j) + axes[2] * (sizes[2] * k)
               for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    found = {}            # (axis, side) -> tie
    for bid, target in bodies.items():
        if target is board or bid in skip or getattr(target, 'SSHidden', False):
            continue
        if bid == board.BodyId or dependency_reaches(target, board, bodies) or _tie_reaches(model, target, board, bodies=bodies):
            continue
        if moved and dependency_reaches(board, _def(target)[0], bodies):
            continue             # a fit or a tied pull already holds it to that board: one link is enough (H743)
        shape = model.world_shape(target)
        if shape.isNull() or not shape.BoundBox.intersect(box):
            continue
        faces = list(_planar_world_faces(shape))
        for axis in ((0, 1, 2) if moved else (0, 1)):
            for side in (-1, 1):
                if (axis, side) in found and found[(axis, side)]['how'] in ('between_faces', 'move'):
                    continue
                n = axes[axis] * side
                p = origin + (axes[axis] * sizes[axis] if side > 0 else V())
                if faces_tie:
                    end = _end_face(origin, axes, sizes, axis, side)
                    for face, fn in faces:
                        if fn.dot(-n) >= 1 - 1e-6 and abs((face.Vertexes[0].Point - p).dot(n)) <= TIE_TOUCH \
                                and _touching(face, end):
                            found[(axis, side)] = dict(axis=axis, side=side, kind='follow' if moved else 'stretch',
                                                       how='move' if moved else 'between_faces',
                                                       target=bid, point=face.Vertexes[0].Point, normal=fn)
                            break
                if axis == 2 or (axis, side) in found or not switches.get('corner'):
                    continue
                for c in corners:
                    if abs((c - p).dot(n)) > 1e-6 or not any((vx.Point - c).Length <= TIE_TOUCH for vx in shape.Vertexes):
                        continue
                    hit = next(((face, fn) for face, fn in faces if abs(fn.dot(n)) >= 1 - 1e-6
                                and abs((face.Vertexes[0].Point - c).dot(fn)) <= TIE_TOUCH
                                and face.distToShape(Part.Vertex(c))[0] <= TIE_TOUCH), None)
                    if hit is not None:
                        found[(axis, side)] = dict(axis=axis, side=side, kind='follow', how='corner', target=bid,
                                                   point=hit[0].Vertexes[0].Point, normal=hit[1])
                        break
    ties = []
    for axis in (0, 1, 2):
        pair = [found.get((axis, s)) for s in (-1, 1)]
        if axis == 2 and all(pair):
            pair[1] = None       # between two faces through its thickness: it rides one, never changes thickness
        if all(pair):
            for t in pair:
                t['kind'] = 'stretch'   # tied at both ends: it stretches between them, whichever way each was made
        ties.extend(t for t in pair if t)
    return ties


def add_board_ties(model, board, ties, switches, bodies=None):
    """Record `ties` on the board (its `SSTies` property, made with the board) under the switches they were made with."""
    if not ties or 'SSTies' not in board.PropertiesList:
        return False
    bodies = model.bodies() if bodies is None else bodies
    data = _tie_data(board)
    have = {(t['axis'], t['side']) for t in data['ties']}
    for t in ties:
        if (t['axis'], t['side']) in have:
            continue
        target = bodies[t['target']]
        pt_l, n_l = _target_local_plane(target, t['point'], t['normal'])
        data['ties'].append({'axis': t['axis'], 'side': t['side'], 'kind': t['kind'], 'how': t['how'],
                             'target': t['target'], 'point': list(pt_l), 'normal': list(n_l), 'owner': board.BodyId,
                             'obj': target.Name, 'world': [list(t['point']), list(t['normal'])],
                             'move_unties': switches.get('move_unties', True),
                             'edit_unties': switches.get('property_edit_unties', True),
                             'copies_tie': switches.get('copies_tie', True)})
    data.pop('seen', None)       # measured afresh by the next refresh
    data['at'] = list(board.Placement.Base)
    board.SSTies = json.dumps(data, sort_keys=True)
    return True


def _tie_reaches(model, target, board, bodies=None):
    """Whether `target` already follows `board` through board ties or attachments (a tie the other way makes a loop)."""
    bodies = model.bodies() if bodies is None else bodies
    pending, seen = [target], set()
    while pending:
        cur = pending.pop()
        if cur is None or cur.BodyId in seen:
            continue
        if cur.BodyId == board.BodyId:
            return True
        seen.add(cur.BodyId)
        pending.extend(bodies.get(t['target']) for t in _tie_data(cur)['ties'])
        support = getattr(cur, 'AttachmentSupport', None)
        if support and getattr(cur, 'MapMode', '') != 'Deactivated':
            pending.append(support[0][0] if getattr(support[0][0], 'BodyId', '') else None)
    return False


def _resolve_tie(model, board, tie, frame, bodies=None):
    """The target face's world plane (point, normal) now, or None when it is gone (I77): the target's planar face
    with the tie's normal, nearest the remembered plane, that still meets the board's end (or the end's corners, for
    a face flush beside it)."""
    bodies = model.bodies() if bodies is None else bodies
    target = bodies.get(tie['target'])
    if target is None or getattr(target, 'SSRole', '') == 'deleted':
        return None
    if tie.get('obj', target.Name) == target.Name:
        want_pt, want_n = _frame_to_world(_target_frame(target), V(*tie['point']), V(*tie['normal']))
    else:   # the board was rebuilt as another object (a Trim's result): its last plane in the world stands in
        want_pt, want_n = V(*tie['world'][0]), V(*tie['world'][1])
    _, _, _, origin, axes, sizes = frame
    axis, side = tie['axis'], tie['side']
    if abs(want_n.dot(axes[axis])) < 1 - 1e-6:
        return None              # turned out of line with this end
    best = None
    for face, fn in _planar_world_faces(model.world_shape(target)):
        if fn.dot(want_n) < 1 - 1e-6:
            continue
        pt = face.Vertexes[0].Point
        end = _end_face(origin, axes, sizes, axis, side, at=(pt, fn))
        if not (_touching(face, end) or any(face.distToShape(vx)[0] <= TIE_TOUCH for vx in end.Vertexes)):
            continue
        gap = abs((pt - want_pt).dot(fn))
        if best is None or gap < best[0]:
            best = (gap, pt, fn)
    return None if best is None else (best[1], best[2])


def _write_axis(board, pad, sk, axes, axis, start, end, new_start, new_end):
    """Move the board's ends along `axis` from (start, end) to (new_start, new_end), world mm along the axis. What was
    drawn on an end that moves (a tenon pulled off it, a cut into it) moves with it (later_steps.py)."""
    inv = board.Placement.Rotation.inverted()
    if abs(new_start - start) > 1e-9:
        pose = sk.Placement
        pose.Base = pose.Base + inv.multVec(axes[axis] * (new_start - start))
        sk.Placement = pose
    size = new_end - new_start
    if axis == 2:
        pad.Length = size
    else:
        sk.setDatum('Length' if axis == 0 else 'Width', App.Units.Quantity(f'{size} mm'))


def _refresh_one(model, board, bodies=None):
    """Bring one tied board to its faces. Returns (changed, dropped tie ids)."""
    bodies = model.bodies() if bodies is None else bodies
    data = _tie_data(board)
    frame = tie_frame(board)
    ties = data['ties']
    dropped = []
    if frame is None:
        dropped = [tie_id(board, t) for t in ties]
        ties = []
    else:
        _, pad, sk, origin, axes, sizes = frame
        if any(_has_expr(sk, f'Constraints.{n}') for n in ('Length', 'Width')) or _has_expr(pad, 'Length'):
            dropped = [tie_id(board, t) for t in ties]       # something else (a fit, a tape link) now sets its size
            ties = []
    moved = board.Placement.Base - V(*data.get('at', list(board.Placement.Base)))
    seen = data.get('seen', {})
    keep, plans = [], {}
    changed = False
    pending = list(ties)
    for attempt in range(3):
        # A tie that doesn't meet its face yet may meet it once the board's other ties have moved it (a corner tie
        # after the stretch across it): such ties are tried again after each write; what never meets lets go (I77).
        retry = []
        for t in pending:
            axis, side = t['axis'], t['side']
            if t.get('owner', board.BodyId) != board.BodyId and not t.get('copies_tie', True):
                dropped.append(tie_id(board, t))
                continue
            plane = _resolve_tie(model, board, t, frame, bodies=bodies)
            if plane is None:
                retry.append(t)
                continue
            start = origin.dot(axes[axis])
            end = start + sizes[axis] if side > 0 else start
            if attempt == 0 and abs(plane[0].dot(axes[axis]) - end) > TOL:      # the end is off its face: what moved?
                along = moved.dot(axes[axis])
                was = seen.get(str(axis))
                if abs(along) > TOL:                           # the board itself moved away from the face
                    if not t.get('move_unties', True):
                        target = bodies[t['target']]
                        raise FitRefusal(f"{board.Label} is tied to {target.Label} that way: untie it to move it there")
                    dropped.append(tie_id(board, t))
                    continue
                if was is not None and abs(end - (was[0] + (was[1] if side > 0 else 0.0))) > TOL \
                        and t.get('edit_unties', True):
                    dropped.append(tie_id(board, t))           # its tied size was edited: that end lets go
                    continue
            keep.append(t)
            plans.setdefault(axis, {})[side] = (t, plane[0].dot(axes[axis]))
        wrote = False
        # Ties that only carry the board move the Body itself, so everything on it comes too (H743).
        carried = plans and all(len(sides) == 1 and next(iter(sides.values()))[0]['kind'] == 'follow'
                                for sides in plans.values())
        if carried:
            shift = V()
            for axis, sides in plans.items():
                (side, (_, at)), = sides.items()
                shift += axes[axis] * (at - origin.dot(axes[axis]) - (sizes[axis] if side > 0 else 0.0))
            if shift.Length > 1e-7:
                pose = board.Placement
                pose.Base = pose.Base + shift
                board.Placement = pose
                wrote = True
        for axis, sides in ({} if carried else plans).items():
            start, size = origin.dot(axes[axis]), sizes[axis]
            end = start + size
            lo, hi = sides.get(-1), sides.get(1)
            if lo and hi:
                new_start, new_end = lo[1], hi[1]
            elif lo:
                new_start = lo[1]
                new_end = new_start + size if lo[0]['kind'] == 'follow' else end
            else:
                new_end = hi[1]
                new_start = new_end - size if hi[0]['kind'] == 'follow' else start
            if new_end - new_start <= TOL:
                names = ', '.join(bodies[s[0]['target']].Label for s in (lo, hi) if s)
                raise FitRefusal(f"{board.Label} can't stay tied to {names}: it would have no length")
            if abs(new_start - start) > 1e-7 or abs((new_end - new_start) - size) > 1e-7:
                _write_axis(board, pad, sk, axes, axis, start, end, new_start, new_end)
                wrote = True
        if wrote:
            changed = True
            board.recompute(True)
            frame = tie_frame(board) or frame
            _, _, _, origin, axes, sizes = frame
        pending = retry
        if not retry or not wrote:
            break
    dropped.extend(tie_id(board, t) for t in pending)
    if frame is not None:
        frame = tie_frame(board) or frame
        _, _, _, origin, axes, sizes = frame
        for t in keep:
            plane = _resolve_tie(model, board, t, frame, bodies=bodies)
            if plane is not None:
                target = bodies[t['target']]
                pt_l, n_l = _target_local_plane(target, *plane)
                t['point'], t['normal'] = list(pt_l), list(n_l)
                t['obj'], t['world'] = target.Name, [list(plane[0]), list(plane[1])]
        data['seen'] = {str(a): [origin.dot(axes[a]), sizes[a]] for a in range(3)}
    data['ties'] = keep
    data['at'] = list(board.Placement.Base)
    text = json.dumps(data, sort_keys=True) if keep else ''
    if text != board.SSTies:
        board.SSTies = text
    return changed, dropped


def _tie_key(model, board, bodies=None):
    """What a board's ties read: its own place, drawing and sizes, and each target's place and box."""
    frame = tie_frame(board)
    if frame is None:
        return None
    _, pad, sk, origin, axes, sizes = frame
    bodies = model.bodies() if bodies is None else bodies
    parts = [board.SSTies, tuple(origin), tuple(tuple(a) for a in axes), tuple(sizes)]
    for t in _tie_data(board)['ties']:
        target = bodies.get(t['target'])
        if target is None:
            return None
        sh = model.world_shape(target)
        bb = sh.BoundBox
        parts.append((t['target'], str(getattr(target, 'Placement', '')), len(sh.Faces),
                      round(bb.XMin, 7), round(bb.YMin, 7), round(bb.ZMin, 7),
                      round(bb.XMax, 7), round(bb.YMax, 7), round(bb.ZMax, 7)))
    return tuple(parts)


def tied_boards(model):
    return [b for b in model.doc.findObjects(Type='PartDesign::Body') if getattr(b, 'SSTies', '')
            and getattr(b, 'SSRole', '') == 'body']


def refresh_board_ties(model):
    """After each edit: every tied board back on its faces, targets before the boards tied to them (a panel tied to
    a rail tied to a stile). Returns the BodyIds whose shape changed."""
    changed = refresh_trim_cutters(model)
    if changed:
        model.doc.recompute()
    pending = tied_boards(model)
    if not pending:
        return changed
    cache = model.__dict__.setdefault('_tie_keys', {})    # transient: only ever skips work, never decides it
    bodies = model.bodies()                             # read after refresh_trim_cutters (which can change boards)
    for _ in range(len(pending) + 1):
        ids = {b.BodyId for b in pending}
        ready = [b for b in pending if not any(t['target'] in ids and t['target'] != b.BodyId
                                               for t in _tie_data(b)['ties'])] or pending[:1]
        for board in ready:
            key = _tie_key(model, board, bodies=bodies)
            if key is not None and cache.get(board.Name) == key:
                continue                 # neither it nor what it's tied to changed since it was last brought to them
            moved, _ = _refresh_one(model, board, bodies=bodies)
            if moved:
                changed.extend(family_bodies(model, board))
            cache[board.Name] = _tie_key(model, board, bodies=bodies)
        pending = [b for b in pending if b not in ready]
        if not pending:
            break
    framed = refresh_trim_cutters(model)        # a tied board's cutter moved with it: its cuts follow (H699)
    if framed:
        model.doc.recompute()
    return list(dict.fromkeys(changed + framed))


def tie_id(board, tie):
    return f"tie:{board.BodyId}:{tie['axis']}:{tie['side']}"


def board_ties(model, bodies=None):
    """Live board ties, attachments (a piece drawn on a face, I125) and Trim cuts that follow their cutter, in the
    window's tie shape (`live_ties`)."""
    bodies = model.bodies() if bodies is None else bodies
    out = []
    for board in tied_boards(model):
        frame = tie_frame(board)
        if frame is None:
            continue
        _, _, _, origin, axes, sizes = frame
        for t in _tie_data(board)['ties']:
            target = bodies.get(t['target'])
            if target is None:
                continue
            axis, side = t['axis'], t['side']
            end = _end_face(origin, axes, sizes, axis, side)
            center = end.CenterOfMass
            t_pt, t_n = _frame_to_world(_target_frame(target), V(*t['point']), V(*t['normal']))
            out.append({'id': tie_id(board, t), 'kind': 'fit' if t['kind'] == 'stretch' else 'follow',
                        'how': t['how'], 'board': board.BodyId, 'label': target.Label,
                        'point': _r3(center), 'normal': _r3(axes[axis] * side), 'target_board': t['target'],
                        'target_face': {'point': _r3(center - t_n * (center - t_pt).dot(t_n)), 'normal': _r3(t_n)}})
    for bid, board in bodies.items():
        support = getattr(board, 'AttachmentSupport', None)
        if (getattr(board, 'TypeId', '') == 'PartDesign::Body' and getattr(board, 'MapMode', '') == 'FlatFace'
                and support and getattr(support[0][0], 'BodyId', '') in bodies):
            target = support[0][0]
            pose = board.getGlobalPlacement()
            n = pose.Rotation.multVec(V(0, 0, 1))
            center = model.world_shape(board).BoundBox.Center
            point = center - n * (center - pose.Base).dot(n)
            out.append({'id': f"attach:{bid}", 'kind': 'attach', 'how': 'drawn_on_face', 'board': bid,
                        'label': target.Label, 'point': _r3(point), 'normal': _r3(-n), 'target_board': target.BodyId,
                        'target_face': {'point': _r3(point), 'normal': _r3(n)}})
    for cut in model.doc.findObjects(Type='Part::Cut'):
        tool = cut.Tool
        if getattr(cut, 'SSRole', '') != 'solid-support' or tool is None or getattr(tool, 'SSRole', '') == 'cutter-kept':
            continue
        cutter = _trim_cutter(tool, bodies)
        board = next((o for o in cut.InListRecursive if getattr(o, 'SSRole', '') == 'body'
                      and bodies.get(getattr(o, 'BodyId', '')) is o and o.BodyId != getattr(cutter, 'BodyId', None)),
                     None)
        if cutter is None or board is None:
            continue
        a, b = model.world_shape(cutter).BoundBox, model.world_shape(board).BoundBox
        if not a.intersect(b):
            a = b
        mid = V((max(a.XMin, b.XMin) + min(a.XMax, b.XMax)) / 2, (max(a.YMin, b.YMin) + min(a.YMax, b.YMax)) / 2,
                (max(a.ZMin, b.ZMin) + min(a.ZMax, b.ZMax)) / 2)
        out.append({'id': f"trim:{board.BodyId}:{cut.Name}", 'kind': 'trim', 'how': 'trim_follows_cutter',
                    'board': board.BodyId, 'label': cutter.Label, 'point': _r3(mid), 'normal': [0.0, 0.0, 1.0],
                    'target_board': cutter.BodyId, 'target_face': {'point': _r3(mid), 'normal': [0.0, 0.0, 1.0]}})
    return out + model.trim_ties(bodies=bodies)


def _trim_cutter(tool, bodies):
    """The board a Trim's cutter input reads (through Napkin's placed links, stencils and compounds)."""
    pending, seen = [tool], set()
    while pending:
        cur = pending.pop(0)
        if cur is None or cur.Name in seen:
            continue
        seen.add(cur.Name)
        if getattr(cur, 'BodyId', '') in bodies and getattr(cur, 'SSRole', '') == 'body':
            return cur
        if is_board(cur) and getattr(cur, 'BodyId', '') in bodies:
            return bodies[cur.BodyId]
        pending.extend(o for o in cur.OutList if o.TypeId not in ('App::VarSet',))
    return None


def frame_trim_cutter(model, cut):
    """A Trim's cutter input becomes a link placed in the trimmed board's frame (H699): when the trimmed board moves,
    the cut is still made where the cutter is, not carried along on top of it (a rail tied to a stile follows it)."""
    tool = cut.Tool
    if tool is None or not (is_board(tool) and getattr(tool, 'BodyId', '')) or tool.TypeId != 'PartDesign::Body':
        return
    link = model.doc.addObject('App::Link', 'TrimCutter')
    owner = cut.getParentGeoFeatureGroup()
    if owner is not None:
        owner.addObject(link)
    link.LinkedObject = tool
    link.Placement = tool.Placement
    add_props(link, SSRole='solid-support', SSTrimCutter=True)
    link.Visibility = False
    cut.Tool = link


def _trim_output(cut, bodies, cutter=None):
    return next((o for o in cut.InListRecursive if getattr(o, 'SSRole', '') == 'body'
                 and bodies.get(getattr(o, 'BodyId', '')) is o and o is not cutter), None)


def refresh_trim_cutters(model):
    """Keep each framed Trim cutter where its board is, seen from the trimmed board. Returns the trimmed BodyIds."""
    changed = model.refresh_trims()
    links = [o for o in model.doc.findObjects(Type='App::Link') if getattr(o, 'SSTrimCutter', False)]
    if not links:
        return changed
    bodies = model.bodies()
    for link in links:
        cutter = link.LinkedObject
        for cut in [o for o in link.InList if o.TypeId == 'Part::Cut']:
            board = _trim_output(cut, bodies, cutter)
            if board is None or cutter is None:
                continue
            want = board.Placement.inverse().multiply(cutter.Placement)
            if not want.isSame(link.Placement, 1e-9):
                link.Placement = want
                changed.append(board.BodyId)
    return changed


def keep_cutter(model, cut):
    """A Trim's cut stops following its cutter: the cutter's shape now, as a plain solid (untie, or the switch off)."""
    tool = cut.Tool
    kept = model.doc.addObject('Part::Feature', 'KeptCutter')
    owner = cut.getParentGeoFeatureGroup()
    if owner is not None:
        owner.addObject(kept)
    kept.Shape = tool.Shape.copy()
    kept.Label = f"{tool.Label} (kept)"
    add_props(kept, SSRole='cutter-kept')
    kept.Visibility = False
    cut.Tool = kept


def untie(model, board, which=''):
    """Take one link (by its live tie id), or every one, off `board`, whatever its kind: the board keeps its size and
    place and stops following. Returns whether anything let go."""
    bodies = model.bodies()
    fits = [tip for tip, _, src, _ in _active_tips(model, bodies)
            if getattr(src, 'BodyId', '') == board.BodyId and which in ('', fit_id(board.BodyId, tip))]
    for tip in fits:
        let_go_of_fit(tip)
    kinds = [untie_board(model, board, which)] + [
        let_go(board.BodyId, which) for let_go in (model.untie_pulls, model.untie_stops, model.untie_tapes)]
    return bool(fits) or any(kinds)


def untie_board(model, board, which=''):
    """`untie` for what `board_ties` lists: the board's own ties, the face it was drawn on, and Trims."""
    let_go = False
    data = _tie_data(board)
    keep = [t for t in data['ties'] if which and tie_id(board, t) != which]
    if len(keep) != len(data['ties']):
        data['ties'] = keep
        board.SSTies = json.dumps(data, sort_keys=True) if keep else ''
        let_go = True
    if (not which or which == f"attach:{board.BodyId}") and getattr(board, 'MapMode', '') == 'FlatFace':
        pose = board.Placement
        board.MapMode = 'Deactivated'
        board.AttachmentSupport = []
        board.Placement = pose
        if getattr(board, 'SSAttachTie', ''):
            board.SSAttachTie = ''
        let_go = True
    for cut in model.doc.findObjects(Type='Part::Cut'):
        if getattr(cut, 'SSRole', '') != 'solid-support' or cut.Tool is None or \
                getattr(cut.Tool, 'SSRole', '') == 'cutter-kept':
            continue
        if which and which != f"trim:{board.BodyId}:{cut.Name}":
            continue
        if any(getattr(o, 'BodyId', '') == board.BodyId and getattr(o, 'SSRole', '') == 'body'
               for o in cut.InListRecursive):
            keep_cutter(model, cut)
            let_go = True
    return model.untie_trims(board.BodyId, which) or let_go


def snap_ties_after_move(model, op):
    """`move_snap_ties` (default on): a board Move left face to face, or corner to corner, with another ties to it. Only boards made with a place for ties (`SSTies`, every board drawn since H699)."""
    switches = tie_switches(op)
    if not switches.get('move_snap_ties') or op.get('copy'):
        return []
    tied = []
    model.doc.recompute()
    bodies = model.bodies()
    moving = set(op.get('targets', []))
    for bid in moving:
        board = bodies.get(bid)
        if board is None or 'SSTies' not in getattr(board, 'PropertiesList', ()):
            continue
        if board.SSTies:       # what it was moved away from lets go first: adding a tie forgets how far it moved
            _refresh_one(model, board, bodies=bodies)
            model.doc.recompute()
        ties = find_board_ties(model, board, switches, skip=moving, moved=True, bodies=bodies)
        if add_board_ties(model, board, ties, switches, bodies=bodies):
            tied.append(bid)
    return tied


# ---------- ties after a FreeCAD save (I133, H743) ----------
def outside_overrides(model):
    """The ties a FreeCAD edit overrode: the edit changed the tied board's own size or place along a tied direction
    (I133). A change to the target is not one: the tie follows it. [{body, tie, feature, note}], `tie` a board tie's
    id, or `feature` the Pad or Pocket whose tied Length was typed over."""
    bodies = model.bodies()
    out = []

    def add(board, target, **which):
        label = bodies[target].Label if target in bodies else 'its face'
        out.append(dict(body=board.BodyId, note=f"Tie to {label} removed: changed in FreeCAD", **which))

    for board in tied_boards(model):
        frame = tie_frame(board)
        data = _tie_data(board)
        seen = data.get('seen', {})
        for t in data['ties']:
            was = seen.get(str(t['axis']))
            if frame is None:
                add(board, t['target'], tie=tie_id(board, t), feature=None)
            elif was is not None:
                _, _, _, origin, axes, sizes = frame
                axis = t['axis']
                if abs(origin.dot(axes[axis]) - was[0]) > TOL or abs(sizes[axis] - was[1]) > TOL:
                    add(board, t['target'], tie=tie_id(board, t), feature=None)
    for kind in ('PartDesign::Pocket', 'PartDesign::Pad'):
        for feat in model.doc.findObjects(Type=kind):
            if not getattr(feat, 'SSTiedBoard', '') or _has_expr(feat, 'Length'):
                continue          # an expression still follows the face itself
            if abs(feat.Length.Value - feat.SSTieLength.Value) > 1e-6:
                board = next((b for b in bodies.values() if feat in getattr(b, 'Group', ())), None)
                if board is not None:
                    add(board, feat.SSTiedBoard, tie=None, feature=feat.Name)
    return out


def settle_outside_ties(model):
    """A FreeCAD save's ties brought up to date, once: the overridden ones removed, the rest following what changed.
    Returns (overrides, whether anything in the document moved)."""
    overrides = outside_overrides(model)
    model.doc.recompute()
    bodies = model.bodies()
    for o in overrides:
        if o['tie']:
            untie(model, bodies[o['body']], o['tie'])
        else:
            feat = model.doc.getObject(o['feature'])
            model.break_length_link(feat, feat.Length.Value)
    try:
        changed = refresh_board_ties(model)
    except FitRefusal:           # a target changed so far a board has no room left: it lets go rather than refusing
        changed = []
        for board in tied_boards(model):
            try:
                changed += [board.BodyId] if _refresh_one(model, board)[0] else []
            except FitRefusal:
                untie_board(model, board)
    model.doc.recompute()
    changed += model.refresh_face_ties()
    model.doc.recompute()
    return overrides, bool(overrides or changed)

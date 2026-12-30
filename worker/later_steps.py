"""What comes after a step whose size changes (H785, G04, G08): a pull made longer, a board made wider, a drawing moved on
its face. The steps after it stay where they belong:
- what stands on a face that moves goes with it: a drawing and what was made from it, a hole, and what stands on that.
  So does one drawn on a side of the pull with an edge on the end that moves (the hook drawn from its arm's top corner).
  One that runs the pull's whole length (a groove from end to end) keeps its far end and follows the moved one: its own
  Length or Width changes by the move (`_stretch_drawing`, H797). A tied length keeps its tie; one stopping short stays.
- a fillet, a chamfer or an edge profile takes its edges again by where they are now, never by FreeCAD's names for them.
- under an outline drawn again (H864) all of these go with the side they stand on, by its map from the old outline to the
  new one (`model._redrawn`, edit_drawing.py `Redrawn`); a cove round a turned leg goes with the leg's side and centre line.

`hold` reads every board with later steps before an action (shape handles only, so it costs next to nothing); `settle`
works out afterwards which steps changed size or place, whatever changed them (a typed value, a tie, a tape), and puts the
later ones right. A board whose steps were added to or taken from is left to the action that did it (delete_step.py). A step the action put
somewhere itself stays there. A later step that can't be made any more refuses the action (`refusal`), unless the board is
stepped back before it: then it waits, grey, as it always did.

All geometry here is in the Body's own frame."""
from collections import namedtuple
from itertools import product

from board_kinds import BoardRef
from common import App, NORMAL_TOL, OpError, PICK_TOL, Part, TOL, V, board_label, is_line, plane_of, unit
from edge_shapes import shape_of_feature
from feature_stack import DRESSUP_TYPES, HOLE, board_shape_chain, predecessor
from naming import rolled_back, step_name

SKETCH = "Sketcher::SketchObject"
PULLS = ("PartDesign::Pad", "PartDesign::Pocket")
SPINS = ("PartDesign::Revolution", "PartDesign::Groove")
EDGE_CUTS = ("PartDesign::Fillet", "PartDesign::Chamfer")
EDGE_TOL = 0.01         # mm, as fillet.py's: the edge references come from the window's float mesh


# ---------- before an action ----------
class Step:
    """One shape step as it was."""

    def __init__(self, model, feat):
        self.feat, self.name, self.kind, self.shape = feat, feat.Name, feat.TypeId, feat.Shape
        self.key = self.shape.hashCode()
        base = predecessor(feat)
        self.base = base.Name if base is not None else ""
        link = model._edge_link(feat) if feat.TypeId in DRESSUP_TYPES else None
        # An edge already lost (a grey step that doesn't fit now) is FreeCAD's to find when the size comes back.
        self.edges = link[2] if link and not any(n.startswith("?") for n in getattr(feat, link[0])[1]) else []
        profile = getattr(feat, "Profile", None)
        sketch = profile[0] if isinstance(profile, (tuple, list)) and profile else profile
        self.sketch = sketch.Name if getattr(sketch, "TypeId", "") == SKETCH else ""
        if self.sketch:
            self.place, self.outline = App.Placement(sketch.Placement), sketch.Shape
        self.fit_end = _fit_end_local(feat)
        self.length = self.reach = self.face_n = None
        if self.sketch and feat.TypeId in PULLS:
            way = -1 if bool(feat.Reversed) != (feat.TypeId == "PartDesign::Pocket") else 1
            self.face_n = unit(self.place.Rotation.multVec(V(0, 0, way)))
            if getattr(feat, "UseCustomVector", False):
                self.reach = unit(V(feat.Direction)) * (-1 if feat.Reversed else 1)
                if self.face_n.dot(self.reach) < 0:
                    self.face_n = self.face_n * -1
            else:
                self.reach = self.face_n
            if str(getattr(feat, "Type", "Length")) == "Length":
                self.length = feat.Length.Value


def read(model, body):
    return [Step(model, f) for f in board_shape_chain(body)]


def _as_read(body, steps):
    """Whether no step was made again since: by FreeCAD's shape handles, the steps kept alive by `steps`."""
    try:
        return body.Group and all(s.feat.Shape.hashCode() == s.key for s in steps)
    except ReferenceError:                  # a step taken out of the document
        return False


def steps_of(model, body):
    """Cached `[Step, ...]` for `body` (by Group length and shape handles)."""
    known = model.__dict__.setdefault("_later_steps", {})
    size = len(body.Group)
    last = known.get(body.Name)
    if last is None or last[0] != size or not _as_read(body, last[1]):
        last = known[body.Name] = size, read(model, body)
    return last[1]


def hold(model):
    """{Body name: its steps}, for every Body with something that could follow: more than a drawing and its pull, or a
    drawing on it not yet pulled."""
    drawn = any(getattr(o, "OnBody", "") and o.getParentGeoFeatureGroup() is None for o in model.doc.Objects
                if o.TypeId in (SKETCH, "Part::Plane"))
    held = {}
    for body in model.doc.findObjects(Type="PartDesign::Body"):
        if not drawn and len(body.Group) <= 2:
            continue
        held[body.Name] = steps_of(model, body)
    return held


FaceSnapshot = namedtuple("FaceSnapshot", "steps frames")
FoundFace = namedtuple("FoundFace", "status point normal local_point local_normal faces moved",
                       defaults=(None, None, None, None, (), None))


def _fit_end_local(feat):
    """(point, outward normal) of a fitted feature's end in its Body's frame, or None."""
    if not hasattr(feat, "SSStock"):
        return None
    pts = getattr(feat, "SSFitCorners", ())
    if len(pts) != 8:
        return None
    start, end = pts[:4], pts[4:]
    n = (end[1] - end[0]).cross(end[3] - end[0])
    if n.Length < 1e-9:
        return None
    n = unit(n)
    if n.dot((sum(end, V()) - sum(start, V())) * 0.25) < 0:
        n = n * -1
    return V(end[0]), n


def hold_faces(model):
    """Capture every Body's steps (cached by shape handle) and every board's frame before an action."""
    steps = {body.Name: steps_of(model, body) for body in model.doc.findObjects(Type="PartDesign::Body")}
    frames = {}
    for bid, obj in model.bodies().items():
        dfn, frame = BoardRef(model, obj).definition_frame()
        frames[bid] = (dfn.Name if dfn is not None else "", frame)
    return FaceSnapshot(steps, frames)


def face_on_plane(face, point, normal, tol=TOL):
    """Whether `face` is planar, faces `normal`, and lies on the plane through `point`."""
    plane = plane_of(face)
    return (plane is not None
            and abs(plane.Axis.dot(normal)) >= NORMAL_TOL
            and abs((plane.Position - point).dot(normal)) <= tol
            and face.normalAt(0, 0).dot(normal) >= NORMAL_TOL)


def _planar_faces_on(shape, point, normal, tol=TOL):
    """Planar faces of `shape` facing `normal` and lying on the plane through `point`."""
    return [f for f in shape.Faces if face_on_plane(f, point, normal, tol)]


def find_face(model, target, local_point, local_normal, *, before=None, world_before=None, rebuilt=False):
    """One finder for every kind of follower (docs/proposals/follower.md, I155): ask where `target`'s face went since
    `before`, never which face is nearest now.
    1. A face made by a step that changed goes where that step's face went (`_moved_faces`, or a fit's end).
    2. If a planar face of `target` is there, that's it (snapped to the face plane so nothing drifts).
    3. Else if a new Pad/Pocket was pushed straight from that face (H817), look at its end.
    4. Otherwise it is gone (a rip, trim or chamfer that removes the face lets every follower go)."""
    if target is None or getattr(target, "SSRole", "") == "deleted":
        return FoundFace("gone")
    shape = model.world_shape(target)
    if shape is None or shape.isNull():
        return FoundFace("gone")
    body, frame = BoardRef(model, target).definition_frame()
    bid = getattr(target, "BodyId", "")
    prev = before.frames.get(bid) if before is not None and bid else None
    if prev is not None:
        prev_body, prev_frame = prev
        prev_back = prev_frame.back()
        was_wp, was_wn = prev_back.pt(V(local_point)), unit(prev_back.dir(V(local_normal)))
        was_steps = before.steps.get(prev_body)
    else:
        prev_body = "" if rebuilt else (body.Name if body is not None else "")
        was_steps = None
        was_wp, was_wn = (V(world_before[0]), unit(V(world_before[1]))) if world_before is not None else (None, None)

    same_body = body is not None and getattr(body, "TypeId", "") == "PartDesign::Body" and body.Name == prev_body
    old = {s.name: s for s in was_steps} if same_body and was_steps is not None else None
    chain = board_shape_chain(body) if old is not None else ()
    if same_body:
        p, n = V(local_point), unit(V(local_normal))
        scaled = model.__dict__.get("_scaled", {}).get(body.Name)
        went = scaled.face_went(p, n) if scaled is not None else None
        if went is not None:                    # a loft, a turned piece...: Scale knows where its faces went
            p, n = went
        elif old is not None:
            for feat in chain:
                s_old = old.get(feat.Name)
                if s_old is None or feat.Shape.hashCode() == s_old.key:
                    continue
                if (drawn := getattr(model, "_redrawn_now", {}).get(feat.Name)) is not None:
                    if went := drawn.ride(p, n):
                        p, n = went.multVec(p), unit(went.Rotation.multVec(n))
                    continue
                if s_old.fit_end is not None and (new_end := _fit_end_local(feat)) is not None:
                    p0, n0 = s_old.fit_end
                    if n0.dot(n) >= NORMAL_TOL and abs((p - p0).dot(n0)) <= TOL:
                        p, n = new_end
                        continue
                for m in _moved_faces(s_old, Step(model, feat)):
                    if m.inside and not (s_old.kind == "PartDesign::Pad" and not s_old.base):
                        continue
                    solid_n = m.normal * -1 if s_old.kind == "PartDesign::Pocket" else m.normal
                    if solid_n.dot(n) >= NORMAL_TOL and _flat_on(m.face, n, p):
                        went = m.motion()
                        p, n = went.multVec(p), unit(went.Rotation.multVec(n))
                        break
    elif was_wp is not None:                    # rebuilt as another object (make_unique, old Trim): where it stood
        p, n = frame.pt(was_wp), unit(frame.dir(was_wn))
    else:
        p, n = V(local_point), unit(V(local_normal))

    back = frame.back()
    wp, wn = back.pt(p), unit(back.dir(n))
    hits = _planar_faces_on(shape, wp, wn)
    if not hits and old is not None:            # H817: pushed straight from the face (adds a Pad or Pocket on it)
        for feat in chain:
            if feat.Name in old or feat.TypeId not in PULLS:
                continue
            s_new = Step(model, feat)
            want = 1 if feat.TypeId == "PartDesign::Pad" else -1
            if s_new.sketch and s_new.reach is not None and s_new.length is not None \
                    and s_new.reach.dot(n) * want >= NORMAL_TOL and abs((s_new.place.Base - p).dot(n)) <= TOL:
                cand_p = p + s_new.reach * s_new.length
                cand_wp = back.pt(cand_p)
                if cand_hits := _planar_faces_on(shape, cand_wp, wn):
                    p, wp, hits = cand_p, cand_wp, cand_hits
                    break
    if not hits:
        return FoundFace("gone")
    f = hits[0]
    fn = unit(f.normalAt(0, 0))
    fp = wp + fn * (plane_of(f).Position - wp).dot(fn)
    lp, ln = frame.pt(fp), unit(frame.dir(fn))
    turned = was_wn is not None and fn.dot(was_wn) < NORMAL_TOL
    moved = (fp - was_wp) if was_wp is not None else None
    return FoundFace("turned" if turned else "live", fp, fn, lp, ln, hits, moved)


# ---------- how a pull's faces moved ----------
class Moved:
    """A face of a pull that moved: `face` as it was, and `turn` (the whole pull went somewhere, a Placement),
    `shift` (the face translated by a vector, e.g. a directional pull's end), or `by` along its `normal`.
    `sides`: the pull's other faces; `start`: how far back along `normal` the pull reached."""

    def __init__(self, face, normal, *, turn=None, by=0.0, shift=None, sides=(), start=0.0, inside=False):
        self.face, self.normal, self.turn, self.by, self.shift = face, normal, turn, by, shift
        self.sides, self.start, self.inside = sides, start, inside

    def translation(self):
        """Pure translation vector of this face, or None when it moved via a whole-pull Placement `turn`."""
        if self.turn is not None:
            return None
        return self.shift if self.shift is not None else self.normal * self.by

    def motion(self):
        return self.turn if self.turn is not None else App.Placement(self.translation(), App.Rotation())


def _profile_face(outline):
    """The area a drawing encloses, or None (a point, an open line)."""
    try:
        wires = [w for w in outline.Wires if w.isClosed()]
        return Part.makeFace(wires, "Part::FaceMakerBullseye") if wires else None
    except Part.OCCError:
        return None


def _same_place(a, b):
    return (a.Base - b.Base).Length <= 1e-7 and a.Rotation.isSame(b.Rotation, 1e-9)


def _ends(edge):
    return edge.valueAt(edge.FirstParameter), edge.valueAt(edge.LastParameter)


def _is_line(edge):
    return not edge.Degenerated and is_line(edge)


def _moved_faces(old, new):
    """The faces of a pull that moved between two readings of it."""
    if not old.sketch or old.reach is None or not new.sketch:
        return []
    turn = new.place.multiply(old.place.inverse())
    placed = not _same_place(old.place, new.place)
    a, b = old.outline.Edges, new.outline.Edges
    back = new.place.inverse(), old.place.inverse()
    pairs = [(_ends(e), _ends(f)) for e, f in zip(a, b)]
    redrawn = len(a) != len(b) or any((back[1].multVec(p) - back[0].multVec(q)).Length > 1e-7
                                      for old_ends, new_ends in pairs for p, q in zip(old_ends, new_ends))
    stretched = (old.length is None) != (new.length is None) or \
        (old.length is not None and abs(old.length - new.length) > 1e-7)
    if not (placed or redrawn or stretched):
        return []
    outline = _profile_face(old.outline)
    if outline is None:
        return []
    depth = old.reach * (old.length if old.length is not None else old.shape.BoundBox.DiagonalLength)
    n = old.face_n if old.face_n is not None else old.reach
    custom = abs(old.reach.dot(n) - 1.0) > 1e-6
    end = outline.copy()
    end.translate(depth)
    # (face, outward normal, how far it moved along it, inside the solid, is moving end)
    faces = [(f, n * -1, (new.place.Base - old.place.Base).dot(n) * -1, True, False) for f in outline.Faces]
    end_shift = None
    if old.length is not None and new.length is not None:
        if custom:
            end_shift = (new.place.Base - old.place.Base) + new.reach * new.length - old.reach * old.length
            faces += [(f, n, end_shift.dot(n), False, True) for f in end.Faces]
        else:
            far = lambda s: s.place.Base.dot(n) + s.length
            faces += [(f, n, far(new) - far(old), False, True) for f in end.Faces]
    for i, edge in enumerate(a):
        if not _is_line(edge):
            continue
        p, q = _ends(edge)
        out = unit((q - p).cross(old.reach))
        if any(f.isInside((p + q) * 0.5 + out * 1e-3, 1e-6, True) for f in outline.Faces):   # one drawing, several cuts
            out = out * -1
        by = 0.0
        if not redrawn:
            by = (turn.multVec(p) - p).dot(out)
        elif len(a) == len(b) and _is_line(b[i]):
            r, s = _ends(b[i])
            if abs(unit(s - r).dot(out)) < 1e-6:
                by = (r - p).dot(out)
        faces.append((edge.extrude(depth), out, by, False, False))
    if placed and not redrawn and not stretched:
        return [Moved(f, out, turn=turn, inside=inside) for f, out, _, inside, _ in faces]
    found = []
    for f, out, by, inside, is_end in faces:
        if custom and is_end and end_shift is not None:
            if turn.Rotation.Angle > 1e-9:
                end_turn = App.Placement(new.reach * new.length, App.Rotation()).multiply(turn).multiply(
                    App.Placement(old.reach * -old.length, App.Rotation()))
                found.append(Moved(f, out, turn=end_turn, inside=False))
            elif end_shift.Length > 1e-7:
                points = [v.Point.dot(out) for g, *_ in faces for v in g.Vertexes]
                found.append(Moved(f, out, shift=end_shift, sides=[g for g, *_ in faces if g is not f],
                                   start=min(points), inside=False))
        elif abs(by) > 1e-7:
            points = [v.Point.dot(out) for g, *_ in faces for v in g.Vertexes]
            found.append(Moved(f, out, by=by, sides=[g for g, *_ in faces if g is not f], start=min(points), inside=inside))
    return found


# ---------- what goes with them ----------
def _flat_on(face, normal, point):
    """Whether a planar face lies in the plane through `point` across `normal`."""
    plane = plane_of(face)
    return plane is not None and abs(abs(plane.Axis.dot(normal)) - 1.0) < 1e-6 \
        and abs((plane.Position - point).dot(normal)) <= PICK_TOL


def _overlap(face, profile):
    try:
        return face.common(profile).Area
    except Part.OCCError:
        return 0.0


def _ride(outline, place, moved, solid, hole=False):
    """Where a drawing goes (a Placement to apply), or None when nothing under it moved. `solid`: what it was drawn on."""
    n = unit(place.Rotation.multVec(V(0, 0, 1)))
    at = place.Base
    drawn, moved = _split(moved)
    if drawn and (hole or outline.Vertexes):
        spots = [at] if hole else [outline.BoundBox.Center] + [v.Point for v in outline.Vertexes]
        for m in drawn:
            way = next((w for w in (m.ride(p, n) for p in spots) if w is not None), None)
            if way is False:
                raise LostSide()
            if way is not None:
                return None if way.isIdentity(1e-7) else way
    if hole:
        spot = Part.Vertex(at)
        return next((m.motion() for m in moved if not m.inside and _flat_on(m.face, n, at)
                     and m.face.distToShape(spot)[0] <= PICK_TOL), None)
    if not outline.Vertexes:
        return None
    profile = _profile_face(outline)
    at = outline.Vertexes[0].Point
    if profile is None:                     # a line on its own: on the face when every end of it is
        ends = [Part.Vertex(p) for e in outline.Edges for p in _ends(e)]
        return next((m.motion() for m in moved if not m.inside and _flat_on(m.face, n, at)
                     and all(m.face.distToShape(p)[0] <= PICK_TOL for p in ends)), None)
    under = [(m, _overlap(m.face, profile)) for m in moved if not m.inside and _flat_on(m.face, n, at)]
    if under:
        best, area = max(under, key=lambda x: x[1])
        # Across two faces: with the one it is mostly on. Half the drawing is enough; only less needs the solid's faces.
        if area > TOL * TOL and (area >= 0.5 * profile.Area or area >= 0.5 * sum(
                _overlap(f, profile) for f in solid.Faces if _flat_on(f, n, at))):
            return best.motion()
    for m in moved:                         # on a side, drawn from the end that moved
        delta = m.translation()
        if delta is None or delta.Length <= 1e-7 or m.inside or abs(delta.dot(n)) > 1e-6 * delta.Length:
            continue
        edge = m.face.Vertexes[0].Point.dot(m.normal)
        on_end = [e for e in outline.Edges if _is_line(e)
                  and all(abs(p.dot(m.normal) - edge) <= PICK_TOL for p in _ends(e))
                  and e.distToShape(m.face)[0] <= PICK_TOL]
        if on_end and min(p.dot(m.normal) for e in outline.Edges for p in _ends(e)) > m.start + PICK_TOL \
                and any(_flat_on(f, n, at) and _overlap(f, profile) > TOL * TOL for f in m.sides):
            return m.motion()
    return None


class LostSide(Exception):
    """What a later step stood on was taken out of the outline (H864)."""


def _split(moved):
    """(outlines drawn again, faces that moved)."""
    return [m for m in moved if hasattr(m, "ride")], [m for m in moved if not hasattr(m, "ride")]


def _shift(point, moved):
    """How far a point of the old solid went: with a pull that went somewhere whole, else with each moved face it is on."""
    drawn, moved = _split(moved)
    if went := next((w for m in drawn if (w := m.shift(point)) is not None), None):
        return went
    spot = Part.Vertex(point)
    on = [m for m in moved if m.face.distToShape(spot)[0] <= EDGE_TOL]
    whole = next((m for m in on if m.turn is not None or m.shift is not None), None)
    if whole is not None:
        return whole.motion().multVec(point) - point
    gone, across = V(), []
    for m in on:                            # the one place on all the faces it is on
        free = V(m.normal)
        for u in across:
            free = free - u * free.dot(u)
        if free.Length > 1e-6:
            gone = gone + free * ((m.by - gone.dot(m.normal)) / free.dot(m.normal))
            across.append(unit(free))
    return gone


# ---------- a dress-up's edges ----------
def _edge_at(shape, a, b, middle, line):
    """The edge of `shape` with exactly these ends (and, on a curve, this middle)."""
    for i, e in enumerate(shape.Edges, 1):
        if e.Degenerated or _is_line(e) != line:
            continue
        p, q = _ends(e)
        if min((p - a).Length + (q - b).Length, (p - b).Length + (q - a).Length) > 2 * EDGE_TOL:
            continue
        if line or e.distToShape(Part.Vertex(middle))[0] <= EDGE_TOL:
            return f"Edge{i}"
    return None


def _find_edge(model, edge, name_now, moved, shape):
    """The names in `shape` of the edge that was `edge`."""
    line = _is_line(edge)
    a, b = _ends(edge)
    middle = edge.valueAt((edge.FirstParameter + edge.LastParameter) / 2)
    da, db, dm = _shift(a, moved), _shift(b, moved), _shift(middle, moved)
    if hit := _edge_at(shape, a + da, b + db, middle + dm, line):
        return [hit]
    if name_now:                            # FreeCAD followed it: a curve that changed its size, an end trimmed anew
        return [name_now]
    # An end trimmed by an earlier dress-up isn't on the face that moved, but it went as far.
    ways = [V()]
    for way in (m.motion().multVec(p) - p for m in _split(moved)[1] for p in (a, b)):
        if all((way - w).Length > TOL for w in ways):
            ways.append(way)
    for u, v in product(ways, ways):
        if (line or (u - v).Length <= TOL) and (hit := _edge_at(shape, a + u, b + v, middle + u, line)):
            return [hit]
    along = b + db - a - da
    return model._find_edges_on(shape, a + da, b + db, (a + b + da + db) * 0.5 if line else middle + dm, line,
                                unit(along) if line and along.Length > TOL else None)


def made(feat):
    """Whether FreeCAD made a step, and it left a solid."""
    return feat.isValid() and not feat.Shape.isNull() and bool(feat.Shape.Solids)


# ---------- after it ----------
def settle(model, held, last=False):
    """Put the later steps right on every Body whose steps changed since `held` was read. Returns the BodyIds changed.
    A step that can't follow refuses the action only in the `last` call: until then a tie or a fit may still move the board
    again, or let go (H714), so the board keeps its first reading."""
    changed = []
    for name, before in list(held.items()):
        body = model.doc.getObject(name)
        if body is None:
            del held[name]
            continue
        if _as_read(body, before):
            continue
        chain = board_shape_chain(body)
        if [f.Name for f in chain] != [s.name for s in before]:
            del held[name]                  # steps added or taken out: the action that did it puts the rest back
            continue
        try:
            touched = _settle_body(model, body, chain, before)
        except OpError:
            if last:
                raise
            changed += _family(model, body)
            continue
        if touched:
            changed += _family(model, body)
        if all(map(made, chain)):
            _still_meet(model, body, chain, before)
            held[name] = read(model, body)
            for feat in chain:                  # read again: the old outline is no longer what the steps stand on
                getattr(model, "_redrawn", {}).pop(feat.Name, None)
    return changed


def _still_meet(model, body, chain, before):
    """Under an outline drawn again, a cut that now takes nothing away, a pull that adds nothing, or a cut shut up inside the
    wood, is refused by its name (H864): FreeCAD calls them made."""
    drawn = getattr(model, "_redrawn", {})
    if not any(f.Name in drawn for f in chain):
        return
    was = {s.name: s for s in before}
    under = None
    for feat in chain:
        old, base = was[feat.Name], was.get(was[feat.Name].base)
        if under is not None and base is not None and feat.Name not in drawn:
            if misses := meets_no_more(old.shape, base.shape, feat.Shape, under.Shape):
                raise refusal(model, body, feat, buried=misses == "buried")
        under = feat


def meets_no_more(was, was_on, now, now_on):
    """"nothing" when a step that changed the wood under it (`was_on`) changes nothing now, "buried" when it is a hollow shut
    up inside it now, else ""."""
    if abs(was.Volume - was_on.Volume) > 1e-3 >= abs(now.Volume - now_on.Volume):
        return "nothing"
    inside = lambda s: sum(len(solid.Shells) for solid in s.Solids)
    return "buried" if inside(now) > max(inside(was), inside(now_on)) else ""


def ride_ahead(model, body):
    """Move what stands on the faces `body`'s steps are about to move, before FreeCAD builds any of them again: the board is
    then built once, not once under its old drawings and once under the new (H829). Call it between a change to a step and
    the first recompute. It stops at a step an expression sizes, whose new size only a recompute knows: `settle`, which
    reads every step afterwards, does the rest."""
    before = model._held_steps.get(body.Name)
    if before is None or not any("Touched" in o.State for o in body.Group):
        return
    chain = board_shape_chain(body)
    if [f.Name for f in chain] == [s.name for s in before]:
        _ride_along(model, body, chain, before, ahead=True)


def _ride_along(model, body, chain, before, ahead=False):
    """Move each step's drawing with the face it stands on. Returns (the faces that moved, the step whose change moved them,
    whether a drawing changed), or None when a step has another drawing now. One already moved isn't moved again: its place,
    or its end, isn't where `before` had it."""
    doc, moved, touched, edited = model.doc, [], False, ""
    redrawn = getattr(model, "_redrawn", {})
    was = {s.name: s for s in before}
    seen = set()
    for feat, old in zip(chain, before):
        if not old.sketch:
            continue
        sketch = doc.getObject(old.sketch)
        if ahead:
            if sketch is None or feat.ExpressionEngine or sketch.ExpressionEngine:
                break
            if "Touched" in sketch.State:
                doc.recompute([sketch])     # its outline at the size just typed
        now = Step(model, feat)
        if now.sketch != old.sketch:
            return None
        if old.sketch not in seen and old.base and _same_place(old.place, now.place) and _free(sketch):
            solid = was[old.base].shape if old.base in was else old.shape
            carried = old.kind in SPINS and any(_carry_spin(model, body, m, feat, sketch, old) for m in _split(moved)[0])
            if carried:
                way, touched = None, True
            elif old.kind == HOLE or old.kind in PULLS and not _across_an_edge(feat):
                try:
                    way = _ride(old.outline, old.place, moved, solid, hole=old.kind == HOLE)
                except LostSide:
                    raise refusal(model, body, feat, gone=True) from None
            else:                           # drawn across an edge: a stopped cut, an edge profile
                gone = _shift(old.place.Base, moved)
                way = App.Placement(gone, App.Rotation()) if gone.Length > 1e-7 else None
                if way is not None and hasattr(feat, "SSStopOrigin"):
                    feat.SSStopOrigin = feat.SSStopOrigin + gone
            if way is not None:
                sketch.Placement = way.multiply(old.place)
                touched = True
                now.place = App.Placement(sketch.Placement)
                now.outline = old.outline.copy()
                now.outline.Placement = way.multiply(old.outline.Placement)
            elif old.kind in PULLS and old.base and not _across_an_edge(feat) and _stretch_drawing(sketch, moved):
                touched = True              # a groove across the whole board: its own length follows its end
        seen.add(old.sketch)
        if old.name in redrawn:
            edited = edited if moved else old.name
            moved.append(redrawn[old.name])
        elif old.kind in PULLS and (went := _moved_faces(old, now)):
            edited = edited if moved else old.name
            moved += went
    return moved, edited, touched


def _carry_spin(model, body, drawn, feat, sketch, old):
    """A later spin goes with the outline under it, once: `ride_ahead` may have done it already."""
    if old.sketch in drawn.rode:
        return True
    bid = getattr(body, "BodyId", "") or next(iter(_family(model, body)), "")
    went = drawn.carry_spin(model, sketch, old.place, feat.Label, bid)
    if went is None:
        return False
    model._redrawn[feat.Name] = went        # what stands on it goes with it in turn
    drawn.rode.add(old.sketch)
    return True


def _settle_body(model, body, chain, before):
    rode = _ride_along(model, body, chain, before)
    if rode is None:
        return False
    moved, edited, touched = rode
    if moved:
        ends = [m for m in _split(moved)[1] if m.translation() is not None and not m.inside]
        m = ends[0] if ends else None       # what was put on one copy, from outside its row, is told (outside.py)
        if m and all((o.translation() - m.translation()).Length <= TOL and _flat_on(o.face, m.normal, m.face.Vertexes[0].Point)
                     for o in ends[1:]):
            model._dressup_face_shifts[body.Name] = (m.face.Vertexes[0].Point, m.normal, m.translation())
        touched = _carry_drawings(model, body, moved) or touched
    if touched:
        model.doc.recompute()
    return _refind_edges(model, body, chain, before, moved, edited) or touched


def _family(model, body):
    """Every board shown with this Body's shape."""
    return [bid for bid, board in model.bodies().items() if model.definition(board) == body]


def _free(sketch):
    return not any(p.lstrip(".").startswith("Placement") for p, _ in sketch.ExpressionEngine) \
        and getattr(sketch, "MapMode", "Deactivated") == "Deactivated"


def _across_an_edge(feat):
    return getattr(feat, "SSStopped", False) or getattr(feat, "SSChamferToPoint", False)


def _stretch_drawing(sketch, moved):
    """A drawing with an end on a face of the board that moved goes with that end (I147, H797): the constraint between its
    two ends changes by the move, so the drawn length or width is still what the file says. The other end stays. A length
    tied to an expression keeps it. Returns whether the sketch changed."""
    place = App.Placement(sketch.Placement)
    back = place.Rotation.inverted()
    moves = {}
    for g, geo in enumerate(sketch.Geometry):
        if not isinstance(geo, Part.LineSegment):
            continue
        for pos in (1, 2):
            spot = Part.Vertex(place.multVec(sketch.getPoint(g, pos)))
            step = V()
            for m in _split(moved)[1]:
                delta = m.translation()
                if delta is not None and not m.inside and delta.Length > 1e-7 and m.face.distToShape(spot)[0] <= EDGE_TOL:
                    step = step + delta
            if step.Length > 1e-7:
                moves[(g, pos)] = back.multVec(step)
    if not moves:
        return False
    tied = {p.lstrip(".") for p, _ in sketch.ExpressionEngine}
    changed = False
    for i, c in enumerate(sketch.Constraints):
        if c.Type not in ("DistanceX", "DistanceY") or c.First < 0 or c.Second < 0 or f"Constraints.{c.Name}" in tied:
            continue
        pick = (lambda d: d.x) if c.Type == "DistanceX" else (lambda d: d.y)
        delta = pick(moves.get((c.Second, c.SecondPos), V())) - pick(moves.get((c.First, c.FirstPos), V()))
        if abs(delta) < 1e-7:
            continue
        sketch.setDatum(i, App.Units.Quantity(f"{c.Value + delta} mm"))
        changed = True
    return changed


def _carry_drawings(model, body, moved):
    """Drawings not yet pulled go with the face they are on, on this board and on its copies."""
    boards = None
    touched = False
    for drawing in model.doc.Objects:
        on = getattr(drawing, "OnBody", "")
        if not on or not hasattr(drawing, "Placement") or drawing.getParentGeoFeatureGroup() is not None:
            continue
        boards = model.bodies() if boards is None else boards
        if on not in boards or model.definition(boards[on]) != body or not _free(drawing) or drawing.Shape.isNull():
            continue
        frame = model.edit_frame(boards[on])[1]
        outline = frame.shape(drawing.Shape)
        n = frame.dir(drawing.Placement.Rotation.multVec(V(0, 0, 1)))
        place = App.Placement(frame.pt(drawing.Placement.Base), App.Rotation(V(0, 0, 1), n))
        way = _ride(outline, place, moved, body.Tip.Shape)
        if way is None:
            continue
        model.forget_drawing_outlines([drawing])
        at = drawing.Placement
        back = frame.back()
        gone = back.pt(way.multVec(place.Base)) - at.Base
        turn = App.Rotation()
        if way.Rotation.Angle > 1e-9:
            turn = App.Rotation(back.dir(way.Rotation.Axis) * (-1 if frame.mirrored else 1), App.Units.Quantity(
                f"{way.Rotation.Angle} rad"))
        drawing.Placement = App.Placement(at.Base + gone, turn.multiply(at.Rotation))
        touched = True
    return touched


def _refind_edges(model, body, chain, before, moved, edited):
    waiting = {f.Name for f in rolled_back(body)}
    was = {s.name: s for s in before}
    touched = False
    for feat, old in zip(chain, before):
        if old.edges and old.base in was:
            prop, base, names = model._edge_link(feat)
            if not made(base):
                if feat.Name in waiting or base.isValid():
                    return touched
                raise refusal(model, body, base, edited=base.Name == edited)
            solid, found, lost = was[old.base].shape, [], []
            now = [n if not raw.startswith("?") else "" for raw, n in zip(getattr(feat, prop)[1], names)]
            for i, name in enumerate(old.edges):
                hits = _find_edge(model, solid.getElement(name), now[i] if len(now) == len(old.edges) else "", moved,
                                  base.Shape)
                found += [h for h in hits if h not in found]
                if not hits:
                    lost.append(name)
            if lost:
                if feat.Name in waiting:
                    continue
                raise refusal(model, body, feat, lost=len(lost))
            if found != now or not made(feat):
                setattr(feat, prop, (base, found))
                model.doc.recompute()
                touched = True
        # FreeCAD can call a rounding made whose own surfaces cross. A fit that let go can leave a pull with nothing in it (H714).
        if not feat.isValid() or old.edges and not (made(feat) and feat.Shape.isValid()):
            if feat.Name in waiting:
                return touched
            raise refusal(model, body, feat, edited=feat.Name == edited)
    return touched


# ---------- a step that can't be made any more ----------
def refusal(model, body, feat, *, lost=0, edited=False, gone=False, buried=False):
    """Why a change is refused when a step can't follow it, and what to do: the step by its number in the board's history,
    sizes in mm (Session puts them in the window's units), nothing of FreeCAD's. `edited`: the step typed into."""
    names = [f.Name for f in board_shape_chain(body)]
    bid = getattr(body, "BodyId", "") or next(iter(_family(model, body)), "")
    board = board_label(bid) if bid else body.Label
    number = names.index(feat.Name) + 1 if feat.Name in names else 0
    why, do = "wouldn't meet the board any more", ""
    if gone or buried:
        why = "would lose the side it is on" if gone else "would be shut up inside the wood"
    if feat.TypeId in DRESSUP_TYPES:
        link = model._edge_link(feat)
        why = "wouldn't fit any more"
        if lost:
            why = "would lose its edge" if lost == 1 else f"would lose {lost} of its edges"
        elif feat.TypeId in EDGE_CUTS and link and not link[1].Shape.isNull():
            here = [n for raw, n in zip(feat.Base[1], link[2]) if not raw.startswith("?")]
            try:
                details = {}
                reason = shape_of_feature(feat).refusal(model, link[1].Shape, here, None, details)
                if details.get("smaller"):
                    do = " Make it smaller first."
                why += f" ({reason[0].lower()}{reason[1:].rstrip('.')})"
            except Exception:       # OCC gave up looking for the reason as well
                pass
    elif number == 1:
        return OpError(f"{board} can't be made that size", about=[bid] if bid else [])
    if number > 1 and not edited:
        do = f"{do[:-1] or ' To make the change without it'}, {'or ' if do else ''}click step {number - 1} in its history and type it there."
    if getattr(model, "_piece_typed", False) and feat.TypeId == "PartDesign::Boolean":      # H898
        union = str(feat.Type) == "Fuse"
        why = "wouldn't join up into one piece" if union else "wouldn't meet the board any more"
        do = f" Keep the joined pieces {'touching' if union else 'overlapping'}."
    where = f"step {number}, {step_name(feat)}," if number else step_name(feat)
    return OpError(f"{board} can't change like that: {where} {why}.{do}", about=[bid] if bid else [])

"""A ball sits on what it was put on (H861, T612, G04): grow or move the lower one and the upper one goes with it, and the
one above that too.

Auto-discovered `SittingActions`. The link is kept on the ball (`SSSits`, JSON) with how far it is sunk beside it (`Sunk`, a
length Properties shows and takes). Napkin holds it, as it holds a board's ties (plane_fit.py `SSTies`): after every
action `carry_sitting` puts each ball back on its surface, lowest first. FreeCAD's own attachment can't: a linked copy has
none, and nothing in it says "straight up from here" on a curve.

What is kept, all in the lower board's own frame: `at` the place on its surface, `up` the way the ball stands, `x` which way
it is turned, `n` the surface's normal and `surface` its kind; and `stood`, where the ball was in the world, which tells a
ball that was moved by hand from one whose lower board changed.
- The lower one changed: the place is where the line through `at` along `up` now meets that surface. A flat face is
  asked for as every follower asks (later_steps.find_face, I155): cut away, the ball lets go and stays where it is.
- The ball was moved: while it still touches along that line it stays tied where it now is, `Sunk` with it (a ball pushed
  down 5 is sunk 5); lifted off, it lets go, or the move is refused if `move_unties` was off when the tie was made (H699).
Entry points: seat, carry_sitting, snap_sits, hold_sitting, keep_sitting, sits_read_again, unseat, sunk_into."""
import json

from board_kinds import BoardRef
from common import App, OpError, PICK_TOL, Part, TOL, V, add_props, mesh_sag, rotation_from, unit

TOUCH = 0.05            # mm: how near a ball's bottom is to a surface and still on it (plane_fit.TIE_TOUCH)
FACING = 0.05           # how far a surface must face the ball: less is a side it would slide down, not a seat
AXES = (V(1, 0, 0), V(0, 0, 1))


def add_place(obj):
    """A board that can sit on another: where the tie lives. Made with the object (worker/AGENTS.md); an older ball gets it
    when it is first tied, and an undo then leaves it empty or takes it away: either is no tie."""
    if "SSSits" not in obj.PropertiesList:
        add_props(obj, SSSits="")
        obj.addProperty("App::PropertyLength", "Sunk", "Napkin", "How far it is sunk into what it sits on")


def surface_hits(shape, at, up, surface=""):
    """[(how far along `up`, the point, the outward normal there, the surface's kind, whether it is on the face itself or only
    on its surface carried on)] where the line through `at` along `up` comes out of `shape`."""
    line, out = Part.Line(at, at + up), []
    for face in shape.Faces:
        kind = type(face.Surface).__name__
        if surface and kind != surface:
            continue
        try:
            points = line.intersectCS(face.Surface)[0]
        except (RuntimeError, Part.OCCError):
            continue
        for p in points:
            p = V(p.X, p.Y, p.Z)
            n = _outward(face, p)
            if n is not None and n.dot(up) > FACING:
                out.append(((p - at).dot(up), p, n, kind, face.distToShape(Part.Vertex(p))[0] <= PICK_TOL))
    return out


def _outward(face, p):
    """The face's outward normal at `p`. A ball's is read from its centre: FreeCAD has none at its poles."""
    centre = getattr(face.Surface, "Center", None) if type(face.Surface).__name__ == "Sphere" else None
    try:
        if centre is None:
            return unit(face.normalAt(*face.Surface.parameter(p)))
        u0, u1, v0, v1 = face.ParameterRange
        u, v = (u0 + u1) / 2, (v0 + v1) / 2
        inside_out = face.normalAt(u, v).dot(face.valueAt(u, v) - centre) < 0
        return unit(p - centre) * (-1 if inside_out else 1)
    except (RuntimeError, ValueError, Part.OCCError):
        return None


def holder(board):
    """The FreeCAD object that keeps a board's tie: itself, or for a board of a row's first copy the one the row repeats."""
    if BoardRef(None, board).is_station:
        return board.LinkedObject if board.slot_idx == 0 else None
    return board


def tie_text(board):
    return getattr(holder(board), "SSSits", "")


def sunk(board):
    return holder(board).Sunk.Value


def _nearest(hits):
    return min(hits, key=lambda h: (abs(h[0]) > TOL, not h[4], abs(h[0])), default=None)


def foot_below(board):
    """How far below its origin a ball touches what it is on: its origin is that place itself, or its centre (a ball drawn
    with "sit on the surface" off, or before H848)."""
    size, at_foot = ball_size(board) or (0.0, True)
    return 0.0 if at_foot else size / 2


def ball_size(board):
    """(diameter, or an egg's height; whether its origin is its bottom rather than its centre) of a ball, or None."""
    from revolve import sphere_feature
    dfn = BoardRef(None, board).definition_frame()[0]
    rev = sphere_feature(dfn)
    if rev is None:
        egg = next((o for o in getattr(dfn, "Group", ()) if o.TypeId == "PartDesign::AdditiveEllipsoid"), None)
        return None if egg is None else (2.0 * egg.Radius1.Value, bool(getattr(egg, "SSOnSurface", False)))
    arc = rev.Profile[0].Geometry[0]
    return 2.0 * arc.Radius, arc.Center.Length > TOL


class SittingActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    def sitting(self, bodies=None):
        """{BodyId: (board, what it keeps)} for every ball that sits on something."""
        out = {}
        for bid, obj in (self.bodies() if bodies is None else bodies).items():
            if text := tie_text(obj):
                out[bid] = obj, json.loads(text)
        return out

    @staticmethod
    def _ball_stands(board):
        """(origin, the way it stands, its x) of a board in the world."""
        back = BoardRef(None, board).definition_frame()[1].back()
        return back.pt(V()), unit(back.dir(AXES[1])), unit(back.dir(AXES[0]))

    def _foot(self, board):
        """(where it touches what it is on, the way it stands) in the world."""
        at, up, _ = self._ball_stands(board)
        return at - up * foot_below(board), up

    def _can_sit(self, board):
        return not self.board(board).is_mirror and holder(board) is not None

    # ---------- made ----------
    def seat(self, bid, on, up, switches):
        """Tie the ball `bid` to the board `on` it stands on: the surface nearest its origin along `up`. The ball is put exactly
        on it (the window clicks on a mesh, a hair inside the curve). False when there is no such surface."""
        bodies = self.bodies()
        ball, target = bodies[bid], bodies.get(on)
        if target is None or not self._can_sit(ball) or self._holds_up(bid, on, bodies):
            return False
        at = self._foot(ball)[0]
        shape = self.world_shape(target)
        hit = _nearest([h for h in surface_hits(shape, at, up) if h[4]])
        reach = max([mesh_sag(f) for f in shape.Faces], default=0.0) + TOUCH
        if hit is None or abs(hit[0]) * hit[2].dot(up) > reach:
            return False
        if abs(hit[0]) > TOL:
            self._bring(ball, App.Placement(hit[1] - at, App.Rotation()))
        add_place(holder(ball))                    # a ball from before H861 has none yet
        holder(ball).Sunk = 0.0
        self._keep(ball, target, hit[1], up, hit[2], hit[3], {
            "move_unties": switches.get("move_unties", True), "copies_tie": switches.get("copies_tie", True)})
        return True

    def _keep(self, ball, target, at, up, n, surface, data):
        frame = BoardRef(None, target).definition_frame()[1]
        stood = self._ball_stands(ball)
        data.update(on=target.BodyId, label=target.Label, at=list(frame.pt(at)), up=list(unit(frame.dir(up))),
                    x=list(unit(frame.dir(stood[2]))), n=list(unit(frame.dir(n))), surface=surface, obj=target.Name,
                    world=[list(at), list(n)], stood=[list(v) for v in stood])
        text = json.dumps(data, sort_keys=True)
        if tie_text(ball) != text:
            holder(ball).SSSits = text

    def _bring(self, ball, turn):
        """Move a ball by a world placement, as Move and Rotate would; in a row's first copy, just it, so in every copy."""
        part = holder(ball)
        if part is not ball and ball._part is not None:
            part.Placement = self.turn_in_group(part, turn).multiply(part.Placement)
        elif turn.Rotation.isIdentity():
            self.move_selection({"targets": [ball.BodyId], "vector": list(turn.Base)})
        else:
            self.apply_board_turn([ball.BodyId], turn)
        self.doc.recompute()

    def _holds_up(self, bid, on, bodies):
        """Whether `on` already follows `bid`, through anything: sitting on it would be a loop."""
        follows, families = {}, {}
        for rec in self.followers(bodies=bodies):
            follows.setdefault(rec.who[0], set()).update(t.board for t in rec.follows)
            if rec.who[1]:              # a step of a shape that others share
                name = BoardRef(None, bodies[rec.who[0]]).definition_frame()[0].Name
                families.setdefault(name, set()).update(t.board for t in rec.follows)
        seen, todo = set(), [on]
        while todo:
            cur = todo.pop()
            if cur == bid:
                return True
            if cur in seen or cur not in bodies:
                continue
            seen.add(cur)
            todo += follows.get(cur, ())
            todo += families.get(BoardRef(None, bodies[cur]).definition_frame()[0].Name, ())
        return False

    # ---------- followed ----------
    def _seat_now(self, ball, target, data, before):
        """(the place, the surface's normal there, its kind) in the world now, or None when that surface is gone."""
        back = BoardRef(None, target).definition_frame()[1].back()
        grown = self._scaled_balls.pop(ball.BodyId, None)      # scaled together: further along the surface (scale.py)
        at, up = back.pt(grown.whole(V(*data["at"])) if grown else V(*data["at"])), unit(back.dir(V(*data["up"])))
        if data["surface"] == "Plane":
            import later_steps
            found = later_steps.find_face(self, target, data["at"], data["n"], before=before, world_before=data["world"],
                                          rebuilt=before is None and data["obj"] != target.Name)
            if found.status == "gone" or found.normal.dot(up) <= FACING:
                return None
            return at + up * ((found.point - at).dot(found.normal) / up.dot(found.normal)), found.normal, "Plane"
        shape = self.world_shape(target)
        hit = _nearest(surface_hits(shape, at, up, data["surface"]))
        if hit is None and BoardRef(None, target).definition_frame()[0].Name in self._scaled:
            hit = _nearest([h for h in surface_hits(shape, at, up) if h[4]])       # a ball stretched into an egg
        return hit and (hit[1], hit[2], hit[3])

    def carry_sitting(self, before=None):
        """Every ball back on what it sits on, the lowest first. Returns the BodyIds that may have changed."""
        waiting, carried = self.sitting(), False
        while waiting:
            ready = [b for b, (_, data) in waiting.items() if data["on"] not in waiting] or list(waiting)[:1]
            for bid in ready:
                ball, data = waiting.pop(bid)
                carried = self._carry(bid, ball, data, before) or carried
        return list(self.bodies()) if carried else []

    def _carry(self, bid, ball, data, before):
        """One ball back on its surface. True when it went somewhere."""
        target = self.bodies().get(data["on"])
        if target is None:
            self.unseat(ball)
            self.add_status_note(f"{ball.Label} stays where it is: {data['label']} under it is gone")
            return False
        stands, stood = self._ball_stands(ball), [V(*v) for v in data["stood"]]
        spot = self._seat_now(ball, target, data, before)
        if spot is not None:
            back = BoardRef(None, target).definition_frame()[1].back()
            up, x = unit(back.dir(V(*data["up"]))), unit(back.dir(V(*data["x"])))
            want = spot[0] + up * (foot_below(ball) - sunk(ball)), up, x
            if self._same_stand(stands, want):
                self._keep(ball, target, spot[0], up, spot[1], spot[2], data)
                return False
            if self._same_stand(stands, stood):         # what it sits on changed, or how far it is sunk
                pose = lambda s: App.Placement(s[0], rotation_from(s[2], s[1].cross(s[2]), s[1]))
                straight = (up - stands[1]).Length <= 1e-9 and (x - stands[2]).Length <= 1e-9
                self._bring(ball, App.Placement(want[0] - stands[0], App.Rotation()) if straight
                            else pose(want).multiply(pose(stands).inverse()))
                self._keep(ball, target, spot[0], up, spot[1], spot[2], data)
                return True
        elif self._same_stand(stands, stood):
            self.unseat(ball)
            self.add_status_note(f"{ball.Label} let go of {target.Label}: the surface it sat on was cut away")
            return False
        # It was moved itself. Still touching along the way it stands: it sits where it is now.
        hit = _nearest([h for h in surface_hits(self.world_shape(target), *self._foot(ball)) if h[4]])
        size = ball_size(ball)
        if hit is not None and size is not None and -TOUCH <= hit[0] < size[0]:
            holder(ball).Sunk = hit[0] if hit[0] > TOL else 0.0
            self._keep(ball, target, hit[1], stands[1], hit[2], hit[3], data)
            return False
        if not data.get("move_unties", True):
            raise OpError(f"{ball.Label} is tied to {target.Label}: untie it to move it off", about=[bid])
        self.unseat(ball)
        return False

    @staticmethod
    def _same_stand(a, b):
        return (a[0] - b[0]).Length <= TOL and all((p - q).Length <= 1e-6 for p, q in zip(a[1:], b[1:]))

    @staticmethod
    def unseat(ball):
        keeps = holder(ball)
        keeps.SSSits, keeps.Sunk = "", 0.0

    # ---------- moved onto something, copied, made another object ----------
    def snap_sits(self, op):
        """`move_snap_ties` (H699): a ball Move left standing on a board sits on it."""
        import plane_fit
        switches = plane_fit.tie_switches(op)
        if not switches.get("move_snap_ties") or op.get("copy"):
            return []
        bodies, sat = self.bodies(), []
        moving = set(op.get("targets", []))
        for bid in moving & set(bodies):
            ball = bodies[bid]
            if not self._can_sit(ball) or tie_text(ball) or not ball_size(ball):
                continue
            at, up = self._foot(ball)
            near = App.BoundBox(at.x, at.y, at.z, at.x, at.y, at.z)
            near.enlarge(TOUCH)
            for other, target in bodies.items():
                if other in moving or getattr(target, "SSHidden", False):
                    continue
                shape = self.world_shape(target)
                if shape.isNull() or not shape.BoundBox.intersect(near):
                    continue
                hit = _nearest([h for h in surface_hits(shape, at, up) if h[4]])
                if hit is not None and abs(hit[0]) <= TOUCH and self.seat(bid, other, up, switches):
                    sat.append(bid)
                    break
        return sat

    def hold_sitting(self):
        """Before an action: what sits on what, for `keep_sitting`."""
        held = self.sitting()
        return {"sits": {bid: (holder(ball).Name, tie_text(ball), sunk(ball)) for bid, (ball, _) in held.items()},
                "boards": set(self.bodies()) if held else set()}

    def keep_sitting(self, held):
        """After an action: a ball that became another object (a linked copy's original, one made unique) keeps its tie, and a copied
        stack sits as the first one does: a copy standing on a copy of the lower one, in the same place on it, is tied to it."""
        if not held["sits"]:
            return
        bodies = self.bodies()
        for bid, (name, text, depth) in held["sits"].items():
            keeps = holder(bodies[bid]) if bid in bodies else None
            if keeps is None or keeps.Name == name or self.board(bodies[bid]).is_mirror:
                continue
            old = self.doc.getObject(name)
            if old is not None and getattr(old, "SSSits", ""):
                old.SSSits, old.Sunk = "", 0.0
            add_place(keeps)
            keeps.SSSits, keeps.Sunk = text, depth
        new = [bid for bid in bodies if bid not in held["boards"]]
        if not new:
            return
        self.doc.recompute()
        shape_of = lambda b: BoardRef(None, bodies[b]).definition_frame()[0].Name
        for first, (ball, data) in self.sitting(bodies).items():
            if first not in held["sits"] or data["on"] not in bodies or not data.get("copies_tie", True):
                continue
            place = self._seen_from(ball, bodies[data["on"]])
            for bid in new:
                copy, ref = bodies[bid], self.board(bodies[bid])
                if ref.is_station or ref.is_mirror or shape_of(bid) != shape_of(first):
                    continue
                under = next((b for b in new if b != bid and shape_of(b) == shape_of(data["on"])
                              and self._same_stand(self._seen_from(copy, bodies[b]), place)), None)
                if under is None:
                    continue
                add_place(copy)
                back = BoardRef(None, bodies[under]).definition_frame()[1].back()
                copy.Sunk = sunk(ball)
                self._keep(copy, bodies[under], back.pt(V(*data["at"])), unit(back.dir(V(*data["up"]))),
                           unit(back.dir(V(*data["n"]))), data["surface"], dict(data))

    def _seen_from(self, ball, target):
        """How a ball stands, seen from a board."""
        frame, stands = BoardRef(None, target).definition_frame()[1], self._ball_stands(ball)
        return frame.pt(stands[0]), unit(frame.dir(stands[1])), unit(frame.dir(stands[2]))

    def sits_read_again(self, bid, turn):
        """Board `bid`'s own frame changed though it stands where it stood (links.ties_read_again)."""
        for ball, data in self.sitting().values():
            if data["on"] == bid:
                at, n = turn(V(*data["at"]), V(*data["n"]))
                data.update(at=list(at), n=list(n), up=list(turn(V(), V(*data["up"]))[1]), x=list(turn(V(), V(*data["x"]))[1]))
                holder(ball).SSSits = json.dumps(data, sort_keys=True)

    # ---------- read ----------
    def _read_sitting(self, bodies):
        """The Follower records (links.py): each ball carried whole by the board under it."""
        from links import Follower, Target
        out = []
        for bid, (ball, data) in self.sitting(bodies).items():
            target = bodies.get(data["on"])
            if target is None:
                continue
            back = BoardRef(None, target).definition_frame()[1].back()
            at, n = back.pt(V(*data["at"])), unit(back.dir(V(*data["n"])))
            out.append(Follower(f"sit:{bid}", "attach", (bid, 0, None), "carry", [Target(data["on"], at, n)], target.Label, at, n * -1,
                                "seat", {}, {"how": "sits"}, "napkin", ball))
        return out

    def sunk_into(self, ball):
        """What `ball` sits on, by name, when how far it is sunk can be typed; else ''."""
        text = tie_text(ball)
        target = self.bodies().get(json.loads(text)["on"]) if text else None
        size = ball_size(ball) if target is not None else None
        return target.Label if size is not None else ""


def check_sunk(model, bid, value):
    """Refuse a depth that isn't one (G10)."""
    ball = model.body(bid)
    under = model.sunk_into(ball)
    if not under:
        raise OpError(f"{ball.Label} doesn't sit on anything now", about=[bid])
    size = ball_size(ball)[0]
    if value < 0:
        raise OpError(f"{ball.Label} can't be sunk less than 0: move it up to lift it off {under}", about=[bid])
    if value >= size:
        raise OpError(f"{ball.Label} is {size:g} mm across: sunk that far it would be all inside {under}", about=[bid])

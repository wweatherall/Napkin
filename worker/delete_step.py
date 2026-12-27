"""Delete a step from a board's history, keeping the steps after it (T618, H867).

The step leaves the Body with its own drawing, and what was built on it is built on the step before it
(`board_steps.remove_step`), so the file is what it would be had the step never been made. Each later step then finds its
edges and faces again by where they are, as after a change of size (`later_steps.py`, G08). One that stood on the deleted
step (its face or its edge is gone, or it has nothing left to cut) refuses the action by its number, with what to delete
first: nothing more than was asked ever goes. Boards that followed the step let go by the usual rules (I155).
Deleting a union, a subtract or an intersect gives back the boards it used up.

Entry point: op_delete_step. The window's draft of it is `Session.preview` (session.py)."""
import plane_fit
from common import OpError, Part, PICK_TOL, TOL, V, board_label, mesh_sag, unit
from edit_drawing import sketch_of
from feature_stack import HOLE, board_shape_chain, predecessor
from fillet import feature_ops
from later_steps import (EDGE_TOL, PULLS, _across_an_edge, _family, _find_edge, _flat_on, _overlap, _profile_face,
                         made, meets_no_more, read)
from naming import step_of

CONTRACT = {
    "type": "delete_step",
    "fields": {
        "body": {"required": True, "kind": "nonempty string", "description": "The board, as Properties shows it (its linked copies change too)."},
        "object": {"required": True, "kind": "nonempty string", "description": "The step's FreeCAD name, as Properties lists it (`feature`)."},
        "of": {"required": False, "kind": "[string]", "description": "The ops that made the step (`made_by`): they find it where its name is another's."},
    },
    "refers_to": ["body"],
    "creates": ["id"],
    "tool": "viewport/property_panel.gd",
}

LINKS = ("App::PropertyLinkSub", "App::PropertyLinkSubList", "App::PropertyXLinkSub", "App::PropertyXLinkSubList")

WHY = {"face": "is on a face it made", "edge": "is on an edge it made", "nothing": "would have nothing left to work on",
       "buried": "would be shut up inside the wood", "fit": "can't be made without it",
       "freecad": "was drawn from it in FreeCAD"}


# ---------- finding a step's edges and faces again ----------
def sub_links(obj):
    """[(property, whether it is a list, [(object, [sub-element names])])] for an object's links to edges and faces."""
    out = []
    for prop in obj.PropertiesList:
        kind = obj.getTypeIdOfProperty(prop)
        if kind not in LINKS:
            continue
        value = getattr(obj, prop)
        many = kind.endswith("List")
        pairs = list(value or ()) if many else [value] if value else []
        pairs = [(o, [subs] if isinstance(subs, str) else list(subs)) for o, subs in pairs if o is not None]
        if any(n for _, subs in pairs for n in subs):
            out.append((prop, many, pairs))
    return out


def _same_face(face, shape):
    """The face of `shape` that is where `face` was."""
    u0, u1, v0, v1 = face.ParameterRange
    spots = [face.valueAt(u0 + (u1 - u0) * i / 4, v0 + (v1 - v0) * j / 4) for i in range(5) for j in range(5)]
    spots = [p for p in spots if face.distToShape(Part.Vertex(p))[0] <= PICK_TOL]
    for i, other in enumerate(shape.Faces, 1):
        for p in spots:
            if other.distToShape(Part.Vertex(p))[0] <= PICK_TOL and \
                    face.normalAt(*face.Surface.parameter(p)).dot(other.normalAt(*other.Surface.parameter(p))) > 1 - 1e-6:
                return f"Face{i}"
    return ""


def found_again(model, name, was, now):
    """The names in the shape `now` of what `name` was in `was`."""
    old = was.getElement(name)
    if name.startswith("Edge"):
        return _find_edge(model, old, "", [], now)
    if name.startswith("Face"):
        return [hit] if (hit := _same_face(old, now)) else []
    return [f"Vertex{i}" for i, v in enumerate(now.Vertexes, 1) if (v.Point - old.Point).Length <= PICK_TOL][:1]


def _stands(shape, at, n, profile):
    """How much of a drawing lies on faces of `shape`: an area, or for a point (a hole) 1 or 0."""
    if profile is not None:
        return sum(_overlap(f, profile) for f in shape.Faces if _flat_on(f, n, at))
    spot = Part.Vertex(at)
    return float(any(f.distToShape(spot)[0] <= PICK_TOL + (0 if _flat_on(f, n, at) else mesh_sag(f)) for f in shape.Faces))


def _edge_along(shape, at, n):
    """Whether an edge of `shape` passes through `at` in the direction n."""
    spot = Part.Vertex(at)
    return any(not e.Degenerated and e.distToShape(spot)[0] <= EDGE_TOL
               and abs(unit(e.tangentAt(e.Curve.parameter(at))).dot(n)) > 1 - 1e-4 for e in shape.Edges)


class Gap:
    """A board's later steps, read before one is taken out and put right after it."""

    def __init__(self, model, body, gone):
        self.model, self.body, self.gone = model, body, gone.Name
        self.before = read(model, body)
        self.was = {s.name: s for s in self.before}
        self.number = {s.name: i for i, s in enumerate(self.before, 1)}
        self.label = {s.name: step_of(s.feat, i)["label"] for i, s in enumerate(self.before)}
        self.later = self.before[self.number[gone.Name]:]
        self.links = {}                 # later step -> [(the step or its drawing, property, list?, links by name)]
        for old in self.later:
            held = [old.feat] + ([sk] if (sk := sketch_of(old.feat)) is not None else [])
            self.links[old.name] = [(o.Name, prop, many, [(target.Name, subs) for target, subs in pairs])
                                    for o in held for prop, many, pairs in sub_links(o)
                                    if any(target.Name in self.was for target, _ in pairs)]

    def close(self):
        """Every later step on what is there now. Returns [(step name, why)] for those that stood on the one that went:
        each is taken out in turn, so what stood on it is found too (the action is refused, and taken back whole)."""
        lost = []
        for old in self.later:
            feat = self.model.doc.getObject(old.name)
            if feat is None or getattr(feat, "SSMitre", "") in self.model._live_mitres():
                continue                    # a mitred corner is made again from its two cuts (fillet.py)
            why = self._put_right(feat, old)
            if why:
                lost.append((old.name, why))
                self.model.remove_step(self.body, feat)
                self.model.doc.recompute()
        return lost

    def _put_right(self, feat, old):
        base, under = predecessor(feat), self.was.get(old.base)
        if base is None or under is None or under.shape.isNull() or not made(base):
            return ""
        broken = old.shape.isNull() or not old.shape.Solids     # it was red before: no worse now
        if why := self._relink(feat, base):
            return "" if broken else why
        self.model.doc.recompute()
        if feat.TypeId == "PartDesign::FeaturePython" and hasattr(feat, "SSStock"):
            feat.SSFitCorners = []              # a fit past the board's own cuts holds a shape made from them: made again
            for tip, _, board, _ in plane_fit._active_tips(self.model, self.model.bodies()):
                if tip == feat:
                    plane_fit.update(self.model, board, tip)
            self.model.doc.recompute()
        if broken:
            return ""
        if old.sketch and self._left_its_place(feat, old, under.shape, base.Shape):
            return "edge" if _across_an_edge(feat) else "face"
        if not made(feat) or not feat.Shape.isValid():
            return "fit"
        return meets_no_more(old.shape, under.shape, feat.Shape, base.Shape)

    def _relink(self, feat, base):
        """Its edges and faces, by where they were."""
        for holder, prop, many, pairs in self.links[feat.Name]:
            obj, new = self.model.doc.getObject(holder), []
            if prop == "ExternalGeometry":
                if any(target == self.gone for target, _ in pairs):
                    return "freecad"
                continue
            for name, subs in pairs:
                target = self.model.doc.getObject(name)
                if name not in self.was or not any(subs):
                    new.append((target, subs))
                    continue
                if target is None or name == self.gone:
                    target = base
                now, names = target.Shape, []
                for sub in subs:
                    if not sub or sub.startswith("?"):      # lost before: FreeCAD's to find when it comes back
                        names.append(sub)
                        continue
                    hits = found_again(self.model, sub, self.was[name].shape, now)
                    if not hits:
                        return "edge" if sub.startswith("Edge") else "face"
                    names += [h for h in hits if h not in names]
                new.append((target, names))
            if new != [(o, [s] if isinstance(s, str) else list(s)) for o, s in
                       (getattr(obj, prop) or () if many else [getattr(obj, prop)])]:
                setattr(obj, prop, [(o, tuple(s)) for o, s in new] if many else new[0])
        return ""

    @staticmethod
    def _left_its_place(feat, old, was, now):
        """Whether the face (or for a stopped cut the edge) a drawing was on is gone. One on no face, a cove's round a leg,
        is judged by what it still cuts."""
        n, at = unit(old.place.Rotation.multVec(V(0, 0, 1))), old.place.Base
        if _across_an_edge(feat):
            return _edge_along(was, at, n) and not _edge_along(now, at, n)
        if old.kind not in PULLS and old.kind != HOLE:
            return False
        profile = None
        if old.kind != HOLE:
            if not old.outline.Vertexes or (profile := _profile_face(old.outline)) is None:
                return False
            at = old.outline.Vertexes[0].Point
        on = _stands(was, at, n, profile)
        return on > TOL * TOL and _stands(now, at, n, profile) < 0.5 * on


def _listed(parts):
    parts = [str(p) for p in parts]
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


class DeleteStepActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    def op_delete_step(self, op):
        bid = op["body"]
        ref = self.board(self.body(bid))
        name, body = board_label(bid), ref.definition
        if not ref.shown.steps_back:
            raise OpError(f"{name} has no steps of its own to delete", about=[bid])
        chain = board_shape_chain(body)
        feat = self._step_to_delete(chain, op)
        if feat is None:
            raise OpError(f"That step of {name} is gone already", about=[bid])
        at = chain.index(feat)
        what = f"Step {at + 1} of {name}, {step_of(feat, at)['label']},"
        if at == 0:
            raise OpError(f"{what} is the board itself: delete the board instead", about=[bid])
        if getattr(feat, "SSMitre", "") in self._live_mitres():
            raise OpError(f"{what} is where two cuts meet: delete one of those", about=[bid])
        gap = Gap(self, body, feat)
        back, corners = self._boards_used_up(body, feat), []
        for key, mitre in self._live_mitres().items():
            if feat.Name in key.split(":"):         # the corner it makes with another cut goes first: it holds this one's drawing
                self._remove_mitre(mitre, self.bodies(), corners)
        self.remove_step(body, feat)
        for board, place in back:
            board.SSRole, board.Placement = "body", place
        self.doc.recompute()
        if lost := gap.close():
            raise OpError(self._stood_on_it(what, gap, lost), about=[bid])
        left = board_shape_chain(body)
        if not left or not made(left[-1]) and not any(f.Name in self.past_tip() for f in left):
            raise OpError(f"{what} can't be deleted: the board can't be made without it", about=[bid])
        return list(dict.fromkeys([bid] + _family(self, body) + corners + [b.BodyId for b, _ in back]))

    @staticmethod
    def _step_to_delete(chain, op):
        """The step the ops `of` made; the one so named when they made several, or it was made in FreeCAD."""
        of, name = set(op.get("of") or ()), op["object"]
        found = [f for f in chain if set(feature_ops(f)) == of] if of else chain
        return found[0] if of and len(found) == 1 else next((f for f in found if f.Name == name), None)

    def _boards_used_up(self, body, feat):
        """[(board, where it is now)]: what a union, subtract or intersect took in, which comes back with the step gone."""
        out = []
        for tool in feat.Group if feat.TypeId == "PartDesign::Boolean" else ():
            board = getattr(tool, "LinkedObject", None)
            if hasattr(tool, "SSFrame") and getattr(board, "SSRole", "") == "deleted":
                out.append((board, body.Placement.multiply(tool.Placement)))
        return out

    @staticmethod
    def _stood_on_it(what, gap, lost):
        numbers = [gap.number[n] for n, _ in lost]
        named = [f"{gap.number[n]}, {gap.label[n]}" for n, _ in lost]
        if len(lost) == 1:
            return f"{what} can't be deleted: step {named[0]}, {WHY[lost[0][1]]}. Delete step {numbers[0]} first."
        steps = "; and ".join(named) if len(lost) == 2 else _listed(numbers)
        return f"{what} can't be deleted: steps {steps} stand on it. Delete steps {_listed(numbers[::-1])} first, in that order."

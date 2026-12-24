"""The proposed way to find a followed face again: not "which face is nearest now?" but "where did this one go?".
Before an action: the target's steps (later_steps.read, already read before every action) and the face's outline.
After it:
1. a face made by a step that changed goes as far as that step's face went (later_steps._moved_faces);
2. if a face is there, that's it. If not, but one face stands evenly behind or in front of all of it, the whole face was
   cut back or built out, whatever tool did it: it went there (`evenly`; William's choice 1);
3. otherwise it is gone."""
import Part
from common import TOL, V
import later_steps as ls, plane_fit as pf
from feature_stack import board_shape_chain


def looking(shape, n):
    out = []
    for f in shape.Faces:
        if isinstance(f.Surface, Part.Plane):
            u0, u1, v0, v1 = f.ParameterRange
            if f.normalAt((u0 + u1) / 2, (v0 + v1) / 2).dot(n) > 0.99999:
                out.append(f)
    return out


def off(face, p, n):
    return (face.Vertexes[0].Point - p).dot(n)


def whole(face):
    """The face without its holes (a mortise in it doesn't make it another face)."""
    return Part.Face(face.OuterWire)


class Before:
    def __init__(self, model, board, point, normal):
        self.body, _ = pf._def(board)
        self.frame = pf._target_frame(board)
        self.world = V(point), V(normal)
        self.p, self.n = self.frame.pt(self.world[0]), self.frame.dir(self.world[1])
        self.steps = ls.read(model, self.body)
        self.faces = [whole(f) for f in looking(self.body.Tip.Shape, self.n) if abs(off(f, self.p, self.n)) <= TOL]


def where_went(model, was, board, evenly=True):
    """The world (point, normal) of the face now, or None when it is gone."""
    if board is None:
        return None
    body, _ = pf._def(board)
    frame = pf._target_frame(board)
    if body == was.body:
        p, n, old = V(was.p), V(was.n), {s.name: s for s in was.steps}
        for feat in board_shape_chain(body):
            if feat.Name not in old:
                continue
            m = next((m for m in ls._moved_faces(old[feat.Name], ls.Step(model, feat))
                      if not m.inside and m.normal.dot(n) > 0.99999 and ls._flat_on(m.face, n, p)), None)
            if m is not None:
                went = m.motion()
                p, n = went.multVec(p), went.Rotation.multVec(n)
    else:                                       # rebuilt as another object: where it stood in the world
        p, n = frame.pt(was.world[0]), frame.dir(was.world[1])
    faces = looking(body.Tip.Shape, n)
    here = next((f for f in faces if abs(off(f, p, n)) <= TOL), None)
    if here is None and evenly and was.faces:
        def covers(f):
            back = [g.copy() for g in was.faces]
            for g in back:
                g.translate(n * off(f, g.Vertexes[0].Point, n))
            return all(whole(f).common(g).Area >= g.Area * (1 - 1e-6) for g in back)
        here = min((f for f in faces if covers(f)), key=lambda f: abs(off(f, p, n)), default=None)
    if here is None:
        return None
    back = frame.back()
    return back.pt(p + n * off(here, p, n)), back.dir(n)

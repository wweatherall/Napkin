"""The proposed way to find a followed face again: not "which face is nearest now?" but "where did this one go?".
Before an action: the target's steps (later_steps.read, already read before every action).
After it:
1. a face made by a step that changed goes as far as that step's face went (later_steps._moved_faces);
2. if a face is there, that's it; else if a new step was pushed straight from that face (H817), look at its end;
3. otherwise it is gone (I155: a rip or trim that cuts the face away lets followers go, however evenly it cuts)."""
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


class Before:
    def __init__(self, model, board, point, normal):
        self.body, _ = pf._def(board)
        self.frame = pf._target_frame(board)
        self.world = V(point), V(normal)
        self.p, self.n = self.frame.pt(self.world[0]), self.frame.dir(self.world[1])
        self.steps = ls.read(model, self.body)


def where_went(model, was, board):
    """The world (point, normal) of the face now, or None when it is gone."""
    if board is None:
        return None
    body, _ = pf._def(board)
    frame = pf._target_frame(board)
    old, chain = {s.name: s for s in was.steps}, board_shape_chain(body) if body is not None else []
    if body == was.body:
        p, n = V(was.p), V(was.n)
        for feat in chain:
            if feat.Name not in old:
                continue
            s_old = old[feat.Name]
            m = next((m for m in ls._moved_faces(s_old, ls.Step(model, feat))
                      if (not m.inside or (s_old.kind == "PartDesign::Pad" and not s_old.base))
                      and (m.normal * (-1 if s_old.kind == "PartDesign::Pocket" else 1)).dot(n) > 0.99999
                      and ls._flat_on(m.face, n, p)), None)
            if m is not None:
                went = m.motion()
                p, n = went.multVec(p), went.Rotation.multVec(n)
    else:                                       # rebuilt as another object: where it stood in the world
        p, n = frame.pt(was.world[0]), frame.dir(was.world[1])
    faces = looking(body.Tip.Shape, n)
    here = next((f for f in faces if abs(off(f, p, n)) <= TOL), None)
    if here is None and body == was.body:
        for feat in chain:
            if feat.Name in old or feat.TypeId not in ls.PULLS:
                continue
            s_new = ls.Step(model, feat)
            want = 1 if feat.TypeId == "PartDesign::Pad" else -1
            if s_new.sketch and s_new.reach is not None and s_new.length is not None \
                    and s_new.reach.dot(n) * want > 0.9999 and abs((s_new.place.Base - p).dot(n)) <= TOL:
                cand = p + s_new.reach * s_new.length
                hit = next((f for f in faces if abs(off(f, cand, n)) <= TOL), None)
                if hit is not None:
                    p, here = cand, hit
                    break
    if here is None:
        return None
    back = frame.back()
    return back.pt(p + n * off(here, p, n)), back.dir(n)

"""What the later-steps scenarios (H785: 99_later_steps*.py) share: a hook and a rail drawn at any size, and a model edited by
typing in Properties, compared with the same boards drawn at the new size from the start."""
from contextlib import closing

from feature_stack import board_shape_chain
from scenario.context import face, on_rect
from session import Session


def rect(oid, at, size, normal=(0, 0, 1)):
    return dict(id=oid, type="rect", plane=dict(origin=list(at), normal=list(normal)), size=list(size))


def board(bid, at, size, thick):
    return [rect(f"r_{bid}", at, size), dict(id=f"n_{bid}", type="new_board", target=dict(rect=f"r_{bid}"), distance=thick, body=bid)]


def pull(oid, bid, normal, point, size, by):
    return [on_rect(f"r_{oid}", bid, normal, point, list(size)), dict(id=oid, type="push_pull", target=dict(rect=f"r_{oid}"), distance=by)]


def edges(bid, *pairs):
    return [dict(body=bid, a=list(a), b=list(b)) for a, b in pairs]


def fillet(oid, bid, radius, *pairs, **more):
    return dict(id=oid, type="fillet", targets=edges(bid, *pairs), radius=radius, **more)


def hole(oid, bid, normal, at):
    return dict(id=oid, type="hole", face=face(bid, normal, at), center=list(at), diameter=4.0, depth_type="through", cut_type="plain")


class Look:
    """One model of its own, edited by typing in Properties."""

    def __init__(self, ctx, name, ops, units=None):
        self.ctx, self.name, self.ops, self.s = ctx, name, ops, Session("")
        self.s.units = units
        self.s.sync(ops)
        bad = [e.get("message") for e in self.s.status() if e["status"] != "ok"]
        self.check("made", not bad, bad)

    def close(self):
        self.s.close()

    def check(self, what, cond, detail=""):
        self.ctx.check(f"{self.name}: {what}", cond, detail)

    def step(self, bid, n):
        return board_shape_chain(self.s.model.body(bid))[n - 1]

    def type(self, bid, n, prop, value, *affects, unit="mm", keep=False):
        """Type `value` for step `n` of a board: its pull's Length, or its drawing's when `prop` is one of the drawing's."""
        feat = self.step(bid, n)
        obj = feat.Name if prop in ("Length", "Radius", "Size") else feat.Profile[0].Name
        ops = [e["op"] for e in self.s.applied] if keep else self.ops
        with self.ctx.affects(*affects):
            self.s.sync(ops + [dict(id=f"e{len(ops)}", type="property_edit", body=bid, object=obj, property=prop, value=str(value),
                                    mode="value", default_unit=unit)])
        return self.s.status()[-1]

    def facts(self, bid):
        shape = self.s.model.world_shape(self.s.model.body(bid))
        b = shape.BoundBox
        c = [sum(x.CenterOfMass[i] * x.Volume for x in shape.Solids) / shape.Volume for i in range(3)]
        return [round(v, 2) + 0.0 for v in (shape.Volume, *c, b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)] + [len(shape.Faces)]

    def same_as(self, what, ops, *bids):
        """The boards are what they'd be drawn like `ops`, and this edit went in."""
        last = self.s.status()[-1]
        with closing(Session("")) as fresh:
            fresh.sync(ops)
            other = Look.__new__(Look)
            other.s = fresh
            bad = [e.get("message") for e in fresh.status() if e["status"] != "ok"]
            here, there = {b: self.facts(b) for b in bids}, {b: other.facts(b) for b in bids}
        near = all(abs(p - q) < 0.03 for b in bids for p, q in zip(here[b], there[b]))
        self.check(what, last["status"] == "ok" and not bad and near, dict(last=last.get("message"), drawn=bad, here=here, there=there))

    def refused(self, what, last, before, bid, *words):
        said = last.get("message") or ""
        self.check(what, last["status"] == "failed" and all(w in said for w in words) and ";#" not in said and "Edge" not in said
                   and "FreeCAD" not in said, last)
        self.check(f"{what}: nothing changed", self.facts(bid) == before, (before, self.facts(bid)))


# ---------- the hook: an arm on a plate, an upturn drawn from the arm's top corner, a peg on the arm's end ----------
def hook_ops(arm, late=True):
    top = 5.0 + arm
    ops = board("h", (0, 0, 0), (30, 60), 5.0)
    ops += pull("arm", "h", (0, 0, 1), (9, 18, 5), (12, 8), arm)
    ops += pull("up", "h", (0, 1, 0), (21, 26, top - 8), (12, 8), 15.0)         # on the arm's side, flush with its end
    ops += pull("peg", "h", (0, 0, 1), (12, 20, top), (6, 4), 6.0)
    ops += pull("tip", "h", (1, 0, 0), (18, 20, top + 1), (4, 3), 2.0)          # on the peg: goes with what goes
    ops += [hole("hl", "h", (0, 0, 1), (15, 50, 5)), hole("h2", "h", (0, 0, 1), (15, 36, top))]
    if late:
        ops += [fillet("f1", "h", 3.0, *[((x, y, 0), (x, y, 5)) for x in (0, 30) for y in (0, 60)]),
                fillet("f2", "h", 1.5, ((9, 18, 5), (9, 18, top)), ((21, 18, 5), (21, 18, top)), ((9, 41, top - 8), (21, 41, top - 8))),
                dict(id="c1", type="chamfer", targets=edges("h", ((9, 41, top), (21, 41, top))), size=1.0),
                dict(id="p1", type="profile_cut", face=face("h", (0, 0, 1), (4, 30, 5)), size=2.0, profile=dict(name="cove"),
                     targets=edges("h", ((0, 3, 5), (0, 57, 5))))]
    return ops


def round_all(oid, bid, l, w, t, radius):
    c = [(x, y, z) for x in (0, l) for y in (0, w) for z in (0, t)]
    return fillet(oid, bid, radius, *[(p, q) for i, p in enumerate(c) for q in c[i + 1:] if sum(a != b for a, b in zip(p, q)) == 1])


# ---------- a rail: what stands at the far end of its length ----------
def rail_ops(length, at=(0, 0, 0)):
    x, y, z = at
    p = lambda *q: tuple(a + b for a, b in zip(at, q))
    ops = board("a", at, (length, 80), 20.0)
    ops += pull("tenon", "a", (1, 0, 0), p(length, 20, 5), (40, 10), 25.0)
    lap = on_rect("r_lap", "a", (0, 0, 1), p(length - 30, 0, 20), [30, 15])
    ops += [lap, dict(id="lap", type="push_pull", target=dict(rect="r_lap"), distance=-6.0)]
    ops += pull("groove", "a", (0, 0, 1), p(50, 40, 20), (60, 10), -4.0)
    ops += [hole("hl", "a", (0, 0, 1), p(80, 70, 20)),
            fillet("f", "a", 2.0, (p(length + 25, 20, 5), p(length + 25, 60, 5)), (p(0, 0, 0), p(0, 80, 0))),
            dict(id="c", type="chamfer", targets=edges("a", (p(0, 80, 20), p(length, 80, 20))), size=3.0)]
    return ops


def copies(oid, bid, by, new_ids, **more):
    return dict(id=oid, type="move", targets=[bid], vector=list(by), copy=True, count=len(new_ids), new_ids=new_ids, **more)

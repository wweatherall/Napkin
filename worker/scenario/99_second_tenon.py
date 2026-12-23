"""H788 (T561): a rail with tenons on both ends: boards along X, Y and Z, turned ones, a rail tied between two stiles, a linked
copy, a row and a mirrored rail. Pulling a bare shoulder, or a side, moves that face and leaves the tenons as they are."""
import math
from contextlib import closing

from scenario.context import face
from scenario.later_steps import Look, board, copies, pull

requires = ()

TIES = {k: True for k in ("between_faces", "corner", "drawn_on_face", "trim_follows_cutter", "copies_tie",
                          "property_edit_unties", "move_snap_ties", "move_unties")}
L, W, T = 500.0, 200.0, 40.0        # the rail: shoulder to shoulder, width, thickness
TW, TT, TL = 50.0, 20.0, 80.0       # two tenons an end: width, thickness, length
SHOULDER = W * T - 2 * TW * TT      # the bare part of an end
WHOLE = L * W * T + 4 * TW * TT * TL


def run(ctx):
    for part in (along_each_axis, turned, tied, other_kinds, then_trimmed, refused_in_words):
        part(ctx)


def rail(name="rail", at=(100.0, 100.0, 0.0), ties=False):
    x, y, z = at
    ops = board(name, at, (L, W), T)
    if ties:
        ops[-1]["ties"] = TIES
    for i, dy in enumerate((30, 120)):
        ops += pull(f"l{i}_{name}", name, (-1, 0, 0), (x, y + dy + TW, z + 10), (TW, TT), TL)
        ops += pull(f"r{i}_{name}", name, (1, 0, 0), (x + L, y + dy, z + 10), (TW, TT), TL)
    return ops


def resize(oid, bid, normal, point, by):
    return dict(id=oid, type="resize_stock", target=dict(face=face(bid, normal, point)), distance=by)


def along_each_axis(ctx):
    """A tenon on each end of a plain board, whichever end first, then its shoulder and a side pulled."""
    size = {0: ((381, 19), 76), 1: ((19, 381), 76), 2: ((19, 76), 381)}
    for axis, (rect, thick) in size.items():
        dims = (*rect, thick)
        low = [0, 0, 0]
        low[axis] = -1
        high = [-v for v in low]
        whole = dims[0] * dims[1] * dims[2]
        end_area = whole / 381
        for order in ((low, high), (high, low)):
            ops = board("a", (0, 0, 0), rect, thick)
            for i, n in enumerate(order):
                at = [6.0, 6.0, 6.0]
                at[axis] = 381.0 if n[axis] > 0 else 0.0
                ops += pull(f"t{i}", "a", n, at, (6, 6), 16)
            with closing(Look(ctx, f"along {'XYZ'[axis]}, {'near' if order[0] is low else 'far'} end first", ops)) as m:
                m.check("both tenons are on", abs(m.facts("a")[0] - whole - 2 * 36 * 16) < 0.1, m.facts("a"))
                for n in order:
                    at = [1.0, 1.0, 1.0]
                    at[axis] = 381.0 if n[axis] > 0 else 0.0
                    m.s.sync(ops + [resize("rs", "a", n, at, 5.0)])
                    f = m.facts("a")
                    m.check(f"the shoulder facing {n} comes out 5 and no tenon grows", m.s.status()[-1]["status"] == "ok"
                            and abs(f[0] - whole - 2 * 36 * 16 - 5 * (end_area - 36)) < 0.1
                            and [f[4 + axis], f[7 + axis]] == [-16.0, 397.0], (m.s.status()[-1], f))
                side = (axis + 1) % 3
                n, at = [0, 0, 0], [3.0, 3.0, 3.0]
                n[side], at[side] = 1, dims[side]
                m.s.sync(ops + [resize("rs", "a", n, at, 5.0)])
                f = m.facts("a")
                m.check("a side pulled 5 widens the board, not its last tenon", m.s.status()[-1]["status"] == "ok"
                        and abs(f[0] - whole * (1 + 5 / dims[side]) - 2 * 36 * 16) < 0.1, (m.s.status()[-1], f))


def shoulder(m, what, bid, normal, point, by, *also, copies_too=1):
    """Pull a bare shoulder and check only it moved."""
    with m.ctx.affects(bid, *also):
        m.s.sync(m.ops)
    before = m.facts(bid)
    with m.ctx.affects(bid, *also):
        m.s.sync(m.ops + [resize("rs", bid, normal, point, by)])
    after = m.facts(bid)
    m.check(f"{what}: the shoulder goes {by:g}", m.s.status()[-1]["status"] == "ok"
            and abs(after[0] - before[0] - by * SHOULDER * copies_too) < 0.5, (m.s.status()[-1], before, after))
    m.check(f"{what}: the tenons' ends stay", all(abs(p - q) < 0.02 for p, q in zip(before[4:10], after[4:10])), (before, after))


def turned(ctx):
    turn = dict(id="q", type="rotate", targets=["rail"], centre=[0, 0, 0], axis=[0, 0, 1], angle=30.0)
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    spin = lambda x, y, z: (c * x - s * y, s * x + c * y, z)
    with closing(Look(ctx, "turned 30 degrees", rail() + [turn])) as m:
        shoulder(m, "near end", "rail", spin(-1, 0, 0), spin(100, 110, 5), 12.0)
        shoulder(m, "far end", "rail", spin(1, 0, 0), spin(600, 110, 5), -12.0)
        m.s.sync(m.ops + pull("more", "rail", spin(1, 0, 0), spin(600, 285, 12), (10, 10), 15.0))
        m.check("a third piece joins its far end", m.s.status()[-1]["status"] == "ok"
                and abs(m.facts("rail")[0] - WHOLE - 1500) < 0.5, m.s.status()[-1])


def tied(ctx):
    """The door (row 18): the rail drawn between two stiles."""
    ops = board("left", (0, 0, 0), (100, 1000), T) + board("right", (600, 0, 0), (100, 1000), T) + rail(ties=True)
    with closing(Look(ctx, "tied between two stiles", ops)) as m:
        for side, x in ((-1, 100), (1, 600)):
            for by in (12.0, -12.0):
                shoulder(m, f"{'left' if side < 0 else 'right'} end", "rail", (side, 0, 0), (x, 110, 5), by)
                was = m.facts("rail")
                with ctx.affects("rail"):
                    m.s.sync([e["op"] for e in m.s.applied] + [dict(id="mv", type="move", targets=["left"], vector=[-50, 0, 0])])
                now = m.facts("rail")
                m.check("then the left stile moved 50: the rail still follows it", m.s.status()[-1]["status"] == "ok"
                        and abs(now[0] - was[0] - 50 * W * T) < 0.5 and abs(now[4] - was[4] + 50) < 0.02, (was, now))


def other_kinds(ctx):
    with closing(Look(ctx, "a linked copy", rail() + [copies("cp", "rail", (0, 400, 0), ["twin"])])) as m:
        shoulder(m, "on the copy", "twin", (-1, 0, 0), (100, 510, 5), 12.0, "rail")
        m.check("the first one changes with it", abs(m.facts("rail")[0] - m.facts("twin")[0]) < 0.1, m.facts("rail"))
    with closing(Look(ctx, "a row of three", rail() + [copies("cp", "rail", (0, 400, 0), ["two", "three"])])) as m:
        shoulder(m, "on its second", "two", (-1, 0, 0), (100, 510, 5), 12.0, "rail", "three")
    ops = board("a", (1000, 0, 0), (100, 50), 18.0) + [copies("cp", "a", (200, 0, 0), ["b"])]
    ops += [dict(id="r", type="rect", plane=dict(on=face("b", (0, 0, 1), (1220, 10, 18))), size=[20, 20]),
            dict(id="n", type="new_board", target=dict(rect="r"), distance=12.0, body="p2", support="b", copies={"a": "p1"})]
    with ctx.affects("p1", "p2"), closing(Look(ctx, "a piece shared by linked copies", ops)) as m:
        for kind in ("push_pull", "resize_stock"):
            for bid, x in (("p1", 1020), ("p2", 1220)):
                m.s.sync(ops + [dict(id="x", type=kind, target=dict(face=face(bid, (0, 0, 1), (x + 5, 15, 30))), distance=8.0)])
                f = [m.facts(b)[0] for b in ("p1", "p2")]
                m.check(f"{kind} on the {'first' if bid == 'p1' else 'copy'}'s: both grow 8", m.s.status()[-1]["status"] == "ok"
                        and all(abs(v - 8000) < 0.1 for v in f), (m.s.status()[-1], f))
        m.s.sync(ops + pull("t", "p2", (0, 0, 1), (1225, 15, 30), (10, 10), 6.0))
        f = [m.facts(b)[0] for b in ("p1", "p2")]
        m.check("a pull drawn on it joins it", m.s.status()[-1]["status"] == "ok" and all(abs(v - 5400) < 0.1 for v in f),
                (m.s.status()[-1], f))
    mirror = dict(id="mr", type="mirror", targets=["rail"], plane=dict(normal=[1, 0, 0], point=[800, 0, 0]), new_ids=["twin"], group="pair")
    with closing(Look(ctx, "a mirrored rail", rail() + [mirror])) as m:
        shoulder(m, "on the mirrored one", "twin", (1, 0, 0), (1500, 110, 5), 12.0, "rail")


def then_trimmed(ctx):
    """Both stiles mortised by the rail; then its shoulder pulled."""
    ops = board("left", (0, 0, 0), (100, 1000), T) + board("right", (600, 0, 0), (100, 1000), T) + rail()
    ops += [dict(id="tr", type="solid", kind="trim", targets=["rail", "left", "right"], cutters=1, follow=True)]
    with closing(Look(ctx, "both stiles trimmed by the rail", ops)) as m:
        mortised = 100 * 1000 * T - 2 * TW * TT * TL
        m.check("two mortises a stile", all(abs(m.facts(b)[0] - mortised) < 0.5 for b in ("left", "right")),
                [m.facts(b)[0] for b in ("left", "right")])
        shoulder(m, "right end", "rail", (1, 0, 0), (600, 110, 5), -12.0, "left", "right")
        m.check("the mortises are as they were", all(abs(m.facts(b)[0] - mortised) < 0.5 for b in ("left", "right")),
                [m.facts(b)[0] for b in ("left", "right")])


def refused_in_words(ctx):
    with closing(Look(ctx, "a face that isn't there", board("a", (0, 0, 0), (100, 50), 20.0))) as m:
        for normal, words in (((0, 1, 0), "faces the back"), ((0, -1, 0), "faces the front"), ((-1, 0, 0), "faces left"),
                              ((0, 0, 1), "faces up"), ((0.6, 0.8, 0), "slopes that way")):
            m.s.sync(m.ops + [dict(id="r", type="rect", plane=dict(on=face("a", normal, (50, 25, 10))), size=[5, 5])])
            said = m.s.status()[-1].get("message") or ""
            m.check(f"no face there that {words}: said in words", m.s.status()[-1]["status"] == "failed"
                    and words in said and "[" not in said, said)

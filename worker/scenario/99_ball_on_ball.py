"""A ball on a ball (H861, T612): a snowman of three. The lower one grows, moves, turns or is deleted; how far a ball is sunk
is typed and stays; balls moved by hand; on a flat board, a dowel and a board that is cut; copies, a mirror, a row, make
unique; loops; undo, save and reopen; what is refused says why."""
import math
import os
import tempfile
import traceback

import object_properties
from session import Session

requires = ()
TIES = dict(between_faces=True, corner=True, drawn_on_face=True, trim_follows_cutter=True, copies_tie=True,
            move_unties=True, property_edit_unties=True, move_snap_ties=True)
UP = [0, 0, 1]


def ball(bid, x, y, z, d, on="", up=UP, **ties):
    """A ball `d` across whose bottom is at x, y, z."""
    op = dict(id="s_" + bid, type="revolve", kind="sphere", center=[a + u * d / 2 for a, u in zip((x, y, z), up)],
              diameter=d, normal=list(up), body=bid)
    return dict(op, support=on, ties=dict(TIES, **ties)) if on else op


def snowman():
    return [ball("low", 0, 0, 0, 60), ball("mid", 0, 0, 60, 45, "low"), ball("head", 0, 0, 105, 30, "mid")]


def move(oid, bids, *vector, **more):
    return dict(id=oid, type="move", targets=bids.split(), vector=list(vector), ties=dict(TIES), **more)


def plank(bid="top", h=20, z=0):
    return [dict(id="r_" + bid, type="rect", plane=dict(origin=[-100, -50, z], normal=UP), size=[200, 100]),
            dict(id="n_" + bid, type="new_board", target=dict(rect="r_" + bid), distance=h, body=bid)]


class Stack:
    def __init__(self, ctx, name, ops):
        self.ctx, self.name, self.ops = ctx, name, []
        self.path = os.path.join(tempfile.mkdtemp(prefix="napkin-balls-"), "m.FCStd")
        self.s = Session(self.path, fresh=True)
        self.do(*ops)

    def do(self, *ops):
        self.ops += ops
        with self.ctx.affects(*[o["body"] for o in self.ops if "body" in o], *[n for o in self.ops for n in o.get("new_ids", ())]):
            self.s.sync(self.ops)
        return self.s.status()[-1]

    def back_to(self, n):
        self.ops = self.ops[:n]
        self.do()

    def bottom(self, bid):
        b = self.s.model.world_shape(self.s.model.body(bid)).BoundBox
        return [round(v, 3) + 0.0 for v in (b.Center.x, b.Center.y, b.ZMin)]

    def at(self, what, **bottoms):
        got = {bid: self.bottom(bid) for bid in bottoms}
        self.ctx.check(f"{self.name}: {what}", all(math.dist(got[b], want) < 2e-3 for b, want in bottoms.items()), got)

    def check(self, what, ok, detail=""):
        self.ctx.check(f"{self.name}: {what}", ok, detail)

    def ties(self):
        return {bid: ties[0]["target_board"] for bid, ties in self.s._collect_ties().items()}

    def size(self, bid, prop, value, key="Diameter"):
        """Type a size in Properties: the ball's Diameter, or how far it is Sunk."""
        fields = [f for sec in object_properties.inspect(self.s.model, bid)["summary"]["values"] for f in sec["fields"]]
        edit = next(f["edit"] for f in fields if f["label"].startswith(prop))
        return self.do(dict(id=f"e{len(self.ops)}", type="property_edit", body=bid, object=edit["object"], property=edit["property"],
                            expected=edit["expected"], value=str(value), mode="value"))

    def label(self, bid):
        return [(f["label"], round(f["value"], 3)) for sec in object_properties.inspect(self.s.model, bid)["summary"]["values"]
                for f in sec["fields"] if f["label"].startswith("Sunk")]


def run(ctx):
    for part in (grows_moves_goes, sunk, by_hand, turned, other_surfaces, cut_away, copies, rows_and_mirrors, loops, kept):
        try:
            part(ctx)
        except Exception:                   # the other parts still say what they find
            ctx.check(f"{part.__name__} ran to its end", False, traceback.format_exc()[-900:])


def grows_moves_goes(ctx):
    m = Stack(ctx, "snowman", snowman())
    m.at("stands", low=[0, 0, 0], mid=[0, 0, 60], head=[0, 0, 105])
    m.check("each is tied to the one under it", m.ties() == {"mid": "low", "head": "mid"}, m.ties())
    m.size("mid", "Diameter", 52)
    m.at("the middle grows, the head goes up", mid=[0, 0, 60], head=[0, 0, 112])
    m.size("low", "Diameter", 80)
    m.at("the bottom grows, both go up", mid=[0, 0, 80], head=[0, 0, 132])
    m.do(move("m1", "low", 100, 30, 0))
    m.at("the bottom moves, both go with it", low=[100, 30, 0], mid=[100, 30, 80], head=[100, 30, 132])
    n = len(m.ops)
    m.do(move("m2", "low mid head", 0, 0, 7))
    m.at("all three moved go once", low=[100, 30, 7], mid=[100, 30, 87], head=[100, 30, 139])
    m.back_to(n)
    st = m.do(dict(id="d1", type="delete", targets=["low"]))
    m.at("the bottom deleted, the rest stays", mid=[100, 30, 80], head=[100, 30, 132])
    m.check("and the middle is untied, the head still tied", m.ties() == {"head": "mid"}, (m.ties(), st))
    m.do(move("m3", "mid", 10, 0, 0))
    m.at("the head still follows", head=[110, 30, 132])
    m.back_to(3)
    m.at("undone, all as first drawn", low=[0, 0, 0], mid=[0, 0, 60], head=[0, 0, 105])
    m.check("tied again", m.ties() == {"mid": "low", "head": "mid"}, m.ties())


def sunk(ctx):
    m = Stack(ctx, "sunk", snowman())
    m.check("Properties says what it is sunk into", m.label("head") == [("Sunk into mid", 0.0)] and m.label("low") == [], (m.label("head"), m.label("low")))
    m.size("head", "Sunk", 4)
    m.at("the head typed 4 deep", head=[0, 0, 101])
    m.size("mid", "Diameter", 52)
    m.at("still 4 deep when the lower one grows", head=[0, 0, 108])
    m.size("head", "Diameter", 40)
    m.at("and when it grows itself", head=[0, 0, 108])
    m.size("mid", "Sunk", 5)
    m.at("the middle sunk takes the head down", mid=[0, 0, 55], head=[0, 0, 103])
    for value, words in ((-3, "less than 0"), (40, "all inside")):
        n = len(m.ops)
        st = m.size("head", "Sunk", value)
        m.check(f"{value} is refused saying why", st["status"] != "ok" and words in st.get("message", ""), st)
        m.back_to(n)
    m.do(dict(id="u", type="untie", body="head", tie="sit:head"))
    m.check("untied, there is nothing to type", m.label("head") == [] and m.ties() == {"mid": "low"}, (m.label("head"), m.ties()))
    m.size("mid", "Diameter", 70)
    m.at("untied, it stays", head=[0, 0, 103])


def by_hand(ctx):
    m = Stack(ctx, "moved by hand", snowman())
    m.do(move("m1", "head", 0, 0, -6))
    m.at("pushed down 6", head=[0, 0, 99])
    m.check("is sunk 6, still tied", m.label("head") == [("Sunk into mid", 6.0)], m.label("head"))
    m.do(move("m2", "mid", 0, 0, 1))
    m.check("lifted off, it lets go", m.ties() == {"head": "mid"}, m.ties())
    m.at("and what sits on it comes along", mid=[0, 0, 61], head=[0, 0, 100])
    m.do(move("m3", "mid", 0, 0, -1))
    m.check("put back on top, it is tied", m.ties() == {"mid": "low", "head": "mid"}, m.ties())
    m.size("low", "Diameter", 70)
    m.at("and follows again", mid=[0, 0, 70], head=[0, 0, 109])
    held = Stack(ctx, "ties kept through moves", [ball("low", 0, 0, 0, 60), ball("mid", 0, 0, 60, 45, "low", move_unties=False)])
    st = held.do(move("m1", "mid", 0, 0, 9))
    held.check("lifting it off is refused", st["status"] != "ok" and "untie it" in st.get("message", ""), st)
    held.back_to(2)
    held.at("and leaves it there", mid=[0, 0, 60])
    drawn_apart = Stack(ctx, "drawn beside, then moved on", [ball("low", 0, 0, 0, 60), ball("mid", 200, 0, 0, 45)])
    drawn_apart.do(move("m1", "mid", -200, 0, 60))
    drawn_apart.size("low", "Diameter", 64)
    drawn_apart.at("a ball moved onto the top follows it", mid=[0, 0, 64])


def turned(ctx):
    m = Stack(ctx, "the bottom turned", snowman())
    m.size("head", "Sunk", 5)
    m.do(dict(id="t", type="rotate", targets=["low"], centre=[0, 0, 30], axis=[0, 1, 0], angle=90))
    box = lambda b: m.s.model.world_shape(m.s.model.body(b)).BoundBox.Center
    m.check("the stack lies down with it", math.dist(box("mid"), (52.5, 0, 30)) < 2e-3 and math.dist(box("head"), (30 + 45 - 5 + 15, 0, 30)) < 2e-3,
            (box("mid"), box("head")))
    m.size("mid", "Diameter", 50)
    m.check("and follows along its own way up", math.dist(box("head"), (30 + 50 - 5 + 15, 0, 30)) < 2e-3, box("head"))


def other_surfaces(ctx):
    x = 30 * math.sin(0.5)
    m = Stack(ctx, "off the top", [ball("low", 0, 0, 0, 60), ball("mid", x, 0, 30 + 30 * math.cos(0.5) - 0.1, 20, "low")])
    m.at("the ball is put on the true curve, straight up", mid=[x, 0, 30 + 30 * math.cos(0.5)])
    m.size("low", "Diameter", 80)
    m.at("and stays over the same spot", mid=[x, 0, 40 + math.sqrt(1600 - x * x)])
    m.size("low", "Diameter", 20)
    m.check("grown too small to be under it: let go, where it was", m.ties() == {}
            and abs(m.bottom("mid")[2] - round(40 + math.sqrt(1600 - x * x), 3)) < 2e-3, (m.ties(), m.bottom("mid")))
    m = Stack(ctx, "on a board", plank() + [ball("b", 10, 5, 20, 40, "top")])
    m.do(dict(id="p", type="push_pull", target=dict(face=dict(body="top", normal=UP, point=[50, 20, 20])), distance=15))
    m.at("a thicker board lifts it", b=[10, 5, 35])
    m.do(move("m1", "b", 30, 0, 0))
    m.check("slid along the board it stays tied", m.ties() == {"b": "top"}, m.ties())
    m.do(move("m2", "top", 0, 0, 4))
    m.at("and follows", b=[40, 5, 39])
    dowel = [dict(id="c", type="circle", plane=dict(origin=[0, 0, 50], normal=[0, 1, 0]), radius=20),
             dict(id="cn", type="new_board", target=dict(rect="c"), distance=200, body="rod")]
    m = Stack(ctx, "on a dowel", dowel + [ball("b", 0, 100, 70, 40, "rod")])
    m.check("tied", m.ties() == {"b": "rod"}, m.ties())
    m.size("rod", "Radius", 25)
    m.at("a thicker dowel lifts it", b=[0, 100, 75])


def cut_away(ctx):
    m = Stack(ctx, "cut away", plank() + [ball("b", 0, 0, 20, 40, "top")])
    m.do(*[dict(id="rr", type="rect", plane=dict(on=dict(body="top", normal=UP, point=[-100, -50, 20])), size=[200, 100]),
           dict(id="cut", type="push_pull", target=dict(rect="rr"), distance=-5)])
    m.at("the whole top cut down takes the ball with it, as it does a follower's end (H817)", b=[0, 0, 15])
    m = Stack(ctx, "sawn off from the front", plank() + [ball("b", 0, 0, 20, 40, "top")])
    m.do(dict(id="rr", type="rect", plane=dict(on=dict(body="top", normal=[0, -1, 0], point=[-100, -50, 15])), size=[200, 5]),
         dict(id="cut", type="push_pull", target=dict(rect="rr"), distance=-100))
    m.at("the ball stays", b=[0, 0, 20])
    m.check("and lets go (I155)", m.ties() == {}, (m.ties(), m.s.status()))
    hole = [dict(id="post", type="circle", plane=dict(origin=[0, 0, 0], normal=UP), radius=5),
            dict(id="pn", type="new_board", target=dict(rect="post"), distance=300, body="post"),
            dict(id="sub", type="solid", kind="subtract", targets=["post", "low"])]
    m = Stack(ctx, "a hole for a peg through the lower ball", [ball("low", 0, 0, 0, 60), ball("mid", 0, 0, 60, 45, "low")] + hole)
    m.at("the ball over the hole stays up", mid=[0, 0, 60])
    m.size("low", "Diameter", 70)
    m.at("and still follows the round of it", mid=[0, 0, 70])


def copies(ctx):
    m = Stack(ctx, "a copied stack", snowman())
    m.size("head", "Sunk", 4)
    m.do(move("cp", "low mid head", 200, 0, 0, copy=True, new_ids=["low2", "mid2", "head2"]))
    m.check("the copy sits as the first does", m.ties() == {"mid": "low", "head": "mid", "mid2": "low2", "head2": "mid2"}, m.ties())
    m.size("mid", "Diameter", 52)
    m.at("a linked size changes both stacks", head=[0, 0, 108], head2=[200, 0, 108], mid2=[200, 0, 60])
    m.do(move("m1", "low2", 0, 50, 0))
    m.at("the copy's bottom moves its own", head2=[200, 50, 108], head=[0, 0, 108])
    m.do(dict(id="mu", type="make_unique", targets=["mid2"]))
    m.size("mid2", "Diameter", 60)
    m.at("made unique, it still sits and carries", mid2=[200, 50, 60], head2=[200, 50, 116], head=[0, 0, 108])
    m = Stack(ctx, "a stack copied as a group", snowman() + [dict(id="g", type="make_assembly", targets=["low", "mid", "head"], new_id="man")])
    m.do(move("cp", "low mid head", 200, 0, 0, copy=True, new_ids=["low2", "mid2", "head2"], groups={"man": "man2"}))
    m.size("mid", "Diameter", 52)
    m.at("both groups follow", head=[0, 0, 112], head2=[200, 0, 112])
    m.do(move("mg", "low2 mid2 head2", 0, 40, 0))
    m.at("a group moved goes once", low2=[200, 40, 0], mid2=[200, 40, 60], head2=[200, 40, 112])
    m = Stack(ctx, "one ball copied", snowman() + [move("cp", "head", 80, 0, 0, copy=True, new_ids=["head2"])])
    m.size("mid", "Diameter", 52)
    m.at("the copy, on nothing, stays", head=[0, 0, 112], head2=[80, 0, 105])


def rows_and_mirrors(ctx):
    m = Stack(ctx, "a row of stacks", snowman() + [dict(id="g", type="make_assembly", targets=["low", "mid", "head"], new_id="man")])
    m.do(move("row", "low mid head", 100, 0, 0, copy=True, count=2, new_ids=["low2", "low3", "mid2", "mid3", "head2", "head3"],
              groups={"man": ["man2", "man3"]}))
    m.size("mid", "Diameter", 52)
    m.at("every one in the row follows", head=[0, 0, 112], head2=[100, 0, 112], head3=[200, 0, 112])
    m = Stack(ctx, "a row of each ball", snowman()[:2] + [move("row", "low mid", 100, 0, 0, copy=True, count=2,
                                                               new_ids=["low2", "low3", "mid2", "mid3"])])
    m.size("low", "Diameter", 70)
    m.at("every one follows", mid=[0, 0, 70], mid2=[100, 0, 70], mid3=[200, 0, 70])
    m = Stack(ctx, "a mirrored stack", snowman())
    m.do(dict(id="mi", type="mirror", targets=["low", "mid", "head"], new_ids=["low2", "mid2", "head2"], group="pair",
              plane=dict(point=[100, 0, 0], normal=[1, 0, 0])))
    m.size("mid", "Diameter", 52)
    m.at("both sides follow", head=[0, 0, 112], head2=[200, 0, 112])
    m = Stack(ctx, "on a mirrored ball", [ball("low", 0, 0, 0, 60), dict(id="mi", type="mirror", targets=["low"], new_ids=["low2"], group="pair",
                                                                      plane=dict(point=[100, 0, 0], normal=[1, 0, 0])),
                                          ball("mid", 200, 0, 60, 40, "low2")])
    m.size("low", "Diameter", 70)
    m.at("it follows the mirrored side", mid=[200, 0, 70])


def loops(ctx):
    m = Stack(ctx, "a loop", [ball("a", 0, 0, 0, 60), ball("b", 0, 0, 60, 60, "a")])
    st = m.do(move("m1", "a", 0, 0, 120))
    m.check("the lower one moved up carries the upper", st["status"] == "ok" and m.ties() == {"b": "a"}, (m.ties(), st))
    m.back_to(2)
    m.do(move("m2", "b", 0, 0, -120), move("m3", "a", 0, 0, 0.5), move("m4", "a", 0, 0, -0.5))
    m.check("the lower ball put on the upper one's top: one way only", m.ties() == {"a": "b"}, m.ties())
    m.size("b", "Diameter", 70)
    m.check("and nothing goes round in circles", m.s.status()[-1]["status"] == "ok", m.s.status()[-1])


def kept(ctx):
    m = Stack(ctx, "saved", snowman())
    m.size("head", "Sunk", 4)
    m.s.save()
    m.s = Session(m.path)
    m.check("reopened, still tied", m.ties() == {"mid": "low", "head": "mid"}, m.ties())
    m.size("mid", "Diameter", 52)
    m.at("and follows", head=[0, 0, 108])
    m.back_to(3)
    m.at("undone past the save", head=[0, 0, 105])

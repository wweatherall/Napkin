"""H867, T618: Delete step. A step in the middle of a board's history goes and the later ones stay: the board, and every object
in the file, is what it would be had the step never been made. A later step that stood on it refuses the action by its number
and says what to delete first. Linked copies, rows, mirrors, one-copy cuts, what followed the step, Scale, joined boards, a
FreeCAD step, saving, undo and redo; and the window's draft (`Session.preview`) is the same board and leaves no trace."""
from collections import Counter
from contextlib import closing
import os
import tempfile

import FreeCAD as App

from feature_stack import board_shape_chain
from scenario.context import face, on_rect
from scenario.later_steps import Look, board, copies, edges, fillet, hole, hook_ops, pull, rail_ops
from session import Session

requires = ()
UP = (0, 0, 1)
PLATE = board("b", (0, 0, 0), (100, 60), 20.0)
CUT = pull("c1", "b", UP, (10, 10, 20), (20, 20), -8.0)
CUT2 = pull("c2", "b", UP, (50, 10, 20), (20, 20), -6.0)
ROUND = [fillet("f", "b", 2.0, ((0, 0, 20), (100, 0, 20)))]
BAR = board("k", (80, 20, -10), (40, 20), 60.0)


def delete(bid, *made_by, oid="del1", feature="?"):
    return dict(id=oid, type="delete_step", body=bid, object=feature, of=list(made_by))


class Steps(Look):
    """A model whose steps are deleted, compared with the same model made without them."""

    def objects(self):
        return Counter(o.TypeId for o in self.s.doc.Objects)

    def names(self):
        return {(o.Name, tuple(o.ExpressionEngine)) for o in self.s.doc.Objects}

    def delete(self, bid, *made_by, then=(), affects=(), **more):
        self.done = self.ops + [delete(bid, *made_by, **more), *then]
        with self.ctx.affects(bid, *affects):
            self.s.sync(self.done)
        return self.s.status()[-1]

    def as_never_made(self, what, ops, *bids):
        self.same_as(what, ops, *bids)
        with closing(Session("")) as fresh:
            fresh.sync(ops)
            want = Counter(o.TypeId for o in fresh.doc.Objects)
        self.check(f"{what}: nothing left behind", self.objects() == want, (self.objects() - want, want - self.objects()))

    def there_and_back(self, bid, *made_by, without, bids=(), affects=(), tidy=True):
        """Deleted it is `without`; undone everything is back, live; done again it is gone again."""
        bids = bids or (bid,)
        was, names = [self.facts(b) for b in bids], self.names()
        self.delete(bid, *made_by, affects=affects)
        (self.as_never_made if tidy else self.same_as)(f"without {'+'.join(made_by)}", without, *bids)
        now = [self.facts(b) for b in bids]
        with self.ctx.affects(*bids):
            self.s.sync(self.ops)
        self.check(f"{'+'.join(made_by)} back with one undo", [self.facts(b) for b in bids] == was and self.names() == names,
                   (was, [self.facts(b) for b in bids], self.names() ^ names))
        with self.ctx.affects(*bids):
            self.s.sync(self.done)
        self.check(f"{'+'.join(made_by)} gone again with redo", [self.facts(b) for b in bids] == now)
        with self.ctx.affects(*bids):
            self.s.sync(self.ops)

    def not_deleted(self, what, bid, made_by, *words):
        before = self.facts(bid)
        self.refused(what, self.delete(bid, made_by), before, bid, "can't be deleted", *words)


def without(ops, *ids):
    gone = {*ids, *(f"r_{i}" for i in ids)}
    return [op for op in ops if op["id"] not in gone]


def run(ctx):
    middle_of_a_rail(ctx)
    what_stands_on_it(ctx)
    copies_change_too(ctx)
    cuts_on_one_copy(ctx)
    what_followed_it(ctx)
    scaled(ctx)
    joined(ctx)
    mitred(ctx)
    curved(ctx)
    stepped_back(ctx)
    from_freecad(ctx)
    saved(ctx)
    drafts(ctx)


def middle_of_a_rail(ctx):
    ops = rail_ops(300)
    with closing(Steps(ctx, "a rail", ops)) as m:
        for step in ("lap", "groove", "f", "c", "hl"):
            m.there_and_back("a", step, without=without(ops, step))
        m.not_deleted("the tenon under a rounding", "a", "tenon", "step 5, ", "edge it made", "Delete step 5 first")
        m.delete("a", "f", then=[delete("a", "tenon", oid="del2")])
        m.as_never_made("the rounding, then the tenon", without(ops, "f", "tenon"), "a")
        before = m.facts("a")
        first = board_shape_chain(m.s.model.body("a"))[0].Name
        m.refused("its first step", m.delete("a", feature=first), m.facts("a"), "a", "is the board itself")
        m.check("a step that is gone", "gone already" in m.delete("a", "nothing")["message"])
        m.s.sync(m.ops)
        m.check("after all that it is the rail", m.facts("a") != before)
    split = PLATE + pull("n", "b", UP, (40, 0, 20), (20, 10), -20.0) + [
        fillet("f", "b", 2.0, ((0, 0, 20), (40, 0, 20)), ((60, 0, 20), (100, 0, 20)))]
    with closing(Steps(ctx, "a notch that split a rounded edge", split)) as m:
        m.there_and_back("b", "n", without=PLATE + ROUND)
    run_ = PLATE + pull("h1", "b", UP, (10, 10, 20), (5, 5), -5.0) + pull("h2", "b", UP, (30, 10, 20), (5, 5), -5.0) + ROUND
    with closing(Steps(ctx, "two cuts in one step", run_)) as m:
        m.there_and_back("b", "h1", "h2", without=without(run_, "h1", "h2"))


def what_stands_on_it(ctx):
    with closing(Steps(ctx, "a hook", hook_ops(35.0))) as m:
        m.not_deleted("the arm", "h", "arm", "steps 3, 4, 5, ", "stand on it", "in that order")
        m.not_deleted("the peg", "h", "peg", "step 5, ", "on a face it made", "Delete step 5 first")
        m.there_and_back("h", "tip", without=without(m.ops, "tip"))
    deep = PLATE + CUT + pull("in", "b", UP, (15, 15, 12), (5, 5), -4.0)
    with closing(Steps(ctx, "a mortise in a mortise", deep)) as m:
        m.not_deleted("the outer one", "b", "c1", "step 3, ", "on a face it made")
    with closing(Steps(ctx, "a hole in a mortise's floor", PLATE + CUT + [hole("h", "b", UP, (20, 20, 12))])) as m:
        m.not_deleted("the mortise", "b", "c1", "step 3, ", "on a face it made")
    wide = PLATE + CUT + pull("w", "b", UP, (5, 5, 20), (30, 30), -4.0)
    with closing(Steps(ctx, "a wide cut over a mortise", wide)) as m:
        m.there_and_back("b", "c1", without=without(wide, "c1"))


def copies_change_too(ctx):
    base = PLATE + CUT + CUT2 + ROUND
    mirror = dict(id="mi", type="mirror", targets=["b"], plane=dict(point=[0, -20, 0], normal=[0, 1, 0]), new_ids=["b2"])
    for name, more, bids in (("a linked copy", copies("mv", "b", (0, 100, 0), ["b2"]), ("b", "b2")),
                             ("a row", copies("mv", "b", (0, 100, 0), ["b2", "b3"]), ("b", "b2", "b3")),
                             ("a mirrored pair", mirror, ("b", "b2"))):
        with closing(Steps(ctx, name, base + [more])) as m:
            for step in ("c1", "f"):
                m.there_and_back("b2", step, without=without(m.ops, step), bids=bids, affects=bids)


def cuts_on_one_copy(ctx):
    row = PLATE + CUT + CUT2 + [copies("mv", "b", (0, 100, 0), ["b2", "b3"])]
    bids = ("b", "b2", "b3")
    own = [on_rect("r_o", "b3", UP, (80, 210, 20), [10, 10]),
           dict(id="o", type="push_pull", target=dict(rect="r_o"), distance=-5.0, outside=True)]
    with closing(Steps(ctx, "a row with a cut on one copy", row + own)) as m:
        m.there_and_back("b", "c1", without=without(m.ops, "c1"), bids=bids, affects=bids)
    own = [fillet("o", "b3", 2.0, ((10, 210, 20), (30, 210, 20)), outside=True)]
    with closing(Steps(ctx, "a row, one copy's mortise rounded", row + own)) as m:
        before = m.facts("b3")
        last = m.delete("b", "c1", affects=bids)
        m.check("refused, naming the copy", last["status"] == "failed" and "own rounding needs it" in last["message"], last)
        m.check("nothing changed", m.facts("b3") == before)


def what_followed_it(ctx):
    tenon = PLATE + pull("t", "b", UP, (60, 20, 20), (20, 20), 15.0)
    rider = [on_rect("r_g", "b", UP, (62, 22, 35), [10, 10]),
             dict(id="g", type="new_board", target=dict(rect="r_g"), distance=10.0, body="g", ties=dict(between_faces=True))]
    with closing(Steps(ctx, "a board standing on a tenon", tenon + rider)) as m:
        on_it = m.facts("g")
        last = m.delete("b", "t")
        m.check("the board on it stays where it is and lets go", last["status"] == "ok" and m.facts("g") == on_it, last)
        with m.ctx.affects("b", "g"):
            m.s.sync(m.done + [dict(id="mv", type="move", targets=["b"], vector=[0, 0, 30])])
        m.check("then it no longer follows", m.s.status()[-1]["status"] == "ok" and m.facts("g") == on_it, m.facts("g"))
    floor = [on_rect("r_fl", "b", UP, (50, 40, 20), [10, 10]),
             dict(id="fl", type="push_pull", target=dict(rect="r_fl"), distance=-8.0,
                  to_face=dict(body="b", normal=list(UP), point=[15, 15, 12]))]
    with closing(Steps(ctx, "a cut as deep as a mortise", PLATE + CUT + floor)) as m:
        names = m.names()
        m.delete("b", "c1")
        m.as_never_made("it keeps its depth", PLATE + [floor[0], {k: v for k, v in floor[1].items() if k != "to_face"}], "b")
        m.s.sync(m.ops)
        m.check("undone it follows the mortise again", m.names() == names, m.names() ^ names)


def scaled(ctx):
    scale = dict(id="s", type="scale", targets=["b"], anchor=[0, 0, 0], factors=[1.5, 1, 1])
    ops = PLATE + CUT + CUT2 + [scale]
    with closing(Steps(ctx, "a scaled board", ops)) as m:
        was = m.facts("b")
        last = m.delete("b", "c1")
        m.check("its cut goes, its size stays", last["status"] == "ok" and abs(m.facts("b")[0] - was[0] - 3200) < 0.1
                and m.facts("b")[4:10] == was[4:10], (last, was, m.facts("b")))
    post = [dict(id="r", type="rect", plane=dict(origin=[0, 0, 0], normal=[0, -1, 0]), size=[30, 50]),
            dict(id="n", type="revolve", kind="profile", body="b", axis=dict(point=[0, 0, 0], direction=list(UP)),
                 profile=dict(drawing=["r"], normal=[0, -1, 0], areas=[[10, 0, 10]])),
            dict(id="s", type="scale", targets=["b"], anchor=[0, 0, 0], factors=[2, 1.5, 1]),
            hole("h", "b", UP, (15, 0, 50)), hole("h2", "b", UP, (-15, 0, 50))]
    with closing(Steps(ctx, "a post stretched unevenly", post)) as m:
        m.there_and_back("b", "h", without=without(post, "h"))


def joined(ctx):
    for kind, order in (("union", ["b", "k"]), ("subtract", ["k", "b"])):
        join = dict(id="u", type="solid", kind=kind, targets=order)
        with closing(Steps(ctx, f"a {kind}", PLATE + CUT + BAR + [join])) as m:
            m.there_and_back("b", "c1", without=PLATE + BAR + [join])
            was, names = m.facts("b"), m.names()
            m.delete("b", "u", affects=("k",))
            m.as_never_made("deleted, it gives the other board back", PLATE + CUT + BAR, "b", "k")
            with ctx.affects("b", "k"):
                m.s.sync(m.ops)
            m.check("undone: joined again", m.facts("b") == was and m.names() == names and "k" not in m.s.model.bodies())
            moved = dict(id="mv", type="move", targets=["b"], vector=[0, 0, 50])
            m.ops = m.ops + [moved]
            m.delete("b", "u", affects=("k",))
            m.same_as("after a move, where it went", PLATE + CUT + BAR + [dict(moved, targets=["b", "k"])], "b", "k")
    trim = dict(id="u", type="solid", kind="trim", cutters=1, targets=["k", "b"])
    with closing(Steps(ctx, "a trim", PLATE + CUT + BAR + [trim])) as m:
        m.there_and_back("b", "u", without=PLATE + CUT + BAR, bids=("b", "k"), affects=("k",))
        m.there_and_back("b", "c1", without=PLATE + BAR + [trim], bids=("b", "k"), affects=("k",))
    both = board("b", (0, 0, 0), (50, 60), 20.0) + board("c", (0, 0, 20), (50, 60), 20.0) + [
        on_rect("r_sh", "c", UP, (20, 20, 40), [10, 10]),
        dict(id="sh", type="push_pull", target=dict(rect="r_sh"), distance=-30.0, reach=["b", "c"])]
    with closing(Steps(ctx, "one cut through two boards", both)) as m:
        cut = m.facts("c")
        m.delete("b", "sh")
        m.check("deleted from one, the other keeps it", m.s.status()[-1]["status"] == "ok" and m.facts("b")[0] == 60000.0
                and m.facts("c") == cut, m.facts("b"))
        m.delete("b", "sh", then=[delete("c", "sh", oid="del2")], affects=("c",))
        m.as_never_made("then from the other", both[:-2], "b", "c")
    fit = board("b", (0, 0, 0), (100, 60), 20.0) + board("t", (0, 0, 50), (100, 60), 10.0) + CUT + [
        dict(id="ft", type="fit", body="b", target_body="t", axis=2, fit_mode=0, face=dict(normal=[0, 0, -1], point=[50, 30, 50]))]
    with closing(Steps(ctx, "a cut under a fit", fit)) as m:
        m.there_and_back("b", "c1", without=without(fit, "c1"), tidy=False)       # on a plain board the fit is another kind of step


def mitred(ctx):
    """Two chamfers that stop on each other's board (H725): their corner is a step of its own, made and unmade with them."""
    frame = [dict(id="r_s", type="rect", plane=dict(origin=[0, 0, 0], normal=list(UP)), size=[80, 20]),
             dict(id="n_s", type="new_board", target=dict(rect="r_s"), distance=400, body="s"),
             dict(id="r_r", type="rect", plane=dict(origin=[80, 0, 340], normal=list(UP)), size=[200, 20]),
             dict(id="n_r", type="new_board", target=dict(rect="r_r"), distance=60, body="r"),
             dict(id="cs", type="chamfer", size=10, targets=edges("s", ((80, 0, 0), (80, 0, 400))),
                  stop_end_face=face("r", (0, 0, -1), (180, 10, 340))),
             dict(id="cr", type="chamfer", size=10, targets=edges("r", ((80, 0, 340), (280, 0, 340))),
                  stop_start_face=face("s", (1, 0, 0), (80, 10, 200)))]
    with closing(Steps(ctx, "a mitred corner", frame)) as m:
        corner = board_shape_chain(m.s.model.body("s"))[-1]
        m.check("is a step", getattr(corner, "SSMitre", "") != "")
        before = m.facts("s")
        m.refused("not deleted by itself", m.delete("s", feature=corner.Name), before, "s", "where two cuts meet: delete one of those")
        m.there_and_back("s", "cs", without=without(frame, "cs"), bids=("s", "r"), affects=("r",))
        m.there_and_back("r", "cr", without=without(frame, "cr"), bids=("s", "r"), affects=("s",))


def curved(ctx):
    leg = [dict(id="rs", type="circle", plane=dict(origin=[50, 30, 0], normal=list(UP)), radius=20),
           dict(id="ns", type="new_board", target=dict(rect="rs"), distance=80.0, body="s")]

    def cove(oid, at, radius):
        return [dict(id=f"r_{oid}", type="circle", plane=dict(normal=[0, -1, 0], origin=at), radius=radius),
                dict(id=oid, type="revolve", kind="profile", cut=True, into="s", axis=dict(point=[50, 30, 0], direction=list(UP)),
                     profile=dict(drawing=[f"r_{oid}"], normal=[0, -1, 0], areas=[at]))]
    side = [dict(id="r_sd", type="circle", plane=dict(on=dict(body="s", normal=[1, 0, 0], point=[70, 30, 20])), radius=4),
            dict(id="sd", type="push_pull", target=dict(rect="r_sd"), distance=-5.0)]
    ops = leg + cove("a", [70, 30, 40], 4) + cove("c", [70, 30, 60], 3) + side
    with closing(Steps(ctx, "a turned leg", ops)) as m:
        for step in ("a", "c", "sd"):
            m.there_and_back("s", step, without=without(ops, step))
    with closing(Steps(ctx, "a cove in a cove", leg + cove("a", [70, 30, 40], 4) + cove("c", [66, 30, 40], 2))) as m:
        m.not_deleted("the outer one", "s", "a", "step 3, ", "shut up inside the wood")


def stepped_back(ctx):
    ops = PLATE + CUT + CUT2 + ROUND
    back = lambda step, oid="tp": dict(id=oid, type="set_board_tip", body="b", step=step)
    with closing(Steps(ctx, "a board stepped back", ops + [back(2)])) as m:
        m.delete("b", "c1")
        m.same_as("the step shown goes: the one before shows", PLATE, "b")
        m.delete("b", "c1", then=[back(3, "tp2")])
        m.same_as("and the later ones are still there", without(ops, "c1"), "b")
        shown = m.facts("b")
        m.delete("b", "c2")
        m.same_as("a grey step goes: nothing to see", PLATE + CUT, "b")
        m.delete("b", "c2", then=[back(3, "tp2")])
        m.same_as("until it is stepped forward", without(ops, "c2"), "b")
        m.check("the two differ", m.facts("b") != shown)
    inside = PLATE + CUT + pull("in", "b", UP, (15, 15, 12), (5, 5), -4.0) + [back(2)]
    with closing(Steps(ctx, "a grey step on the one shown", inside)) as m:
        m.not_deleted("still refuses", "b", "c1", "step 3, ", "on a face it made")
    with closing(Steps(ctx, "another way from here", ops)) as m:                       # a side branch in the history
        m.delete("b", "c1")
        gone = m.facts("b")
        m.s.sync(ops + [hole("h", "b", UP, (80, 50, 20))])
        m.s.sync(m.done)
        m.check("back on the path with the deletion", m.facts("b") == gone and m.s.status()[-1]["status"] == "ok")


def from_freecad(ctx):
    path = os.path.join(tempfile.mkdtemp(dir=ctx.TESTDIR), "freecad.FCStd")
    with closing(Session(path, fresh=True)) as s:
        s.sync(PLATE + CUT)
        s.save()
        doc = App.openDocument(path)
        body = next(o for o in doc.Objects if getattr(o, "BodyId", "") == "b")
        thick = body.newObject("PartDesign::Chamfer", "Chamfer")
        edge = next(i for i, e in enumerate(body.Shape.Edges, 1) if e.BoundBox.YMin > 59 and e.BoundBox.ZMin > 19)
        thick.Base, thick.Size = (thick.BaseFeature, [f"Edge{edge}"]), 3
        thick.addProperty("App::PropertyFloat", "MadeByHand")       # no Napkin action for it: the save stays FreeCAD's
        doc.recompute()
        volume = body.Shape.Volume
        doc.save()
        App.closeDocument(doc.Name)
        s.reload_outside()
        look = Steps.__new__(Steps)
        look.ctx, look.name, look.s, look.ops = ctx, "a board changed in FreeCAD", s, []
        look.check("read back", abs(look.facts("b")[0] - volume) < 0.1, (look.facts("b"), volume))
        chain = board_shape_chain(s.model.body("b"))
        applied = [e["op"] for e in s.applied]
        for feat, more in ((chain[1].Name, 3200.0), (chain[2].Name, 450.0)):
            before = look.facts("b")[0]
            with ctx.affects("b"):
                s.sync(applied + [delete("b", feature=feat)])
            look.check(f"{feat} deleted", s.status()[-1]["status"] == "ok" and abs(look.facts("b")[0] - before - more) < 0.1,
                       (s.status()[-1], before, look.facts("b")))
            with ctx.affects("b"):
                s.sync(applied)
            look.check(f"{feat} back", look.facts("b")[0] == before)


def saved(ctx):
    path = os.path.join(tempfile.mkdtemp(dir=ctx.TESTDIR), "deleted.FCStd")
    ops = PLATE + CUT + CUT2 + ROUND
    with closing(Steps(ctx, "a board saved after it", ops)) as m:
        was = m.facts("b")
        m.delete("b", "c1")
        now, names = m.facts("b"), {n for n, _ in m.names()}
        m.s.path = path
        m.s.save()
        m.s.close()
        m.s = Session(path)
        m.check("opened again it is the same", m.facts("b") == now and {n for n, _ in m.names()} == names)
        m.s.sync(ops)
        m.check("and undo still brings it back", m.facts("b") == was, m.facts("b"))


def drafts(ctx):
    """What the window draws first: the board FreeCAD will make, and no trace of having asked."""
    row = PLATE + CUT + CUT2 + ROUND + [copies("mv", "b", (0, 100, 0), ["b2", "b3"])]
    out = tempfile.mkdtemp(dir=ctx.TESTDIR)
    with closing(Steps(ctx, "a draft", row)) as m:
        was, names, steps = m.facts("b"), m.names(), list(m.s.doc.UndoNames)
        seen = m.s.preview(delete("b", "c1"), out)
        m.check("says what every copy would be", seen["refused"] == "" and seen["gone"] == []
                and sorted(b["id"] for b in seen["boards"]) == ["b", "b2", "b3"], seen)
        m.check("each with its mesh", all(os.path.getsize(os.path.join(out, "meshes", b["mesh"])) > 100 for b in seen["boards"]))
        m.check("and nothing happened", m.facts("b") == was and m.names() == names and list(m.s.doc.UndoNames) == steps
                and len(m.s.applied) == len(row), m.s.doc.UndoNames)
        with ctx.affects("b", "b2", "b3"):
            m.s.sync(row[:-1])
        m.check("undo takes back the last action, not the draft", "b3" not in m.s.model.bodies())
        with ctx.affects("b", "b2", "b3"):
            m.s.sync(row)
        m.delete("b", "c1", affects=("b2", "b3"))
        m.check("it is what FreeCAD then makes", all(abs(b["volume_mm3"] - m.facts(b["id"])[0]) < 0.1 for b in seen["boards"]), seen)
        again = m.s.preview(delete("b", "c2", oid="x"), out)
        m.check("the next draft takes the last one's files away", len(os.listdir(os.path.join(out, "meshes"))) == len(again["boards"]) == 3,
                os.listdir(os.path.join(out, "meshes")))
    with closing(Steps(ctx, "a refused draft", hook_ops(35.0))) as m:
        was = m.facts("h")
        seen = m.s.preview(delete("h", "peg"), out)
        m.check("says why, at once", "Delete step 5 first" in seen["refused"] and seen["boards"] == [] and m.facts("h") == was, seen)
    join = dict(id="u", type="solid", kind="union", targets=["b", "k"])
    with closing(Steps(ctx, "a join's draft", PLATE + BAR + [join])) as m:
        seen = m.s.preview(delete("b", "u"), out)
        m.check("both boards", sorted(b["id"] for b in seen["boards"]) == ["b", "k"], seen)
        used = next(o for o in m.s.doc.Objects if getattr(o, "BodyId", "") == "k")
        m.check("and the one used up is hidden again", used.SSRole == "deleted" and not used.Visibility)

"""H784, T557: a Trim is one more step in the board's own Body (or a cut on top of one linked copy), so the board keeps
its sizes, ties and links. Move a stile and the rail still stretches, every joint is cut again where the parts now meet,
and nothing waits for itself. Trims sent without `cutters` are made as before (89_solid_tools, 99_trim_row, 99_board_ties)."""
from contextlib import closing
from itertools import combinations
import os
import tempfile

from scenario.context import on_rect
from session import Session

requires = ()

ON = dict(between_faces=True, corner=True, drawn_on_face=True, trim_follows_cutter=True, copies_tie=True,
          move_unties=True, property_edit_unties=True, move_snap_ties=False)
TENON = 100 * 100 * 20.0        # a tenon right through a 100 wide stile


def board(bid, x, y, w, h, z=0.0, t=40.0):
    return [dict(id=f"r_{bid}", type="rect", plane=dict(origin=[x, y, z], normal=[0, 0, 1]), size=[w, h]),
            dict(id=f"n_{bid}", type="new_board", target=dict(rect=f"r_{bid}"), distance=t, body=bid, ties=dict(ON))]


def trim(oid, cutters, targets, **more):
    return dict(id=oid, type="solid", kind="trim", targets=[*cutters, *targets], cutters=len(cutters), follow=True, **more)


def as_before(op):
    return {k: v for k, v in op.items() if k != "cutters"}


def move(oid, bid, v, **more):
    return dict(id=oid, type="move", targets=[bid] if isinstance(bid, str) else bid, vector=list(v), **more)


def copy(oid, bid, v, new_ids, **more):
    many = 1 if isinstance(bid, str) else len(bid)
    return move(oid, bid, v, copy=True, count=len(new_ids) // many, new_ids=new_ids, **more)


def frame():
    """Two stiles, a rail between them with a tenon right through each (drawn on its ends, pulled to the far faces)."""
    ops = board("sl", 0, 0, 100, 1000) + board("sr", 600, 0, 100, 1000) + board("rail", 100, 400, 500, 200)
    for n, side, x, far, stile in (("a", -1, 100, 0, "sl"), ("b", 1, 600, 700, "sr")):
        ops += [on_rect(f"r_t{n}", "rail", [side, 0, 0], [x, 450, 10], [100, 20]),
                dict(id=f"p_t{n}", type="push_pull", target=dict(rect=f"r_t{n}"), distance=100,
                     to_face=dict(body=stile, normal=[side, 0, 0], point=[far, 500, 20]))]
    return ops


MUNTIN = board("mu", 330, 560, 40, 300, z=15.0, t=10.0)            # its foot stands 40 into the rail
JOINTS = [trim("t1", ["rail"], ["sl"]), trim("t2", ["rail"], ["sr"]), trim("t3", ["mu"], ["rail"])]
FOOT = 40 * 40 * 10.0


class Look:
    """One model of its own: what is where, and what is wrong with it."""

    def __init__(self, ctx, name):
        self.ctx, self.name, self.s = ctx, name, Session("")

    def close(self):
        self.s.close()

    def do(self, ops, *affects):
        """Sync to `ops`, by way of what they share with the ops before, so each step is one action or an undo."""
        old = [e["op"] for e in self.s.applied]
        same = next((i for i, (a, b) in enumerate(zip(old, ops)) if a != b), min(len(old), len(ops)))
        if same < len(old):
            with self.ctx.affects(*self.s.model.bodies()):
                self.s.sync(ops[:same])
        with self.ctx.affects(*affects):
            self.s.sync(ops)
        return self

    def shape(self, bid):
        return self.s.model.world_shape(self.s.model.body(bid))

    def vol(self, bid):
        return round(self.shape(bid).Volume, 1)

    def x(self, bid):
        b = self.shape(bid).BoundBox
        return round(b.XMin, 3), round(b.XMax, 3)

    def kind(self, bid):
        return self.s.model.board(bid).kind

    def ties(self, bid):
        return sorted(t["kind"] for t in self.s._collect_ties().get(bid, []))

    def steps(self, bid):
        return [f.Label for f in self.s.model.body(bid).Group if f.isDerivedFrom("PartDesign::Feature")]

    def notes(self):
        return self.s.status()[-1].get("message") or ""

    def check(self, what, cond, detail=""):
        self.ctx.check(f"{self.name}: {what}", cond, detail)

    def loops(self):
        doc = self.s.doc
        return len(doc.Objects) - len(doc.TopologicalSortedObjects)

    def sound(self, what):
        """Every action went in, no two boards overlap, each is one solid, and nothing waits for itself."""
        bad = [x for x in self.s.status() if x["status"] != "ok"]
        shapes = {b: self.shape(b) for b in self.s.model.bodies()}
        over = [(a, b) for a, b in combinations(sorted(shapes), 2)
                if shapes[a].BoundBox.intersect(shapes[b].BoundBox) and shapes[a].common(shapes[b]).Volume > 1e-3]
        pieces = {b: len(sh.Solids) for b, sh in shapes.items() if len(sh.Solids) != 1}
        doc = self.s.doc
        stray = [o.Name for o in doc.Objects if o.Name.startswith(("TrimCutter", "KeptCutter", "StationStock", "CutPiece")) and not o.InList]
        self.check(what, not (bad or over or pieces or stray or self.loops()),
                   dict(refused=bad, overlaps=over, pieces=pieces, stray=stray))


def run(ctx):
    for part in (rail_stays_one_solid, trimmed_boards_keep_everything, shared_legs, mirrored_pair, rows, groups, copies_out_of_a_row,
                 drawn_on_what_it_cuts, cutting_each_other, copied_afterwards, refusals):
        part(ctx)


def rail_stays_one_solid(ctx):
    """William's door, 2026-12-22 ('this guy is back'): a Trim of the rail grew its tied tenon out past the stile."""
    ops = frame() + MUNTIN
    for name, made in (("as before H784", [as_before(t) for t in JOINTS]), ("as a step", JOINTS)):
        with closing(Look(ctx, f"a trimmed rail, {name}")) as m:
            m.do(ops + made)
            m.check("one solid between its stiles' outer faces", (m.x("rail"), len(m.shape("rail").Solids)) == ((0, 700), 1),
                    (m.x("rail"), m.notes()))
            m.do(ops + made + [move("m1", "mu", (20, 0, 0))], "rail")
            m.check("and still is after the next action", m.x("rail") == (0, 700), m.x("rail"))
            m.check("no end let go", "let go" not in str(m.s.status()), m.s.status()[-1])


def trimmed_boards_keep_everything(ctx):
    ops = frame() + MUNTIN + JOINTS
    stile, rail = 100 * 1000 * 40 - TENON, 500 * 200 * 40 + 2 * TENON - FOOT
    with closing(Look(ctx, "a trimmed frame")) as m:
        m.do(ops)
        m.sound("sound")
        m.check("each stile lost its tenon, the rail the muntin's foot", (m.vol("sl"), m.vol("sr"), m.vol("rail")) == (stile, stile, rail),
                (m.vol("sl"), m.vol("sr"), m.vol("rail")))
        m.check("the trims are steps, named after what cuts", m.steps("sr")[-1] == f"Trim by {m.s.model.body('rail').Label}"
                and m.steps("rail")[-1] == f"Trim by {m.s.model.body('mu').Label}", (m.steps("sr"), m.steps("rail")))
        tools = [o.Label for f in m.s.model.body("sr").Group if f.TypeId == "PartDesign::Boolean" for o in f.Group]
        m.check("and each refers to the board that cuts, by name", tools == [f"{m.s.model.body('rail').Label} (cutter)"], tools)
        m.check("the rail is still tied to both stiles", m.ties("rail").count("fit") == 2 and "trim" in m.ties("rail"), m.ties("rail"))
        wider = ops + [move("m1", "sr", (50, 0, 0))]
        m.do(wider, "rail")
        m.sound("right stile 50 out: sound")
        m.check("the rail stretched, its tenon right through", m.x("rail") == (0, 750), m.x("rail"))
        m.check("the mortise is cut where the tenon now is", m.vol("sr") == stile, m.vol("sr"))
        pad = next(f for f in m.s.model.body("sl").Group if f.TypeId == "PartDesign::Pad")
        thick = dict(id="e1", type="property_edit", body="sl", object=pad.Name, property="Length", value="45 mm", mode="value",
                     expected=dict(value="40 mm", expression=""), default_unit="mm")
        m.do(wider + [thick])
        m.check("a trimmed stile's thickness is still an edit in Properties", m.vol("sl") == stile + 100 * 1000 * 5, (m.vol("sl"), m.notes()))
        m.do(ops)
        m.check("undone: as it was", (m.x("rail"), m.vol("sl"), m.vol("sr")) == ((0, 700), stile, stile), (m.x("rail"), m.vol("sr")))
        m.do(ops + [dict(id="u1", type="untie", body="sr"), move("m1", "mu", (20, 0, 0))], "rail")
        m.check("untied, the stile's cut is a plain one", m.ties("sr") == [] and m.vol("sr") == stile, (m.ties("sr"), m.vol("sr")))
        m.do(ops + [dict(id="d1", type="delete", targets=["mu"])])
        m.check("the muntin deleted: the rail keeps its notch", m.vol("rail") == rail, m.vol("rail"))
        m.sound("and the model is sound")
        m.do(ops)
        path = os.path.join(tempfile.mkdtemp(dir=ctx.TESTDIR), "trimmed.FCStd")
        m.s.path = path
        m.s.save()
        m.s.close()
        m.s = Session(path)
        m.do(wider, "rail")
        m.sound("reopened, then the stile moved: sound")
        m.check("reopened: stretched and cut again", (m.x("rail"), m.vol("sr")) == ((0, 750), stile), (m.x("rail"), m.vol("sr")))
        m.do([])                                          # the file is only this check's


def shared_legs(ctx):
    """A table's end: four linked legs, two linked aprons whose ends stand 50 into them."""
    legs = board("a", 0, 0, 60, 60, t=400.0) + [copy("c1", "a", (600, 0, 0), ["b"]), copy("c2", "a", (0, 300, 0), ["c"]),
                                                copy("c3", "a", (600, 300, 0), ["d"])]
    aprons = board("p", 10, 20, 640, 20, z=300, t=80.0) + [copy("c4", "p", (0, 300, 0), ["q"])]
    joints = [trim("t1", ["p", "q"], ["a", "b", "c", "d"])]
    leg = 60 * 60 * 400 - 50 * 20 * 80.0
    every = ("a", "b", "c", "d")
    with closing(Look(ctx, "linked legs")) as m:
        m.do(legs + aprons + joints)
        m.sound("every mortise is cut")
        m.check("all six are still linked copies", {m.kind(b) for b in (*every, "p", "q")} == {"link"},
                {b: m.kind(b) for b in (*every, "p", "q")})
        m.check("one mortise each", {m.vol(b) for b in every} == {leg}, {b: m.vol(b) for b in every})
        pad = next(f for f in m.s.model.definition(m.s.model.body("a")).Group if f.TypeId == "PartDesign::Pad")
        taller = dict(id="e1", type="property_edit", body="a", object=pad.Name, property="Length", value="450 mm", mode="value",
                      expected=dict(value="400 mm", expression=""), default_unit="mm")
        m.do(legs + aprons + joints + [taller], *every)
        m.check("one length for all four", {m.vol(b) for b in every} == {leg + 60 * 60 * 50}, {b: m.vol(b) for b in every})
        # 100 longer: the shared apron's length, then the legs at its far end
        sketch = next(f for f in m.s.model.definition(m.s.model.body("p")).Group if f.TypeId == "Sketcher::SketchObject")
        longer = [dict(id="e2", type="property_edit", body="p", object=sketch.Name, property="Constraints.Length", value="740 mm",
                       mode="value", expected=dict(value="640 mm", expression=""), default_unit="mm"),
                  move("m1", "b", (100, 0, 0)), move("m2", "d", (100, 0, 0))]
        m.do(legs + aprons + joints + longer, *every, "q")
        m.sound("the table 100 longer: every joint fits")
        m.check("and every mortise is still full", {m.vol(b) for b in every} == {leg} and m.x("q") == (10, 750),
                ({b: m.vol(b) for b in every}, m.x("q"), m.notes()))
        m.do(legs + aprons + joints + [dict(id="mu", type="make_unique", targets=["b"])])
        m.sound("a leg made unique keeps its own mortise")
        m.check("and is its own board", (m.kind("b"), m.vol("b"), m.vol("a")) == ("body", leg, leg), (m.kind("b"), m.vol("b")))


        # on main a leg trimmed by itself, before H784 too, couldn't be made unique at all
        m.do(legs + aprons + [as_before(trim("t1", ["p"], ["b"])), dict(id="mu", type="make_unique", targets=["b"])])
        m.check("trimmed before H784, one made unique keeps its mortise", (m.kind("b"), m.vol("b")) == ("body", leg),
                (m.kind("b"), m.vol("b"), m.notes()))
        m.do(legs + aprons + joints + [dict(id="d1", type="delete", targets=["b"])])
        m.sound("a leg deleted takes its cut with it")
        m.do(legs + aprons + joints + [dict(id="d1", type="delete", targets=["a"])])
        m.sound("the first leg deleted: sound")
        m.check("the other three keep length and mortise", {m.vol(b) for b in "bcd"} == {leg}, {b: m.vol(b) for b in "bcd"})


def mirrored_pair(ctx):
    pair = board("a", 0, 0, 100, 500) + [dict(id="mi", type="mirror", targets=["a"], group="g1", new_ids=["b"],
                                              plane=dict(point=[300, 0, 0], normal=[1, 0, 0]))]
    cut = 100 * 500 * 40 - 60 * 50 * 20.0
    rail = board("r", 40, 200, 520, 50, z=10, t=20.0)
    with closing(Look(ctx, "a mirrored pair")) as m:
        for picked in (["a", "b"], ["b", "a"]):
            m.do(pair + rail + [trim("t1", ["r"], picked)])
            m.sound(f"both trimmed at once ({picked[0]} first)")
            m.check("both have the mortise", (m.vol("a"), m.vol("b")) == (cut, cut), (m.vol("a"), m.vol("b"), m.notes()))
        both = pair + rail + [trim("t1", ["r"], ["a", "b"])]
        m.do(both + [move("m1", "r", (0, 30, 0))], "a", "b")
        m.sound("the rail moved: both mortises follow")
        off = board("r", 50, 200, 500 + 40, 50, z=10, t=20.0)          # 50 into one side, 90 into the other
        m.do(pair + off + [trim("t1", ["r"], ["a", "b"])])
        m.sound("a rail deeper in the mirrored side: nothing overlaps")
        m.do(both + [dict(id="mu", type="make_unique", targets=["b"])])
        m.sound("the mirrored one made unique keeps its mortise")
        m.check("at its size", m.vol("b") == cut, (m.kind("b"), m.vol("b"), m.notes()))
        # William's door: the original deleted, then the mirrored one copied to the other side
        m.do(both + [dict(id="d1", type="delete", targets=["a"]), copy("c1", "b", (0, 700, 0), ["c"])])
        m.sound("the original deleted and the mirrored one copied")
        m.check("the two are linked copies, trimmed alike", (m.kind("b"), m.kind("c"), m.vol("b"), m.vol("c")) == ("link", "link", cut, cut),
                (m.kind("b"), m.kind("c"), m.vol("b"), m.vol("c"), m.notes()))
        m.check("and in no group, the pair being gone", not m.s.model.assemblies(), list(m.s.model.assemblies()))
        # a rail drawn on the mirrored board's own face, reaching into the original
        on_image = pair + [on_rect("r_w", "b", [-1, 0, 0], [500, 200, 10], [50, 20]),
                           dict(id="n_w", type="new_board", target=dict(rect="r_w"), distance=460, body="w", support="b", ties=dict(ON))]
        m.do(on_image + [trim("t1", ["w"], ["a"])])
        m.sound("a rail built on the mirrored one cuts the original")
        m.check("the mirrored one stays whole", m.vol("b") == 100 * 500 * 40 and m.vol("a") == cut, (m.vol("a"), m.vol("b"), m.notes()))


def rows(ctx):
    rails = ["r0", "r1", "r2"]
    row = board("r0", 40, 60, 200, 40, z=10, t=20.0) + [copy("row", "r0", (0, 180, 0), rails[1:])]
    stile = board("st", 0, 0, 60, 1000, t=40.0)
    bite = 20 * 40 * 20.0
    whole = 200 * 40 * 20.0
    with closing(Look(ctx, "rows")) as m:
        m.do(row + stile + [trim("t1", rails, ["st"])])
        m.sound("a row cuts a stile, one step")
        m.check("a mortise for each rail", m.vol("st") == 60 * 1000 * 40 - 3 * bite and m.steps("st")[-1].startswith("Trim by "),
                (m.vol("st"), m.steps("st")))
        m.do(row + stile + [trim("t1", rails, ["st"]), move("m1", "st", (-10, 0, 0))])
        m.sound("the stile moved: the cuts stay where the rails are")
        m.check("half as deep", m.vol("st") == 60 * 1000 * 40 - 1.5 * bite, m.vol("st"))
        m.do(row + stile + [trim("t1", ["st"], rails)])
        m.sound("a stile cuts a whole row")
        m.check("every copy trimmed, still one row", {m.vol(r) for r in rails} == {whole - bite}
                and {m.kind(r) for r in rails} == {"linear_station"}, {r: (m.kind(r), m.vol(r)) for r in rails})
        m.do(row + stile + [trim("t1", ["st"], rails), dict(id="dt", type="detach", targets=["r1"])])
        m.sound("one taken out of the row keeps its trim")
        m.do(row + stile + [trim("t1", ["st"], ["r1"])])
        m.check("one of the row picked: only it is cut, and it says it left its copies", m.vol("r1") == whole - bite
                and m.vol("r0") == whole and m.vol("r2") == whole and "left its copies" in m.notes(),
                ([m.vol(r) for r in rails], m.notes()))


def groups(ctx):
    post, rail = board("a", 0, 0, 60, 60, t=400.0), board("r", 20, 20, 300, 20, z=100, t=50.0)
    together = post + rail + [dict(id="g", type="make_assembly", targets=["a", "r"], new_id="g1")]
    cut = 60 * 60 * 400 - 40 * 20 * 50.0
    with closing(Look(ctx, "a group")) as m:
        joint = trim("t1", ["r"], ["a"])
        m.do(together + [joint, move("m1", ["g1"], (0, 0, 70))], "a", "r")
        m.sound("one of its boards cuts another, and the group moves")
        m.check("still tied by its trim", m.vol("a") == cut and m.ties("a") == ["trim"], (m.vol("a"), m.ties("a")))
        m.do(together + [joint, copy("c", ["a", "r"], (0, 500, 0), ["a2", "r2"], groups={"g1": ["g2"]})])
        m.sound("copied after the trim, both groups are whole")
        m.check("and both posts are cut", (m.vol("a"), m.vol("a2")) == (cut, cut), (m.vol("a"), m.vol("a2"), m.notes()))
        row = together + [copy("c", ["a", "r"], (0, 500, 0), ["a2", "a3", "r2", "r3"], groups={"g1": ["g2", "g3"]})]
        posts = ("a", "a2", "a3")
        m.do(row + [trim("t1", ["r"], ["a"], inside=True)], *posts)
        m.sound("a repeated group entered and trimmed: every copy is cut")
        m.check("alike", {m.vol(b) for b in posts} == {cut}, ({b: m.vol(b) for b in posts}, m.notes()))
        bar = board("bar", 0, -100, 30, 1400, z=300, t=40.0)
        m.do(row + bar + [trim("t1", ["bar"], posts)])
        shapes = {m.vol(b) for b in posts}
        m.check("a bar through every copy, from outside: one cut each, all still copies", shapes == {60 * 60 * 400 - 30 * 60 * 40.0}
                and len({m.kind(b) for b in posts}) == 1 and "left its copies" not in m.notes(), (shapes, m.notes()))
        m.do(row + bar + [trim("t1", ["bar"], posts), move("m1", "bar", (-10, 0, 0))], *posts)
        m.check("the bar moved: the cuts follow", {m.vol(b) for b in posts} == {60 * 60 * 400 - 20 * 60 * 40.0}, {b: m.vol(b) for b in posts})


def copies_out_of_a_row(ctx):
    """A rail copied or mirrored out of a row that was trimmed whole came out untrimmed: the trim is on the row."""
    base = (board("r0", 40, 60, 200, 40, z=10, t=20.0) + [copy("row", "r0", (0, 180, 0), ["r1", "r2"])]
            + board("st", 0, 0, 60, 1000, t=40.0))
    out = dict(copied=copy("cp", "r1", (500, 0, 0), ["c1"]),
               mirrored=dict(id="mi", type="mirror", targets=["r1"], group="g1", new_ids=["c1"],
                             plane=dict(point=[600, 0, 0], normal=[1, 0, 0])))
    made = trim("t1", ["st"], ["r0", "r1", "r2"])
    for style, op in (("as before H784", as_before(made)), ("as now", made)):
        for how, last in out.items():
            with closing(Look(ctx, f"a rail {how} out of a row trimmed {style}")) as m:
                m.do(base + [op, last])
                box = m.x("c1")
                m.check("has the row's trim", (m.vol("c1"), box) == (180 * 40 * 20, (560, 740) if how == "copied" else (960, 1140)),
                        (m.vol("c1"), box, m.notes()))
                m.sound("and the model is sound")


def drawn_on_what_it_cuts(ctx):
    """A piece drawn on a board's face rides that board; when it also cuts it, neither may wait for the other."""
    ops = board("a", 0, 0, 300, 100) + [
        on_rect("r_p", "a", [0, 0, 1], [100, 30, 40], [50, 40]),
        dict(id="n_p", type="new_board", target=dict(rect="r_p"), distance=30, body="p", support="a", ties=dict(ON))]
    sunk = ops + [move("m1", "p", (0, 0, -10)), trim("t1", ["p"], ["a"])]
    riding = ops + board("w", 80, 20, 20, 60, z=30, t=60.0) + [trim("t1", ["p"], ["a"])]
    want = 300 * 100 * 40 - 50 * 40 * 10.0
    with closing(Look(ctx, "a piece drawn on a board")) as m:
        m.do(riding)
        m.check("only touching it, it cuts nothing", m.s.status()[-1]["status"] == "failed", m.s.status()[-1])
        m.do(sunk)
        m.sound("let into it: the board is cut")
        m.do(sunk + [move("m2", "a", (0, 0, -5))])
        m.check("the board moved down 5: half the recess", m.vol("a") == want + 50 * 40 * 5.0, (m.vol("a"), m.notes()))
        # an L: the piece stands on its ledge and runs 50 into its upright, so what cuts is attached to what it cuts
        ell = board("a", 0, 0, 300, 100) + [
            on_rect("r_u", "a", [0, 0, 1], [200, 0, 40], [100, 100]),
            dict(id="p_u", type="push_pull", target=dict(rect="r_u"), distance=60),
            on_rect("r_p", "a", [0, 0, 1], [100, 30, 40], [150, 40]),
            dict(id="n_p", type="new_board", target=dict(rect="r_p"), distance=30, body="p", support="a", ties=dict(ON)),
            trim("t1", ["p"], ["a"])]
        left = 300 * 100 * 40 + 100 * 100 * 60 - 50 * 40 * 30.0
        m.do(ell)
        m.sound("attached to it and standing in it: cut, and no loop")
        m.check("at the piece's size", (m.vol("a"), m.ties("p")) == (left, ["attach"]), (m.vol("a"), m.ties("p"), m.notes()))
        m.do(ell + [move("m1", "a", (50, 0, 0))], "p")
        m.sound("moved, the piece riding it: sound")
        m.check("cut the same", (m.vol("a"), m.x("p")) == (left, (150, 300)), (m.vol("a"), m.x("p")))


def cutting_each_other(ctx):
    """Two boards that cut each other: the second is read as it was before the first cut it, or FreeCAD would loop."""
    ops = board("a", 0, 0, 300, 100) + board("b", 100, 50, 100, 300, z=20)
    with closing(Look(ctx, "two boards that cut each other")) as m:
        m.do(ops + [trim("t1", ["b"], ["a"]), trim("t2", ["a"], ["b"])])
        st = m.s.status()[-1]
        m.check("the second has nothing left to cut, and says so", st["status"] == "failed" and "overlap" in st["message"], st)
        apart = ops + [trim("t1", ["b"], ["a"]), move("m1", "a", (0, 0, 10)), move("m2", "b", (0, 0, -10))]
        m.do(apart)
        m.sound("moved into each other, the first cut follows")
    # three in a ring, each cutting the next
    ring = board("p", 0, 0, 300, 40, z=0, t=20.0) + board("a", 0, 0, 40, 300, z=10, t=20.0) + board("r", 20, 20, 260, 260, z=15, t=10.0)
    cuts = [trim("t1", ["p"], ["a"]), trim("t2", ["a"], ["r"]), trim("t3", ["r"], ["p"])]
    linked = [copy(f"c{b}", b, (0, 1000 * (i + 1), 0), [f"{b}2"]) for i, b in enumerate("par")]
    for name, more in (("three boards", []), ("three linked copies", linked), ("a linked copy and two boards", linked[:1])):
        with closing(Look(ctx, f"{name} in a ring, each cutting the next")) as m:
            m.do(ring + more + cuts)
            m.sound("nothing refused, nothing overlaps, no loop")
            m.do(ring + more + cuts + [move("m1", "r", (5, 0, 0))], "a", "p")
            m.check("one moved: still no loop", m.s.status()[-1]["status"] == "ok" and not m.loops(), (m.notes(), m.loops()))


def copied_afterwards(ctx):
    ops = board("a", 0, 0, 300, 100) + board("b", 250, 20, 200, 50, z=10, t=20.0) + [trim("t1", ["b"], ["a"])]
    want = 300 * 100 * 40 - 50 * 50 * 20.0
    with closing(Look(ctx, "a trimmed board copied")) as m:
        m.do(ops + [copy("c1", "a", (0, 500, 0), ["c"])])
        m.sound("sound")
        m.check("both have the trim, and the board's own still follows (H872)", (m.vol("a"), m.vol("c")) == (want, want)
                and not m.notes() and m.ties("a") == ["trim"], (m.vol("a"), m.vol("c"), m.notes(), m.ties("a")))
        m.do(ops + [copy("c1", "a", (0, 500, 0), ["c"]), dict(id="mu", type="make_unique", targets=["c"])])
        m.check("made unique, it still has it", m.vol("c") == want, (m.vol("c"), m.notes()))
        m.do(ops + [copy("c1", "a", (0, 500, 0), ["c"]), move("mv", "b", (-10, 0, 0))], "a")
        m.check("the cutter moved: the board follows it, the copy without one keeps the shape it had",
                (m.vol("a"), m.vol("c")) == (want - 10 * 50 * 20, want), (m.vol("a"), m.vol("c"), m.notes()))
        m.do(ops + [copy("c1", "a", (0, 500, 0), ["c", "d"])])
        m.sound("a row made of it is sound")
        m.check("every copy of the row has it", {m.vol(b) for b in "acd"} == {want}, {b: m.vol(b) for b in "acd"})
        m.do(ops + [dict(id="mi", type="mirror", targets=["a"], group="g", new_ids=["c"], plane=dict(point=[0, -50, 0], normal=[0, 1, 0]))])
        m.check("mirrored, both have it", (m.vol("a"), m.vol("c")) == (want, want), (m.vol("a"), m.vol("c"), m.notes()))


def refusals(ctx):
    bar = board("a", 0, 0, 300, 50) + board("b", 100, -50, 50, 200) + board("far", 900, 0, 50, 50)
    with closing(Look(ctx, "refused")) as m:
        for name, op, why in (("a cut that splits a board", trim("t1", ["b"], ["a"]), "in two"),
                              ("a cutter that touches nothing", trim("t1", ["far"], ["a"]), "nothing to cut"),
                              ("every board a cutter", dict(trim("t1", ["b"], ["a"]), cutters=2), "needs at least one")):
            m.do(bar + [op])
            st = m.s.status()[-1]
            m.check(name, st["status"] == "failed" and why in st["message"], st)
            m.check(f"{name}: nothing changed", m.vol("a") == 300 * 50 * 40, m.vol("a"))

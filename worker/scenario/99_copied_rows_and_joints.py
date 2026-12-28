"""Copies of rows and of jointed boards (H872): FreeCAD shows in the saved file what the window shows, and every dado stays
where its own shelf is, in the original and in the copy. probes/H872-copies has more cases, and measures main beside them."""
import json
import os
from contextlib import closing
from pathlib import Path

from scenario.later_steps import board
from session import Session
from test_load import solids_freecad_shows

requires = ()

SHELVES = ["a", "b", "c"]
CASE = ["l", "r", *SHELVES]
NEW = ["l2", "r2", "a2", "b2", "c2"]


def move(oid, bids, *v, **more):
    return dict(id=oid, type="move", targets=list(bids), vector=list(v), **more)


def copy(oid, bids, new, *v, count=1, **more):
    return move(oid, bids, *v, copy=True, count=count, new_ids=list(new), **more)


def mirror(oid, bids, new, x, group):
    return dict(id=oid, type="mirror", targets=list(bids), plane=dict(normal=[1, 0, 0], point=[x, 0, 0]), new_ids=list(new), group=group)


ROW = board("a", (0, 0, 0), (100, 50), 10) + [copy("row", ["a"], ["b", "c"], 0, 0, 60, count=2)]
POLAR = board("a", (100, 0, 0), (50, 20), 10) + [dict(id="row", type="rotate", targets=["a"], centre=[0, 0, 0], axis=[0, 0, 1], angle=90,
                                                     copy=True, count=2, new_ids=["b", "c"])]
TO_COPY = ["d", "e", "f"]
ROWS = {
    "a row": ROW + [copy("cp", SHELVES, TO_COPY, 300, 0, 0)],
    "a copy of a copy": ROW + [copy("cp", SHELVES, TO_COPY, 300, 0, 0), copy("c2", TO_COPY, ["g", "h", "i"], 300, 0, 0)],
    "a copy made into a row": ROW + [copy("cp", ["a"], ["d"], 300, 0, 0), copy("c2", ["d"], ["g", "h"], 300, 0, 0, count=2)],
    "a row in a group": ROW + board("p", (0, 0, 200), (100, 50), 10) + [
        dict(id="g", type="make_assembly", targets=[*SHELVES, "p"], new_id="G"),
        copy("cp", [*SHELVES, "p"], [*TO_COPY, "q"], 300, 0, 0, groups=dict(G="G2"))],
    "a mirrored row": ROW + [mirror("m", SHELVES, ["ma", "mb", "mc"], 150, "M"),
                             copy("cp", [*SHELVES, "ma", "mb", "mc"], [*TO_COPY, "md", "me", "mf"], 0, 300, 0, groups=dict(M="M2"))],
    "a polar row": POLAR + [copy("cp", SHELVES, TO_COPY, 500, 0, 0)],
}
SIDES = board("l", (0, 0, 0), (20, 200), 300) + board("r", (200, 0, 0), (20, 200), 300)
PAIR = board("l", (0, 0, 0), (20, 200), 300) + [mirror("m", ["l"], ["r"], 110, "M")]
LET_IN = board("a", (10, 0, 40), (200, 200), 10) + [
    copy("row", ["a"], ["b", "c"], 0, 0, 100, count=2),
    dict(id="t", type="solid", kind="trim", targets=[*SHELVES, "l", "r"], cutters=3, inside=False, follow=True)]


def run(ctx):
    for name, ops in ROWS.items():
        copied_row(ctx, name, ops)
    for name, made, more in (("a bookshelf", SIDES, {}), ("a bookshelf whose sides are a mirrored pair", PAIR, dict(groups=dict(M="M2")))):
        copied_joints(ctx, name, made + LET_IN + [copy("cp", CASE, NEW, 500, 0, 0, **more)])
    old_file(ctx)
    real_bookshelf(ctx)


def model(ctx, name):
    return closing(Session(str(Path(ctx.TESTDIR) / f"copied-{name.replace(' ', '-')}.FCStd"), fresh=True))


def went_in(s):
    return [st.get("message") for st in s.status() if st["status"] != "ok"]


def volumes(s):
    return {b: round(s.model.world_shape(o).Volume, 1) for b, o in s.model.bodies().items()}


def parts(s):
    """How many boards the parts list has."""
    out = os.path.join(os.path.dirname(s.path), "out-" + os.path.basename(s.path))
    s.export(out)
    listed = json.loads(Path(out, "bodies.json").read_text())
    return len(listed["bodies"] if isinstance(listed, dict) else listed)


def drawn(s):
    """How many solids the drawing shows."""
    import Part
    from export import drawing_sources
    return sum(len(Part.getShape(o).Solids) for o in drawing_sources(s.doc))


def copied_row(ctx, name, ops):
    with model(ctx, name) as s, ctx.model(f"H872 {name}, copied"):
        s.sync(ops[:-1])
        before = volumes(s)
        s.sync(ops)
        boards = len(s.model.bodies())
        counts = (solids_freecad_shows(s), parts(s), drawn(s))
        ctx.check(f"H872 {name}: the file, the parts list and the drawing have the window's {boards} boards",
                  not went_in(s) and counts == (boards,) * 3, (went_in(s), boards, counts))
        s.sync(ops[:-1])
        ctx.check(f"H872 {name}: the copy undoes in one step", volumes(s) == before, (before, volumes(s)))


def loose(s, pairs):
    """The joints of `pairs` (shelf, side) that aren't right: where a shelf cuts into a side, or its dado isn't there."""
    shape = {b: s.model.world_shape(o) for b, o in s.model.bodies().items()}
    return [(shelf, side) for shelf, side in pairs
            if shape[shelf].common(shape[side]).Volume > 0.01 or shape[shelf].distToShape(shape[side])[0] > 0.001]


def copied_joints(ctx, name, ops):
    pairs = [(shelf + n, side + n) for n in ("", "2") for shelf in SHELVES for side in ("l", "r")]
    three_dados = 20 * 200 * 300 - 3 * 10 * 200 * 10
    with model(ctx, name) as s, ctx.model(f"H872 {name}, copied"), ctx.affects(*CASE, *NEW):
        s.sync(ops)
        for what, more in (("copied", []), ("its shelves moved", [move("up", SHELVES, 0, 0, 15)]),
                           ("a shelf of the copy moved", [move("up", SHELVES, 0, 0, 15), move("u2", ["b2"], 0, 0, 7)])):
            s.sync(ops + more)
            sides = {b: v for b, v in volumes(s).items() if b in ("l", "r", "l2", "r2")}
            wrong, shows = loose(s, pairs), solids_freecad_shows(s)
            ctx.check(f"H872 {name}, {what}: every dado is where its own shelf is, and there is no other",
                      not went_in(s) and not wrong and set(sides.values()) == {three_dados} and shows == 10, (went_in(s), wrong, sides, shows))
        s.sync(ops[:-1])
        ctx.check(f"H872 {name}: the copy undoes in one step", sorted(s.model.bodies()) == sorted(CASE) and not loose(s, pairs[:6]), volumes(s))


def old_file(ctx):
    """A file saved before H872: each copied board is a link to the Body of the whole row."""
    with model(ctx, "old file") as s, ctx.model("H872 a file with extra shelves, opened"):
        s.sync(ROWS["a row"])
        for link in s.doc.findObjects(Type="App::Link"):
            if (whole := getattr(link, "SSCopyOf", None)) is not None:
                link.SSCopyOf = None
                link.LinkTransform, link.LinkedObject = False, whole
        s.doc.recompute()
        before, path, window = solids_freecad_shows(s), s.path, volumes(s)
    with closing(Session(path)) as s:
        ctx.check("H872 a file with extra shelves loses them as it opens, and the window stays as it was",
                  before == 12 and solids_freecad_shows(s) == 6 and volumes(s) == window, (before, solids_freecad_shows(s), volumes(s)))


def real_bookshelf(ctx):
    """William's: mirrored sides with rounded edges and screw holes, a row of three shelves let in, and a back."""
    ops = json.loads(Path(__file__).resolve().parents[2].joinpath("tests/bookshelf/bookshelf-24-wide.json").read_text())["ops"]
    with model(ctx, "the real bookshelf") as s, ctx.model("H872 the real bookshelf, copied"):
        s.sync(ops)
        boards, groups = s.model.bodies(), list(s.model.assemblies())
        sides = [b for b in boards if boards[b].Label in ("Board 1", "Board 2")]
        shelves = [b for b in boards if boards[b].Label in ("Board 3", "Board 5", "Board 6")]
        ctx.check("H872 the real bookshelf has two sides and three shelves", (len(sides), len(shelves), len(boards)) == (2, 3, 6),
                  {b: o.Label for b, o in boards.items()})
        whole = list(boards)
        cp = copy("cp", whole, [b + "_c" for b in whole], 914.4, 0, 0, groups={g: g + "_c" for g in groups})
        pairs = [(a + n, b + n) for n in ("", "_c") for a in shelves for b in sides]
        with ctx.affects(*whole, *cp["new_ids"]):
            for what, more in (("copied", []), ("a shelf moved in each", [move("up", shelves, 0, 0, 12), move("u2", [shelves[1] + "_c"], 0, 0, -20)])):
                s.sync(ops + [cp, *more])
                wrong, shows = loose(s, pairs), solids_freecad_shows(s)
                ctx.check(f"H872 the real bookshelf, {what}: 12 boards in the file, each dado where its own shelf is",
                          not went_in(s) and not wrong and shows == 12, (went_in(s), wrong, shows))

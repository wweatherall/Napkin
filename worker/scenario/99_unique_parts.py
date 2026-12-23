"""T565: "Unique parts" in Properties: trims and subtracts, and several changes on one row."""
from contextlib import closing
from pathlib import Path

from scenario.context import face
from scenario.one_board_list import cuts, own, typed
from scenario.outside_edits import IDS, LINE, RAIL, board, edits, volumes
from session import Session

requires = ()


def run(ctx):
    trims(ctx)
    together(ctx)
    deeper(ctx)


def trims(ctx):
    """A trim and a subtract are listed on the board they cut, with no size."""
    peg = board("peg", 190, 15, size=(10, 60), thick=30)      # across rail2 alone (180 to 220)
    group = dict(kind="row", source="rail", members=IDS)
    for kind in ("trim", "subtract"):
        solid = dict(id="s", type="solid", kind=kind, inside=False, targets=["peg", "rail2"])
        cut = dict(solid, cutters=1, follow=True) if kind == "trim" else solid
        base = RAIL + [LINE] + [dict(o, plane=dict(o["plane"], origin=[190, 120, 15])) if o["type"] == "rect" else o for o in peg]
        with closing(Session(str(Path(ctx.TESTDIR) / f"unique-{kind}.FCStd"), fresh=True)) as s, ctx.model(f"unique parts: {kind}"), \
                ctx.affects("peg", *IDS):
            s.sync(base + [cut])
            bad = [r for r in s.status() if r["status"] != "ok"]
            listed = own(s, "rail", group)[0]
            ctx.check(f"a {kind} is listed on the board it cut, with no size", not bad and len(listed) == 1
                      and listed[0]["affected"] == ["rail2"] and listed[0]["fields"] == [] and listed[0]["show"]
                      and listed[0]["title"].startswith(kind.capitalize() + " on "), (bad, listed))


def together(ctx):
    """Several on one row: each its own line in order, and a size typed in one leaves the others."""
    group = dict(kind="row", source="rail", members=IDS)
    at = lambda shift: lambda x, y, z: [x + shift, y, z]
    two, three = edits("rail2", at(80)), edits("rail3", at(160))
    ops = RAIL + [LINE, dict(two["fillet"], id="e1", outside=True), dict(three["hole"], id="e2", outside=True),
                  dict(cuts("rail3", at(160))["cut"], id="e3", outside=True), dict(three["chamfer"], id="e4", outside=True)]
    with closing(Session(str(Path(ctx.TESTDIR) / "unique-together.FCStd"), fresh=True)) as s, ctx.model("unique parts: several"), \
            ctx.affects(*IDS):
        s.sync(ops)
        bad = [r for r in s.status() if r["status"] != "ok"]
        listed = own(s, "rail", group)[0]
        what = [(v["title"].split(" on ")[0], v["affected"][0]) for v in listed]
        ctx.check("each has its own line", not bad and sorted(what) == [("Chamfer", "rail3"), ("Cut", "rail3"), ("Fillet", "rail2"), ("Hole", "rail3")], (bad, what))
        name = lambda oid, bid, label, kind="board": dict(id=oid, type="rename", kind=kind, object_id=bid, label=label)
        s.sync(ops + [name("n1", "rail", "Rail", "component"), name("n2", "rail2", "Low rail")])
        named = sorted(v["title"] for v in own(s, "rail", group)[0])
        ctx.check("copies of one name are told apart by number, and a name of its own stays", named == [
            "Chamfer on Rail 3", "Cut on Rail 3", "Fillet on Low rail", "Hole on Rail 3"], named)
        s.sync(ops)
        was = volumes(s)
        hole = next(v for v in listed if v["title"].startswith("Hole"))
        s.sync(ops + [typed(hole, "diameter", "6 mm", "rail")])
        bad = [r for r in s.status() if r["status"] != "ok"]
        now, again = volumes(s), own(s, "rail", group)[0]
        ctx.check("typing one leaves the others", not bad and abs(now["rail2"] - was["rail2"]) < 1e-3 and now["rail3"] < was["rail3"]
                  and len(again) == 4, (bad, now, was))


def deeper(ctx):
    """The row in a group, picked by a board outside the row; and a cut typed so deep it would reach the next board."""
    ops = RAIL + [LINE] + board("post", 500, 20) + [
        dict(id="g", type="make_assembly", targets=["post", *IDS], new_id="a1"),
        dict(id="e", type="push_pull", target=dict(face=face("rail2", [-1, 0, 0], [180, 115, 26])), distance=-4, outside=True)]
    group = dict(kind="assembly", source="a1", members=["post", *IDS])
    with closing(Session(str(Path(ctx.TESTDIR) / "unique-deeper.FCStd"), fresh=True)) as s, ctx.model("unique parts: deeper"), \
            ctx.affects("post", *IDS):
        s.sync(ops)
        bad, was = [r for r in s.status() if r["status"] != "ok"], volumes(s)
        listed = own(s, "post", group)[0]
        ctx.check("a group holding a row lists it", not bad and len(listed) == 1 and listed[0]["affected"] == ["rail2"], (bad, listed))
        s.sync(ops + [typed(listed[0], "depth", "8 mm", "post")])
        bad, now = [r for r in s.status() if r["status"] != "ok"], volumes(s)
        ctx.check("typed with another board of the group clicked", not bad and abs(now["rail2"] - was["rail2"] + 4 * 30 * 12) < 1e-3
                  and all(abs(now[b] - was[b]) < 1e-3 for b in was if b != "rail2"), (bad, now, was))
        listed = own(s, "rail2")[0]
        s.sync(ops + [typed(listed[0], "depth", "200 mm", "rail2", "deep")])
        bad = [r for r in s.status() if r["status"] != "ok"]
        ctx.check("one that would take the board away or reach another is refused", len(bad) == 1
                  and all(abs(volumes(s)[b] - was[b]) < 1e-3 for b in was), (bad, volumes(s)))

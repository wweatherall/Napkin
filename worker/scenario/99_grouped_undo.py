"""H767: groups are history metadata, survive save/open, undo, branches and refusals. H873: a Trim by several pieces is
refused whole, even with more cuts than FreeCAD keeps undo steps for."""
from contextlib import closing

from journal_file import read_journal
from session import Session
from test_link import board_ops, fresh_model


def run(ctx):
    path = fresh_model(ctx.TESTDIR, "grouped-undo")
    base = board_ops(100, rid="gu_rect", bid="gu_board", origin=(9500, 0, 0))
    guides = [dict(id=f"gu_{i}", type="guide", point=[9500, i * 10, 0], direction=[1, 0, 0])
              for i in range(5)]
    groups = {op["id"]: guides[0]["id"] for op in guides}
    alternative = dict(id="gu_alt", type="guide", point=[9500, 90, 0], direction=[1, 0, 0])
    with closing(Session(path, fresh=True)) as s:
        s.sync(base + guides[:1])
        s.sync(base + guides, groups=groups)
        s.save()
        ctx.check("the embedded journal has the whole group, including the previously confirmed head",
                  read_journal(path)["tree"].get("groups") == groups)
    with closing(Session(path)) as s:
        ctx.check("the current path's group comes back", s.tree.get("groups") == groups)
        s.sync(base)
        s.sync(base + [alternative])
        s.save()
    with closing(Session(path)) as s:
        ctx.check("the undone group's branch comes back", s.tree.get("groups") == groups and
                  {n["id"] for n in s.tree["branches"]} == set(groups))
        s.sync(base + guides)
        ctx.check("restoring the kept branch preserves its group", s.tree.get("groups") == groups)
        # The first op of a group is refused, but its independent later ops succeed.
        refused = dict(id="gu_bad", type="hide", targets=["gu_missing"])
        survivors = [dict(guides[i], id=f"gu_survive_{i}") for i in range(2)]
        mixed = {op["id"]: refused["id"] for op in [refused, *survivors]}
        s.sync(base + [refused, *survivors], groups=mixed)
        ctx.check("the group head fails and independent members succeed",
                  [e["status"] for e in s.applied[-3:]] == ["failed", "ok", "ok"])
        s.save()
    with closing(Session(path)) as s:
        ctx.check("opening removes the refusal and keeps the survivors' group identity",
                  all(s.tree.get("groups", {}).get(op["id"]) == refused["id"] for op in survivors)
                  and refused["id"] not in s.tree.get("groups", {})
                  and [e["op"] for e in s.applied] == base + survivors)
        s.sync(base)
        ctx.check("undo of the surviving group preserves the preceding board", set(s.model.bodies()) == {"gu_board"})

    # Reload the still-saved earlier revision while a group is drawn on top.
    path = fresh_model(ctx.TESTDIR, "grouped-undo-reload")
    with closing(Session(path, fresh=True)) as s:
        s.sync(base)
        s.save()
        s.sync(base + guides, groups=groups)
        s.reload_outside()
        branch = {n["op"]["id"]: n["id"] for n in s.tree["branches"]}
        ctx.check("a reload keeps the displaced group on a branch",
                  all(s.tree["groups"].get(branch.get(op["id"])) == guides[0]["id"] for op in guides))

    # 22 pegs cut a post, then a back that only touches it is refused (test_bugs_we_met.py has the small cases).
    pegs = ["gu_p"] + [f"gu_p{i}" for i in range(2, 23)]
    def board(bid, origin, size, height):
        return [dict(id=f"r_{bid}", type="rect", plane=dict(normal=[0, 0, 1], origin=origin), size=size),
                dict(id=f"n_{bid}", type="new_board", target=dict(rect=f"r_{bid}"), distance=height, body=bid)]
    ops = (board("gu_post", [9500, 500, 0], [20, 20], 400) + board("gu_p", [9495, 505, 5], [10, 5], 5)
           + [dict(id="gu_row", type="move", targets=["gu_p"], vector=[0, 0, 15], copy=True, count=21, new_ids=pegs[1:])]
           + board("gu_back", [9500, 520, 0], [20, 10], 400))
    cuts = [dict(id=f"gu_c{i}", type="solid", kind="trim", targets=[by, "gu_post"], cutters=1, follow=True)
            for i, by in enumerate([*pegs, "gu_back"])]
    with closing(Session("")) as s:
        s.sync(ops)
        volume = lambda: round(s.model.world_shape(s.model.body("gu_post")).Volume, 2)
        before, objects = volume(), sorted(o.Name for o in s.doc.Objects)
        s.sync(ops + cuts, groups={c["id"]: "gu_c0" for c in cuts})
        ctx.check("a Trim past FreeCAD's undo steps is refused whole and leaves nothing",
                  {e["status"] for e in s.applied[len(ops):]} == {"failed"} and len(s.applied) == len(ops) + len(cuts)
                  and volume() == before and sorted(o.Name for o in s.doc.Objects) == objects)

"""H767: groups are history metadata, survive save/open, undo, branches and refusals."""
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

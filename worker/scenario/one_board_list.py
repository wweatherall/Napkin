"""Shared by the 99_unique_parts*.py scenarios. T565: Properties lists what was done to one board alone, under "Unique parts", for a row, a group and a mirrored pair,
and for the one board. A size typed there changes that board alone; a trim is listed with no size. (William, 2026-12-23.)"""
from contextlib import closing
from pathlib import Path

import FreeCAD as App

import object_properties as props
from scenario.context import face
from scenario.outside_edits import IDS, edits, volumes
from session import Session

X = 300
# each size typed: (field, what it's called, new value)
TYPED = {"fillet": ("radius", "3 mm"), "chamfer": ("size", "3 mm"), "uneven chamfer": ("size2", "6 mm"),
         "angled chamfer": ("size2", "40"), "profile": ("depth", "4 mm"), "stopped chamfer": ("size", "3 mm"),
         "stopped profile": ("size", "5 mm"), "hole": ("diameter", "6 mm"), "blind countersunk hole": ("depth", "7 mm"),
         "counterbored hole": ("cut_diameter", "9 mm")}


def cuts(bid, at):
    end = dict(face=face(bid, [0, 1, 0], at(120, 130, 26)))
    return {"cut": dict(type="push_pull", target=end, distance=-4), "pull": dict(type="push_pull", target=end, distance=4)}


def own(s, body, group=None):
    values = props.inspect(s.model, body, group)["summary"]["values"]
    return [v for v in values if v.get("group") == "Unique parts"], values


def undo_state(s):
    return list(s.doc.UndoNames), s.doc.UndoCount, [(o.Name, tuple(o.State)) for o in s.doc.Objects]


def typed(section, size, value, body, oid="pe"):
    edit = next(f for f in section["fields"] if f["key"].endswith("." + size))["edit"]
    return dict(id=oid, type="property_edit", body=body, object=edit["object"], property=edit["property"], value=value,
                mode="value", expected=edit["expected"])


def each_kind(ctx, kind, base, group):
    ids = group["members"]
    slug = kind.replace(" ", "-")
    with closing(Session(str(Path(ctx.TESTDIR) / f"unique-{slug}.FCStd"), fresh=True)) as s, ctx.model(f"unique parts: {kind}"):
        def sync(ops):
            with ctx.affects(*ids):
                s.sync(ops)
            return [(r["id"], r.get("message")) for r in s.status() if r["status"] != "ok"]
        bad = sync(base)
        ctx.check(f"{kind}: made, and nothing is listed", not bad and own(s, "rail", group)[0] == [], bad)
        plain = volumes(s)
        if kind == "mirrored pair":
            at = lambda x, y, z: [2 * X - x, y, z]
        else:
            first, copy = (s.model.board(s.model.body(b)).world_placement for b in ("rail", "rail2"))
            there = copy.multiply(first.inverse())
            at = lambda *p: [round(c, 9) for c in there.multVec(App.Vector(*p))]
        for name, edit in {**edits("rail2", at), **cuts("rail2", at)}.items():
            what = f"{name} on one board of a {kind}"
            op = dict(edit, id="e", outside=True)
            bad = sync(base + [op])
            was, state = volumes(s), undo_state(s)
            listed, values = own(s, "rail", group)
            ctx.check(f"{what}: looking changes nothing in FreeCAD", undo_state(s) == state)
            ctx.check(f"{what}: one line, lighting up one board", not bad and len(listed) == 1
                      and listed[0]["affected"] == ["rail2"] and len(listed[0]["show"]) >= 2, (bad, listed))
            if bad or len(listed) != 1:
                continue
            shape = s.model.world_shape(s.model.body("rail2")).BoundBox
            shape.enlarge(0.01)
            pulled = 4 if name in ("pull", "cut") else 0
            shape.enlarge(pulled)
            ctx.check(f"{what}: its lines are on that board", all(shape.isInside(App.Vector(*p)) for p in listed[0]["show"]),
                      (listed[0]["show"][:4], str(shape)))
            ctx.check(f"{what}: the shared sizes leave it out",
                      not any(v["title"] in ("Fillet", "Chamfer") or v["title"].endswith((" and cut", " and pull")) for v in values),
                      [v["title"] for v in values])
            ctx.check(f"{what}: on that board's own Properties, not on another's",
                      len(own(s, "rail2")[0]) == 1 and own(s, "rail")[0] == [])
            size, value = TYPED.get(name, ("depth" if kind != "mirrored pair" else "distance", "6 mm"))
            change = typed(listed[0], size, value, "rail")
            bad = sync(base + [op, change])
            now = volumes(s)
            others = {b: now[b] - was[b] for b in ids if b != "rail2" and abs(now[b] - was[b]) > 1e-3}
            ctx.check(f"{what}: a typed size changes that board alone", not bad and not others
                      and abs(now["rail2"] - was["rail2"]) > 0.05, (bad, others, now["rail2"] - was["rail2"]))
            if bad:
                continue
            again = own(s, "rail", group)[0]
            shown = next(f["value"] for f in again[0]["fields"] if f["key"].endswith("." + size)) if again else None
            ctx.check(f"{what}: and the list shows it", len(again) == 1 and abs(shown - float(value.split()[0])) < 1e-6, again)
            direct = {"fillet": "radius", "chamfer": "size", "hole": "diameter"}.get(name)
            if direct:
                sync(base + [dict(op, **{direct: float(value.split()[0])})])
                ctx.check(f"{what}: as if made at that size", abs(volumes(s)["rail2"] - now["rail2"]) < 1e-3)
                sync(base + [op, change])
            sync(base + [op])
            ctx.check(f"{what}: undo", abs(volumes(s)["rail2"] - was["rail2"]) < 1e-3)
            for why, broken in (("too big", dict(change, value="500 mm")), ("zero", dict(change, value="0 mm")),
                                ("a stale size", dict(change, expected=dict(value="1.25 mm", expression=""))),
                                ("a formula", dict(change, mode="expression"))):
                if name != "fillet" and why == "too big" or name in ("cut", "pull") and why == "a formula":
                    continue
                refused = sync(base + [op, broken])
                ctx.check(f"{what}: {why} is refused, and nothing changes", len(refused) == 1
                          and all(abs(volumes(s)[b] - was[b]) < 1e-3 for b in ids), refused)

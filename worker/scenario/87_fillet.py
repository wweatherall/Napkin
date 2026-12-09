"""Fillet (T108, I94, H310): a `fillet` op rounds edges named by geometry ({body, a, b}) with one PartDesign::Fillet
in the board's Body, found again from their points at every rebuild (A03).

A 600 x 400 x 18 plank's four top edges at 5 mm lose 4 x (25 - 25pi/4) x each edge's length, within 0.1 mm^3 per
mm (the corners, where two roundings meet, are the only difference); 30 mm on an 18 mm board is refused, saying
why, and leaves nothing behind; a hole made before the fillet changes FreeCAD's edge numbers but not the edges
found; a linked copy's edge rounds the shared definition (every copy follows); a circle board's curved top edge,
sent as one short piece of it, rounds the whole circle."""
import math
from scenario.context import face, ok, only

requires = ()

X, Y = 3000.0, 3000.0           # away from the fixture
PLANK = [{"id": "fil_r", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [X, Y, 0]}, "size": [600, 400]},
         {"id": "fil_p", "type": "new_board", "target": {"rect": "fil_r"}, "distance": 18, "body": "fil"}]
TOP = [((X, Y, 18), (X + 600, Y, 18)), ((X + 600, Y, 18), (X + 600, Y + 400, 18)),
       ((X, Y + 400, 18), (X + 600, Y + 400, 18)), ((X, Y, 18), (X, Y + 400, 18))]
TOP_LENGTH = 2 * 600 + 2 * 400


def edge(body, a, b, shift=(0, 0, 0)):
    return {"body": body, "a": [a[i] + shift[i] for i in range(3)], "b": [b[i] + shift[i] for i in range(3)]}


def fillet(oid, targets, radius):
    return {"id": oid, "type": "fillet", "targets": targets, "radius": radius}


def drop(r, length):
    return (r * r - math.pi * r * r / 4) * length


def _fillets(model, bid):
    dfn = model.definition(model.body(bid))
    return [o for o in dfn.Group if o.TypeId == "PartDesign::Fillet"]


def run(ctx):
    FIX = ctx.FIX
    top = [edge("fil", a, b) for a, b in TOP]

    def rounded(st, a, b):
        m = ctx.S.model
        fs = _fillets(m, "fil")
        lost = a["boards"].get("fil", {}).get("vol", 600 * 400 * 18.0) if "fil" in a["boards"] else 600 * 400 * 18.0
        lost -= b["boards"]["fil"]["vol"]
        want = drop(5, TOP_LENGTH)
        return [ok(st, 3), only(a, b, {"fil"}),
                ("one PartDesign::Fillet in the board's Body, the tip, 5 mm, four edges",
                 len(fs) == 1 and m.body("fil").Tip == fs[0] and abs(fs[0].Radius.Value - 5) < 1e-9
                 and len(fs[0].Base[1]) == 4, [(f.Name, f.Radius, f.Base) for f in fs]),
                ("volume drops by 4 x (25 - 25pi/4) x length, within 0.1 mm^3 per mm",
                 abs(lost - want) <= 0.1 * TOP_LENGTH, (round(lost, 2), round(want, 2))),
                ("the box is unchanged", b["boards"]["fil"]["box"] == (X, Y, 0, X + 600, Y + 400, 18),
                 b["boards"]["fil"]["box"])]
    ctx.step("fillet: four top edges of a plank at 5 mm", FIX + PLANK + [fillet("fil_f", top, 5)], rounded)

    # The window's points come from a float mesh: a few microns off still finds the edge.
    noisy = [edge("fil", a, b, (0.003, -0.002, 0.001)) for a, b in TOP]
    ctx.step("fillet: points a few microns off the edge still find it", FIX + PLANK + [fillet("fil_f", noisy, 5)],
             rounded)

    def refused(st, a, b):
        e = st[-1]
        return [("refused", e["status"] == "failed", e),
                ("saying why: the 18 mm face beside the edges", "18 mm across" in e.get("message", "")
                 and "30 mm" in e.get("message", ""), e.get("message")),
                ("about the board", e.get("about") == ["fil"], e.get("about")),
                ("nothing left behind", not _fillets(ctx.S.model, "fil"), _fillets(ctx.S.model, "fil"))]
    ctx.step("fillet: 30 mm on an 18 mm board is refused, saying why", FIX + PLANK + [fillet("fil_f", top, 30)], refused)

    def together(st, a, b):
        e = st[-1]
        return [("refused", e["status"] == "failed", e),
                ("saying the roundings run into each other", "run into each other" in e.get("message", ""),
                 e.get("message"))]
    sides = [edge("fil", (X, Y, 0), (X + 600, Y, 0)), edge("fil", (X, Y, 18), (X + 600, Y, 18))]
    ctx.step("fillet: two edges of an 18 mm face at 10 mm each run into each other",
             FIX + PLANK + [fillet("fil_f", sides, 10)], together)

    # All twelve edges: three roundings meet at each corner, where FreeCAD makes edges whose curve Python can't name;
    # the window's mesh export must still read them (William, 2026-12-06: the draft stayed, "undefined curve type").
    box = [(a, b) for a, b in [((X, Y, z), (X + 600, Y, z)) for z in (0, 18)] + [((X, Y + 400, z), (X + 600, Y + 400, z)) for z in (0, 18)]
           + [((X, Y, z), (X, Y + 400, z)) for z in (0, 18)] + [((X + 600, Y, z), (X + 600, Y + 400, z)) for z in (0, 18)]
           + [((x, y, 0), (x, y, 18)) for x in (X, X + 600) for y in (Y, Y + 400)]]

    def all_edges(st, a, b):
        import os
        try:
            entries, _ = ctx.S.export(os.path.join(ctx.TESTDIR, "fillet-all-edges"))
            err = None
        except Exception as e:  # noqa: BLE001
            entries, err = [], repr(e)
        entry = next((e for e in entries if e.get("id") == "fil"), None)
        mesh = entry.get("mesh") if entry else None
        wb = entry.get("world_bbox") if entry else None
        want_wb = [X, Y, 0.0, X + 600, Y + 400, 18.0]
        return [ok(st, 3), ("the window's export reads the corners' edges", err is None and bool(mesh), err or mesh),
                ("the world box matches the plank within 0.01 mm",
                 bool(wb) and all(abs(a - b) <= 0.01 for a, b in zip(wb, want_wb)), wb)]
    ctx.step("fillet: all twelve edges at 5 mm export for the window", FIX + PLANK + [fillet("fil_f", [edge("fil", a, b) for a, b in box], 5)],
             all_edges)

    ctx.step("fillet: an edge that isn't there is refused", FIX + PLANK + [fillet("fil_f", [edge(
        "fil", (X + 50, Y + 50, 18), (X + 70, Y + 50, 18))], 5)], lambda st, a, b: [
        ("refused", st[-1]["status"] == "failed" and "isn't on" in st[-1].get("message", ""), st[-1])])

    # Edges are found by their points: a hole made first renumbers FreeCAD's edges, not the ones found.
    hole = [{"id": "fil_hr", "type": "rect", "size": [50, 50],
             "plane": {"on": face("fil", [0, 0, 1], [X + 200, Y + 200, 18])}},
            {"id": "fil_hp", "type": "push_pull", "target": {"rect": "fil_hr"}, "distance": -18, "through": True}]

    def holed(st, a, b):
        fs = _fillets(ctx.S.model, "fil")
        lost = 600 * 400 * 18.0 - 50 * 50 * 18.0 - b["boards"]["fil"]["vol"]
        return [ok(st, 5), ("one fillet, four edges", len(fs) == 1 and len(fs[0].Base[1]) == 4,
                            [(f.Name, f.Base) for f in fs]),
                ("the same volume drop as without the hole", abs(lost - drop(5, TOP_LENGTH)) <= 0.1 * TOP_LENGTH,
                 round(lost, 2))]
    ctx.step("fillet: edges found by geometry after a hole renumbers them",
             FIX + PLANK + hole + [fillet("fil_f", top, 5)], holed)

    # A linked copy's edge rounds the definition: both boards lose the same volume.
    copy = PLANK + [{"id": "fil_c", "type": "move", "targets": ["fil"], "vector": [0, 600, 0], "copy": True,
                     "new_ids": ["fil_copy"]}]
    one = TOP[0]

    def linked(st, a, b):
        want = 600 * 400 * 18.0 - drop(5, 600)
        return [ok(st, 4),
                ("the copy rounds", abs(b["boards"]["fil_copy"]["vol"] - want) < 1, b["boards"]["fil_copy"]["vol"]),
                ("the original follows", abs(b["boards"]["fil"]["vol"] - want) < 1, b["boards"]["fil"]["vol"]),
                ("one fillet in the shared definition", len(_fillets(ctx.S.model, "fil_copy")) == 1,
                 _fillets(ctx.S.model, "fil_copy"))]
    ctx.step("fillet: a linked copy's edge rounds every copy", FIX + copy + [
        fillet("fil_f", [edge("fil_copy", one[0], one[1], (0, 600, 0))], 5)], linked, affects={"fil"})

    # A curved edge arrives as many short pieces; one of them finds the whole circle.
    R, r = 100.0, 4.0
    circle = [{"id": "fil_cr", "type": "circle", "plane": {"normal": [0, 0, 1], "origin": [X, Y - 500, 0]}, "radius": R},
              {"id": "fil_cp", "type": "new_board", "target": {"rect": "fil_cr"}, "distance": 18, "body": "fil_disc"}]
    t0, t1 = 0.3, 0.35
    piece = edge("fil_disc", (X + R * math.cos(t0), Y - 500 + R * math.sin(t0), 18),
                 (X + R * math.cos(t1), Y - 500 + R * math.sin(t1), 18))

    def disc(st, a, b):
        import os
        # Pappus: the corner's cross-section r^2(1 - pi/4) swept round at its centroid, (10 - 3pi) / (12 - 3pi) r in
        centroid = R - (10 - 3 * math.pi) / (12 - 3 * math.pi) * r
        want = math.pi * R * R * 18 - 2 * math.pi * centroid * drop(r, 1)
        entries, _ = ctx.S.export(os.path.join(ctx.TESTDIR, "fillet-disc"))
        wb = next((e.get("world_bbox") for e in entries if e.get("id") == "fil_disc"), None)
        want_wb = [X - R, Y - 500 - R, 0.0, X + R, Y - 500 + R, 18.0]
        return [ok(st, 3), ("the whole circle rounds (Pappus)", abs(b["boards"]["fil_disc"]["vol"] - want) < 1,
                            (b["boards"]["fil_disc"]["vol"], round(want, 2))),
                ("the circle's world box has no control-polygon bloat",
                 bool(wb) and all(abs(a - b) <= 0.01 for a, b in zip(wb, want_wb)), wb)]
    ctx.step("fillet: a circle board's top edge from one short piece of it", FIX + circle + [
        fillet("fil_f", [piece], r)], disc)

    # Other actions meet a filleted board: delete, mirror, a later cut, make unique.
    done = PLANK + [fillet("fil_f", top, 5)]
    rounded_vol = 600 * 400 * 18.0 - drop(5, TOP_LENGTH)
    ctx.step("fillet: a filleted board deletes whole", FIX + done + [
        {"id": "fil_d", "type": "delete", "targets": ["fil"]}], lambda st, a, b: [
        ok(st, 4), ("gone", "fil" not in b["boards"], sorted(b["boards"])),
        ("no fillet left behind", not [o for o in ctx.S.doc.Objects if o.TypeId == "PartDesign::Fillet"
                                       and getattr(o, "SSOp", "") == "fil_f"], "")])
    ctx.step("fillet: a mirror of a filleted board is rounded too", FIX + done + [
        {"id": "fil_m", "type": "mirror", "targets": ["fil"], "new_ids": ["fil_mirror"], "group": "fil_pair",
         "plane": {"point": [X - 100, 0, 0], "normal": [1, 0, 0]}}], lambda st, a, b: [
        ok(st, 4), ("the same volume as the rounded board", abs(b["boards"]["fil_mirror"]["vol"] - b["boards"]["fil"]["vol"]) < 0.01
                    and b["boards"]["fil"]["vol"] < 600 * 400 * 18.0 - 10000,
                    (b["boards"]["fil_mirror"]["vol"], b["boards"]["fil"]["vol"]))])
    cut = [{"id": "fil_cr2", "type": "rect", "size": [50, 50],
            "plane": {"on": face("fil", [0, 0, 1], [X + 200, Y + 200, 18])}},
           {"id": "fil_cp2", "type": "push_pull", "target": {"rect": "fil_cr2"}, "distance": -6}]
    ctx.step("fillet: a pocket cut after the fillet", FIX + done + cut, lambda st, a, b: [
        ok(st, 5), ("rounded and pocketed", abs(b["boards"]["fil"]["vol"] - (rounded_vol - 50 * 50 * 6)) <= 0.1 * TOP_LENGTH,
                    b["boards"]["fil"]["vol"]),
        ("the fillet stays the tip, after the pocket (H394)", ctx.S.model.body("fil").Tip.TypeId == "PartDesign::Fillet"
         and any(o.TypeId == "PartDesign::Pocket" for o in ctx.S.model.body("fil").Tip.OutListRecursive), ctx.S.model.body("fil").Tip.TypeId)])
    unique = copy + [fillet("fil_f", [edge("fil_copy", one[0], one[1], (0, 600, 0))], 5),
                     {"id": "fil_u", "type": "make_unique", "targets": ["fil_copy"]}]
    ctx.step("fillet: a filleted copy made unique keeps its rounding", FIX + unique, lambda st, a, b: [
        ok(st, 5), ("still rounded", abs(b["boards"]["fil_copy"]["vol"] - (600 * 400 * 18.0 - drop(5, 600))) < 1,
                    b["boards"]["fil_copy"]["vol"])], affects={"fil"})

"""T82 stage 1: saved segments, closed polygon profiles, native solids and undo/reopen."""
from session import Session
from scenario.context import face, ok, only, snap

requires = ()


def run(ctx):
    def lines(points, on=None, normal=(0, 0, 1)):
        out = []
        for i, (a, b) in enumerate(zip(points, points[1:])):
            plane = {"on": face(on, normal, a)} if on else {"origin": a, "normal": list(normal)}
            op = dict(id="line%d" % i, type="line", plane=plane, end=b)
            if i == len(points) - 2 and points[0] == points[-1]: op["outline"] = points[:-1]
            out.append(op)
        return out

    triangle = [[800, 0, 0], [900, 0, 0], [800, 60, 0], [800, 0, 0]]
    drawing = lines(triangle)
    ctx.step("lines preserve drawings without solids", ctx.FIX + drawing, lambda st, a, b: [ok(st, 3),
        ("no solid changed", a == b, ""),
        ("each line is an editable constrained sketch", len([o for o in ctx.S.doc.Objects if getattr(o, "SSLineId", "")]) == 3 and all(o.FullyConstrained for o in ctx.S.doc.Objects if getattr(o, "SSLineId", "")), ""),
        ("closed outline has exact triangular area", abs(ctx.S.model.rect_obj("line2").Shape.Area - 3000) < 1e-6, "")])
    def push(distance, body=None):
        op = dict(id="linepush", type="new_board" if body else "push_pull", target={"rect": "line2"}, distance=distance)
        if body: op["body"] = body
        return op
    solid = drawing + [push(20, "triangle")]
    ctx.step("closed lines push into a board", ctx.FIX + solid, lambda st, a, b: [ok(st, 4), only(a, b, {"triangle"}),
        ("triangular prism exact volume", abs(b["boards"].get("triangle", {}).get("vol", 0) - 60000) < 0.02, b["boards"].get("triangle"))])
    on_face = lines([[50, 150, 18], [150, 150, 18], [50, 210, 18], [50, 150, 18]], "bottom")
    for distance in (-5, 10):
        ctx.step("closed lines on face push %s" % distance, ctx.FIX + on_face + [push(distance)], lambda st, a, b, d=distance: [ok(st, 4), only(a, b, {"bottom"}),
            ("triangle alone changes volume", abs(b["boards"]["bottom"]["vol"] - a["boards"]["bottom"]["vol"] - 3000 * d) < 0.02, "")])
    vertical = lines([[18, 160, 200], [18, 200, 200], [18, 160, 240], [18, 160, 200]], "left", (1, 0, 0))
    ctx.step("closed lines on vertical mirrored face", ctx.FIX + vertical + [push(-5)], lambda st, a, b: [ok(st, 4),
        ("source and mirror both lose triangular pocket", all(abs(a["boards"][k]["vol"] - b["boards"][k]["vol"] - 4000) < 0.02 for k in ("left", "right")), "")],
        affects={"right"})
    for end in ([800, 0, 0], [800, 0, 1]):
        ctx.step("invalid line endpoint rejected atomically %s" % end, ctx.FIX + [dict(id="badline", type="line", plane={"origin": [800, 0, 0], "normal": [0, 0, 1]}, end=end)], lambda st, a, b: [
            ("rejected", st[-1]["status"] == "failed", st[-1]), ("solids unchanged", a == b, ""),
            ("no rejected drawing remains", not any(getattr(o, "SSLineId", "") == "badline" for o in ctx.S.doc.Objects), "")])
    ctx.S.sync(ctx.FIX + solid)
    live = snap(ctx.S)
    ctx.S.sync(ctx.FIX + drawing)
    ctx.check("line undo push leaves loose profile", ctx.S.model.rect_obj("line2") is not None and "triangle" not in ctx.S.model.bodies())
    ctx.S.sync(ctx.FIX + solid)
    ctx.check("line redo restores solid", snap(ctx.S) == live)
    fresh = Session(None)
    try:
        fresh.sync(ctx.FIX + solid)
        ctx.check("line live equals fresh build", snap(fresh) == live)
    finally: fresh.close()
    ctx.S.save()
    path = ctx.S.path
    ctx.S.close()
    ctx.S = Session(path)
    ctx.check("line reopen preserves solid with no leftover loose lines",
              snap(ctx.S) == live
              and not [o for o in ctx.S.doc.Objects if getattr(o, "SSLineId", "")]
              and not any(o.TypeId == "Part::Feature" and getattr(o, "SSRole", "") == "line-profile" for o in ctx.S.doc.Objects))
    # Move + hide + reopen still leaves no loose lines in FreeCAD (T573, H804)
    moved_hidden = solid + [
        dict(id="tri_mv", type="move", targets=["triangle"], vector=[120, 40, 0]),
        dict(id="tri_hd", type="hide", targets=["triangle"], hidden=True),
    ]
    ctx.S.sync(ctx.FIX + moved_hidden)
    mh_live = snap(ctx.S)
    ctx.S.save()
    path = ctx.S.path
    ctx.S.close()
    ctx.S = Session(path)
    ctx.check("moved and hidden line-drawn board reopens with no loose lines",
              snap(ctx.S) == mh_live and not [o for o in ctx.S.doc.Objects if getattr(o, "SSLineId", "")])
    # Shared line between two adjacent triangles stays until the second shape is also pulled
    shared_draw = [
        dict(id="sh_mid", type="line", plane={"origin": [800, 0, 0], "normal": [0, 0, 1]}, end=[900, 0, 0]),
        dict(id="sh_a1", type="line", plane={"origin": [900, 0, 0], "normal": [0, 0, 1]}, end=[850, 80, 0]),
        dict(id="sh_a2", type="line", plane={"origin": [850, 80, 0], "normal": [0, 0, 1]}, end=[800, 0, 0],
             outline=[[800, 0, 0], [900, 0, 0], [850, 80, 0]]),
        dict(id="sh_b1", type="line", plane={"origin": [900, 0, 0], "normal": [0, 0, 1]}, end=[850, -80, 0]),
        dict(id="sh_b2", type="line", plane={"origin": [850, -80, 0], "normal": [0, 0, 1]}, end=[800, 0, 0]),
    ]
    sh_pull1 = dict(id="sh_p1", type="new_board", target={"rect": "sh_a2"}, distance=20, body="sh_t1")
    sh_pull2 = dict(id="sh_p2", type="new_board",
                    target={"region": {"outline": [[800, 0, 0], [900, 0, 0], [850, -80, 0]], "holes": [],
                                       "normal": [0, 0, 1], "lines": ["sh_mid", "sh_b1", "sh_b2"]}},
                    distance=20, body="sh_t2")
    ctx.S.sync(ctx.FIX + shared_draw + [sh_pull1])
    kept = {getattr(o, "SSLineId", "") for o in ctx.S.doc.Objects if getattr(o, "SSLineId", "")}
    ctx.check("shared line stays in FreeCAD while adjacent shape uses it", kept == {"sh_mid", "sh_b1", "sh_b2"}, kept)
    ctx.S.sync(ctx.FIX + shared_draw + [sh_pull1, sh_pull2])
    kept2 = {getattr(o, "SSLineId", "") for o in ctx.S.doc.Objects if getattr(o, "SSLineId", "")}
    ctx.check("pulling second adjacent shape retires shared line too", kept2 == set(), kept2)
    ctx.S.sync(ctx.FIX + shared_draw + [sh_pull1])
    kept_u = {getattr(o, "SSLineId", "") for o in ctx.S.doc.Objects if getattr(o, "SSLineId", "")}
    ctx.check("undoing second pull restores shared line and second shape in FreeCAD", kept_u == {"sh_mid", "sh_b1", "sh_b2"}, kept_u)
    ctx.S.sync(ctx.FIX + drawing)
    ctx.S.save()
    path = ctx.S.path
    ctx.S.close()
    ctx.S = Session(path)
    ctx.check("loose line-only work reopens without adding a solid", "triangle" not in ctx.S.model.bodies() and ctx.S.model.rect_obj("line2") is not None and len([o for o in ctx.S.doc.Objects if getattr(o, "SSLineId", "")]) == 3)
    # Old model check (H804): a pre-H804 file saved with leftover loose lines beside its board opens unchanged
    ctx.S.sync(ctx.FIX + solid)
    old_snap = snap(ctx.S)
    ctx.S.model.op_line(dict(id="legacy_leftover", type="line", plane={"origin": [800, 0, 0], "normal": [0, 0, 1]}, end=[900, 0, 0]))
    ctx.S.save()
    path = ctx.S.path
    ctx.S.close()
    ctx.S = Session(path)
    ctx.check("old model with leftover lines opens with identical boards", snap(ctx.S) == old_snap)
    ctx.S.sync(ctx.FIX)
    ctx.check("line undo all restores fixture", snap(ctx.S) == ctx.S0)

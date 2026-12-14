"""H503: Delete and Make Unique on the first, a middle and the last copy of both polar rows (PartDesign::PolarPattern
and a Draft polar Link array): every other board stays where it was, none appears, undo gives the row back and a
reopened file agrees. Then a PolarPattern with a slot missing: Number, Angle and a whole-row move."""
from pathlib import Path

from scenario.context import diff, ok, on_rect, reopened_snapshot, snap
from session import Session

requires = ()

IDS = ["p1", "p2", "p3", "p4"]
BOARD = [dict(id="p-rect", type="rect", plane=dict(normal=[0, 0, 1], origin=[200, 0, 0]), size=[40, 20]),
         dict(id="p-pull", type="new_board", target=dict(rect="p-rect"), distance=12, body="p1")]
COMPONENT = BOARD + [dict(id="p-comp", type="make_component", body="p1", name="Spoke")]


def turned(angle=90, count=3, divide=True, targets=("p1",), new_ids=IDS[1:], **extra):
    return [dict(id="ring", type="rotate", targets=list(targets), centre=[0, 0, 0], axis=[0, 0, 1], angle=angle,
                 copy=True, count=count, divide=divide, new_ids=list(new_ids), **extra)]


ROWS = {"PolarPattern": (BOARD + turned(), "polar"),
        "PolarPattern round a circle": (BOARD + turned(angle=360, count=4), "polar"),
        "Draft polar": (COMPONENT + turned(), "polar_link")}
# A board pulled off another: the two copy together, as stations of two parts.
PAIR = BOARD + [dict(id="q-rect", type="rect", size=[10, 8],
                     plane={"on": dict(body="p1", normal=[0, 0, 1], point=[210, 5, 12])}),
                dict(id="q-pull", type="new_board", target=dict(rect="q-rect"), distance=10, body="q1", group="g1")] \
    + turned(targets=("p1", "q1"), new_ids=[*IDS[1:], "q2", "q3", "q4"], groups=dict(g1=["g2", "g3", "g4"]))


def run(ctx):
    check = ctx.check

    def edited(s, name, ops, edits, gone=()):
        """Apply `edits` to the row `ops` made: the rest stays put, undo and reopening agree."""
        row = snap(s)
        s.sync(ops + edits)
        now = snap(s)
        check(f"{name}: accepted", *ok(s.status(), len(edits))[1:])
        want = {b: v["box"] for b, v in row["boards"].items() if b not in gone}
        got = {b: v["box"] for b, v in now["boards"].items()}
        check(f"{name}: the other boards stay, and none appears", got == want, (got, want))
        reopened, _ = reopened_snapshot(s, ctx.TESTDIR)
        check(f"{name}: a reopened file agrees", reopened == now, diff(now, reopened))
        how, _ = s.sync(ops)
        check(f"{name}: undo gives the row back", snap(s) == row and how != "rebuilt", (how, diff(row, snap(s))))

    for n, (label, (ops, kind)) in enumerate(ROWS.items()):
        s = Session(str(Path(ctx.S.path).with_name(f"polar-rows-{n}.FCStd")), fresh=True)
        try:
            with ctx.model(f"polar rows: {label}"):
                s.sync(ops)
                arr = s.model.arrays_of(s.model.body("p1"))[0]
                check(f"{label}: made", arr.SSArrayKind == kind and len(s.model.bodies()) == 4, arr.SSArrayKind)
                for where, bid in (("first", "p1"), ("middle", "p3"), ("last", "p4")):
                    edited(s, f"{label}: delete the {where} copy", ops, [dict(id="d", type="delete", targets=[bid])], [bid])
                    edited(s, f"{label}: make the {where} copy unique", ops, [dict(id="u", type="make_unique", targets=[bid])])
                edited(s, f"{label}: make every copy unique at once", ops, [dict(id="u", type="make_unique", targets=IDS)])
                edited(s, f"{label}: make a middle copy unique, then delete the first", ops,
                       [dict(id="u", type="make_unique", targets=["p2"]), dict(id="d", type="delete", targets=["p1"])], ["p1"])
        finally:
            s.close()

    s = Session(str(Path(ctx.S.path).with_name("polar-rows-pair.FCStd")), fresh=True)
    try:
        with ctx.model("polar rows: two-board component"):
            s.sync(PAIR)
            edited(s, "two-board polar row: delete one board of the first station", PAIR,
                   [dict(id="d", type="delete", targets=["p1"])], ["p1"])
            with ctx.affects("q1", "q2", "q3", "q4"):     # links of their own now, each in its place
                edited(s, "two-board polar row: make one board of each station unique", PAIR,
                       [dict(id="u", type="make_unique", targets=IDS)])
    finally:
        s.close()

    # A PolarPattern with a slot missing is still a row.
    s = Session(str(Path(ctx.S.path).with_name("polar-rows-gap.FCStd")), fresh=True)
    try:
        with ctx.model("polar rows: a slot missing"):
            gap = ROWS["PolarPattern"][0] + [dict(id="d", type="delete", targets=["p2"])]
            s.sync(gap)
            arr = s.model.arrays_of(s.model.body("p1"))[0]

            def angles():
                return {m.BodyId: round(s.model.polar_slot_angle(arr, m.slot_idx), 6) for m in s.model.draft_row_members(arr)}

            check("a slot missing: FreeCAD's own Spacing, one wider gap",
                  (arr.Mode, arr.Occurrences, round(arr.Offset.Value, 6), [round(g, 6) for g in arr.Spacings])
                  == ("Spacing", 3, 30.0, [60.0, -1.0]), (arr.Mode, arr.Occurrences, arr.Offset, arr.Spacings))
            with ctx.affects("p5"):
                s.sync(gap + [dict(id="n", type="array_number", body="p1", row="ring", number=4, new_ids=["p5"])])
            check("a slot missing: Number 4 adds one after the last",
                  angles() == {"p1": 0, "p3": 60, "p4": 90, "p5": 120}, (angles(), s.status()[-1]))
            with ctx.affects("p3", "p4"):
                s.sync(gap + [dict(id="a", type="property_edit", body="p1", object=arr.Name, property="Angle",
                                   value="120", mode="value")])
            check("a slot missing: Angle 120 spreads the copies and keeps the gap",
                  angles() == {"p1": 0, "p3": 80, "p4": 120}, (angles(), s.status()[-1]))
            with ctx.affects("p3", "p4"):
                s.sync(gap + [dict(id="m", type="move", targets=["p1"], vector=[0, 0, 100])])
            boxes = {b: v["box"][2] for b, v in snap(s)["boards"].items()}
            check("a slot missing: the whole row moves", boxes == {"p1": 100, "p3": 100, "p4": 100}, boxes)

            circle = ROWS["PolarPattern round a circle"][0]
            s.sync(circle + [dict(id="d", type="delete", targets=["p2"]),
                             dict(id="n", type="array_number", body="p1", row="ring", number=4, new_ids=["p5"])])
            arr = s.model.arrays_of(s.model.body("p1"))[0]
            check("a circle with a slot missing: Number fills the empty slot, not the first board's",
                  angles() == {"p1": 0, "p5": 90, "p3": 180, "p4": 270}, (angles(), s.status()[-1]))
            s.sync(circle + [dict(id="u", type="make_unique", targets=["p2"]),
                             dict(id="n", type="array_number", body="p1", row="ring", number=5, new_ids=["p5"])])
            last = s.status()[-1]
            check("a full circle refuses another copy and says why",
                  last["status"] != "ok" and "no room on the circle" in last.get("message", "") and "p5" not in s.model.bodies(), last)
    finally:
        s.close()

    # H556 (T355): PolarPattern detach links to a live single-board definition, keeps world placement,
    # outside edits and live source relationship across save/reopen, and undoes cleanly.
    s = Session(str(Path(ctx.S.path).with_name("polar-rows-detach.FCStd")), fresh=True)
    try:
        with ctx.model("polar rows: PolarPattern detach (H556)"):
            cases = [
                ("90deg", ROWS["PolarPattern"][0], (("first copy", "p2"), ("middle", "p3"), ("last", "p4"))),
                ("360deg", ROWS["PolarPattern round a circle"][0], (("middle", "p3"),)),
            ]
            for row_tag, base_row, slots in cases:
                for where, bid in slots:
                    for with_cut in (False, True):
                        tag = f"{row_tag} detach {where} ({bid}, {'with outside cut' if with_cut else 'plain'})"
                        s.sync(base_row)
                        base_ops = list(base_row)
                        if with_cut:
                            bb = s.model.board(bid).world_shape().BoundBox
                            cx, cy = (bb.XMin + bb.XMax) / 2, (bb.YMin + bb.YMax) / 2
                            base_ops += [on_rect("det_r", bid, [0, 0, 1], [cx, cy, 12], [6, 6]),
                                         dict(id="det_cut", type="push_pull", target=dict(rect="det_r"),
                                              distance=-5, outside=True)]
                            s.sync(base_ops)
                        before = snap(s)
                        pl_before = {b: s.model.body(b).Placement for b in IDS}

                        s.sync(base_ops + [dict(id="det", type="detach", targets=[bid])])
                        now = snap(s)
                        pl_now = {b: s.model.body(b).Placement for b in IDS}
                        det_ref = s.model.board(bid)
                        check(f"{tag}: accepted", *ok(s.status(), 1)[1:])
                        check(f"{tag}: links to live single-board definition",
                              det_ref.is_link and det_ref.definition.SSRole == "definition"
                              and not det_ref.definition.AllowCompound,
                              (det_ref.kind, det_ref.definition.SSRole, det_ref.definition.AllowCompound))
                        geom = lambda snap_d: {b: {k: v for k, v in d.items() if k != "shown"}
                                               for b, d in snap_d["boards"].items()}
                        check(f"{tag}: all placements and volumes unchanged, no new IDs",
                              geom(now) == geom(before) and pl_now == pl_before, diff(before, now))
                        reopened, _ = reopened_snapshot(s, ctx.TESTDIR)
                        check(f"{tag}: reopened file agrees", reopened == now, diff(now, reopened))

                        src_bid = "p2" if bid == "p1" else "p1"
                        src_bb = s.model.board(src_bid).world_shape().BoundBox
                        src_pt = [(src_bb.XMin + src_bb.XMax) / 2, (src_bb.YMin + src_bb.YMax) / 2, 12]
                        src_edit = dict(id="src_pull", type="push_pull",
                                        target=dict(face=dict(body=src_bid, normal=[0, 0, 1], point=src_pt)),
                                        distance=4)
                        with ctx.affects(*[b for b in IDS if b != src_bid]):
                            s.sync(base_ops + [dict(id="det", type="detach", targets=[bid]), src_edit])
                        after_src = snap(s)
                        check(f"{tag}: source edit reaches detached board",
                              abs((after_src["boards"][bid]["vol"] - now["boards"][bid]["vol"]) - 3200.0) < 1e-2,
                              (now["boards"][bid]["vol"], after_src["boards"][bid]["vol"]))
                        reopened_src, _ = reopened_snapshot(s, ctx.TESTDIR)
                        check(f"{tag}: reopened file agrees after source edit",
                              reopened_src == after_src, diff(after_src, reopened_src))

                        with ctx.affects(*[b for b in IDS if b != src_bid]):
                            how, _ = s.sync(base_ops)
                        check(f"{tag}: undo gives the row back",
                              snap(s) == before and how != "rebuilt", (how, diff(before, snap(s))))
    finally:
        s.close()

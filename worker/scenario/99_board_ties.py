"""H699, I125: boards drawn against other boards tie to them without asking, and follow them. A rail drawn between two
stiles stretches when either moves; its corner on a stile's corner follows that stile; a piece drawn on a face rides
it; a Trim's cut follows its cutter. A tie lets go gently when its face goes (I77), on Untie, on a Move away, or when
its tied size is edited; each kind is a switch the action carries (preferences "ties"), and old ops make no ties."""
from scenario.context import face, ok, on_rect
from session import Session

requires = ()

X = 40000.0
T = 40.0
ON = dict(between_faces=True, corner=True, drawn_on_face=True, trim_follows_cutter=True, copies_tie=True,
          move_unties=True, property_edit_unties=True, move_snap_ties=False)


def board(bid, x, y, w, h, z=0.0, t=T, ties=ON):
    op = dict(id=f"n_{bid}", type="new_board", target=dict(rect=f"r_{bid}"), distance=t, body=bid)
    if ties is not None:
        op["ties"] = dict(ties)
    return [dict(id=f"r_{bid}", type="rect", plane=dict(origin=[x, y, z], normal=[0, 0, 1]), size=[w, h]), op]


def move(oid, bid, v, **extra):
    return dict(id=oid, type="move", targets=[bid], vector=list(v), **extra)


def run(ctx):
    # Stile L at x 0..100, stile R at x 600..700 (50 lower, so the rail's corner meets only stile L's corner).
    frame = ctx.FIX + board("sl", X, 0, 100, 1000) + board("sr", X + 600, -50, 100, 1000)
    rail = frame + board("rail", X + 100, 0, 500, 200)

    def ties_of(bid):
        return sorted((t["kind"], t["target_board"], t["id"]) for t in ctx.S._collect_ties().get(bid, []))

    def box(after, bid):
        return after["boards"][bid]["box"]

    def rail_at(n, x0, x1, y0=0.0, extra=()):
        def check(st, before, after):
            return [ok(st, n), ("rail's box", box(after, "rail") == (X + x0, y0, 0.0, X + x1, y0 + 200, T),
                                box(after, "rail")), *[c(after) for c in extra]]
        return check

    ctx.step("drawn between two stiles, from a corner: tied at both ends and along the corner", rail,
             lambda st, before, after: [ok(st, 2), ("two stretch ties and a corner tie", ties_of("rail") == [
                 ("fit", "sl", "tie:rail:0:-1"), ("fit", "sr", "tie:rail:0:1"), ("follow", "sl", "tie:rail:1:-1")],
                 ties_of("rail")), ("the stiles aren't tied", not ties_of("sl") and not ties_of("sr"), "")])
    ctx.step("stile L moves out 50: the rail stretches, still tied at its corner", rail + [move("m1", "sl", (-50, 0, 0))],
             rail_at(1, 50, 600, extra=[lambda a: ("all three ties stay", len(ties_of("rail")) == 3, ties_of("rail"))]),
             affects=("rail",))
    tenon = [on_rect("r_tn", "rail", [-1, 0, 0], [X + 100, 50, 10], [100, 20]),
             dict(id="p_tn", type="push_pull", target=dict(rect="r_tn"), distance=30)]
    ctx.step("a tenon on the rail's end goes with the end when stile L moves out",
             rail + tenon + [move("m1", "sl", (-50, 0, 0))],
             lambda st, before, after: [ok(st, 1), ("the tenon still sticks out 30 past the moved end",
                                                   box(after, "rail")[0::3] == (X + 20, X + 600), box(after, "rail"))],
             affects=("rail",))
    ctx.step("stile R moves in 30: the rail shortens", rail + [move("m1", "sr", (-30, 0, 0))],
             rail_at(1, 100, 570), affects=("rail",))
    ctx.step("stile L moves up 30: the rail's corner follows it", rail + [move("m1", "sl", (0, 30, 0))],
             rail_at(1, 100, 600, 30.0), affects=("rail",))
    ctx.step("both stiles move apart, one after the other", rail + [move("m1", "sl", (-50, 0, 0)),
                                                                     move("m2", "sr", (25, 0, 0))],
             rail_at(2, 50, 625), affects=("rail",))
    ctx.step("stile L deleted: that end lets go, the rail keeps its size",
             rail + [dict(id="d1", type="delete", targets=["sl"])],
             rail_at(1, 100, 600, extra=[lambda a: ("only the tie to stile R is left",
                                                    ties_of("rail") == [("fit", "sr", "tie:rail:0:1")], ties_of("rail"))]))
    ctx.step("untie from stile L, then move stile L: the rail stays",
             rail + [dict(id="u1", type="untie", body="rail", tie="tie:rail:0:-1"), move("m1", "sl", (-50, 0, 0))],
             rail_at(2, 100, 600, extra=[lambda a: ("the tie to stile L is gone",
                                                    [t[2] for t in ties_of("rail")] == ["tie:rail:0:1"], ties_of("rail"))]))
    ctx.step("untie every tie", rail + [dict(id="u1", type="untie", body="rail"), move("m1", "sr", (40, 0, 0))],
             rail_at(2, 100, 600, extra=[lambda a: ("no ties", not ties_of("rail"), ties_of("rail"))]))
    ctx.step("untie on a board with no tie is refused", frame + [dict(id="u1", type="untie", body="sl")],
             lambda st, before, after: [("refused, saying why", st[-1]["status"] == "failed"
                                         and "isn't tied" in (st[-1].get("message") or ""), st[-1])])
    off = {k: False for k in ON}
    ctx.step("switches off: drawn the same, the rail isn't tied",
             frame + board("rail", X + 100, 0, 500, 200, ties=off) + [move("m1", "sl", (-50, 0, 0))],
             rail_at(1, 100, 600, extra=[lambda a: ("no ties", not ties_of("rail"), ties_of("rail"))]))
    ctx.step("an op from before H699 makes no ties",
             frame + board("rail", X + 100, 0, 500, 200, ties=None) + [move("m1", "sl", (-50, 0, 0))],
             rail_at(1, 100, 600))
    ctx.step("between faces only: no corner tie",
             frame + board("rail", X + 100, 0, 500, 200, ties=dict(ON, corner=False)) + [move("m1", "sl", (0, 30, 0))],
             rail_at(1, 100, 600, extra=[lambda a: ("two stretch ties", [t[0] for t in ties_of("rail")] == ["fit", "fit"],
                                                    ties_of("rail"))]))

    # Move: away from a face unties it (move_unties), along it keeps it; with the switch off the end stays tied.
    ctx.step("the rail moved 10 along x, off both stiles' faces and stile L's corner: every tie lets go",
             rail + [move("m1", "rail", (10, 0, 0)), move("m2", "sl", (-50, 0, 0))],
             rail_at(2, 110, 610, extra=[lambda a: ("no ties", not ties_of("rail"), ties_of("rail"))]))
    ctx.step("the rail moved up 10, along the stiles: its x ties stay",
             rail + [move("m1", "rail", (0, 10, 0)), move("m2", "sl", (-50, 0, 0))],
             rail_at(2, 50, 600, 10.0), affects=("rail",))
    ctx.step("move_unties off: moving the rail off its faces is refused, saying why",
             frame + board("rail", X + 100, 0, 500, 200, ties=dict(ON, move_unties=False)) + [
                 move("m1", "rail", (10, 0, 0))],
             lambda st, before, after: [("refused", st[-1]["status"] == "failed"
                                         and "untie it" in (st[-1].get("message") or ""), st[-1])])
    ctx.step("the whole frame moved together: the ties stay",
             rail + [dict(id="m1", type="move", targets=["sl", "sr", "rail"], vector=[0, 0, 100]),
                     move("m2", "sl", (-50, 0, 0))],
             lambda st, before, after: [ok(st, 2), ("still stretches", box(after, "rail")[0::3] == (X + 50, X + 600),
                                                   box(after, "rail"))], affects=("rail",))

    # An edit of a tied size unties that end (property_edit_unties); the other end stays tied.
    push_start = dict(id="e1", type="resize_stock", target=dict(face=face("rail", (-1, 0, 0), (X + 100, 100, 20))),
                      distance=10.0)
    ctx.step("the rail's tied end pushed 10 into stile L: that end lets go",
             rail + [push_start, move("m1", "sr", (30, 0, 0))], rail_at(2, 90, 630), affects=("rail",))

    # A piece drawn on a face as a separate board follows it, shown as a link.
    piece = [on_rect("r_pc", "rail", [0, 0, 1], [X + 200, 50, T], [100, 50]),
             dict(id="n_pc", type="new_board", target=dict(rect="r_pc"), distance=10, body="pc", support="rail",
                  ties=dict(ON))]
    lift = move("m1", "rail", (0, 0, 15))

    def piece_at(z, linked, n=1):
        def check(st, before, after):
            kinds = [t[0] for t in ties_of("pc")]
            return [ok(st, n), ("piece's height", box(after, "pc")[2] == z, box(after, "pc")),
                    ("shown as a link", kinds == (["attach"] if linked else []), kinds)]
        return check

    ctx.step("a piece drawn on the rail follows it up", rail + piece + [lift], piece_at(T + 15, True),
             affects=("pc",))
    ctx.step("drawn_on_face off: the piece stays", rail + piece[:1] + [dict(piece[1], ties=dict(ON, drawn_on_face=False))]
             + [lift], piece_at(T, False))
    # Moved off its face, the piece lets go, as a tied end does (the H699 challenge); along the face it keeps riding.
    ctx.step("the piece moved 50 up off the rail, then the rail lifted: the piece stays",
             rail + piece + [move("mp", "pc", (0, 0, 50)), lift], piece_at(T + 50, False, 2))
    ctx.step("the piece moved 10 along the rail's face, then the rail lifted: it follows",
             rail + piece + [move("mp", "pc", (10, 0, 0)), lift], piece_at(T + 15, True, 2), affects=("pc",))
    ctx.step("move_unties off: moving the piece off the rail is refused, saying why",
             rail + piece[:1] + [dict(piece[1], ties=dict(ON, move_unties=False)), move("mp", "pc", (0, 0, 50))],
             lambda st, before, after: [("refused", st[-1]["status"] == "failed"
                                         and "untie it" in (st[-1].get("message") or ""), st[-1])])
    ctx.step("untie the piece: it stays", rail + piece + [dict(id="u1", type="untie", body="pc"), lift],
             piece_at(T, False))

    # Trim: the cut follows its cutter (trim_follows_cutter), or keeps the cutter's shape.
    panel = board("pn", X + 80, 300, 300, 200, z=15.0, t=10.0)
    trim = dict(id="t1", type="solid", kind="trim", targets=["sl", "pn"], follow=True)
    full = 300 * 200 * 10.0

    def panel_vol(n, notch, tied):
        def check(st, before, after):
            kinds = [t[0] for t in ties_of("pn")]
            return [ok(st, n), ("the panel's notch", abs(after["boards"]["pn"]["vol"] - (full - notch * 200 * 10)) < 0.1,
                                after["boards"]["pn"]["vol"]), ("trim tie", kinds == (["trim"] if tied else []), kinds)]
        return check

    ctx.step("trimmed by stile L", frame + panel + [trim], panel_vol(1, 20, True))
    ctx.step("stile L moves 10: the trim follows", frame + panel + [trim, move("m1", "sl", (-10, 0, 0))],
             panel_vol(1, 10, True), affects=("pn",))
    ctx.step("the trimmed panel moves 10 along: its notch stays where stile L is",
             frame + panel + [trim, move("m1", "pn", (10, 0, 0))], panel_vol(1, 10, True))
    rail_trim = dict(id="t2", type="solid", kind="trim", targets=["rail", "sl"], follow=True)
    ctx.step("a stile trimmed by the rail tied to it, then moved: the cut stays where the rail now is",
             rail + tenon + [rail_trim, move("m1", "sl", (-50, 0, 0))],
             lambda st, before, after: [ok(st, 1), ("stile L lost just the tenon (30 deep, 50 x 20), as before it moved",
                                                   abs(after["boards"]["sl"]["vol"] - (100 * 1000 * T - 30 * 50 * 20)) < 0.1,
                                                   after["boards"]["sl"]["vol"])], affects=("rail",))
    ctx.step("trim_follows_cutter off: the cut stays",
             frame + panel + [dict(trim, follow=False), move("m1", "sl", (-10, 0, 0))], panel_vol(1, 20, False))
    ctx.step("untie the trim: the cut stays",
             frame + panel + [trim, dict(id="u1", type="untie", body="pn"), move("m1", "sl", (-10, 0, 0))],
             panel_vol(1, 20, False))

    # move_snap_ties (default off): a board moved in between the stiles ties as if drawn there.
    loose = frame + board("lb", X + 2100, 400, 500, 100)
    snap_in = move("m1", "lb", (-2000, 0, 0), ties=dict(ON, move_snap_ties=True))
    ctx.step("move_snap_ties: moved between the stiles, it stretches with them", loose + [snap_in,
                                                                                         move("m2", "sr", (30, 0, 0))],
             lambda st, before, after: [ok(st, 2), ("stretched", box(after, "lb")[0::3] == (X + 100, X + 630),
                                                   box(after, "lb"))], affects=("lb",))
    ctx.step("move_snap_ties off: moved in, it doesn't tie", loose + [dict(snap_in, ties=dict(ON)),
                                                                       move("m2", "sr", (30, 0, 0))],
             lambda st, before, after: [ok(st, 2), ("not stretched", box(after, "lb")[0::3] == (X + 100, X + 600),
                                                   box(after, "lb"))])

    # Ties are in the file: reopened, the rail still follows.
    ctx.S.sync(rail)
    ctx.S.save()
    path = ctx.S.path
    ctx.S.close()
    ctx.S = Session(path)
    with ctx.affects("rail"):
        ctx.S.sync(rail + [move("m1", "sl", (-50, 0, 0))])
    b = ctx.S.model.world_shape(ctx.S.model.body("rail")).BoundBox
    ctx.check("reopened: the rail still stretches", (round(b.XMin, 3), round(b.XMax, 3)) == (X + 50, X + 600),
              (b.XMin, b.XMax))
    ctx.S.sync(ctx.FIX)

"""H753 (T475): Trim with a row as the cutter (one Boolean, same geometry) and notice when a mirror stays whole."""
from contextlib import closing

from session import Session

requires = ()


def _box_board(bid, x, y, z, w, d, h):
    rect = f"{bid}_rect"
    return [
        dict(id=rect, type="rect", plane={"origin": [x, y, z], "normal": [0, 0, 1]}, size=[w, d]),
        dict(id=f"{bid}_pad", type="new_board", target={"rect": rect}, distance=h, body=bid),
    ]


def _snapshot(sess):
    out = {}
    for bid, obj in sorted(sess.model.bodies().items()):
        sh = sess.model.world_shape(obj)
        if sh is not None and not sh.isNull():
            out[bid] = (sh.Volume, len(sh.Faces), len(sh.Solids))
    return out


def _check_one_boolean_matches_per_member(ctx):
    """A row of 5 rails cutting a stile gives one Part::Cut and matches cutting one rail at a time (volume & faces)."""
    rails = [f"tr5_r{i}" for i in range(5)]
    base = (
        _box_board("tr5_stile", 0, 0, 0, 60, 1000, 40)
        + _box_board("tr5_r0", 40, 60, 10, 200, 40, 20)
        + [
            dict(id="tr5_rmv", type="move", targets=["tr5_r0"], vector=[0, 10, 0]),
            dict(id="tr5_row", type="move", targets=["tr5_r0"], vector=[0, 180, 0],
                 copy=True, count=4, new_ids=rails[1:]),
        ]
    )

    with closing(Session("")) as s:
        row_trim = dict(id="tr5_trim", type="solid", kind="trim", targets=[*rails, "tr5_stile"], follow=True)
        s.sync(base + [row_trim])
        st = s.status()[-1]
        ctx.check("five-rail row Trim succeeds", st["status"] == "ok", st)
        cuts = [o for o in s.doc.findObjects(Type="Part::Cut") if getattr(o, "SSOp", "") == "tr5_trim"]
        cfs = [o for o in s.doc.Objects if o.Name.startswith("CutPiece")]
        ctx.check("five-rail row Trim creates one Part::Cut and no CompoundFilter chain",
                  len(cuts) == 1 and len(cfs) == 0, (len(cuts), len(cfs)))
        one_bool = _snapshot(s)

    with closing(Session("")) as s:
        seq_ops = [
            dict(id=f"tr5_m{i}", type="solid", kind="trim", targets=[r, "tr5_stile"], follow=True)
            for i, r in enumerate(rails)
        ]
        s.sync(base + seq_ops)
        bad = [x for x in s.status() if x["status"] != "ok"]
        ctx.check("member-by-member reference cuts succeed", not bad, bad)
        per_member = _snapshot(s)

    diffs = []
    for bid in sorted(set(one_bool) | set(per_member)):
        a, b = one_bool.get(bid), per_member.get(bid)
        if a is None or b is None:
            diffs.append(f"{bid}: missing")
            continue
        if abs(a[0] - b[0]) > 1e-2 or a[1] != b[1] or a[2] != b[2]:
            diffs.append(f"{bid}: one={a} vs seq={b}")
    ctx.check("one-Boolean row Trim matches member-by-member volumes, faces, and solids", not diffs, diffs)


def _check_mirror_stays_whole_notice(ctx):
    """When a cutter is built on a mirror of the trimmed board, the mirror stays whole and the status note says so."""
    # Source stile at x=0..60, y=0..600, z=0..40; mirrored across x=200 -> mirror at x=340..400.
    setup = (
        _box_board("mw_stile", 0, 0, 0, 60, 600, 40)
        + [dict(id="mw_mir", type="mirror", targets=["mw_stile"],
                plane={"point": [200, 0, 0], "normal": [1, 0, 0]}, new_ids=["mw_stile_m"])]
        # Rail drawn on the mirror's inner face (x=340, normal -X) and spanning back into the source stile (x=0..60).
        + [
            dict(id="mw_rail_rect", type="rect",
                 plane={"on": {"body": "mw_stile_m", "normal": [-1, 0, 0], "point": [340, 300, 20]}},
                 corner=[280, 10], size=[40, 20]),
            dict(id="mw_rail_pad", type="new_board", target={"rect": "mw_rail_rect"},
                 distance=300, body="mw_rail", support="mw_stile_m",
                 ties={"drawn_on_face": True}),
        ]
    )

    # Single-cutter Trim on source stile.
    with closing(Session("")) as s:
        s.sync(setup)
        src_v0 = s.model.world_shape(s.model.body("mw_stile")).Volume
        mir_v0 = s.model.world_shape(s.model.body("mw_stile_m")).Volume
        trim = dict(id="mw_trim1", type="solid", kind="trim", targets=["mw_rail", "mw_stile"], follow=True)
        with ctx.affects("mw_stile"):
            s.sync(setup + [trim])
        st = s.status()[-1]
        src_v1 = s.model.world_shape(s.model.body("mw_stile")).Volume
        mir_v1 = s.model.world_shape(s.model.body("mw_stile_m")).Volume
        mir_label = s.model.body("mw_stile_m").Label
        msg = st.get("message", "")
        ctx.check("single Trim succeeds when cutter is built on mirror", st["status"] == "ok", st)
        ctx.check("source stile is cut and mirror stays whole",
                  src_v1 < src_v0 and abs(mir_v1 - mir_v0) < 1e-3, (src_v0, src_v1, mir_v0, mir_v1))
        ctx.check("notice says the mirror stayed whole because the cutter is built on it",
                  mir_label in msg and "stayed whole" in msg and "built on it" in msg
                  and "trim" in msg.lower(), msg)

    # Row-cutter Trim on source stile.
    row_setup = setup + [
        dict(id="mw_row", type="move", targets=["mw_rail"], vector=[0, 120, 0],
             copy=True, count=1, new_ids=["mw_rail2"]),
    ]
    with closing(Session("")) as s:
        s.sync(row_setup)
        src_v0 = s.model.world_shape(s.model.body("mw_stile")).Volume
        mir_v0 = s.model.world_shape(s.model.body("mw_stile_m")).Volume
        trim = dict(id="mw_trim_row", type="solid", kind="trim",
                    targets=["mw_rail", "mw_rail2", "mw_stile"], follow=True)
        with ctx.affects("mw_stile"):
            s.sync(row_setup + [trim])
        st = s.status()[-1]
        src_v1 = s.model.world_shape(s.model.body("mw_stile")).Volume
        mir_v1 = s.model.world_shape(s.model.body("mw_stile_m")).Volume
        mir_label = s.model.body("mw_stile_m").Label
        msg = st.get("message", "")
        ctx.check("row Trim succeeds when cutter is built on mirror", st["status"] == "ok", st)
        ctx.check("row Trim cuts source stile and leaves mirror whole",
                  src_v1 < src_v0 and abs(mir_v1 - mir_v0) < 1e-3, (src_v0, src_v1, mir_v0, mir_v1))
        ctx.check("row Trim notice says the mirror stayed whole because the cutter is built on it",
                  mir_label in msg and "stayed whole" in msg and "built on it" in msg
                  and "trim" in msg.lower(), msg)


def _check_leaving_a_trimmed_row(ctx):
    """A trim across a whole row is one cut on the row: a rail that leaves the row where it stands keeps its trim."""
    rails = ["lv_r0", "lv_r1", "lv_r2"]
    base = (_box_board("lv_r0", 40, 60, 10, 200, 40, 20)
            + [dict(id="lv_row", type="move", targets=["lv_r0"], vector=[0, 180, 0], copy=True, count=2, new_ids=rails[1:])]
            + _box_board("lv_stile", 0, 0, 0, 60, 1000, 14)
            + [dict(id="lv_trim", type="solid", kind="trim", targets=["lv_stile", *rails], follow=True)])
    wider = dict(id="lv_wide", type="resize_stock", distance=10,
                 target=dict(face=dict(body="lv_stile", normal=[1, 0, 0], point=[60, 20, 7])))
    with closing(Session("")) as s:
        def volumes(ops):
            with ctx.affects(*rails):
                s.sync(ops)
            bad = [x.get("message") for x in s.status() if x["status"] != "ok"]
            return bad, {b: round(v[0], 2) for b, v in _snapshot(s).items()}

        bad, trimmed = volumes(base)
        ctx.check("a row trimmed whole by a stile", not bad and trimmed["lv_r1"] == 200 * 40 * 20 - 20 * 40 * 4, (bad, trimmed))
        for rail in rails[:2]:
            for kind in ("make_unique", "detach")[:1 if rail == rails[0] else 2]:     # the row's first can't be detached
                bad, after = volumes(base + [dict(id="lv_out", type=kind, targets=[rail])])
                ctx.check(f"{kind} on a trimmed row's {rail} keeps every trim", not bad and after == trimmed, (bad, after, trimmed))
        bad, after = volumes(base + [dict(id="lv_out", type="detach", targets=["lv_r1"]), wider])
        ctx.check("a detached rail's trim follows the stile's width as the row's does",
                  not bad and after["lv_r1"] == after["lv_r0"] < trimmed["lv_r1"], (bad, after))
        turn = dict(id="lv_out", type="rotate", targets=["lv_r1"], centre=[60, 260, 20], axis=[0, 0, 1], angle=10, detach=True)
        bad, after = volumes(base + [turn])
        kept = 200 * 40 * 20 - after["lv_r1"]
        ctx.check("a rail turned out of the row is trimmed where it now meets the stile", not bad and kept > 1000, (bad, after))
        drilled = base[:-1] + [dict(id="lv_trim", type="solid", kind="subtract", targets=["lv_stile", *rails])]
        bad, cut = volumes(drilled)
        _, after = volumes(drilled + [dict(id="lv_out", type="make_unique", targets=["lv_r1"])])
        ctx.check("the same when the stile is subtracted", not bad and cut["lv_r1"] == trimmed["lv_r1"] and after == cut, (bad, cut, after))
        bad, after = volumes(base)
        ctx.check("undone, the row is as it was", not bad and after == trimmed, (bad, after))


def _check_leaving_a_trimmed_group_row(ctx):
    """The same for a row of groups: one board of one group made unique keeps the trim across the row."""
    base = (_box_board("lg_a", 40, 60, 10, 200, 40, 20) + _box_board("lg_b", 40, 100, 10, 200, 20, 20)
            + [dict(id="lg_g", type="make_assembly", targets=["lg_a", "lg_b"], new_id="lg_G"),
               dict(id="lg_row", type="move", targets=["lg_a", "lg_b"], vector=[0, 180, 0], copy=True, count=2, selection=True,
                    groups={"lg_G": ["lg_G1", "lg_G2"]}, new_ids=["lg_a1", "lg_a2", "lg_b1", "lg_b2"])]
            + _box_board("lg_stile", 0, 0, 0, 60, 1000, 14)
            + [dict(id="lg_trim", type="solid", kind="trim", follow=True,
                    targets=["lg_stile", "lg_a", "lg_b", "lg_a1", "lg_b1", "lg_a2", "lg_b2"])])
    with closing(Session("")) as s:
        s.sync(base)
        ctx.check("a row of groups trimmed", all(x["status"] == "ok" for x in s.status()), s.status())
        before = {b: round(v[0], 2) for b, v in _snapshot(s).items()}
        for board in ("lg_a", "lg_a1"):
            with ctx.affects("lg_b", "lg_b1"):      # the other board of the group: its trim is what FreeCAD shows of it now
                s.sync(base + [dict(id="lg_u", type="make_unique", targets=[board])])
            after = {b: round(v[0], 2) for b, v in _snapshot(s).items()}
            ctx.check(f"{board} of a trimmed row of groups made unique keeps every trim",
                      after == before and before[board] == 200 * 40 * 20 - 20 * 40 * 4, (s.status()[-1], before, after))


def run(ctx):
    _check_leaving_a_trimmed_group_row(ctx)
    _check_leaving_a_trimmed_row(ctx)
    _check_one_boolean_matches_per_member(ctx)
    _check_mirror_stays_whole_notice(ctx)

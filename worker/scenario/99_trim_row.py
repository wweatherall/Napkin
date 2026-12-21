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


def run(ctx):
    _check_one_boolean_matches_per_member(ctx)
    _check_mirror_stays_whole_notice(ctx)

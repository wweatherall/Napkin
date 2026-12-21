"""H701: Trim with rows (skip missing members, tenoned rails into dadoed stile, Make Unique / Detach keep cuts)."""
from contextlib import closing

from session import Session

requires = ()


def _box_board(bid, x, y, z, w, d, h):
    rect = f"{bid}_rect"
    return [
        dict(id=rect, type="rect", plane={"origin": [x, y, z], "normal": [0, 0, 1]}, size=[w, d]),
        dict(id=f"{bid}_pad", type="new_board", target={"rect": rect}, distance=h, body=bid),
    ]


def _frame_ops():
    """Small frame: left stile, bottom rail, high miss board, row of 3 tenoned rails, row of 3 panels."""
    ops = []
    # Left stile: x=0..60, y=0..800, z=0..40
    ops += _box_board("tr_stile", 0, 0, 0, 60, 800, 40)
    # Bottom rail: x=60..300, y=0..50, z=0..40 (overlaps bottom panel tr_pan0 only)
    ops += _box_board("tr_bottom", 60, 0, 0, 240, 50, 40)
    # High cap board: x=60..300, y=900..950, z=0..40 (overlaps no panel)
    ops += _box_board("tr_miss", 60, 900, 0, 240, 50, 40)
    # Row of 3 rails (y=140, 340, 540; width 50; extending into stile x=40..280 to act as tenons).
    # Move before copying so the host Pad carries a non-zero local Placement, like the door's rail row.
    ops += _box_board("tr_rail0", 40, 120, 10, 240, 50, 20)
    ops += [
        dict(id="tr_rail_mv", type="move", targets=["tr_rail0"], vector=[0, 20, 0]),
        dict(id="tr_rail_row", type="move", targets=["tr_rail0"], vector=[0, 200, 0],
             copy=True, count=2, new_ids=["tr_rail1", "tr_rail2"]),
    ]
    # Native LinearPattern row of 3 panels (y=35..145, 235..345, 435..545; count=2 makes a LinearPattern).
    ops += _box_board("tr_pan0", 40, 35, 14, 240, 110, 12)
    ops += [
        dict(id="tr_pan_row", type="move", targets=["tr_pan0"], vector=[0, 200, 0],
             copy=True, count=2, new_ids=["tr_pan1", "tr_pan2"]),
    ]
    return ops


def run(ctx):
    panels = ["tr_pan0", "tr_pan1", "tr_pan2"]
    rails = ["tr_rail0", "tr_rail1", "tr_rail2"]
    base = _frame_ops()

    with closing(Session("")) as s:
        s.sync(base)
        stile_v0 = s.model.world_shape(s.model.body("tr_stile")).Volume
        bottom_v0 = s.model.world_shape(s.model.body("tr_bottom")).Volume

        # 1. Retry order: panel dados first, then row of 3 tenoned rails into the same stile.
        dados = dict(id="tr_dados", type="solid", kind="trim", targets=[*panels, "tr_stile"], follow=True)
        tenons = dict(id="tr_tenons", type="solid", kind="trim", targets=[*rails, "tr_stile"], follow=True)
        s.sync(base + [dados])
        stile_vd = s.model.world_shape(s.model.body("tr_stile")).Volume
        ctx.check("panel row cuts three dados into stile",
                  s.status()[-1]["status"] == "ok" and stile_vd < stile_v0, s.status()[-1])

        s.sync(base + [dados, tenons])
        stile_sh = s.model.world_shape(s.model.body("tr_stile"))
        ctx.check("three tenoned rails cut into already-dadoed stile leaving one valid solid",
                  s.status()[-1]["status"] == "ok" and stile_sh.Volume < stile_vd
                  and stile_sh.isValid() and len(stile_sh.Solids) == 1, s.status()[-1])

        # 2. Partial row overlap: only tr_pan0 overlaps tr_bottom; tr_pan1 and tr_pan2 are skipped.
        part_trim = dict(id="tr_part", type="solid", kind="trim", targets=[*panels, "tr_bottom"], follow=True)
        s.sync(base + [dados, tenons, part_trim])
        bottom_v1 = s.model.world_shape(s.model.body("tr_bottom")).Volume
        ctx.check("row Trim skips non-overlapping panels and cuts overlapping bottom rail",
                  s.status()[-1]["status"] == "ok" and bottom_v1 < bottom_v0, s.status()[-1])

        # Undo the partly skipped row Trim.
        s.sync(base + [dados, tenons])
        bottom_vu = s.model.world_shape(s.model.body("tr_bottom")).Volume
        ctx.check("undo restores bottom rail after partly skipped row Trim",
                  abs(bottom_vu - bottom_v0) < 1e-3, bottom_vu - bottom_v0)

        # 3. No member overlaps any target: refused, naming the row.
        miss_trim = dict(id="tr_miss_op", type="solid", kind="trim", targets=[*panels, "tr_miss"], follow=True)
        s.sync(base + [miss_trim])
        st = s.status()[-1]
        ctx.check("row Trim missing all targets refuses and names the row",
                  st["status"] == "failed" and "row" in st["message"] and "nothing to cut" in st["message"], st)

        # 4. Make Unique on the first panel (source) keeps all three dados in the stile.
        mu0 = dict(id="tr_mu0", type="make_unique", targets=["tr_pan0"])
        s.sync(base + [dados, mu0])
        stile_vmu0 = s.model.world_shape(s.model.body("tr_stile")).Volume
        ctx.check("Make Unique on first panel keeps all dados in stile",
                  s.status()[-1]["status"] == "ok" and abs(stile_vmu0 - stile_vd) < 1e-3,
                  stile_vmu0 - stile_vd)

        # 5. With H699 follow=True, moving the now-unique first panel out of the stile moves its cut with it.
        mv0 = dict(id="tr_mv0", type="move", targets=["tr_pan0"], vector=[100, 0, 0])
        with ctx.affects("tr_stile"):
            s.sync(base + [dados, mu0, mv0])
        stile_vmv0 = s.model.world_shape(s.model.body("tr_stile")).Volume
        ctx.check("moving unique panel with follow=True takes its Trim cut out of the stile",
                  s.status()[-1]["status"] == "ok" and stile_vmv0 > stile_vd,
                  stile_vmv0 - stile_vd)

        # 6. Make Unique on the second panel (non-source) keeps all three dados in the stile.
        mu1 = dict(id="tr_mu1", type="make_unique", targets=["tr_pan1"])
        with ctx.affects("tr_stile"):
            s.sync(base + [dados, mu1])
        stile_vmu1 = s.model.world_shape(s.model.body("tr_stile")).Volume
        ctx.check("Make Unique on second panel keeps all dados in stile",
                  s.status()[-1]["status"] == "ok" and abs(stile_vmu1 - stile_vd) < 1e-3,
                  stile_vmu1 - stile_vd)

        # 7. Detach from array on the second panel keeps all three dados in the stile.
        dt1 = dict(id="tr_dt1", type="detach", targets=["tr_pan1"])
        # convert_linear_to_point recomputes grain orientation on remaining row members (pre-existing).
        with ctx.affects("tr_pan0", "tr_pan2"):
            s.sync(base + [dados, dt1])
        stile_vdt1 = s.model.world_shape(s.model.body("tr_stile")).Volume
        ctx.check("Detach from array on panel keeps all dados in stile",
                  s.status()[-1]["status"] == "ok" and abs(stile_vdt1 - stile_vd) < 1e-3,
                  stile_vdt1 - stile_vd)

    # 8. Multiple targets in one row Trim: each target is cut by the members that reach it.
    with closing(Session("")) as s:
        multi = dict(id="tr_multi", type="solid", kind="trim", targets=[*panels, "tr_stile", "tr_bottom"], follow=True)
        s.sync(base + [multi])
        st = s.status()[-1]
        sv = s.model.world_shape(s.model.body("tr_stile")).Volume
        bv = s.model.world_shape(s.model.body("tr_bottom")).Volume
        ctx.check("row Trim with two targets cuts each with the members that reach it",
                  st["status"] == "ok" and sv < stile_v0 and bv < bottom_v0, (st, sv, bv))
        cuts = [o for o in s.doc.findObjects(Type="Part::Cut") if getattr(o, "SSOp", "") == "tr_multi"]
        cf = [o for o in s.doc.Objects if o.Name.startswith("CutPiece")]
        ctx.check("batched row Trim uses one Part::Cut per target with no CompoundFilter chain (H716)",
                  len(cuts) == 2 and len(cf) == 0, (len(cuts), len(cf)))

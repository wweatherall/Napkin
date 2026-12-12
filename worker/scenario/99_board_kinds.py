"""H340 / T267: one board-kind layer (`board_kinds.py` / `Model.board()`), one check row per kind."""
from contextlib import closing
from pathlib import Path

from scenario.context import on_rect
from session import Session
from test_link import board_ops

requires = ()


def _sync_ok(session, ops):
    session.sync(ops)
    failures = [st for st in session.status() if st["status"] != "ok"]
    if failures:
        raise AssertionError(failures)


def run(ctx):
    path = Path(ctx.TESTDIR) / "board-kinds.FCStd"
    # Build one representative of each board kind in a single model:
    # - b_plain: plain PartDesign::Body
    # - b_mir: Part::Mirroring of b_plain
    # - b_src / b_link: App::Link pair sharing a definition Body
    # - b_ortho_2 / b_ortho_3: Draft Ortho Link Array (from copying b_link x2)
    # - b_lin_1..3: PartDesign::LinearPattern row
    # - b_pt_1..3: Draft Point Link Array (LinearPattern converted via off-axis move)
    ops = (
        board_ops(100, "r_plain", "b_plain", origin=(0, 0, 0))
        + [dict(id="mir1", type="mirror", targets=["b_plain"],
                plane={"point": [-20, 0, 0], "normal": [1, 0, 0]}, new_ids=["b_mir"])]
        + board_ops(100, "r_src", "b_src", origin=(0, 300, 0))
        + [dict(id="cp1", type="move", targets=["b_src"], copy=True, count=1,
                vector=[200, 0, 0], new_ids=["b_link"]),
           dict(id="ortho1", type="move", targets=["b_link"], copy=True, count=2,
                vector=[200, 0, 0], new_ids=["b_ortho_2", "b_ortho_3"])]
        + board_ops(100, "r_lin", "b_lin_1", origin=(0, 600, 0))
        + [dict(id="lin1", type="move", targets=["b_lin_1"], copy=True, count=2,
                vector=[200, 0, 0], new_ids=["b_lin_2", "b_lin_3"])]
        + board_ops(100, "r_pt", "b_pt_1", origin=(0, 900, 0))
        + [dict(id="pt1", type="move", targets=["b_pt_1"], copy=True, count=2,
                vector=[200, 0, 0], new_ids=["b_pt_2", "b_pt_3"]),
           dict(id="pt_off", type="move", targets=["b_pt_3"], detach=True, vector=[0, 80, 0])]
    )
    with closing(Session(str(path))) as s:
        _sync_ok(s, ops)
        m = s.model
        single_vol = m.board("b_plain").world_shape().Volume

        # 1. Plain Body
        r_body = m.board("b_plain")
        body_dfn, _, body_pat = r_body.feature_target()
        ctx.check(
            "board_kinds: plain body kind, shape, definition, feature target",
            r_body.kind == "body"
            and abs(r_body.world_shape().Volume - single_vol) < 1e-3
            and r_body.definition is r_body.obj
            and body_dfn is r_body.obj and body_pat is None
            and r_body.outside_mode is None and r_body.motion_path == "Placement.Base",
            (r_body.kind, r_body.outside_mode, body_pat),
        )

        # 2. App::Link
        r_link = m.board("b_src")
        link_dfn, _, link_pat = r_link.feature_target()
        ctx.check(
            "board_kinds: link kind, shape, definition, feature target",
            r_link.kind == "link" and r_link.is_instance
            and abs(r_link.world_shape().Volume - single_vol) < 1e-3
            and r_link.definition.TypeId == "PartDesign::Body"
            and link_dfn is r_link.definition and link_pat is None
            and r_link.outside_mode == "stack" and r_link.outside_frame is r_link.obj,
            (r_link.kind, r_link.outside_mode, link_pat),
        )

        # 3. LinearPattern station (world_shape is ONE station, never the whole row)
        r_lin = m.board("b_lin_2")
        lin_dfn, _, lin_pat = r_lin.feature_target()
        lin_ws = r_lin.world_shape()
        ctx.check(
            "board_kinds: linear_station kind, single-station shape, definition, feature target",
            r_lin.kind == "linear_station" and r_lin.is_linear_station
            and abs(lin_ws.Volume - single_vol) < 1e-3
            and abs(lin_ws.BoundBox.XMin - 200.0) < 0.5
            and r_lin.definition.TypeId == "PartDesign::Body"
            and lin_dfn is r_lin.definition and lin_pat is r_lin.row
            and r_lin.outside_mode == "after_pattern" and r_lin.outside_frame is r_lin.definition
            and r_lin.outside_tip is None,
            (r_lin.kind, lin_ws.Volume, lin_ws.BoundBox.XMin, r_lin.outside_mode),
        )

        # 4. Draft Ortho station
        r_ortho = m.board("b_ortho_2")
        ortho_dfn, _, ortho_pat = r_ortho.feature_target()
        ortho_ws = r_ortho.world_shape()
        ctx.check(
            "board_kinds: ortho_station kind, single-station shape, definition, feature target",
            r_ortho.kind == "ortho_station" and r_ortho.is_station
            and abs(ortho_ws.Volume - single_vol) < 1e-3
            and abs(ortho_ws.BoundBox.XMin - 400.0) < 0.5
            and r_ortho.definition is r_link.definition
            and ortho_dfn is r_ortho.definition and ortho_pat is None
            and r_ortho.outside_mode == "stack" and r_ortho.outside_frame is r_ortho.row,
            (r_ortho.kind, ortho_ws.Volume, ortho_ws.BoundBox.XMin, r_ortho.outside_mode),
        )

        # 5. Draft Point station
        r_pt = m.board("b_pt_2")
        pt_dfn, _, pt_pat = r_pt.feature_target()
        pt_ws = r_pt.world_shape()
        ctx.check(
            "board_kinds: point_station kind, single-station shape, definition, feature target",
            r_pt.kind == "point_station" and r_pt.is_station
            and abs(pt_ws.Volume - single_vol) < 1e-3
            and abs(pt_ws.BoundBox.XMin - 200.0) < 0.5
            and r_pt.definition.TypeId == "PartDesign::Body"
            and pt_dfn is r_pt.definition and pt_pat is None
            and r_pt.outside_mode == "stack" and r_pt.outside_frame is r_pt.row,
            (r_pt.kind, pt_ws.Volume, pt_ws.BoundBox.XMin, r_pt.outside_mode),
        )

        # 6. Mirror
        r_mir = m.board("b_mir")
        mir_dfn, _, mir_pat = r_mir.feature_target()
        ctx.check(
            "board_kinds: mirror kind, shape, definition, mirror_source/root, feature target",
            r_mir.kind == "mirror" and r_mir.is_mirror
            and abs(r_mir.world_shape().Volume - single_vol) < 1e-3
            and r_mir.definition is r_body.obj
            and r_mir.mirror_source is r_body.obj and r_mir.mirror_root.id == "b_plain"
            and r_mir.motion_path == "Base"
            and mir_dfn is r_body.obj and mir_pat is None,
            (r_mir.kind, r_mir.motion_path, r_mir.mirror_root.id),
        )

        # 7. Station with outside stack (A57 post-LinearPattern pocket on b_lin_2)
        ops_out = ops + [
            on_rect("out_cut_r", "b_lin_2", [0, 0, 1], [220, 620, 18], [20, 20]),
            dict(id="out_cut_p", type="push_pull", target={"rect": "out_cut_r"},
                 distance=-10, outside=True),
        ]
        _sync_ok(s, ops_out)
        r_lin_out = m.board("b_lin_2")
        r_lin_sib = m.board("b_lin_1")
        ctx.check(
            "board_kinds: outside-stacked station exposes outside_tip and cuts only that station",
            r_lin_out.outside_tip is r_lin_out.definition
            and r_lin_out.world_shape().Volume < r_lin_out.upstream_shape().Volume - 100.0
            and abs(r_lin_sib.world_shape().Volume - single_vol) < 1e-3,
            (r_lin_out.outside_tip, r_lin_out.world_shape().Volume,
             r_lin_out.upstream_shape().Volume, r_lin_sib.world_shape().Volume),
        )

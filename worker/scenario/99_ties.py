"""H343 / T63: live ties and broken ties reported in bodies.json for fits, face-following Pads,
same-board pocket-floor ties, and cross-board face-following blind Pockets."""
from contextlib import closing
from pathlib import Path

from scenario.context import on_rect
from session import Session

requires = ()


def _box_ops(rid, bid, origin, size, height):
    return [
        {"id": rid, "type": "rect",
         "plane": {"origin": list(origin), "normal": [0, 0, 1]},
         "corner": [0, 0], "size": list(size)},
        {"id": f"nb_{bid}", "type": "new_board",
         "target": {"rect": rid}, "distance": float(height), "body": bid},
    ]


def _sync_export(session, ops, outdir):
    session.sync(ops)
    failures = [st for st in session.status() if st["status"] != "ok"]
    if failures:
        raise AssertionError(failures)
    boards, _ = session.export(str(outdir), write_boards=True)
    return {b["id"]: b for b in boards}


def _face_ref(board_dict, want_normal):
    sf = board_dict["stock_frame"]
    orig, axes, sizes = sf["origin"], sf["axes"], sf["sizes"]
    for i in range(6):
        ax = axes[i // 2]
        n = ax if i % 2 == 1 else [-c for c in ax]
        if sum(a * b for a, b in zip(n, want_normal)) > 0.99:
            center = [
                orig[k]
                + axes[0][k] * (sizes[0] if i == 1 else (0.0 if i == 0 else sizes[0] * 0.5))
                + axes[1][k] * (sizes[1] if i == 3 else (0.0 if i == 2 else sizes[1] * 0.5))
                + axes[2][k] * (sizes[2] if i == 5 else (0.0 if i == 4 else sizes[2] * 0.5))
                for k in range(3)
            ]
            return {"point": center, "normal": n}
    raise AssertionError(f"no face matching {want_normal} in {sf}")


def run(ctx):
    td = Path(ctx.TESTDIR)
    outdir = td / "ties_out"

    # 1. Face-following Pad (parallel Butt fit) + delete target -> broken tie
    with closing(Session(str(td / "ties_pad.FCStd"))) as s:
        ops = (
            _box_ops("r_src", "b_src", (0, 0, 0), (100, 60), 20)
            + _box_ops("r_tgt", "b_tgt", (200, -40, 0), (20, 140), 100)
        )
        by_id = _sync_export(s, ops, outdir)
        face_ref = _face_ref(by_id["b_tgt"], (-1, 0, 0))
        ops_fit = ops + [{
            "id": "fit_pad", "type": "fit", "body": "b_src", "target_body": "b_tgt",
            "axis": 0, "face": face_ref, "fit_mode": 0, "reverse": False,
        }]
        by_id = _sync_export(s, ops_fit, outdir)
        ties = by_id["b_src"].get("ties", [])
        ctx.check(
            "ties: face-following Pad reports live tie at joint",
            len(ties) == 1
            and ties[0]["kind"] == "pad"
            and ties[0]["board"] == "b_src"
            and ties[0]["target_board"] == "b_tgt"
            and abs(ties[0]["point"][0] - 200.0) < 0.05
            and abs(ties[0]["normal"][0] - 1.0) < 1e-4
            and abs(ties[0]["target_face"]["point"][0] - 200.0) < 0.05
            and abs(ties[0]["target_face"]["normal"][0] + 1.0) < 1e-4
            and by_id["b_src"].get("broken_ties", []) == [],
            (ties, by_id["b_src"].get("broken_ties")),
        )

        # Delete target board -> tie breaks and is reported in broken_ties
        ops_del = ops_fit + [{"id": "del_tgt", "type": "delete", "targets": ["b_tgt"]}]
        by_id = _sync_export(s, ops_del, outdir)
        broken = by_id["b_src"].get("broken_ties", [])
        ctx.check(
            "ties: deleting target reports broken Pad tie",
            by_id["b_src"].get("ties", []) == []
            and len(broken) == 1
            and broken[0]["kind"] == "pad"
            and broken[0]["board"] == "b_src"
            and broken[0]["target_board"] == "b_tgt",
            (by_id["b_src"].get("ties"), broken),
        )

        # No-op sync clears broken_ties
        by_id = _sync_export(s, ops_del, outdir)
        ctx.check(
            "ties: no-op sync clears broken_ties",
            by_id["b_src"].get("broken_ties", []) == [],
            by_id["b_src"].get("broken_ties"),
        )

        # Undo of a fit does NOT report a broken tie
        by_id = _sync_export(s, ops_fit, outdir)
        by_id = _sync_export(s, ops, outdir)
        ctx.check(
            "ties: undoing a fit does not report a broken tie",
            by_id["b_src"].get("ties", []) == []
            and by_id["b_src"].get("broken_ties", []) == [],
            (by_id["b_src"].get("ties"), by_id["b_src"].get("broken_ties")),
        )

    # 2. Sloped PlaneFit (Slice) + detach on purpose by pushing fitted end
    with closing(Session(str(td / "ties_fit.FCStd"))) as s:
        import math
        rad = math.radians(25.0)
        ops = (
            _box_ops("r_s2", "b_s2", (0, 0, 0), (100, 60), 20)
            + [{"id": "r_t2", "type": "rect",
                "plane": {"origin": [200, -40, 0], "normal": [0, 0, 1]},
                "x": [math.cos(rad), math.sin(rad), 0.0],
                "corner": [0, 0], "size": [20, 140]},
               {"id": "nb_b_t2", "type": "new_board",
                "target": {"rect": "r_t2"}, "distance": 100.0, "body": "b_t2"}]
        )
        by_id = _sync_export(s, ops, outdir)
        # Find the face of b_t2 whose normal points most toward -X
        sf = by_id["b_t2"]["stock_frame"]
        orig, axes, sizes = sf["origin"], sf["axes"], sf["sizes"]
        best_f = min(
            range(6),
            key=lambda i: (axes[i // 2][0] if i % 2 == 1 else -axes[i // 2][0]),
        )
        ax = axes[best_f // 2]
        bn = ax if best_f % 2 == 1 else [-c for c in ax]
        bpt = [
            orig[k]
            + axes[0][k] * (sizes[0] if best_f == 1 else (0.0 if best_f == 0 else sizes[0] * 0.5))
            + axes[1][k] * (sizes[1] if best_f == 3 else (0.0 if best_f == 2 else sizes[1] * 0.5))
            + axes[2][k] * (sizes[2] if best_f == 5 else (0.0 if best_f == 4 else sizes[2] * 0.5))
            for k in range(3)
        ]
        ops_fit = ops + [{
            "id": "fit_slice", "type": "fit", "body": "b_s2", "target_body": "b_t2",
            "axis": 0, "face": {"point": bpt, "normal": bn}, "fit_mode": 1, "reverse": False,
        }]
        by_id = _sync_export(s, ops_fit, outdir)
        ties = by_id["b_s2"].get("ties", [])
        ctx.check(
            "ties: sloped Slice fit reports live tie",
            len(ties) == 1
            and ties[0]["kind"] == "fit"
            and ties[0]["board"] == "b_s2"
            and ties[0]["target_board"] == "b_t2",
            ties,
        )
        end_pt = ties[0]["point"]
        end_n = ties[0]["normal"]
        ops_detach = ops_fit + [{
            "id": "push_detach", "type": "push_pull",
            "target": {"face": {"body": "b_s2", "point": end_pt, "normal": end_n}},
            "distance": 10.0,
        }]
        by_id = _sync_export(s, ops_detach, outdir)
        broken = by_id["b_s2"].get("broken_ties", [])
        ctx.check(
            "ties: pushing fitted end detaches and reports broken fit tie",
            by_id["b_s2"].get("ties", []) == []
            and len(broken) == 1
            and broken[0]["kind"] == "fit"
            and broken[0]["target_board"] == "b_t2",
            (by_id["b_s2"].get("ties"), broken),
        )

    # 3. Same-board pocket-floor tie + detach on purpose
    with closing(Session(str(td / "ties_pocket.FCStd"))) as s:
        ops = (
            _box_ops("r_pk", "b_pk", (0, 0, 0), (200, 120), 40)
            + [on_rect("r_c1", "b_pk", [0, 0, 1], [30, 30, 40], [50, 60]),
               {"id": "p_c1", "type": "push_pull", "target": {"rect": "r_c1"}, "distance": -15.0},
               on_rect("r_c2", "b_pk", [0, 0, 1], [120, 30, 40], [50, 60]),
               {"id": "p_c2", "type": "push_pull", "target": {"rect": "r_c2"}, "distance": -15.0,
                "to_face": {"point": [55, 60, 25], "normal": [0, 0, 1]}}]
        )
        by_id = _sync_export(s, ops, outdir)
        ties = by_id["b_pk"].get("ties", [])
        ctx.check(
            "ties: same-board pocket-floor tie reports live tie at floor",
            len(ties) == 1
            and ties[0]["kind"] == "pocket_floor"
            and ties[0]["board"] == "b_pk"
            and ties[0]["target_board"] == "b_pk"
            and abs(ties[0]["point"][2] - 25.0) < 0.05
            and abs(ties[0]["normal"][2] - 1.0) < 1e-4,
            ties,
        )
        fl_pt = ties[0]["point"]
        ops_det = ops + [{
            "id": "p_det", "type": "push_pull",
            "target": {"face": {"body": "b_pk", "point": fl_pt, "normal": [0, 0, 1]}},
            "distance": -4.0,
        }]
        by_id = _sync_export(s, ops_det, outdir)
        broken = by_id["b_pk"].get("broken_ties", [])
        ctx.check(
            "ties: pushing tied pocket floor detaches and reports broken pocket_floor tie",
            by_id["b_pk"].get("ties", []) == []
            and len(broken) == 1
            and broken[0]["kind"] == "pocket_floor",
            (by_id["b_pk"].get("ties"), broken),
        )

    # 4. Cross-board blind pocket following another board's face + delete target
    with closing(Session(str(td / "ties_pocket_face.FCStd"))) as s:
        ops = (
            _box_ops("r_top", "b_top", (0, 0, 0), (200, 120), 30)
            + _box_ops("r_stop", "b_stop", (240, 0, 0), (100, 120), 18)
            + [on_rect("r_cf", "b_top", [0, 0, 1], [70, 30, 30], [60, 60]),
               {"id": "p_cf", "type": "push_pull", "target": {"rect": "r_cf"}, "distance": -12.0,
                "to_face": {"point": [290, 60, 18], "normal": [0, 0, 1]}}]
        )
        by_id = _sync_export(s, ops, outdir)
        ties = by_id["b_top"].get("ties", [])
        ctx.check(
            "ties: cross-board pocket-face tie reports live tie",
            len(ties) == 1
            and ties[0]["kind"] == "pocket_face"
            and ties[0]["board"] == "b_top"
            and ties[0]["target_board"] == "b_stop"
            and abs(ties[0]["point"][2] - 18.0) < 0.05,
            ties,
        )
        ops_del = ops + [{"id": "del_stop", "type": "delete", "targets": ["b_stop"]}]
        by_id = _sync_export(s, ops_del, outdir)
        broken = by_id["b_top"].get("broken_ties", [])
        ctx.check(
            "ties: deleting cross-board pocket target reports broken pocket_face tie",
            by_id["b_top"].get("ties", []) == []
            and len(broken) == 1
            and broken[0]["kind"] == "pocket_face"
            and broken[0]["target_board"] == "b_stop",
            (by_id["b_top"].get("ties"), broken),
        )

"""H385: reopening and rebuilding a journal whose integer fields are whole-number floats (as Godot JSON writes them)."""
from contextlib import closing
import os

from session import Session, read_journal, write_meta_journal

requires = ()


def _floatify(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return float(value)
    if isinstance(value, list):
        return [_floatify(v) for v in value]
    if isinstance(value, dict):
        return {k: _floatify(v) for k, v in value.items()}
    return value


def run(ctx):
    path = os.path.join(ctx.TESTDIR, "reopen-float-ints.FCStd")
    base_ops = [
        {"id": "r1", "type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "size": [200, 100]},
        {"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 20.0, "body": "b1"},
        {"id": "r2", "type": "rect", "plane": {"origin": [20, 20, 0], "normal": [0, 0, 1]}, "size": [60, 40]},
        {
            "id": "nb2",
            "type": "new_board",
            "target": {"rect": "r2"},
            "distance": 15.0,
            "body": "b2",
            "fit": {
                "target_body": "b1",
                "face": {"normal": [0.0, 0.0, 1.0], "point": [50.0, 40.0, 20.0]},
                "fit_mode": 0.0,
            },
        },
        {"id": "uf1", "type": "unfit", "body": "b2", "axis": 2.0, "value": "36 mm"},
    ]
    trailing = [
        {"id": "r3", "type": "rect", "plane": {"origin": [300, 0, 0], "normal": [0, 0, 1]}, "size": [50, 50]},
        {"id": "nb3", "type": "new_board", "target": {"rect": "r3"}, "distance": 18.0, "body": "b3"},
    ]

    with closing(Session(path, fresh=True)) as s:
        s.sync(base_ops + trailing)
        ctx.check("float-int sync: initial ops ok",
                  all(st["status"] == "ok" for st in s.status()) and set(s.model.bodies()) == {"b1", "b2", "b3"},
                  s.status())
        s.save()

    # Ensure the on-disk journal holds whole-number floats for fit_mode and axis, as Godot writes them.
    journal = read_journal(path)
    journal["ops"] = _floatify(journal["ops"])
    write_meta_journal(path, journal)

    with closing(Session(path)) as s:
        reopened_ops = [e["op"] for e in s.applied]
        ctx.check("float-int reopen: journal kept float fit_mode and axis",
                  isinstance(reopened_ops[3]["fit"]["fit_mode"], float)
                  and isinstance(reopened_ops[4]["axis"], float),
                  (reopened_ops[3]["fit"]["fit_mode"], reopened_ops[4]["axis"]))
        # Undoing past session_base triggers _rebuild, replaying the floatified ops from scratch.
        how, _ = s.sync(reopened_ops[:-2])
        ctx.check("float-int reopen: rebuild succeeded with all ops ok",
                  how == "rebuilt" and all(st["status"] == "ok" for st in s.status()),
                  (how, s.status()))
        bodies = s.model.bodies()
        ctx.check("float-int reopen: fitted and unfitted board b2 present", set(bodies) == {"b1", "b2"}, list(bodies))
        bb = s.model.world_shape(bodies["b2"]).BoundBox
        ctx.check("float-int reopen: unfitted b2 keeps 36 mm height",
                  abs((bb.ZMax - bb.ZMin) - 36.0) < 0.01, (bb.ZMin, bb.ZMax))

        # Non-whole floats for integer fields are still refused with the contract message (G10).
        bad_nb = [
            {"id": "r_bad", "type": "rect", "plane": {"origin": [300, 0, 0], "normal": [0, 0, 1]}, "size": [40, 40]},
            {
                "id": "nb_bad",
                "type": "new_board",
                "target": {"rect": "r_bad"},
                "distance": 15.0,
                "body": "b_bad",
                "fit": {
                    "target_body": "b1",
                    "face": {"normal": [0.0, 0.0, 1.0], "point": [50.0, 40.0, 20.0]},
                    "fit_mode": 0.5,
                },
            },
        ]
        s.sync(reopened_ops[:-2] + bad_nb)
        bad_nb_st = s.status()[-1]
        ctx.check("float-int reopen: non-whole fit_mode refused",
                  bad_nb_st["status"] == "failed" and bad_nb_st["message"] == "new_board: fit.fit_mode must be an integer"
                  and "b_bad" not in s.model.bodies(),
                  bad_nb_st)

        bad_uf = {"id": "uf_bad", "type": "unfit", "body": "b2", "axis": 2.5, "value": "40 mm"}
        s.sync(reopened_ops[:-2] + [bad_uf])
        bad_uf_st = s.status()[-1]
        ctx.check("float-int reopen: non-whole unfit axis refused",
                  bad_uf_st["status"] == "failed" and bad_uf_st["message"] == "unfit: axis must be an integer",
                  bad_uf_st)

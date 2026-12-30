"""Trace the shape of the fit before and after recomputing Board 2."""
import json
import sys
from pathlib import Path
from contextlib import closing
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "worker"))
from session import Session
import plane_fit

folder = Path.home() / "Documents/Napkin/Feedback/2026-12-29 205310"
ops = json.loads((folder / "ops.json").read_text())["ops"][:-1]
request = dict(type="fit", id="ft1", body=ops[38]["body"], target_body=ops[1]["body"],
               axis=2, face=dict(normal=[0, 0, 1], point=[-59, -23, 15.3]), fit_mode=0, reverse=True)
update = plane_fit.update


def trace(model, board, tip, reference=None):
    print("FITTING", board, tip, tip.SSStock, tip.State, board.State, flush=True)
    pad = tip.SSStock
    src, profile = plane_fit._source_frame_and_profile(board, tip)
    print("FIT FRAME", src, profile, pad.Shape.BoundBox, pad.Shape.Volume, pad.Profile[0].Placement, flush=True)
    shape = pad.Shape.copy()
    shape.Placement = pad.Profile[0].Placement.inverse().multiply(shape.Placement)
    print("FIT LOCAL", shape.BoundBox, shape.Volume, flush=True)
    try:
        update(model, board, tip, reference)
    except Exception as e:
        print("FIT ERROR", repr(e), flush=True)
        raise
    print("FIT AFTER", tip.Shape.BoundBox, tip.State, board.State, flush=True)


with closing(Session("")) as s, patch.object(plane_fit, "update", trace):
    if "--small" in sys.argv:
        ops = ops[:2] + ops[37:48]
    s.sync(ops)
    s.sync(ops + [request])
    print("FIT STATUS", s.status()[-1], flush=True)
    board = s.model.body(request["body"])
    bounds = s.model.world_shape(board).BoundBox
    print("FIT FINAL", board.State, bounds, "earlier refusals",
          [step["id"] for step in s.status()[:-1] if step["status"] != "ok"], flush=True)
    assert s.status()[-1]["status"] == "ok" and "Invalid" not in board.State
    assert abs(bounds.ZMin + 4) < 0.001 and abs(bounds.ZMax - 15.3) < 0.001

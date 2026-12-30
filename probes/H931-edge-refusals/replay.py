"""Replay the five requests, including rejected ops absent from the journal, against original and fixed code."""
import json
import sys
from contextlib import closing
from pathlib import Path
from time import monotonic
from unittest.mock import patch

root = Path(__file__).resolve().parents[2]
if "--baseline" in sys.argv:
    root = root / "scratch/h931-main"
sys.path.insert(0, str(root / "worker"))
from edge_shapes import Round
from session import Session


def timed(method):
    def measure(*args, **kwargs):
        start = monotonic()
        try:
            return method(*args, **kwargs)
        finally:
            print("Timing", method.__name__, round(monotonic() - start, 3), "s", flush=True)
    return measure


check = "--check" in sys.argv
notes = [n for n in sys.argv[1:] if not n.startswith("--")]


def replay(s, note):
    folder = Path.home() / "Documents/Napkin/Feedback" / ("2026-12-29 " + note)
    ops = json.loads((folder / "ops.json").read_text())["ops"]
    keys = json.loads((folder / "input.json").read_text())["keys"]
    print("Input", note, [k.get("key") for k in keys if not k.get("up")][-12:], flush=True)
    if note == "210435":
        request = ops.pop()  # still pending at Send
    else:
        failed = (folder / "worker.log").read_text().rsplit("WORKER op failed: ", 1)[1]
        request = json.JSONDecoder().raw_decode(failed)[0]
    s.sync(ops)
    failed = [entry for entry in s.status() if entry["status"] != "ok"]
    assert not failed, failed
    targets = request.get("targets", [])
    print("Request", note, len(ops), request["type"], len(targets), flush=True)
    if note == "210435":
        # Only the first fits() is the original attempt. All further trials belong to refusal().
        first = Round.fits

        def initial(*args):
            Round.fits = first
            return timed(first)(*args)

        with patch.object(Round, "fits", initial), patch.object(Round, "refusal", timed(Round.refusal)):
            s.sync(ops + [request])
    else:
        s.sync(ops + [request])
    answer = s.status()[-1]
    print("Result", note, {k: v for k, v in answer.items() if k != "key"}, flush=True)
    if not check:
        return
    assert answer["status"] == "failed"
    message = answer["message"]
    if note == "202844":
        assert "step 7" in message and "step 6" in message and "Make it smaller" not in message
        assert "4 edges (128 mm long)" in message and "no size that fits" in message
        return
    if note == "210435":
        assert "stopped looking" in message and "try fewer edges" in message.lower()
        assert "Leave out" not in message and "no size" not in message
        assert set(answer.get("blocked_targets", [])) <= set(range(len(targets)))
        return
    blocked = set(answer["blocked_targets"])
    assert blocked and blocked <= set(range(len(targets)))
    assert "stopped looking" not in message
    if note == "202122":
        assert len(blocked) == 8 and "3 edges fail even alone" in message
    if note == "210636":
        assert "16.23 mm" not in message and len(blocked) == 3
    if note == "202509":
        assert len(blocked) == 8 and "0.22 mm" in message
        assert {9, 10, 24, 27} <= blocked
    kept = [t for i, t in enumerate(targets) if i not in blocked]
    if kept:
        retry = dict(request, targets=kept, id="retry" + note)
        s.sync(ops + [retry])
        print("Retry", note, len(kept), s.status()[-1]["status"], flush=True)
        assert s.status()[-1]["status"] == "ok"


for note in notes or ("202122", "202509", "202844", "210636", "210435"):
    with closing(Session("")) as session:
        replay(session, note)

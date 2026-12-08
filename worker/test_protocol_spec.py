# runner: python3
"""Exercise protocol diagnostics on the real worker socket in strict and app modes."""
import json
from pathlib import Path
from subprocess import TimeoutExpired
import sys
import tempfile

from test_link import Checks, Deadline, Window, start_worker

checks = Checks("MESSAGE SPEC")


def strict_check(folder, req, issue):
    worker = start_worker(folder)
    win = Window(worker.port)
    try:
        reply = win.ask(req, req["cmd"], timeout=4)
        try:
            stopped = Deadline(2).retry(worker.proc.wait)
        except TimeoutExpired:
            stopped = None
        log = Path(worker.log).read_text()
        checks.check(issue, reply is None and stopped not in (None, 0) and issue in log, (stopped, log))
    finally:
        win.drop()
        worker.stop()


with tempfile.TemporaryDirectory(prefix="napkin-messages-") as tmp:
    root = Path(tmp)
    strict_check(root / "required", {"cmd": "open"},
                 "request 'open': model expected text (missing)")
    strict_check(root / "wrong-type", {"cmd": "hello", "seq": True},
                 "request 'hello': seq expected number or null (got bool)")

    mismatch_path = root / "mismatches.jsonl"
    worker = start_worker(root / "app", SERVE_MESSAGE_TEST="0", SERVE_MISMATCH_LOG=mismatch_path)
    win = Window(worker.port)
    try:
        reply = win.ask({"cmd": "hello", "seq": True}, "hello")
        rows = [json.loads(line) for line in mismatch_path.read_text().splitlines()]
        checks.check("the app worker checks both ways, logs the field and sends the reply anyway",
                     reply["ok"] and reply["seq"] is True
                     and [row["differences"] for row in rows] == [
                         ["request 'hello': seq expected number or null (got bool)"],
                         ["reply 'hello': seq expected number or null (got bool)"]]
                     and all(row["action"]["kind"] == "message" for row in rows), rows)

        hello = win.ask({"cmd": "hello"}, "hello")
        presets = hello.get("profiles", {})
        checks.check("hello sends the five edge-profile presets from worker/profiles.py, once (H361)",
                     list(presets) == ["cove", "ogee", "roman ogee", "bead", "roundover"]
                     and presets["cove"] == [{"arc": {"c": [0, 0], "r": 1, "a0": 0, "a1": 90}}]
                     and all(isinstance(segs, list) and segs for segs in presets.values()), presets)

        unknown = win.ask({"cmd": "replay", "model": str(root / "model.FCStd"), "seq": 10}, "replay")
        checks.check("replay command is rejected as an unknown command (H176)",
                     unknown and not unknown["ok"] and unknown["cmd"] == "replay"
                     and "unknown cmd 'replay'" in unknown["error"], unknown)
    finally:
        win.drop()
        worker.stop()

sys.exit(checks.done())

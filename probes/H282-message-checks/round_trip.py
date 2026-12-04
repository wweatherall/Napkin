"""Time sync round trips over the real FreeCAD worker socket."""
import json
from pathlib import Path
import statistics
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "worker"))
from test_link import Window, board_ops, start_worker


def measure():
    with tempfile.TemporaryDirectory(prefix="sync-timing-", dir=ROOT / "scratch") as directory:
        worker = start_worker(directory)
        try:
            win = Window(worker.port)
            try:
                model = str(Path(directory) / "model.FCStd")
                assert win.ask({"cmd": "hello"}, "hello")["ok"]
                assert win.ask({"cmd": "open", "model": model, "fresh": True}, "open")["ok"]
                base = [op for i in range(12) for op in board_ops(
                    300, f"r{i}", f"b{i}", (i * 350, 0, 0))]
                samples = []
                for i in range(120):
                    req = {"cmd": "sync", "model": model, "outdir": directory,
                           "oplog": {"format": "oplog/0.1", "units": "mm",
                                     "ops": base + ([{"id": "move", "type": "move",
                                                       "targets": ["b0"], "vector": [0, 0, 10]}] if i % 2 else [])}}
                    start = time.perf_counter()
                    reply = win.ask(req, "sync")
                    elapsed = (time.perf_counter() - start) * 1000
                    assert reply["ok"] and all(op["status"] == "ok" for op in reply["result"]["ops"]), reply
                    if i >= 20:
                        samples.append(elapsed)
                return statistics.median(samples), statistics.quantiles(samples, n=20)[18]
            finally:
                win.drop()
        finally:
            worker.stop()


if __name__ == "__main__":
    print(json.dumps([dict(zip(("median_ms", "p95_ms"), measure())) for _ in range(5)], indent=2))

"""Run inside freecadcmd on one isolated worker copy prepared by run.py."""
import builtins
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time

ROOT = Path(os.environ["H465_WORKER"])
CASE = Path(os.environ["H465_CASE"])
SNAPSHOT = os.environ["H465_SNAPSHOT"]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "worker"))

import plane_fit
import serve
import session
from model import Model
from session import Session

ms = Counter()
cpu_ms = Counter()
calls = Counter()
clock = time.perf_counter
cpu_clock = time.process_time


def recompute(obj, site):
    start, cpu_start = clock(), cpu_clock()
    try:
        result = obj.recompute()
    finally:
        elapsed = (clock() - start) * 1000
        cpu_ms["recompute"] += (cpu_clock() - cpu_start) * 1000
        ms["recompute"] += elapsed
        ms[f"recompute {site}"] += elapsed
        calls[site] += 1
    if type(result) is int and result == 0:
        ms[f"recompute {site}, zero objects"] += elapsed
        calls[f"{site}, zero objects"] += 1
    return result


builtins._probe_recompute = recompute


def wrap(owner, name, label, *, minus_recompute=False):
    original = getattr(owner, name, None)
    if original is None:
        return

    def measured(*args, **kwargs):
        before = ms["recompute"]
        cpu_before = cpu_ms["recompute"]
        start, cpu_start = clock(), cpu_clock()
        try:
            return original(*args, **kwargs)
        finally:
            cpu_elapsed = (cpu_clock() - cpu_start) * 1000
            elapsed = (clock() - start) * 1000
            if minus_recompute:
                cpu_elapsed -= cpu_ms["recompute"] - cpu_before
                elapsed -= ms["recompute"] - before
            cpu_ms[label] += cpu_elapsed
            ms[label] += elapsed
            calls[label] += 1
    setattr(owner, name, measured)


def answer(s, ops):
    return serve.run_sync(s, {"ops": ops, "outdir": str(CASE / "out")})[0]


def build():
    # Use the exact generator and extra Push/Pull from H261's build_fixture.py.
    source = Path(os.environ["H465_GENERATOR"]).read_text()
    fixture = json.loads((ROOT / "tests/scenario_fixture.json").read_text())["ops"]
    scope = {"FIX": fixture, "json": json}
    exec(source[source.index("def unit_ops"):source.index("\n\nOPS =")], scope)
    ops = [op for i in range(40) for op in scope["unit_ops"](i)]
    ops.append({"id": "p_before_open", "type": "push_pull", "distance": 7,
                "target": {"face": {"body": "shelf", "normal": [0, 0, 1], "point": [310, 130, 378]}}})
    assert len(ops) == 601
    s = Session(str(CASE / "fixture.FCStd"), fresh=True)
    copies = {}
    for n in (570, 600, 601):
        s.sync(ops[:n])
        assert all(e["status"] == "ok" for e in s.applied)
        if n >= 600:
            assert len(s.model.bodies()) == 200
        s.save()
        path = CASE / f"{n}.FCStd"
        shutil.copyfile(s.path, path)
        copies[n] = path.stat().st_size
    s.close()
    return copies


def measure():
    path = CASE / "model.FCStd"
    shutil.copyfile(ROOT / "build/601.FCStd", path)
    s = Session(str(path))
    ops = [e["op"] for e in s.applied]
    assert len(ops) == s.session_base == 601
    assert s.undo_floor == 0 and not s.external
    # H468: a reopened model offers the checkpoint its save kept. "saved" measures that; the other cases drop it.
    opened = [len(entries) for entries, _ in s._autosaves]
    if SNAPSHOT == "saved":
        assert opened == [600], opened
    else:
        s._autosaves = []

    # H261's one-push run: open, Push/Pull the left side, undo it, undo the pre-open shelf push.
    push = {"id": "p_after_open", "type": "push_pull", "distance": 5,
            "target": {"face": {"body": "left", "normal": [0, 0, 1], "point": [12, 133.333, 720]}}}
    assert len(answer(s, ops)["boards"]) == 200
    assert answer(s, ops + [push])["ops"][-1]["status"] == "ok"
    s.save(str(CASE / "out"))
    assert answer(s, ops)["how"] == "undid 1, applied 0"
    s.save(str(CASE / "out"))

    if SNAPSHOT != "saved" and int(SNAPSHOT):
        # Model one extra retained checkpoint with actual saved bytes and the saved prefix entries.
        checkpoint = ROOT / "build" / f"{SNAPSHOT}.FCStd"
        data = checkpoint.read_bytes()
        assert len(data) + sum(len(saved) for _, saved in s._autosaves) <= session.AUTOSAVE_BYTES
        s._autosaves.insert(0, (s.applied[:int(SNAPSHOT)], data))
    candidates = [{"ops": len(entries), "bytes": len(data)} for entries, data in s._autosaves]

    for name, label in (("_rebuild", "rebuild"), ("_new_doc", "new document"), ("_apply", "replay"),
                        ("_close_transaction", "close transaction"), ("_label_nodes", "label nodes")):
        wrap(Session, name, label)
    wrap(serve, "run_sync", "worker reply")
    wrap(Session, "export", "export call")
    open_document = Session._open_document

    def measured_open(path):
        start = clock()
        try:
            return open_document(path)
        finally:
            ms["open checkpoint"] += (clock() - start) * 1000
    Session._open_document = staticmethod(measured_open)

    wrap(Model, "apply", "model apply")
    for name in Model.HANDLERS:
        wrap(Model, "op_" + name, "handlers less recompute", minus_recompute=True)
    for name in ("hold_rolled_back_dressups", "reseat_through_holes", "sync_draft_visibility",
                 "_refresh_pd_cut_stops", "show_as_hidden"):
        wrap(Model, name, name, minus_recompute=True)
    for name in ("refit_inputs", "refit_changed"):
        wrap(plane_fit, name, name, minus_recompute=True)
    wrap(session, "record_sync", "record tree")

    ms.clear()
    cpu_ms.clear()
    calls.clear()
    load = os.getloadavg()[0]
    result = answer(s, ops[:-1])
    end_load = os.getloadavg()[0]
    assert result["how"] == "rebuilt", result["how"]
    assert len(result["ops"]) == 600 and all(e["status"] == "ok" for e in result["ops"])
    assert len(result["boards"]) == 200
    assert s.session_base == (600 if SNAPSHOT == "saved" else int(SNAPSHOT))
    assert calls["replay"] == 600 - s.session_base

    # Check that the trial checkpoint paths yield the same board bounds, stock dimensions, material and volumes.
    geometry = [(b["id"], [round(v, 4) for v in b["world_bbox"]], b["size"], b["material"],
                 b["volume_mm3"], b["hidden"]) for b in result["boards"]]
    signature = hashlib.sha256(json.dumps(sorted(geometry)).encode()).hexdigest()
    ms["sync"] = result["total_ms"]
    ms["export"] = result["export_ms"]
    return dict(case=SNAPSHOT, opened=opened, base=s.session_base, floor=s.undo_floor, candidates=candidates, replayed=calls["replay"],
                objects=len(s.doc.Objects), load=[load, end_load], calls=dict(calls), geometry=signature,
                ms={k: round(v, 2) for k, v in ms.items()},
                cpu_ms={k: round(v, 2) for k, v in cpu_ms.items()})


result = measure() if SNAPSHOT else build()
(CASE / "result.json").write_text(json.dumps(result, indent=2) + "\n")

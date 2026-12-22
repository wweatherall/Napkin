"""Measure H739 deep-undo options inside freecadcmd.

Reads H739_MODE:
  - build_601: build H468's 601-op fixture (200 boards), saving snapshots at every 10 ops from 400..601
               and at key depths (500, 550, 570, 581, 600, 601) + measure per-20-op delta sizes & zip anatomy.
  - build_door: build William's 51-op five-panel door fixture, saving snapshots at every op or key depths
                (0, 10, 20, 30, 31, 40, 50, 51) + measure delta sizes & zip anatomy.
  - undo_bench: open a saved model, optionally inject checkpoints (delta or raw) or clear them,
                time rebuild + export for requested depths (wall + CPU ms + RSS).
  - bg_rebuild: simulate background rebuild of target-N in a fresh Session after opening,
                measuring wall time, CPU time, peak RSS before/after, and subsequent undo times.
  - reload_bytes: test how FreeCAD rewrites shape bytes after save+reopen+save (_mostly_shared check).
"""
import io
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import tempfile
import time
import zipfile

ROOT = Path(os.environ["H739_REPO"])
OUT = Path(os.environ["H739_OUT"])
MODE = os.environ["H739_MODE"]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "worker"))

import FreeCAD as App
import serve
import session
from session import Session, checkpoint_delta, checkpoint_manifest, _shared_members, _mostly_shared, SHAPE_RE, napkin_extra


def rss_mb():
    """Peak RSS in MiB (macOS ru_maxrss is in bytes)."""
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024), 1)


def load_601_ops():
    source = (ROOT / "probes/H254-snapshot-probe/probe.py").read_text()
    fixture = json.loads((ROOT / "tests/scenario_fixture.json").read_text())["ops"]
    scope = {"FIX": fixture, "json": json}
    exec(source[source.index("def unit_ops"):source.index("\n\nOPS =")], scope)
    ops = [op for i in range(40) for op in scope["unit_ops"](i)]
    ops.append({"id": "p_before_open", "type": "push_pull", "distance": 7,
                "target": {"face": {"body": "shelf", "normal": [0, 0, 1], "point": [310, 130, 378]}}})
    assert len(ops) == 601, len(ops)
    return ops


def load_door_ops():
    data = json.loads((ROOT / "tests/door/william-five-panel-door.json").read_text())
    ops = [step["op"] for step in data["steps"]]
    return ops


def zip_anatomy(fcstd_bytes):
    """Break down an .FCStd zip into Document.xml, shapes (.brp/.brep), and other members."""
    xml_raw = xml_cmp = shape_raw = shape_cmp = other_raw = other_cmp = 0
    shape_count = other_count = 0
    with zipfile.ZipFile(io.BytesIO(fcstd_bytes)) as z:
        for info in z.infolist():
            name = info.filename
            if napkin_extra(name):
                continue
            if name == "Document.xml":
                xml_raw += info.file_size
                xml_cmp += info.compress_size
            elif SHAPE_RE.search(name):
                shape_count += 1
                shape_raw += info.file_size
                shape_cmp += info.compress_size
            else:
                other_count += 1
                other_raw += info.file_size
                other_cmp += info.compress_size
    return {
        "total_bytes": len(fcstd_bytes),
        "doc_xml_raw": xml_raw, "doc_xml_cmp": xml_cmp,
        "shapes_count": shape_count, "shapes_raw": shape_raw, "shapes_cmp": shape_cmp,
        "other_count": other_count, "other_raw": other_raw, "other_cmp": other_cmp,
    }


def delta_stats(final_bytes, cp_bytes, cp_n):
    """Size of a single delta from final_bytes -> cp_bytes, plus how many shapes changed."""
    with zipfile.ZipFile(io.BytesIO(final_bytes)) as zf:
        shared = _shared_members(zf)
    manifest = checkpoint_manifest(cp_bytes)
    t0 = time.perf_counter()
    c0 = time.process_time()
    delta = checkpoint_delta(cp_bytes, manifest, shared)
    wall_ms = round((time.perf_counter() - t0) * 1000, 2)
    cpu_ms = round((time.process_time() - c0) * 1000, 2)
    mostly = _mostly_shared(cp_bytes, manifest, shared)
    with zipfile.ZipFile(io.BytesIO(delta)) as dz:
        m_names = [n for n in dz.namelist() if n.startswith("m/")]
        shape_changed = sum(1 for n in m_names if SHAPE_RE.search(n))
        manifest_cmp = dz.getinfo("manifest.json").compress_size
    return {
        "ops": cp_n,
        "raw_fcstd_bytes": len(cp_bytes),
        "delta_bytes": len(delta),
        "manifest_cmp_bytes": manifest_cmp,
        "changed_members": len(m_names),
        "changed_shapes": shape_changed,
        "mostly_shared": mostly,
        "pack_wall_ms": wall_ms,
        "pack_cpu_ms": cpu_ms,
    }


def build_and_measure_deltas(name, ops, checkpoints_to_save, final_n):
    """Build ops in one continuous Session, saving raw FreeCAD copies at each requested op count."""
    OUT.mkdir(parents=True, exist_ok=True)
    snap_dir = OUT / "snaps"
    snap_dir.mkdir(exist_ok=True)
    s = Session(str(OUT / "model.FCStd"), fresh=True)
    raw_bytes_map = {}
    save_times = {}

    t_build_0 = time.perf_counter()
    c_build_0 = time.process_time()
    for n in sorted(set(checkpoints_to_save) | {final_n}):
        s.sync(ops[:n])
        bad = [e for e in s.applied if e["status"] != "ok"]
        if bad:
            print(f"WARN {name} n={n}: {len(bad)} failed ops, first={bad[0]['type']}: {bad[0].get('message')}", flush=True)
        # Raw FreeCAD saveCopy (without Napkin additions) — same bytes Session._write caches.
        t0, c0 = time.perf_counter(), time.process_time()
        tmp = str(snap_dir / f"raw_{n}.FCStd")
        with session.no_backups():
            s.doc.saveCopy(tmp)
        save_ms = round((time.perf_counter() - t0) * 1000, 1)
        save_cpu = round((time.process_time() - c0) * 1000, 1)
        save_times[str(n)] = {"wall_ms": save_ms, "cpu_ms": save_cpu}
        raw_bytes_map[n] = Path(tmp).read_bytes()
        print(f"BUILT {name} n={n}/{final_n}: {len(raw_bytes_map[n])} bytes, save {save_ms} ms (cpu {save_cpu}), bodies={len(s.model.bodies())}", flush=True)

    # Also do one real Session.save() at final_n to measure full save with current 2-checkpoint scheme.
    t0, c0 = time.perf_counter(), time.process_time()
    s.save()
    final_save_wall = round((time.perf_counter() - t0) * 1000, 1)
    final_save_cpu = round((time.process_time() - c0) * 1000, 1)
    final_saved_size = (OUT / "model.FCStd").stat().st_size
    s.close()

    final_raw = raw_bytes_map[final_n]
    anatomy = zip_anatomy(final_raw)
    deltas = []
    for n in sorted(raw_bytes_map):
        if n == final_n:
            continue
        deltas.append(delta_stats(final_raw, raw_bytes_map[n], n))

    # Measure multi-checkpoint container sizes (stored zip of deltas, same as NapkinCheckpoint.FCStd).
    schemes = {}
    if name == "601":
        scheme_defs = {
            "none": [],
            "current_2_anchor30": [570, 600],
            "every_20_last_9": [440, 460, 480, 500, 520, 540, 560, 580, 600],
            "every_20_all": list(range(20, 601, 20)),
            "every_50_last_4": [450, 500, 550, 600],
            "every_50_all": list(range(50, 601, 50)),
            "every_100_all": list(range(100, 601, 100)),
        }
    else:
        scheme_defs = {
            "none": [],
            "current_2_anchor30": [20, 50],
            "every_10_all": [10, 20, 30, 40, 50],
            "every_20_all": [20, 40, 50],
        }

    with zipfile.ZipFile(io.BytesIO(final_raw)) as zf:
        shared = _shared_members(zf)
    for sname, pts in scheme_defs.items():
        valid_pts = [p for p in pts if p in raw_bytes_map]
        # Delta container size + packing time
        t0, c0 = time.perf_counter(), time.process_time()
        buf = io.BytesIO()
        raw_sum = 0
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as box:
            for p in valid_pts:
                b = raw_bytes_map[p]
                raw_sum += len(b)
                m = checkpoint_manifest(b)
                box.writestr(f"{p}.zip", checkpoint_delta(b, m, shared))
        pack_wall = round((time.perf_counter() - t0) * 1000, 1)
        pack_cpu = round((time.process_time() - c0) * 1000, 1)
        delta_container = len(buf.getvalue())
        schemes[sname] = {
            "points": valid_pts,
            "count": len(valid_pts),
            "base_file_bytes": len(final_raw),
            "delta_container_bytes": delta_container,
            "total_with_deltas_bytes": len(final_raw) + delta_container,
            "total_with_whole_copies_bytes": len(final_raw) + raw_sum,
            "pack_wall_ms": pack_wall,
            "pack_cpu_ms": pack_cpu,
        }

    # Check single-op delta (600->601 or 50->51) vs 20-op delta
    result = {
        "name": name,
        "final_n": final_n,
        "build_wall_s": round(time.perf_counter() - t_build_0, 2),
        "build_cpu_s": round(time.process_time() - c_build_0, 2),
        "final_raw_bytes": len(final_raw),
        "final_saved_bytes": final_saved_size,
        "final_save_wall_ms": final_save_wall,
        "final_save_cpu_ms": final_save_cpu,
        "peak_rss_mb": rss_mb(),
        "anatomy": anatomy,
        "save_times": save_times,
        "deltas": deltas,
        "schemes": schemes,
        "load": list(os.getloadavg()),
    }
    (OUT / f"build_{name}.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"DONE build_{name}: base={len(final_raw)} bytes, saved={final_saved_size} bytes, rss={rss_mb()} MiB", flush=True)


def run_undo_bench():
    """Measure undo time from base checkpoint `cp_n` to target `final_n - depth`."""
    model_src = Path(os.environ["H739_MODEL"])
    snap_dir = Path(os.environ["H739_SNAPS"])
    depth = int(os.environ["H739_DEPTH"])
    cp_n = os.environ["H739_CP"]  # "empty" or integer string
    with tempfile.TemporaryDirectory(prefix="h739-undo-") as td:
        model_path = Path(td) / "model.FCStd"
        shutil.copyfile(model_src, model_path)
        s = Session(str(model_path))
        ops = [e["op"] for e in s.applied]
        final_n = len(ops)
        target_n = final_n - depth
        s.clear_autosaves()
        if cp_n != "empty":
            n = int(cp_n)
            data = (snap_dir / f"raw_{n}.FCStd").read_bytes()
            s._autosaves = [(s.applied[:n], data)]

        load_start = os.getloadavg()[0]
        t0, c0 = time.perf_counter(), time.process_time()
        res, _ = serve.run_sync(s, {"ops": ops[:target_n], "outdir": str(Path(td) / "out")})
        wall_ms = round((time.perf_counter() - t0) * 1000, 1)
        cpu_ms = round((time.process_time() - c0) * 1000, 1)
        load_end = os.getloadavg()[0]
        base = s.session_base
        replayed = target_n - base
        boards = len(res["boards"])
        s.close()

    out = {
        "final_n": final_n,
        "depth": depth,
        "target_n": target_n,
        "cp": cp_n,
        "base": base,
        "replayed": replayed,
        "boards": boards,
        "how": res["how"],
        "sync_ms": res["total_ms"],
        "export_ms": res["export_ms"],
        "wall_ms": wall_ms,
        "cpu_ms": cpu_ms,
        "peak_rss_mb": rss_mb(),
        "load": [round(load_start, 2), round(load_end, 2)],
    }
    print("UNDO_RESULT " + json.dumps(out), flush=True)
    OUT.write_text(json.dumps(out, indent=2) + "\n")


def run_bg_rebuild():
    """Simulate William's background rebuild after opening:
    open model, record RSS, build `ops[:final_n - back]` in a fresh Session in memory,
    capture saveCopy bytes, record wall/cpu/RSS, then time undo to depths 1, 20, 40."""
    model_src = Path(os.environ["H739_MODEL"])
    back = int(os.environ["H739_BACK"])
    with tempfile.TemporaryDirectory(prefix="h739-bg-") as td:
        model_path = Path(td) / "model.FCStd"
        shutil.copyfile(model_src, model_path)
        s = Session(str(model_path))
        ops = [e["op"] for e in s.applied]
        final_n = len(ops)
        target_n = final_n - back
        s.clear_autosaves()
        rss_before = rss_mb()

        load_start = os.getloadavg()[0]
        t0, c0 = time.perf_counter(), time.process_time()
        bg = Session(None, fresh=True)
        bg.sync(ops[:target_n])
        # Capture bytes in memory as background checkpoint
        tmp = str(Path(td) / "bg.FCStd")
        with session.no_backups():
            bg.doc.saveCopy(tmp)
        bg_bytes = Path(tmp).read_bytes()
        bg_wall_ms = round((time.perf_counter() - t0) * 1000, 1)
        bg_cpu_ms = round((time.process_time() - c0) * 1000, 1)
        bg.close()
        App.setActiveDocument(s.doc.Name)
        rss_after = rss_mb()
        load_end = os.getloadavg()[0]

        out = {
            "final_n": final_n,
            "back": back,
            "target_n": target_n,
            "bg_wall_ms": bg_wall_ms,
            "bg_cpu_ms": bg_cpu_ms,
            "bg_bytes": len(bg_bytes),
            "rss_before_mb": rss_before,
            "rss_after_mb": rss_after,
            "rss_delta_mb": round(rss_after - rss_before, 1),
            "load": [round(load_start, 2), round(load_end, 2)],
        }
        s.close()
    print("BG_RESULT " + json.dumps(out), flush=True)
    OUT.write_text(json.dumps(out, indent=2) + "\n")


def run_reload_bytes():
    """Measure what FreeCAD does to shape bytes after save -> close -> reopen -> save."""
    model_src = Path(os.environ["H739_MODEL"])
    snap_prev = Path(os.environ["H739_SNAP_PREV"])
    with tempfile.TemporaryDirectory(prefix="h739-reload-") as td:
        p = Path(td) / "model.FCStd"
        shutil.copyfile(model_src, p)
        s = Session(str(p))
        tmp = str(Path(td) / "resaved.FCStd")
        with session.no_backups():
            s.doc.saveCopy(tmp)
        resaved_bytes = Path(tmp).read_bytes()
        s.close()
    prev_bytes = snap_prev.read_bytes()
    orig_bytes = model_src.read_bytes()
    # Compare prev_bytes (before reopen) against resaved_bytes (after reopen + save)
    d_reopened = delta_stats(resaved_bytes, prev_bytes, -1)
    # Compare orig_bytes (before reopen) against resaved_bytes (after reopen + save)
    d_self = delta_stats(resaved_bytes, orig_bytes, -2)
    out = {
        "prev_vs_resaved": d_reopened,
        "orig_vs_resaved": d_self,
    }
    print("RELOAD_RESULT " + json.dumps(out), flush=True)
    OUT.write_text(json.dumps(out, indent=2) + "\n")


if MODE == "build_601":
    ops = load_601_ops()
    # Save every 20 ops from 20..600, plus 570, 581, 601 (and 450, 550 for every-50 schemes).
    pts = sorted(set(list(range(20, 601, 20)) + [50, 150, 250, 350, 450, 550, 570, 581, 601]))
    build_and_measure_deltas("601", ops, pts, 601)
elif MODE == "build_door":
    ops = load_door_ops()
    n = len(ops)
    pts = sorted(set([p for p in [10, 20, 30, 31, 40, 50] if p < n] + [n]))
    build_and_measure_deltas("door", ops, pts, n)
elif MODE == "undo_bench":
    run_undo_bench()
elif MODE == "bg_rebuild":
    run_bg_rebuild()
elif MODE == "reload_bytes":
    run_reload_bytes()
else:
    raise RuntimeError(f"Unknown H739_MODE={MODE}")

os._exit(0)

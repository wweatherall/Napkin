"""Self-checking saves (H281, T228): reopen the saved file in its own process and compare it with what was saved.

In the worker: `summarize(doc)` writes down each shaped object's volume and bounding box at save (session.py
`_write`); serve.py runs this file with freecadcmd at background priority (`command`) once the person has paused
and the machine is free. In the check's own process (`SAVE_CHECK_JOB` set): read the job (path, sha256, objects),
hash the file, open it without a window, summarize it the same way, and write the differences to `SAVE_CHECK_OUT`.
A difference is anything past the tolerances below (FreeCAD's own rounding must not raise an alarm).
Entry points: summarize, compare, command, main."""
import hashlib
import json
import os
import sys
import time

VOLUME_TOLERANCE = 1e-6  # tunable [save_check.VOLUME_TOLERANCE]: a reopened object's volume differing by more than this counts as a change (G09, T228)
BOX_TOLERANCE_MM = 1e-3  # tunable [save_check.BOX_TOLERANCE_MM]: a reopened object's bounding-box corner moving further than this counts as a change (G09, T228)


def summarize(doc):
    """{object name: {"volume": mm³, "box": [xmin, ymin, zmin, xmax, ymax, zmax]}} for every object with a shape."""
    out = {}
    for o in doc.Objects:
        if "Shape" not in o.PropertiesList:
            continue
        try:
            sh = o.Shape
            if sh.isNull():
                continue
            # Clear cached triangulation on a copy so export()'s tessellate(0.1) doesn't shrink curved BoundBoxes (H325).
            clean = sh.copy()
            clean.cleaned()
            b = clean.BoundBox
            out[o.Name] = {"volume": sh.Volume, "box": [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]}
        except Exception:               # a shape FreeCAD can't measure: say so rather than skip it
            out[o.Name] = {"volume": None, "box": None}
    return out


def compare(saved, reopened):
    """What differs between two summaries, in words (empty: the same within the tolerances)."""
    diffs = []
    for name in sorted(set(saved) - set(reopened)):
        diffs.append(f"{name} is missing")
    for name in sorted(set(reopened) - set(saved)):
        diffs.append(f"{name} wasn't saved")
    for name in sorted(set(saved) & set(reopened)):
        a, b = saved[name], reopened[name]
        if (a["volume"] is None) != (b["volume"] is None) or (a["box"] is None) != (b["box"] is None):
            diffs.append(f"{name} can't be measured")
            continue
        if a["volume"] is not None and abs(a["volume"] - b["volume"]) > VOLUME_TOLERANCE * max(abs(a["volume"]), 1.0):
            diffs.append(f"{name}'s volume {a['volume']:.6g} mm³ reopened as {b['volume']:.6g} mm³")
        if a["box"] is not None and max(abs(x - y) for x, y in zip(a["box"], b["box"])) > BOX_TOLERANCE_MM:
            diffs.append(f"{name}'s bounding box moved")
    return diffs


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def command(folder):
    """The check's command line: the worker's own freecadcmd (sys.argv[0] inside freecadcmd) with its own config
    files in `folder`, at background priority (taskpolicy -b: efficiency cores on Apple Silicon).
    SAVE_CHECK_BACKGROUND=0 runs it at normal priority: tests check what it answers, not how the machine schedules
    it (on a loaded machine a background reopen took over two minutes and the test gave up waiting)."""
    exe = sys.argv[0] if os.path.basename(sys.argv[0]).lower().startswith("freecad") else \
        "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"
    cmd = [exe, "-u", os.path.join(folder, "user.cfg"), "-s", os.path.join(folder, "system.cfg"),
           os.path.join(os.path.dirname(os.path.abspath(__file__)), "save_check.py")]
    background = os.environ.get("SAVE_CHECK_BACKGROUND", "1") != "0" and os.path.exists("/usr/sbin/taskpolicy")
    return (["/usr/sbin/taskpolicy", "-b"] if background else []) + cmd


def check(job):
    """Hash the file, reopen it without a window and compare. Returns the result written to SAVE_CHECK_OUT."""
    import FreeCAD as App
    t0 = time.perf_counter()
    res = {"model": job["path"], "rev": job.get("rev"), "sha_ok": None, "differences": []}
    try:
        res["sha_ok"] = sha256_file(job["path"]) == job["sha256"]
        if not res["sha_ok"]:
            res["differences"].append("the file on disk isn't the one Napkin saved")
        t1 = time.perf_counter()
        doc = App.openDocument(job["path"], hidden=True)
        res["open_ms"] = round((time.perf_counter() - t1) * 1000, 1)
        try:
            t2 = time.perf_counter()
            res["differences"] += compare(job["objects"], summarize(doc))
            res["compare_ms"] = round((time.perf_counter() - t2) * 1000, 1)
        finally:
            App.closeDocument(doc.Name)
    except Exception as e:
        res["differences"].append(f"couldn't reopen it: {type(e).__name__}: {e}")
    res["ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return res


def exit_with_parent():
    """The worker that started this check is gone (killed, crashed): nobody will read the answer, so leave at once
    without FreeCAD's shutdown, which can end in a macOS crash report (H527)."""
    import threading
    parent = os.getppid()

    def watch():
        while True:
            time.sleep(1)
            if os.getppid() != parent:
                os._exit(0)
    threading.Thread(target=watch, daemon=True).start()


def main():
    exit_with_parent()
    out = os.environ["SAVE_CHECK_OUT"]
    try:
        with open(os.environ["SAVE_CHECK_JOB"]) as f:
            res = check(json.load(f))
    except Exception as e:
        res = {"differences": [f"the check couldn't run: {type(e).__name__}: {e}"]}
    with open(out + ".tmp", "w") as f:
        json.dump(res, f)
    os.replace(out + ".tmp", out)


if os.environ.get("SAVE_CHECK_JOB") and not os.environ.get("SAVE_CHECK_RAN"):
    os.environ["SAVE_CHECK_RAN"] = "1"       # freecadcmd runs a script that raised a second time: once is enough
    main()

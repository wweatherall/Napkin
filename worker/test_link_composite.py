# runner: python3 (it starts freecadcmd itself)
"""Composite worker link, units, length protocol, and outside-save test (T194).

Distills test_serve.py, test_model_units.py, test_outside_save.py, and test_length_protocol.py
into one scripted session with settable worker timers (SERVE_IDLE_SAVE_S, SERVE_WATCH_S,
SERVE_IDLE_EXIT) and one persistent FreeCAD helper process.
  python3 worker/test_link_composite.py   (TESTDIR=<folder>; FREECAD=<freecadcmd>)"""
import hashlib
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
import xml.etree.ElementTree as ET
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from test_link import Checks, Deadline, Window, board_ops, freecad_command, fresh_model as _fresh_model, read_only, start_worker, sync, unreadable

tmp = os.path.abspath(os.environ.get("TESTDIR") or tempfile.mkdtemp(prefix="napkin-link-"))
os.makedirs(tmp, exist_ok=True)
checks = Checks("LINK COMPOSITE")
check = checks.check

FAST_ENV = {"SERVE_IDLE_SAVE_S": "0.02", "SERVE_WATCH_S": "0.02", "SERVE_IDLE_EXIT": "0.2"}

# Persistent FreeCAD helper process for direct .FCStd edits, plain files, Meta edits, and Session checks.
FC_HELPER = os.path.join(tmp, "freecad_helper.py")
with open(FC_HELPER, "w") as f:
    f.write('''import json, os, sys, FreeCAD as App
sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["SESSION_SRC"])
print("HELPER_READY", flush=True)
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    req = json.loads(line)
    cmd = req.get("cmd")
    if cmd == "quit":
        break
    if cmd == "plain":
        doc = App.newDocument("Old")
        doc.saveAs(req["model"])
        App.closeDocument(doc.Name)
        print("HELPER_RESP:" + json.dumps({"ok": True}), flush=True)
    elif cmd == "set_meta":
        doc = App.openDocument(req["model"])
        meta = doc.Meta
        for k, v in (req.get("meta") or {}).items():
            if v is None:
                meta.pop(k, None)
            else:
                meta[k] = v
        doc.Meta = meta
        doc.save()
        App.closeDocument(doc.Name)
        print("HELPER_RESP:" + json.dumps({"ok": True}), flush=True)
    elif cmd == "edit":
        doc = App.openDocument(req["model"])
        edits = req.get("meta") or {}
        if edits:
            meta = doc.Meta
            for key, value in edits.items():
                if value is None:
                    meta.pop(key, None)
                else:
                    meta[key] = value
            doc.Meta = meta
        if req.get("label") is not None:
            doc.Label = req["label"]
        add = float(req.get("add", 12))
        if add:
            pads = [o for o in doc.Objects if o.TypeId == "PartDesign::Pad"]
            if pads:
                pads[0].Length = pads[0].Length.Value + add
                if not req.get("plain"):      # a setting Napkin has no action for: the save stays FreeCAD's whole (A71, H639)
                    pads[0].Refine = not pads[0].Refine
            else:
                ex = [o for o in doc.Objects if o.TypeId == "Part::Extrusion"][0]
                ex.LengthFwd = ex.LengthFwd.Value + add
        if req.get("thickness"):
            bodies = [o for o in doc.Objects if o.TypeId == "PartDesign::Body"]
            b = bodies[0]
            tip = b.Tip
            top = max(((i, f) for i, f in enumerate(tip.Shape.Faces, 1)
                       if f.normalAt(*f.Surface.parameter(f.CenterOfMass)).z > 0.99), key=lambda pair: pair[1].Area)[0]
            th = b.newObject("PartDesign::Thickness", "Thickness")
            th.Base = (tip, [f"Face{top}"])
            th.Value = float(req["thickness"])
            th.Reversed = True
        if req.get("plans_only"):
            doc.Front.X = float(req["plans_only"])
        doc.recompute()
        doc.save()
        App.closeDocument(doc.Name)
        print("HELPER_RESP:" + json.dumps({"ok": True}), flush=True)
    elif cmd == "read_label":
        doc = App.openDocument(req["model"])
        label = doc.Label
        App.closeDocument(doc.Name)
        print("HELPER_RESP:" + json.dumps({"ok": True, "label": label}), flush=True)
    elif cmd == "session_meta":
        from session import Session, finalize_fcstd, no_backups
        session = Session(req["model"], fresh=True)
        ops = req["ops"]
        session.sync(ops[:2])
        session.save()
        session.close()
        doc = App.openDocument(req["model"])
        fresh_without_old_key = "NapkinOps" not in doc.Meta
        App.closeDocument(doc.Name)

        session = Session(req["model"])
        old_meta = dict(session.doc.Meta)
        opens_cleanly = (not session.external and [e["op"] for e in session.applied] == ops[:2])
        mismatch = session._file_ops(session.path, session.rev + 1) == []
        session.sync(ops)
        write = session._write
        def fail_write(g, outdir, checkpoints=()):
            meta = session.doc.Meta
            assert meta["NapkinRev"] == "2" and json.loads(meta["NapkinJournal"])["ops"] == ops
            assert "NapkinOps" not in meta
            raise OSError("injected save failure")
        session._write = fail_write
        try:
            session.save()
        except OSError:
            restored = session.rev == 1 and dict(session.doc.Meta) == old_meta
        else:
            restored = False
        session._write = write
        session.save()
        session.rev_ops.clear()
        retried = session.rev == 2 and [e["op"] for e in session._file_ops(session.path, 2)] == ops
        session.close()
        session = Session(req["model"])
        saved_without_old_key = ("NapkinOps" not in session.doc.Meta
                                 and not session.external and [e["op"] for e in session.applied] == ops)
        session.close()
        print("HELPER_RESP:" + json.dumps({
            "ok": True, "mismatch": mismatch, "rollback": restored and retried,
            "one_op_list": fresh_without_old_key and opens_cleanly and saved_without_old_key,
        }), flush=True)
''')

_fc_proc = subprocess.Popen(
    freecad_command(tmp, FC_HELPER),
    env=dict(os.environ, SESSION_SRC=HERE),
    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
)
# Start the first worker in parallel with the FreeCAD helper so their startups overlap.
worker = start_worker(tmp, SERVE_BOARDS_FILE="1", **FAST_ENV)

while True:
    _line = _fc_proc.stdout.readline()
    if not _line or _line.strip() == "HELPER_READY":
        break


def _fc_call(req):
    _fc_proc.stdin.write(json.dumps(req) + "\n")
    _fc_proc.stdin.flush()
    while True:
        line = _fc_proc.stdout.readline()
        if not line:
            raise RuntimeError("freecad helper exited unexpectedly")
        # FreeCAD can leave progress text on the same line as the helper's reply.
        _, marker, reply = line.partition("HELPER_RESP:")
        if marker:
            return json.loads(reply)


def freecad_save(model, add=12, label=None, plain=False, thickness=0, plans_only=0, **meta):
    """FreeCAD makes the first board thicker (and flips its Pad's Refine, which Napkin has no action for; `plain=True`
    leaves that out so Napkin can read the save back as its own actions, H639)."""
    _fc_call({"cmd": "edit", "model": model, "add": add, "label": label, "plain": plain,
              "thickness": thickness, "plans_only": plans_only, "meta": meta})


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def journal(model):
    with zipfile.ZipFile(model) as z:
        root = ET.fromstring(z.read("Document.xml"))
    meta = {i.get("key"): i.get("value") for i in root.findall("./Properties/Property[@name='Meta']/Map/Item")}
    return json.loads(meta["NapkinJournal"])


def meta_units(fcstd):
    with zipfile.ZipFile(fcstd) as z:
        xml = z.read("Document.xml").decode("utf-8", "replace")
    m = re.search(r'<Item key="NapkinUnits" value="([^"]*)"', xml)
    return m.group(1) if m else None


def fresh_model(name):
    return _fresh_model(tmp, name)


def second(w):
    return board_ops(w, rid="r2", bid="b2", origin=(0, 300, 0))


def multi_boards(n):
    ops = []
    for i in range(1, n + 1):
        ops.extend(board_ops(100, rid=f"r{i}", bid=f"b{i}", origin=(0, i * 120, 0), ppid=f"pp{i}"))
    return ops


def thickness(outdir, bid):
    for b in json.load(open(os.path.join(outdir, "bodies.json"))):
        if b["id"] == bid:
            return round(b["world_bbox"][5] - b["world_bbox"][2], 3)
    return None


def wait_outside(win, model, timeout=2, *, fixed=False):
    return win.wait("outside_save", timeout=timeout, model=model, fixed=fixed)


def stray(win):
    return [m for m in win.extra if m.get("cmd") == "outside_save"]


def cycle_win(win, port):
    """Say bye on `win` after opening its replacement so the worker never sees zero clients prematurely."""
    nxt = Window(port)
    win.ask({"cmd": "bye"}, "bye")
    win.drop()
    return nxt


try:
    # --- PART 1: Multi-window serve, ownership, save failures, T110 helpers, drawing export ---
    m1, m2 = fresh_model("serve_one"), fresh_model("serve_two")
    a, b = Window(worker.port), Window(worker.port)
    ha, hb = a.ask({"cmd": "hello", "seq": 11}, "hello"), b.ask({"cmd": "hello", "seq": None}, "hello")
    check("both windows reach the same worker, which says who it is",
          ha and hb and ha["app"] == "napkin" and ha["pid"] == hb["pid"] and len(ha["worker"]) == 32, (ha, hb))

    oa = a.ask({"cmd": "open", "model": m1, "fresh": True, "seq": 12}, "open")
    ob = b.ask({"cmd": "open", "model": m2, "fresh": True}, "open")
    check("each window opens its own model", oa["ok"] and ob["ok"], (oa, ob))
    check("an open reply echoes its seq and model, so a late one can be told apart (T70)",
          oa.get("seq") == 12 and oa["model"] == os.path.abspath(m1), oa)
    sa, sb = sync(a, m1, board_ops(300)), sync(b, m2, board_ops(500))
    vols = [json.load(open(os.path.join(m + "-out", "bodies.json")))[0]["volume_mm3"] for m in (m1, m2)]
    check("both get their own board, in their own document", sa["ok"] and sb["ok"] and vols == [300 * 100 * 18, 500 * 100 * 18],
          (sa.get("error"), sb.get("error"), vols))
    saved = a.wait("saved", timeout=2, model=m1)
    check("the window that owns a model hears when it's saved", saved is not None and saved["model"] == m1, saved)
    # Napkin Assembly (protocol 78): a model kept at P/.napkin/P.FCStd writes P's part files and Assembly after each save
    proj = os.path.join(tmp, "Desk")
    shutil.rmtree(proj, ignore_errors=True)
    mp = os.path.join(proj, ".napkin", "Desk.FCStd")
    os.makedirs(os.path.dirname(mp))
    c = Window(worker.port)
    op = c.ask({"cmd": "open", "model": mp, "fresh": True}, "open")
    check("opening a project's model says which project folder it is",
          op["ok"] and op.get("project") == {"folder": proj, "changed_outside": []}, op)
    sync(c, mp, board_ops(300))
    ps = c.wait("saved", timeout=10, model=mp)
    pw = c.wait("project_written", timeout=10, model=mp)
    written = sorted((pw or {}).get("project", {}).get("written", []))
    check("its save writes the board as its own part file and the Assembly that places it, and says so",
          ps is not None and "project" not in ps and written == ["Desk.FCStd", "parts/Board 1.FCStd"]
          and all(os.path.exists(os.path.join(proj, f)) for f in written), (ps, pw))
    c.close()
    ob2 = b.ask({"cmd": "open", "model": m1, "seq": 13}, "open")
    focus = a.wait("focus", timeout=2, model=m1)
    check("opening a model another window has is refused (one window per model)",
          ob2 and not ob2["ok"] and ob2["error"] == "already_open" and ob2.get("seq") == 13, ob2)
    fl = b.ask({"cmd": "flush", "seq": 14}, "flush")
    check("flush echoes its seq (T70)", fl and fl.get("seq") == 14, fl)
    check("and the window that has it is asked to come forward", focus is not None and focus["model"] == m1, focus)
    sb2 = sync(b, m1, board_ops(50))
    check("a sync on another window's model is refused too", not sb2["ok"] and "another window" in sb2["error"], sb2)
    bye = a.ask({"cmd": "bye", "seq": 15}, "bye")
    check("a window leaving says bye (its model saved and let go)", bye is not None and bye["ok"] and bye.get("seq") == 15, bye)
    a.close()
    ob3 = b.ask({"cmd": "open", "model": m1}, "open")
    check("then the other window can open it, with its work", ob3["ok"] and len(ob3["ops"]) == 2, ob3)

    # T79: a save that fails stays pending, the window is told, timer does not retry, flush retries.
    m3 = fresh_model("readonly_fail")
    ro = os.path.dirname(m3)
    b.ask({"cmd": "open", "model": m3, "fresh": True}, "open")
    sync(b, m3, board_ops(200))
    first = b.wait("saved", timeout=2, model=m3)
    with read_only(ro):
        sync(b, m3, board_ops(250))
        bad = b.wait("save_failed", timeout=2, model=m3)
        check("a save that fails tells the window that owns the model (save_failed: model, rev, error)",
              bad is not None and bad["model"] == m3 and first and bad["rev"] == first["rev"] + 1
              and bad.get("error") == f"PermissionError: the folder {os.path.basename(ro)} is read-only",
              (first, bad))
        time.sleep(0.08)                        # 4x SERVE_IDLE_SAVE_S=0.02: timer doesn't retry a failed save
        fl2 = b.ask({"cmd": "flush", "seq": 17}, "flush")
        tries = [m for m in b.extra if m.get("cmd") == "save_failed"]
        check("the timer doesn't retry a failed save; flush does, and answers not ok with what failed",
              len(tries) == 1 and fl2 and not fl2["ok"] and fl2.get("seq") == 17 and fl2["saved"] == []
              and [f["rev"] for f in fl2["failed"]] == [bad["rev"]] and os.path.basename(m3) in fl2.get("error", ""),
              (len(tries), fl2))
    fl3 = b.ask({"cmd": "flush", "seq": 18}, "flush")
    landed = next((m for m in reversed(b.extra) if m.get("cmd") == "saved"), None)
    jr = journal(m3)
    check("once the folder is writable again the retry saves the same revision, and flush answers ok",
          fl3 and fl3["ok"] and fl3["saved"] == [{"model": m3, "rev": bad["rev"]}] and fl3["failed"] == []
          and landed and landed["rev"] == bad["rev"] and jr["rev"] == bad["rev"] and len(jr["ops"]) == 2
          and not os.path.exists(os.path.join(ro, "readonly_fail.napkin.json")),
          (fl3, landed, jr.get("rev")))
    fl4 = b.ask({"cmd": "flush", "seq": 19}, "flush")
    check("a flush with nothing pending saves nothing and answers ok", fl4["ok"] and fl4["saved"] == [], fl4)
    b.ask({"cmd": "bye"}, "bye")
    b.drop()

    w = Window(worker.port)

    # T125, H249: a drawing sync writes views.json before its reply even when the model can't be saved
    md = fresh_model("drawing_serve")
    md_dir, md_out = os.path.dirname(md), md + "-out"
    w.ask({"cmd": "open", "model": md, "fresh": True}, "open")
    sync(w, md, board_ops(300))
    w.ask({"cmd": "flush", "model": md}, "flush")
    views_file = os.path.join(md_out, "views.json")
    with read_only(md_dir):
        dr_ro = w.ask({"cmd": "sync", "model": md, "oplog": {"units": "mm", "ops": board_ops(320)},
                       "outdir": md_out, "drawing": True}, "sync")
        views_ro = os.path.exists(views_file)
        failed_ro = w.wait("save_failed", timeout=2, model=md)
        has_td_ro = "TechDraw" in zipfile.ZipFile(md).read("Document.xml").decode()
    fl_draw_ok = w.ask({"cmd": "flush", "model": md}, "flush")
    has_td = "TechDraw" in zipfile.ZipFile(md).read("Document.xml").decode()
    baks = [n for n in os.listdir(md_dir) if ".FCBak" in n]
    check("a drawing sync writes views.json even when the model can't be saved, and the save is retried after",
          dr_ro and dr_ro["ok"] and views_ro and failed_ro is not None and fl_draw_ok and fl_draw_ok["ok"]
          and not has_td_ro and has_td and not baks,
          (dr_ro, views_ro, failed_ro, fl_draw_ok, has_td_ro, has_td, baks))
    w = cycle_win(w, worker.port)

    rt_samples = [
        ("8' 3 1/4\"", 2520.95, "in"), ("-8' 3 1/4\"", -2520.95, "in"), ("1' 0\"", 304.8, "in"),
        ("1' 1/2\"", 317.5, "in"), ("-1' 1/2\"", -317.5, "in"), ("99 1/4\"", 2520.95, "in"),
        ("-99 1/4\"", -2520.95, "in"), ("3/4\"", 19.05, "in"), ("-3/4\"", -19.05, "in"),
        ("1/64\"", 25.4 / 64.0, "in"), ("0\"", 0.0, "in"), ("99.25\"", 2520.95, "in"),
        ("0.125\"", 3.175, "in"), ("1.234 m", 1234.0, "m"), ("12.5 cm", 125.0, "cm"),
        ("19.06 mm", 19.06, "mm"), ("-19.1 mm", -19.1, "mm"), ("12", 304.8, "in"),
        ("3/4", 19.05, "in"), ("19mm", 19.0, "in"), ("2.5", 25.0, "cm"), ("1.5", 1500.0, "m"),
    ]
    rt_wrong = []
    for idx, (text, want_mm, du) in enumerate(rt_samples, 10):
        lr = w.ask({"cmd": "length", "request_id": idx, "texts": [text], "default_unit": du}, "length")
        if not lr or not lr.get("ok") or abs(lr["values"][0] - want_mm) > 1e-6:
            rt_wrong.append((text, du, want_mm, lr))
    check("FreeCAD's length_input round-trips all formatted styles and bare-number default_units (P21)",
          not rt_wrong, rt_wrong[:5])

    # --- PART 3: Model units (before first worker quit) ---
    mu1 = fresh_model("units_save_only")
    o = w.ask({"cmd": "open", "model": mu1, "fresh": True}, "open")
    check("new model open reply has no units field", o and o["ok"] and "units" not in o, o)
    su = w.ask({"cmd": "set_units", "model": mu1, "units": "ft-in:1/32"}, "set_units")
    check("set_units succeeds and advances anticipated rev", su and su["ok"] and su["units"] == "ft-in:1/32" and su["rev"] == 1, su)
    bad_su = w.ask({"cmd": "set_units", "model": mu1, "units": "furlongs"}, "set_units")
    check("set_units refuses an unknown units spec", bad_su and not bad_su["ok"], bad_su)
    fl = w.ask({"cmd": "flush", "model": mu1}, "flush")
    check("flush saves the units-only change", fl and fl["ok"] and len(fl["saved"]) == 1 and meta_units(mu1) == "ft-in:1/32",
          (fl, meta_units(mu1)))
    # I143: the model's hyphen style is saved beside its units, per model, and comes back in the open reply.
    mh = fresh_model("hyphens_subtract")
    w.ask({"cmd": "open", "model": mh, "fresh": True}, "open")
    sh = w.ask({"cmd": "set_units", "model": mu1, "units": "ft-in:1/32", "hyphens": "join"}, "set_units")
    sh2 = w.ask({"cmd": "set_units", "model": mh, "units": "in-frac:1/16", "hyphens": "subtract"}, "set_units")
    keep = w.ask({"cmd": "set_units", "model": mu1, "units": "ft-in:1/32"}, "set_units")
    bad_h = w.ask({"cmd": "set_units", "model": mu1, "units": "ft-in:1/32", "hyphens": "sideways"}, "set_units")
    check("set_units takes a hyphen style, keeps it when not given and refuses an unknown one",
          sh and sh["ok"] and sh["hyphens"] == "join" and sh2["hyphens"] == "subtract" and keep["hyphens"] == "join"
          and bad_h and not bad_h["ok"], (sh, sh2, keep, bad_h))
    w.ask({"cmd": "flush", "model": mu1}, "flush")
    w.ask({"cmd": "flush", "model": mh}, "flush")
    w = cycle_win(w, worker.port)
    o1 = w.ask({"cmd": "open", "model": mu1}, "open")
    o2 = w.ask({"cmd": "open", "model": mh}, "open")
    check("two models keep their own hyphen styles across a reopen",
          o1 and o1.get("hyphens") == "join" and o1.get("units") == "ft-in:1/32" and o2 and o2.get("hyphens") == "subtract",
          (o1 and {k: o1.get(k) for k in ("units", "hyphens")}, o2 and {k: o2.get(k) for k in ("units", "hyphens")}))
    w = cycle_win(w, worker.port)

    mu2 = fresh_model("units_rebuild")
    w.ask({"cmd": "open", "model": mu2, "fresh": True}, "open")
    w.ask({"cmd": "set_units", "model": mu2, "units": "in-frac:1/16"}, "set_units")
    many = multi_boards(12)
    s1 = sync(w, mu2, many)
    check("24 actions synced", s1 and s1["ok"], s1)
    s2 = sync(w, mu2, many[:2])
    check("undoing past 20 actions triggers a rebuild", s2 and s2["ok"] and s2["result"]["how"] == "rebuilt", s2)
    w.ask({"cmd": "flush", "model": mu2}, "flush")
    w = cycle_win(w, worker.port)

    mu3 = fresh_model("units_floor_rebuild")
    w.ask({"cmd": "open", "model": mu3, "fresh": True}, "open")
    sync(w, mu3, multi_boards(1))
    w.ask({"cmd": "set_units", "model": mu3, "units": "mm:1"}, "set_units")
    w.ask({"cmd": "flush", "model": mu3}, "flush")
    freecad_save(mu3, add=10.0)
    ev = wait_outside(w, mu3)
    check("outside save noticed before floor-copy rebuild check", ev is not None, ev)
    w.ask({"cmd": "reload", "model": mu3, "outdir": mu3 + "-out"}, "reload")
    w.ask({"cmd": "set_units", "model": mu3, "units": "in-dec:0.01"}, "set_units")
    more = multi_boards(13)
    sync(w, mu3, more)
    s_reb = sync(w, mu3, more[:4])
    check("undoing past 20 steps above floor rebuilds from floor copy", s_reb and s_reb["ok"] and s_reb["result"]["how"] == "rebuilt", s_reb)
    w.ask({"cmd": "flush", "model": mu3}, "flush")
    w = cycle_win(w, worker.port)

    mu4 = fresh_model("units_undo_keeps")
    w.ask({"cmd": "open", "model": mu4, "fresh": True}, "open")
    ops4 = multi_boards(2)
    sync(w, mu4, ops4)
    w.ask({"cmd": "set_units", "model": mu4, "units": "cm:0.1"}, "set_units")
    sync(w, mu4, ops4[:2])
    w.ask({"cmd": "flush", "model": mu4}, "flush")
    check("undo after a units change leaves the units intact", meta_units(mu4) == "cm:0.1", meta_units(mu4))
    w = cycle_win(w, worker.port)

    mu5 = fresh_model("units_old_no_units")
    _fc_call({"cmd": "plain", "model": mu5})
    o5 = w.ask({"cmd": "open", "model": mu5}, "open")
    check("pre-T66 file with no NapkinUnits opens with no units field", o5 and o5["ok"] and "units" not in o5, o5)
    w.ask({"cmd": "set_units", "model": mu5, "units": "m:0.001"}, "set_units")
    w.ask({"cmd": "flush", "model": mu5}, "flush")
    check("and saving writes the chosen units into Meta", meta_units(mu5) == "m:0.001", meta_units(mu5))
    w = cycle_win(w, worker.port)

    mu6 = fresh_model("units_corrupt")
    _fc_call({"cmd": "plain", "model": mu6})
    _fc_call({"cmd": "set_meta", "model": mu6, "meta": {"NapkinFormat": "1", "NapkinUnits": "furlongs"}})
    check("fixture genuinely has NapkinUnits='furlongs'", meta_units(mu6) == "furlongs", meta_units(mu6))
    o6 = w.ask({"cmd": "open", "model": mu6}, "open")
    check("unreadable NapkinUnits ('furlongs') never stops open and reads as unset", o6 and o6["ok"] and "units" not in o6, o6)
    w.ask({"cmd": "set_units", "model": mu6, "units": "in-frac:1/32"}, "set_units")
    w.ask({"cmd": "flush", "model": mu6}, "flush")
    check("subsequent save replaces unreadable Meta with valid units", meta_units(mu6) == "in-frac:1/32", meta_units(mu6))
    w = cycle_win(w, worker.port)

    mu7 = fresh_model("units_outside_reload")
    w.ask({"cmd": "open", "model": mu7, "fresh": True}, "open")
    sync(w, mu7, multi_boards(1))
    w.ask({"cmd": "set_units", "model": mu7, "units": "mm:0.1"}, "set_units")
    w.ask({"cmd": "flush", "model": mu7}, "flush")
    freecad_save(mu7, add=10.0, NapkinUnits="ft-in:1/16")
    ev7 = wait_outside(w, mu7)
    check("outside save detected for reload units check", ev7 is not None, ev7)
    r7 = w.ask({"cmd": "reload", "model": mu7, "outdir": mu7 + "-out"}, "reload")
    check("reload takes the units in FreeCAD's file", r7 and r7["ok"] and r7.get("units") == "ft-in:1/16", r7)
    w = cycle_win(w, worker.port)

    mu8 = fresh_model("units_outside_keep_mine")
    w.ask({"cmd": "open", "model": mu8, "fresh": True}, "open")
    sync(w, mu8, multi_boards(1))
    w.ask({"cmd": "set_units", "model": mu8, "units": "mm:0.1"}, "set_units")
    w.ask({"cmd": "flush", "model": mu8}, "flush")
    freecad_save(mu8, add=10.0, NapkinUnits="ft-in:1/8")
    ev8 = wait_outside(w, mu8)
    check("outside save detected for keep_mine units check", ev8 is not None, ev8)
    w.ask({"cmd": "set_units", "model": mu8, "units": "in-dec:0.001"}, "set_units")
    k8 = w.ask({"cmd": "keep_mine", "model": mu8, "outdir": mu8 + "-out"}, "keep_mine")
    aside8 = (k8 or {}).get("aside") or ""
    check("Keep Napkin's saves the window's units and preserves FreeCAD's in the aside copy",
          k8 and k8["ok"] and meta_units(mu8) == "in-dec:0.001" and aside8 and meta_units(aside8) == "ft-in:1/8",
          (k8, meta_units(mu8), meta_units(aside8) if aside8 else None))
    w = cycle_win(w, worker.port)

    # --- PART 4: Outside saves (part A, before clean quit) ---
    mo1 = fresh_model("quiet")
    out1 = mo1 + "-out"
    w.ask({"cmd": "open", "model": mo1, "fresh": True}, "open")
    ops = board_ops(300)
    sync(w, mo1, ops)
    w.ask({"cmd": "flush", "model": mo1}, "flush")
    freecad_save(mo1)
    fc_sha = sha(mo1)
    ev = wait_outside(w, mo1)
    check("an outside save is noticed without a sync, and the window told", ev is not None and ev["model"] == mo1, ev)
    check("with nothing unsaved it says so, and gives the file's revision", ev and ev["unsaved"] is False and ev["rev"] == 1, ev)
    r = w.ask({"cmd": "reload", "model": mo1, "outdir": out1}, "reload")
    check("reload answers with the model's ops and the board FreeCAD changed",
          r and r["ok"] and r["changed"] == ["b1"] and len(r["ops"]) == 2 and r["dropped"] == [], r)
    check("the reloaded board has FreeCAD's thickness (18 + 12)", thickness(out1, "b1") == 30.0, thickness(out1, "b1"))
    check("undo stops at the FreeCAD change (undo_floor = 2)", r and r["undo_floor"] == 2, r and r["undo_floor"])
    check("reloading leaves FreeCAD's file as it is and writes no sidecars",
          sha(mo1) == fc_sha and not os.path.exists(os.path.splitext(mo1)[0] + ".napkin.json")
          and not os.path.exists(os.path.splitext(mo1)[0] + ".floor.FCStd"))
    bad = sync(w, mo1, ops[:1])
    check("a sync taking back an op below the floor is refused", bad and not bad["ok"] and "FreeCAD" in bad["error"], bad)
    sync(w, mo1, ops + second(200))
    w.ask({"cmd": "flush", "model": mo1}, "flush")
    label_read = _fc_call({"cmd": "read_label", "model": mo1})
    expected_label = os.path.splitext(os.path.basename(mo1))[0]
    with zipfile.ZipFile(mo1) as archive:
        saved_label = ET.fromstring(archive.read("Document.xml")).find("./Properties/Property[@name='Label']/String").get("value")
    check("FreeCAD reopens the saved reload with the model's file stem as its label",
          label_read.get("label") == expected_label and saved_label == expected_label, f"saved label: {saved_label!r}")
    j = journal(mo1)
    check("a later save keeps the floor in the journal", j["floor"] == 2 and len(j["ops"]) == 4, (j.get("floor"), len(j["ops"])))
    check("and no outside save is reported for our own save", wait_outside(w, mo1, 0.15) is None)
    w = cycle_win(w, worker.port)

    # A save Napkin can read (a Pad Length) comes back as its own action, in the history, undoable (H639, A70, H774)
    mp = fresh_model("read_back")
    outp = mp + "-out"
    w.ask({"cmd": "open", "model": mp, "fresh": True}, "open")
    ops = board_ops(300)
    sync(w, mp, ops)
    w.ask({"cmd": "flush", "model": mp}, "flush")
    freecad_save(mp, plain=True)
    evp = wait_outside(w, mp)
    check("unchanged FreeCAD length edit sends freecad=True, branch=False",
          evp is not None and evp.get("freecad") is True and evp.get("branch") is False, evp)
    req_p = {"cmd": "reload", "model": mp, "outdir": outp}
    if evp and evp.get("branch"):
        req_p["branch"] = True
    r = w.ask(req_p, "reload")
    check("a readable FreeCAD save comes back as an action marked in_freecad, with no floor and no branch",
          r and r["ok"] and not r.get("branched") and r["undo_floor"] == 0 and len(r["ops"]) == 3
          and r["ops"][2]["type"] == "property_edit" and r["in_freecad"] == [r["ops"][2]["id"]]
          and not r["tree"]["branches"], r)
    check("the rebuilt board is FreeCAD's thickness (18 + 12)", thickness(outp, "b1") == 30.0, thickness(outp, "b1"))
    w.ask({"cmd": "flush", "model": mp}, "flush")
    check("our rebuild is saved over FreeCAD's file with the mark in the journal",
          journal(mp)["in_freecad"] == r["in_freecad"] and len(journal(mp)["ops"]) == 3, journal(mp).get("in_freecad"))
    back = sync(w, mp, ops)
    check("undo goes through it", back and back["ok"] and thickness(outp, "b1") == 18.0, (back, thickness(outp, "b1")))
    w.ask({"cmd": "flush", "model": mp}, "flush")
    w = cycle_win(w, worker.port)
    # Close and reopen keeps the undone model (18 mm, undo_floor 0)
    op_undone = w.ask({"cmd": "open", "model": mp}, "open")
    sy_undone = sync(w, mp, op_undone["ops"], outdir=outp)
    check("closing and reopening after undo keeps the model from before FreeCAD's save",
          op_undone and op_undone["ok"] and op_undone["undo_floor"] == 0 and not op_undone["external"]
          and len(op_undone["ops"]) == 2 and sy_undone["ok"] and thickness(outp, "b1") == 18.0,
          (op_undone, thickness(outp, "b1")))
    w = cycle_win(w, worker.port)

    # H774 (T549): untranslatable FreeCAD edit (Thickness) with Napkin unchanged -> one FreeCAD floor step (A71)
    m_th = fresh_model("h774_thickness")
    out_th = m_th + "-out"
    w.ask({"cmd": "open", "model": m_th, "fresh": True}, "open")
    sync(w, m_th, board_ops(300), outdir=out_th)
    w.ask({"cmd": "flush", "model": m_th}, "flush")
    vol_before = json.load(open(os.path.join(out_th, "bodies.json")))[0]["volume_mm3"]
    freecad_save(m_th, add=0, thickness=3)
    ev_th = wait_outside(w, m_th)
    check("unchanged FreeCAD Thickness sends freecad=True, branch=False",
          ev_th is not None and ev_th.get("freecad") is True and ev_th.get("branch") is False, ev_th)
    req_th = {"cmd": "reload", "model": m_th, "outdir": out_th}
    if ev_th and ev_th.get("branch"):
        req_th["branch"] = True
    r_th = w.ask(req_th, "reload")
    vol_after = json.load(open(os.path.join(out_th, "bodies.json")))[0]["volume_mm3"]
    check("untranslatable FreeCAD Thickness comes in as one undo-floor step with hollowed solid and no branch",
          r_th and r_th["ok"] and not r_th.get("branched") and r_th["undo_floor"] == 2
          and not r_th.get("in_freecad") and not r_th["tree"]["branches"] and vol_after < vol_before,
          (r_th, vol_before, vol_after))
    w = cycle_win(w, worker.port)

    # H774 (T549): Napkin changed and autosaved after FreeCAD opened -> FreeCAD save becomes a branch, both kept
    m_both = fresh_model("h774_both_autosaved")
    out_both = m_both + "-out"
    w.ask({"cmd": "open", "model": m_both, "fresh": True}, "open")
    ops_v1 = board_ops(300)
    sync(w, m_both, ops_v1, outdir=out_both)
    w.ask({"cmd": "flush", "model": m_both}, "flush")
    fc_copy = m_both + ".fc_open.FCStd"
    shutil.copy2(m_both, fc_copy)
    ops_v2 = ops_v1 + second(200)
    sync(w, m_both, ops_v2, outdir=out_both)
    w.ask({"cmd": "flush", "model": m_both}, "flush")
    freecad_save(fc_copy, add=12, plain=True)
    os.replace(fc_copy, m_both)
    ev_both = wait_outside(w, m_both)
    check("FreeCAD save after Napkin autosaved a newer rev sends freecad=True, branch=True",
          ev_both is not None and ev_both.get("freecad") is True and ev_both.get("branch") is True and ev_both.get("rev") == 1, ev_both)
    r_both = w.ask({"cmd": "reload", "model": m_both, "outdir": out_both, "branch": True}, "reload")
    fc_branch = [b for b in (r_both or {}).get("tree", {}).get("branches", []) if b["op"].get("type") == "freecad_save"]
    check("both-changed non-clashing edit auto-merges FreeCAD's 30 mm b1 on top of Napkin's b2 and keeps the branch",
          r_both and r_both["ok"] and r_both.get("branched") is False and r_both.get("merge_kind") == "auto_merged"
          and [o["id"] for o in r_both["ops"][:4]] == ["r1", "pp1", "r2", "pp2"]
          and len(r_both["ops"]) == 5 and r_both["ops"][4]["type"] == "property_edit"
          and len(fc_branch) == 1 and fc_branch[0]["parent"] == "pp1"
          and thickness(out_both, "b1") == 30.0 and thickness(out_both, "b2") == 18.0, (r_both, fc_branch))
    # Switching to the FreeCAD branch restores FreeCAD's 30 mm board; switching back restores Napkin's two boards
    sync(w, m_both, ops_v1 + [fc_branch[0]["op"]], outdir=out_both)
    fc_branch_t = thickness(out_both, "b1")
    sync(w, m_both, ops_v2, outdir=out_both)
    check("switching to the FreeCAD branch gives its 30 mm board and switching back restores both Napkin boards",
          fc_branch_t == 30.0 and thickness(out_both, "b1") == 18.0 and thickness(out_both, "b2") == 18.0,
          (fc_branch_t, thickness(out_both, "b1"), thickness(out_both, "b2")))
    w = cycle_win(w, worker.port)

    # H774 (T549, I106): plan-page-only FreeCAD save with Napkin unchanged merges into Napkin's line
    m_plan = fresh_model("h774_plans_only")
    out_plan = m_plan + "-out"
    w.ask({"cmd": "open", "model": m_plan, "fresh": True}, "open")
    sync(w, m_plan, board_ops(300), outdir=out_plan)
    ep = w.ask({"cmd": "export_plans", "model": m_plan, "outdir": out_plan}, "export_plans")
    check("export_plans creates the Plans page and saves", ep and ep["ok"], ep)
    freecad_save(m_plan, add=0, plans_only=111)
    ev_plan = wait_outside(w, m_plan)
    check("plans-only FreeCAD save sends freecad=True, branch=True",
          ev_plan is not None and ev_plan.get("freecad") is True and ev_plan.get("branch") is True, ev_plan)
    r_plan = w.ask({"cmd": "reload", "model": m_plan, "outdir": out_plan, "branch": True}, "reload")
    check("plans-only FreeCAD save merges into Napkin's line with plans_merged=True and undo_floor=0",
          r_plan and r_plan["ok"] and r_plan.get("branched") is True and r_plan.get("plans_merged") is True
          and r_plan["undo_floor"] == 0 and len(r_plan["ops"]) == 2, r_plan)
    w = cycle_win(w, worker.port)

    # H774 (T549): unknown opened revision (corrupt NapkinJournal / missing NapkinRev) branches instead of dropping Napkin's line
    m_unk = fresh_model("h774_unknown_rev")
    out_unk = m_unk + "-out"
    w.ask({"cmd": "open", "model": m_unk, "fresh": True}, "open")
    sync(w, m_unk, board_ops(300) + second(200), outdir=out_unk)
    w.ask({"cmd": "flush", "model": m_unk}, "flush")
    freecad_save(m_unk, add=12, NapkinRev=None, NapkinJournal="[")
    ev_unk = wait_outside(w, m_unk)
    check("FreeCAD save with unknown rev/corrupt journal sends freecad=True, branch=True",
          ev_unk is not None and ev_unk.get("freecad") is True and ev_unk.get("branch") is True and ev_unk.get("rev") is None, ev_unk)
    r_unk = w.ask({"cmd": "reload", "model": m_unk, "outdir": out_unk, "branch": True}, "reload")
    check("unknown-rev FreeCAD save branches safely and keeps Napkin's line",
          r_unk and r_unk["ok"] and r_unk.get("branched") is True and len(r_unk["ops"]) == 4
          and thickness(out_unk, "b1") == 18.0 and thickness(out_unk, "b2") == 18.0, r_unk)
    w = cycle_win(w, worker.port)

    mo2 = fresh_model("busy")
    out2 = mo2 + "-out"
    w.ask({"cmd": "open", "model": mo2, "fresh": True}, "open")
    sync(w, mo2, board_ops(300))
    w.ask({"cmd": "flush", "model": mo2}, "flush")
    edit = mo2 + ".edited.FCStd"
    shutil.copy2(mo2, edit)
    freecad_save(edit)
    fc_sha = sha(edit)
    os.kill(worker.proc.pid, signal.SIGSTOP)
    _, stopped = os.waitpid(worker.proc.pid, os.WUNTRACED)
    assert os.WIFSTOPPED(stopped), stopped
    try:
        os.makedirs(out2, exist_ok=True)
        w.send({"cmd": "sync", "model": mo2, "outdir": out2,
                "oplog": {"format": "oplog/0.1", "units": "mm", "ops": board_ops(300) + second(200)}})
        os.replace(edit, mo2)
    finally:
        os.kill(worker.proc.pid, signal.SIGCONT)
    landed = w.wait("sync")
    check("the pending actions land before the outside-save notification", landed and landed["ok"], landed)
    ev = wait_outside(w, mo2)
    check("an outside save with actions unsaved says so", ev and ev["unsaved"] is True, ev)
    time.sleep(0.08)                                     # 4x SERVE_IDLE_SAVE_S=0.02
    check("no autosave writes over the outside save meanwhile", sha(mo2) == fc_sha)
    r = w.ask({"cmd": "reload", "model": mo2, "outdir": out2}, "reload")
    check("the reload takes the actions FreeCAD's save didn't have out of the list",
          r and [o["id"] for o in r["ops"]] == ["r1", "pp1"] and [o["id"] for o in r["dropped"]] == ["r2", "pp2"], r)
    check("b2 is gone from the boards and b1 changed", r["changed"] == ["b1"] and r["removed"] == ["b2"], r)
    sync(w, mo2, board_ops(300) + second(200))
    w.ask({"cmd": "flush", "model": mo2}, "flush")
    j = journal(mo2)
    check("they stay in the journal's history, a branch off where FreeCAD's version began (H640), not a dropped list",
          "dropped" not in j and [b["id"] for b in j["tree"]["archived"][0]["nodes"]] == ["r1", "pp1", "r2", "pp2"], j.get("dropped"))
    w = cycle_win(w, worker.port)

    mo3 = fresh_model("mine")
    out3 = mo3 + "-out"
    w.ask({"cmd": "open", "model": mo3, "fresh": True}, "open")
    sync(w, mo3, board_ops(300))
    w.ask({"cmd": "flush", "model": mo3}, "flush")
    freecad_save(mo3)
    fc_sha = sha(mo3)
    sync(w, mo3, board_ops(300) + second(200))
    wait_outside(w, mo3)
    k = w.ask({"cmd": "keep_mine", "model": mo3, "outdir": out3}, "keep_mine")
    aside = (k or {}).get("aside") or ""
    check("Keep Napkin's copies FreeCAD's file aside as <model>.freecad-<time>.FCStd",
          k and k["ok"] and re.fullmatch(r"mine\.freecad-\d{8}-\d{6}\.FCStd", os.path.basename(aside)) is not None, k)
    check("the copy is FreeCAD's save, byte for byte", os.path.exists(aside) and sha(aside) == fc_sha)
    j = journal(mo3)
    check("then Napkin's version is the model, with every action",
          sha(mo3) != fc_sha and len(j["ops"]) == 4 and "dropped" not in j, len(j["ops"]))
    sync(w, mo3, board_ops(300) + second(220))
    w.ask({"cmd": "flush", "model": mo3}, "flush")
    check("autosave carries on after the choice", journal(mo3)["ops"][2]["size"] == [220, 100])
    check("one choice, one copy: no second outside save after ours", stray(w) == [] and
          len([n for n in os.listdir(os.path.dirname(mo3)) if ".freecad-" in n]) == 1, stray(w))
    w = cycle_win(w, worker.port)

    mo4 = fresh_model("closing")
    w.ask({"cmd": "open", "model": mo4, "fresh": True}, "open")
    sync(w, mo4, board_ops(300))
    w.ask({"cmd": "flush", "model": mo4}, "flush")
    freecad_save(mo4)
    fc_sha = sha(mo4)
    sync(w, mo4, board_ops(300) + second(200))
    wait_outside(w, mo4)
    fl = w.ask({"cmd": "flush", "model": mo4}, "flush")
    asides = [s.get("aside") for s in (fl or {}).get("saved", [])]
    check("a flush of a held model copies FreeCAD's save aside before saving ours",
          fl and fl["ok"] and asides and asides[0] and sha(asides[0]) == fc_sha and len(journal(mo4)["ops"]) == 4, fl)
    w = cycle_win(w, worker.port)

    # Closed model prop-only check prep + older rev prep before clean quit.
    m_prop = fresh_model("prop_only")
    w.ask({"cmd": "open", "model": m_prop, "fresh": True}, "open")
    sync(w, m_prop, board_ops(300))
    w.ask({"cmd": "flush", "model": m_prop}, "flush")
    w = cycle_win(w, worker.port)

    mo5 = fresh_model("older")
    w.ask({"cmd": "open", "model": mo5, "fresh": True}, "open")
    sync(w, mo5, board_ops(300))
    w.ask({"cmd": "flush", "model": mo5}, "flush")
    rev1_5 = mo5 + ".rev1"
    shutil.copy2(mo5, rev1_5)
    sync(w, mo5, board_ops(300) + second(200))
    w.ask({"cmd": "flush", "model": mo5}, "flush")
    freecad_save(rev1_5)
    os.replace(rev1_5, mo5)
    mo5_sha = sha(mo5)
    ev5 = wait_outside(w, mo5)
    check("an outside save of an older revision is noticed", ev5 and ev5["rev"] == 1, ev5)

    q = w.ask({"cmd": "quit", "seq": 16}, "quit")
    check("quit from the last window stops the worker",
          q and q["stopped"] and q.get("seq") == 16
          and Deadline(20).retry(worker.proc.wait) == 0, q)
    w.drop()

    # --- WORKER 2 (after clean quit): verify reopened units, external open, prop-only, outside_save part B ---
    worker = worker.restart()
    w = Window(worker.port)

    check("reopening returns the saved units", w.ask({"cmd": "open", "model": mu1}, "open").get("units") == "ft-in:1/32")
    w = cycle_win(w, worker.port)
    check("units survive a rebuild past 20 undo steps", w.ask({"cmd": "open", "model": mu2}, "open").get("units") == "in-frac:1/16")
    w = cycle_win(w, worker.port)
    check("units survive a floor-copy rebuild without reverting to floor Meta",
          w.ask({"cmd": "open", "model": mu3}, "open").get("units") == "in-dec:0.01")
    w = cycle_win(w, worker.port)

    o5_new = w.ask({"cmd": "open", "model": mo5}, "open")
    check("a new worker opens it as FreeCAD's (external, nothing recovered), the file untouched",
          o5_new and o5_new["external"] and "recovered" not in o5_new and sha(mo5) == mo5_sha
          and not os.path.exists(os.path.splitext(mo5)[0] + ".unmatched.FCStd"), o5_new)
    w = cycle_win(w, worker.port)

    o_ours = w.ask({"cmd": "open", "model": m_prop}, "open")
    check("a file saved by Napkin reopens non-external", o_ours and o_ours["ok"] and o_ours["external"] is False, o_ours)
    w = cycle_win(w, worker.port)
    freecad_save(m_prop, add=0, label="PropOnlyLabel")
    o_prop = w.ask({"cmd": "open", "model": m_prop}, "open")
    check("a FreeCAD save changing only a property (no geometry) while closed opens external",
          o_prop and o_prop["ok"] and o_prop["external"] is True, o_prop)
    w = cycle_win(w, worker.port)

    # 6. Older-revision save in one worker
    mo6 = fresh_model("older_live")
    w.ask({"cmd": "open", "model": mo6, "fresh": True}, "open")
    sync(w, mo6, board_ops(300))
    w.ask({"cmd": "flush", "model": mo6}, "flush")
    rev1_6 = mo6 + ".rev1"
    shutil.copy2(mo6, rev1_6)
    sync(w, mo6, board_ops(300) + second(200))
    w.ask({"cmd": "flush", "model": mo6}, "flush")
    freecad_save(rev1_6)
    os.replace(rev1_6, mo6)
    wait_outside(w, mo6)
    r6 = w.ask({"cmd": "reload", "model": mo6, "outdir": mo6 + "-out"}, "reload")
    check("the actions saved after the revision FreeCAD opened are dropped",
          r6 and [o["id"] for o in r6["ops"]] == ["r1", "pp1"] and [o["id"] for o in r6["dropped"]] == ["r2", "pp2"], r6)
    check("the reload's rev is the session's (2), not the older file's", r6 and r6["rev"] == 2, r6 and r6.get("rev"))
    w = cycle_win(w, worker.port)

    # 7. Undo since revision FreeCAD opened
    mo7 = fresh_model("undone")
    w.ask({"cmd": "open", "model": mo7, "fresh": True}, "open")
    sync(w, mo7, board_ops(300) + second(200))
    w.ask({"cmd": "flush", "model": mo7}, "flush")
    rev1_7 = mo7 + ".rev1"
    shutil.copy2(mo7, rev1_7)
    third = board_ops(150, rid="r3", bid="b3", origin=(0, 600, 0))
    sync(w, mo7, board_ops(300) + third)
    w.ask({"cmd": "flush", "model": mo7}, "flush")
    os.replace(rev1_7, mo7)
    wait_outside(w, mo7)
    r7_u = w.ask({"cmd": "reload", "model": mo7, "outdir": mo7 + "-out"}, "reload")
    check("after an undo the reload keeps the revision's own ops and drops only the newer ones",
          r7_u and [o["id"] for o in r7_u["ops"]] == ["r1", "pp1", "r2", "pp2"]
          and [o["id"] for o in r7_u["dropped"]] == ["r3", "pp3"]
          and r7_u["changed"] == ["b2"] and r7_u["removed"] == ["b3"], r7_u)
    w = cycle_win(w, worker.port)

    # 7b. Rejected action in saved revision
    mo7b = fresh_model("rejected")
    w.ask({"cmd": "open", "model": mo7b, "fresh": True}, "open")
    sync(w, mo7b, board_ops(300) + [{"id": "bad1", "type": "push_pull", "target": {"rect": "r1"}, "distance": 0}])
    w.ask({"cmd": "flush", "model": mo7b}, "flush")
    freecad_save(mo7b)
    wait_outside(w, mo7b)
    r7b = w.ask({"cmd": "reload", "model": mo7b, "outdir": mo7b + "-out"}, "reload")
    check("a reload of a revision with a rejected action keeps only the ops that worked",
          r7b and [o["id"] for o in r7b["ops"]] == ["r1", "pp1"] and r7b["undo_floor"] == 2 and r7b["dropped"] == [], r7b)
    w = cycle_win(w, worker.port)

    # Unreadable outside save leaves live document and floor intact
    broken = fresh_model("unreadable")
    w.ask({"cmd": "open", "model": broken, "fresh": True}, "open")
    ops_b = board_ops(300)
    sync(w, broken, ops_b)
    w.ask({"cmd": "flush", "model": broken}, "flush")
    freecad_save(broken)
    wait_outside(w, broken)
    live_out = broken + "-out"
    first_reload = w.ask({"cmd": "reload", "model": broken, "outdir": live_out}, "reload")
    check("the previous outside edit sets a floor and changes the live board",
          first_reload and first_reload["ok"] and first_reload["undo_floor"] == 2 and thickness(live_out, "b1") == 30.0,
          first_reload)
    freecad_save(broken)
    held_event = wait_outside(w, broken)
    ops_b += second(200)
    sync(w, broken, ops_b)
    with open(broken + ".invalid", "wb") as f:
        f.write(b"invalid FCStd")
    os.replace(broken + ".invalid", broken)
    broken_sha = sha(broken)
    rb = w.ask({"cmd": "reload", "model": broken, "outdir": live_out}, "reload")
    check("an unreadable outside save fails reload while the model is held", held_event and rb and not rb["ok"], rb)
    check("failed reload leaves the outside file intact", sha(broken) == broken_sha)
    os.remove(os.path.join(live_out, "bodies.json"))
    still_live = sync(w, broken, ops_b, outdir=live_out)
    check("after failed reload the live document still exports both boards",
          still_live and still_live["ok"] and thickness(live_out, "b1") == 30.0 and thickness(live_out, "b2") == 18.0,
          still_live)
    kb = w.ask({"cmd": "keep_mine", "model": broken, "outdir": live_out}, "keep_mine")
    check("after failed reload Keep Napkin's copies the unreadable file aside and saves ours",
          kb and kb["ok"] and sha(kb["aside"]) == broken_sha
          and journal(broken)["ops"] == ops_b and journal(broken)["floor"] == 2, kb)
    w = cycle_win(w, worker.port)

    # H098 regressions 1-3
    m_del = fresh_model("deleted_keep_mine")
    out_del = m_del + "-out"
    os.makedirs(out_del, exist_ok=True)
    w.ask({"cmd": "open", "model": m_del, "fresh": True}, "open")
    ops_del = board_ops(300)
    sync(w, m_del, ops_del)
    w.ask({"cmd": "flush", "model": m_del}, "flush")
    freecad_save(m_del)
    wait_outside(w, m_del)
    ops_del += second(200)
    sync(w, m_del, ops_del)
    os.remove(m_del)
    r_del = w.ask({"cmd": "reload", "model": m_del, "outdir": out_del}, "reload")
    k_del = w.ask({"cmd": "keep_mine", "model": m_del, "outdir": out_del}, "keep_mine")
    check("after a deleted outside save fails reload, Keep Napkin's still saves ours",
          r_del and not r_del["ok"] and k_del and k_del["ok"] and os.path.exists(m_del)
          and journal(m_del)["ops"] == ops_del, (r_del, k_del))
    w = cycle_win(w, worker.port)

    m_xml = fresh_model("corrupt_xml")
    out_xml = m_xml + "-out"
    os.makedirs(out_xml, exist_ok=True)
    w.ask({"cmd": "open", "model": m_xml, "fresh": True}, "open")
    sync(w, m_xml, board_ops(300))
    w.ask({"cmd": "flush", "model": m_xml}, "flush")
    bad_zip = m_xml + ".badxml"
    with zipfile.ZipFile(bad_zip, "w") as z:
        z.writestr("Document.xml", "<<<not xml>>>")
    os.replace(bad_zip, m_xml)
    wait_outside(w, m_xml)
    r_xml = w.ask({"cmd": "reload", "model": m_xml, "outdir": out_xml}, "reload")
    check("an outside save with corrupt Document.xml fails reload instead of wiping the model", r_xml and not r_xml["ok"], r_xml)
    w = cycle_win(w, worker.port)

    m_flr = fresh_model("floor_fail")
    out_flr = m_flr + "-out"
    w.ask({"cmd": "open", "model": m_flr, "fresh": True}, "open")
    ops_flr = board_ops(300)
    sync(w, m_flr, ops_flr, outdir=out_flr)
    w.ask({"cmd": "flush", "model": m_flr}, "flush")
    freecad_save(m_flr)
    wait_outside(w, m_flr)
    ops_flr += second(200)
    sync(w, m_flr, ops_flr, outdir=out_flr)
    bodies_flr = os.path.join(out_flr, "bodies.json")
    live_bodies = open(bodies_flr, "rb").read()
    blocked_outdir = os.path.join(out_flr, "blocked")
    open(blocked_outdir, "w").close()
    r_export = w.ask({"cmd": "reload", "model": m_flr, "outdir": blocked_outdir}, "reload")
    check("a failed reload export keeps the last viewport export intact",
          r_export and not r_export["ok"] and open(bodies_flr, "rb").read() == live_bodies, r_export)
    k_flr = w.ask({"cmd": "keep_mine", "model": m_flr, "outdir": out_flr}, "keep_mine")
    km_ops = journal(m_flr)["ops"] if k_flr and k_flr.get("ok") else []
    s_flr = sync(w, m_flr, ops_flr, outdir=out_flr)
    b1_t = thickness(out_flr, "b1") if os.path.exists(bodies_flr) else None
    b2_t = thickness(out_flr, "b2") if os.path.exists(bodies_flr) else None
    check("a reload failure while writing the floor copy leaves the live document intact",
          r_export and not r_export["ok"] and k_flr and k_flr["ok"] and km_ops == ops_flr
          and s_flr and s_flr["ok"] and b1_t == 18.0 and b2_t == 18.0,
          (r_export, k_flr, len(km_ops), b1_t, b2_t))
    w = cycle_win(w, worker.port)

    # H094: 52 more saves, live reload, and journal fallbacks
    def saved_reload_fixture(model):
        w.ask({"cmd": "open", "model": model, "fresh": True}, "open")
        kept = board_ops(300) + second(200) + [
            {"id": "c1", "type": "make_component", "body": "b1", "name": '18 mm " & < 90°'}
        ]
        assert sync(w, model, kept)["ok"]
        assert w.ask({"cmd": "flush", "model": model}, "flush")["ok"]
        rev1 = model + ".rev1.FCStd"
        shutil.copy2(model, rev1)
        recent = list(kept)
        for rev in range(2, 54):
            recent.append({"id": f"r{rev + 1}", "type": "rect", "plane": kept[0]["plane"], "size": [rev, 100]})
            assert sync(w, model, recent)["ok"]
            assert w.ask({"cmd": "flush", "model": model}, "flush")["ok"]
        assert journal(model)["rev"] >= 53
        return rev1, kept, recent[len(kept):]

    m_live = fresh_model("meta_live")
    rev1_live, kept_live, dropped_live = saved_reload_fixture(m_live)
    m_cold = fresh_model("meta_cold")
    rev1_cold = m_cold + ".rev1.FCStd"
    shutil.copy2(m_live, m_cold)
    shutil.copy2(rev1_live, rev1_cold)
    status_live = journal(rev1_live)["status"]
    freecad_save(rev1_live)
    os.replace(rev1_live, m_live)
    wait_outside(w, m_live)
    out_live = m_live + "-out"
    r_live = w.ask({"cmd": "reload", "model": m_live, "outdir": out_live}, "reload")
    check("FreeCAD's rev 1 save keeps both boards' ops and drops newer actions after 52 more saves",
          r_live and r_live["ok"] and [o["id"] for o in r_live["ops"]] == ["r1", "pp1", "r2", "pp2", "c1"]
          and r_live["dropped"] == dropped_live and r_live["undo_floor"] == 5
          and thickness(out_live, "b1") == 30.0 and thickness(out_live, "b2") == 18.0, r_live)
    unchanged = sync(w, m_live, kept_live)
    w.ask({"cmd": "set_units", "model": m_live, "units": "mm:1"}, "set_units")
    w.ask({"cmd": "flush", "model": m_live}, "flush")
    j_live = journal(m_live)
    check("XML quotes, ampersand, angle bracket and degree sign survive with the same canonical op keys",
          r_live and r_live["ops"] == kept_live and unchanged and unchanged["ok"]
          and unchanged["result"]["how"] == "nothing", (r_live, unchanged))
    check("the reload journal saves the kept ops and their results",
          j_live["ops"] == kept_live and j_live["status"] == status_live, j_live.get("status"))
    w = cycle_win(w, worker.port)

    for case, (name, metadata, keep) in enumerate((
        ("an unreadable journal falls back to the live revision", {"NapkinJournal": "["}, True),
        ("a journal with no file revision falls back to no ops", {"NapkinRev": None}, False),
    ), 1):
        mf_c = fresh_model(f"meta_fallback_{case}")
        w.ask({"cmd": "open", "model": mf_c, "fresh": True}, "open")
        kept_c = board_ops(300)
        sync(w, mf_c, kept_c)
        w.ask({"cmd": "flush", "model": mf_c}, "flush")
        rev1_c = mf_c + ".rev1.FCStd"
        shutil.copy2(mf_c, rev1_c)
        sync(w, mf_c, kept_c + second(200))
        w.ask({"cmd": "flush", "model": mf_c}, "flush")
        freecad_save(rev1_c, **metadata)
        os.replace(rev1_c, mf_c)
        wait_outside(w, mf_c)
        rc = w.ask({"cmd": "reload", "model": mf_c, "outdir": mf_c + "-out"}, "reload")
        check(name, rc and rc["ok"] and rc["ops"] == (kept_c if keep else []), rc)
        w = cycle_win(w, worker.port)

    # Prep fixtures for after worker.kill(): crash_mid_reload, meta_cold, and held-deleted
    m_cr = fresh_model("crash_mid_reload")
    w.ask({"cmd": "open", "model": m_cr, "fresh": True}, "open")
    sync(w, m_cr, board_ops(300))
    w.ask({"cmd": "flush", "model": m_cr}, "flush")
    rev1_cr = m_cr + ".rev1"
    shutil.copy2(m_cr, rev1_cr)
    previous_boards = sync(w, m_cr, board_ops(300) + second(200))["result"]["boards"]
    w.ask({"cmd": "flush", "model": m_cr}, "flush")
    # H594: the model still has rev 1's features and NapkinRev, but its embedded
    # NapkinJournal holds rev 2. A restarted worker has no separate history of rev 1.
    ahead = fresh_model("journal_ahead")
    shutil.copy2(rev1_cr, ahead)
    newer = journal(m_cr)
    assert journal(ahead)["rev"] == 1 and newer["rev"] == 2
    freecad_save(ahead, NapkinJournal=json.dumps(newer))
    ahead_sha = sha(ahead)
    freecad_save(rev1_cr)
    os.replace(rev1_cr, m_cr)
    wait_outside(w, m_cr)
    w = cycle_win(w, worker.port)

    # H774 (T549): worker restarts between FreeCAD save and reload — neither version is lost (unchanged AND both-changed)
    m_r_unch = fresh_model("h774_restart_unchanged")
    out_r_unch = m_r_unch + "-out"
    w.ask({"cmd": "open", "model": m_r_unch, "fresh": True}, "open")
    r_unch_prev = sync(w, m_r_unch, board_ops(300), outdir=out_r_unch)["result"]["boards"]
    w.ask({"cmd": "flush", "model": m_r_unch}, "flush")
    freecad_save(m_r_unch, add=12, plain=True)
    ev_r_unch = wait_outside(w, m_r_unch)
    check("H774 restart unchanged: outside_save has freecad=True, branch=False before crash",
          ev_r_unch and ev_r_unch.get("freecad") is True and ev_r_unch.get("branch") is False, ev_r_unch)
    w = cycle_win(w, worker.port)

    m_r_both = fresh_model("h774_restart_both")
    out_r_both = m_r_both + "-out"
    w.ask({"cmd": "open", "model": m_r_both, "fresh": True}, "open")
    sync(w, m_r_both, board_ops(300), outdir=out_r_both)
    w.ask({"cmd": "flush", "model": m_r_both}, "flush")
    fc_rb = m_r_both + ".fc.FCStd"
    shutil.copy2(m_r_both, fc_rb)
    sync(w, m_r_both, board_ops(300) + second(200), outdir=out_r_both)
    w.ask({"cmd": "flush", "model": m_r_both}, "flush")
    freecad_save(fc_rb, add=12, plain=True)
    os.replace(fc_rb, m_r_both)
    m_r_both_sha = sha(m_r_both)
    ev_r_both = wait_outside(w, m_r_both)
    check("H774 restart both-changed: outside_save has freecad=True, branch=True before crash",
          ev_r_both and ev_r_both.get("freecad") is True and ev_r_both.get("branch") is True, ev_r_both)
    w = cycle_win(w, worker.port)

    # m_cold was copied from m_live after 52 saves; now apply FreeCAD's rev 1 save to it.
    freecad_save(rev1_cold)
    os.replace(rev1_cold, m_cold)

    # 8. Held model deleted + window dropped: worker keeps running and answers next window
    mo8 = fresh_model("deleted")
    w.ask({"cmd": "open", "model": mo8, "fresh": True}, "open")
    sync(w, mo8, board_ops(300))
    w.ask({"cmd": "flush", "model": mo8}, "flush")
    freecad_save(mo8)
    wait_outside(w, mo8)
    sync(w, mo8, board_ops(300) + second(200))
    os.remove(mo8)
    w.drop()
    time.sleep(0.05)
    check("a held model's file deleted and its window closed: the worker keeps running", worker.proc.poll() is None,
          worker.proc.poll())
    w = Window(worker.port)
    h_alive = w.ask({"cmd": "hello"}, "hello")
    check("and still answers the next window", h_alive is not None and h_alive.get("ok"), h_alive)

    # Worker.kill + Worker.restart
    worker.kill()
    gone = w.wait("hello", timeout=5)
    w.drop()
    worker = worker.restart()
    w = Window(worker.port)
    h_re = w.ask({"cmd": "hello"}, "hello")
    check("helper Worker.kill ends the link (wait returns None) and restart gives a worker answering hello",
          gone is None and h_re and h_re.get("ok") and h_re.get("app") == "napkin", (gone, h_re))

    # --- WORKER 3 (after kill): crash_mid_reload, meta_cold, then idle_exit ---
    out_cr = m_cr + "-out"
    os.makedirs(out_cr, exist_ok=True)
    r_cr = w.ask({"cmd": "reload", "model": m_cr, "outdir": out_cr, "previous_boards": previous_boards}, "reload")
    check("a retried reload on a new worker after a crash drops post-rev ops and keeps the rev",
          r_cr and r_cr["ok"] and [o["id"] for o in r_cr["ops"]] == ["r1", "pp1"]
          and r_cr["undo_floor"] == 2 and r_cr["dropped"] == []
          and r_cr["rev"] == 1 and r_cr["changed"] == ["b1"] and r_cr["removed"] == ["b2"]
          and thickness(out_cr, "b1") == 30.0 and thickness(out_cr, "b2") is None, r_cr)
    w = cycle_win(w, worker.port)

    out_ahead = ahead + "-out"
    request = {"cmd": "reload", "model": ahead, "outdir": out_ahead}
    refused = w.ask(dict(request, branch=True), "reload")
    check("journal ahead of the file: a restarted worker refuses to branch and leaves the source intact",
          refused and not refused["ok"] and "restarted" in refused["error"] and sha(ahead) == ahead_sha, refused)
    recovered = w.ask(request, "reload")
    # No matching revision to replay. Keep FreeCAD's solid, and offer all successful ops as dropped.
    check("journal ahead of the file: reload keeps the newer revision and drops its ops without replay",
          recovered and recovered["ok"] and recovered["rev"] == newer["rev"]
          and recovered["ops"] == [] and recovered["undo_floor"] == 0 and recovered["dropped"] == newer["ops"]
          and thickness(out_ahead, "b1") == 30.0 and thickness(out_ahead, "b2") is None
          and sha(ahead) == ahead_sha, recovered)
    w.ask({"cmd": "set_units", "model": ahead, "units": "mm:1"}, "set_units")
    w.ask({"cmd": "flush", "model": ahead}, "flush")
    saved = journal(ahead)
    check("journal ahead of the file: the next save records each of them once, as a branch (H640)",
          saved["rev"] == newer["rev"] + 1 and saved["ops"] == []
          and "dropped" not in saved and [b["op"] for b in saved["tree"]["branches"]] == newer["ops"], saved)
    w = cycle_win(w, worker.port)

    out_cold = m_cold + "-out"
    r_cold = w.ask({"cmd": "reload", "model": m_cold, "outdir": out_cold}, "reload")
    check("FreeCAD's rev 1 save keeps both boards' ops and drops newer actions after worker restart",
          r_cold and r_cold["ok"] and [o["id"] for o in r_cold["ops"]] == ["r1", "pp1", "r2", "pp2", "c1"]
          and r_cold["dropped"] == [] and r_cold["undo_floor"] == 5
          and thickness(out_cold, "b1") == 30.0 and thickness(out_cold, "b2") == 18.0, r_cold)
    w = cycle_win(w, worker.port)

    # H774 (T549): verify both worker-restart cases on the new worker
    r_ru = w.ask({"cmd": "reload", "model": m_r_unch, "outdir": out_r_unch, "previous_boards": r_unch_prev}, "reload")
    check("H774 restart unchanged: reload on restarted worker brings in FreeCAD's 30 mm edit as undoable action",
          r_ru and r_ru["ok"] and not r_ru.get("branched") and r_ru["undo_floor"] == 0
          and len(r_ru["ops"]) == 3 and r_ru["ops"][2]["type"] == "property_edit"
          and r_ru["changed"] == ["b1"] and thickness(out_r_unch, "b1") == 30.0, r_ru)
    ru_back = sync(w, m_r_unch, board_ops(300), outdir=out_r_unch)
    check("H774 restart unchanged: undoing restores Napkin's 18 mm board",
          ru_back and ru_back["ok"] and thickness(out_r_unch, "b1") == 18.0, (ru_back, thickness(out_r_unch, "b1")))
    w = cycle_win(w, worker.port)

    r_rb1 = w.ask({"cmd": "reload", "model": m_r_both, "outdir": out_r_both, "branch": True}, "reload")
    r_rb2 = w.ask({"cmd": "reload", "model": m_r_both, "outdir": out_r_both, "branch": True}, "reload")
    check("H774 restart both-changed: restarted worker refuses branch reload (and retry) leaving FreeCAD's file untouched",
          r_rb1 and not r_rb1["ok"] and "restarted" in r_rb1["error"]
          and r_rb2 and not r_rb2["ok"] and "restarted" in r_rb2["error"]
          and sha(m_r_both) == m_r_both_sha, (r_rb1, r_rb2))
    w = cycle_win(w, worker.port)

    w.ask({"cmd": "bye"}, "bye")
    w.drop()

    idle_limit = Deadline(5)
    try:
        code = idle_limit.retry(worker.proc.wait)
    except subprocess.TimeoutExpired:
        code = None
    check("a worker stops by itself after the last window leaves (SERVE_IDLE_EXIT)",
          code == 0 and time.monotonic() < idle_limit.expires, (code, round(time.monotonic() - idle_limit.started, 2)))

    # Session-boundary Meta checks (via persistent FreeCAD helper)
    sm = _fc_call({"cmd": "session_meta", "model": fresh_model("meta_failed_save"),
                   "ops": board_ops(300) + second(200)})
    check("a journal whose revision isn't the file's falls back to no ops", sm["mismatch"], sm)
    check("a failed save restores Meta and a retry saves the new revision and journal", sm["rollback"], sm)
    check("a save writes only NapkinJournal (no NapkinOps) and reopens with the same ops", sm["one_op_list"], sm)

    # T200: who may write a model, and when (fast timers so only the path under test saves).
    from journal_file import read_journal
    own_dir = os.path.join(tmp, "ownership")
    os.makedirs(own_dir, exist_ok=True)

    def width(model):
        j = read_journal(model) if os.path.exists(model) else None
        return j["ops"][0]["size"][0] if j else None

    def raw(model):
        with open(model, "rb") as f:
            return f.read()

    def put(model, data):
        with open(model + ".new", "wb") as f:
            f.write(data)
        os.replace(model + ".new", model)

    def saved_model(win, name, mm=300):
        m = _fresh_model(own_dir, name)
        win.ask({"cmd": "open", "model": m, "fresh": True}, "open")
        sync(win, m, board_ops(mm))
        win.ask({"cmd": "flush", "model": m}, "flush")
        win.extra.clear()
        return m

    def hung_up(win):
        def recv(remaining):
            win.sock.settimeout(remaining)
            return win.sock.recv(65536)
        try:
            return Deadline(2).retry(recv, socket.timeout) == b""
        except (socket.timeout, OSError):
            return not isinstance(sys.exc_info()[1], socket.timeout)

    def opens(win, model):
        return win.ask({"cmd": "open", "model": model}, "open")

    pool = ThreadPoolExecutor(max_workers=2)
    def prestart(tag, **env):
        return pool.submit(start_worker, os.path.join(own_dir, f"w_{tag}"), **env)

    f_own = prestart("own", SERVE_IDLE_SAVE_S="60", SERVE_WATCH_S="0.02")
    f_tw = prestart("tw", SERVE_IDLE_SAVE_S="0.4", SERVE_WATCH_S="60")
    own = f_own.result()
    try:
        a, b = Window(own.port), Window(own.port)
        ma, mb = saved_model(a, "quit_a"), saved_model(b, "quit_b")
        sync(a, ma, board_ops(310))
        sync(b, mb, board_ops(320))
        q = a.ask({"cmd": "quit"}, "quit")
        check("a window that quits while another stays saves only its own models, and the worker stays",
              q and q["ok"] and q["stopped"] is False and [x["model"] for x in q["saved"]] == [ma]
              and hung_up(a) and width(ma) == 310 and width(mb) == 300 and own.proc.poll() is None
              and sync(b, mb, board_ops(330))["ok"], (q, width(ma), width(mb)))
        a.drop()

        a = Window(own.port)
        m = saved_model(a, "bye")
        sync(a, m, board_ops(340))
        before = width(m)
        bye = a.ask({"cmd": "bye"}, "bye")
        got = opens(b, m)
        check("bye on an unsaved model saves it before another window can open it, and the worker hangs up",
              before == 300 and bye and bye["ok"] and [x["model"] for x in bye["saved"]] == [m] and width(m) == 340
              and hung_up(a) and got["ok"] and got["ops"][0]["size"][0] == 340, (before, bye, got))
        a.drop()

        a = Window(own.port)
        m = saved_model(a, "dropped")
        sync(a, m, board_ops(350))
        a.drop()
        deadline = Deadline(3)
        while width(m) != 350 and deadline.remaining():
            time.sleep(0.02)
        got = opens(b, m)
        check("a window that vanishes without bye has its model saved and freed for another window",
              got["ok"] and got["ops"][0]["size"][0] == 350 and width(m) == 350, (got, width(m)))

        a = Window(own.port)
        m1_own = saved_model(a, "switch_one")
        sync(a, m1_own, board_ops(360))
        m2_own = _fresh_model(own_dir, "switch_two")
        a.ask({"cmd": "open", "model": m2_own, "fresh": True}, "open")
        left_saved = width(m1_own)
        got = opens(b, m1_own)
        check("a window that moves to another model saves the one it left and frees it",
              left_saved == 360 and got["ok"], (left_saved, got))
        sync(b, m1_own, board_ops(370))
        bye = a.ask({"cmd": "bye"}, "bye")
        check("a window's leaving doesn't save a model it left earlier, now another window's",
              bye and m1_own not in [x["model"] for x in bye["saved"]] and width(m1_own) == 360, (bye, width(m1_own)))
        a.drop()

        a = Window(own.port)
        m = saved_model(a, "refused")
        on_disk = raw(m)
        out = m + "-out"
        asks = {"open": {"fresh": True}, "sync": {"outdir": out, "oplog": {"units": "mm", "ops": board_ops(999)}},
                "reload": {"outdir": out}, "keep_mine": {}, "set_units": {"units": "in"},
                "inspect_properties": {"request_id": "q7", "body": "b1"},
                "face_grid": {"request_id": "q9", "body": "b1", "normal": [0, 0, 1], "point": [0, 0, 18]},
                "drawing_at": {"request_id": "q10", "body": "b1", "normal": [0, 0, 1], "point": [0, 0, 18]},
                "without_step": {"request_id": "q11", "body": "b1", "object": "Pad", "of": [], "outdir": out}}
        replies = {c: b.ask(dict(extra, cmd=c, model=m), c) for c, extra in asks.items()}
        focus = a.wait("focus", timeout=2, model=m)
        a.ask({"cmd": "flush"}, "flush")
        check("every request for a model another window has is refused and changes nothing, inspect included",
              all(r and not r["ok"] for r in replies.values())
              and all(re.search("another window|already_open", r["error"]) for r in replies.values())
              and replies["inspect_properties"].get("request_id") == "q7" and replies["face_grid"].get("request_id") == "q9" and focus and focus["ok"] is True
              and raw(m) == on_disk and opens(a, m)["ops"][0]["size"][0] == 300, replies)
        a.ask({"cmd": "bye"}, "bye")
        a.drop()

        a = Window(own.port)
        m = saved_model(a, "inspected")
        a.ask({"cmd": "bye"}, "bye")
        a.drop()
        a = Window(own.port)
        seen = a.ask({"cmd": "inspect_properties", "model": m, "request_id": "q8", "body": "b1"}, "inspect_properties")
        got = opens(b, m)
        check("inspecting a free model answers with its properties and takes the model for that window",
              seen and seen["ok"] is True and seen["request_id"] == "q8" and seen["model"] == m and seen["properties"]
              and not got["ok"] and got["error"] == "already_open", (seen, got))
        a.ask({"cmd": "bye"}, "bye")
        a.drop()

        a = Window(own.port)
        m = saved_model(a, "reopen_held")
        freecad_save(m, add=12)
        noticed = wait_outside(a, m)
        got = opens(a, m)
        sy = sync(a, m, got["ops"] + board_ops(200, "r2", "b2", origin=(0, 300, 0)))
        fl = a.ask({"cmd": "flush", "model": m}, "flush")
        check("opening a waiting model again takes FreeCAD's file, and saving goes on with no copy aside",
              noticed and got["ok"] and got["external"] and fl["ok"] and len(fl["saved"]) == 1
              and "aside" not in fl["saved"][0] and len(read_journal(m)["ops"]) == 4, (noticed, sy, fl))

        m = saved_model(a, "reload_drops")
        sync(a, m, board_ops(390))
        time.sleep(0.05)
        freecad_save(m, add=12)
        noticed = wait_outside(a, m)
        theirs = raw(m)
        rl = a.ask({"cmd": "reload", "model": m, "outdir": m + "-out"}, "reload")
        fl = a.ask({"cmd": "flush", "model": m}, "flush")
        check("after taking FreeCAD's version, the actions Napkin hadn't saved are never written over it",
              noticed and noticed["unsaved"] and rl["ok"] and fl["ok"] and fl["saved"] == [] and raw(m) == theirs,
              (noticed, rl, fl))

        m = saved_model(a, "reload_names")
        before_rn = sync(a, m, board_ops(300) + board_ops(200, "r2", "b2", origin=(0, 300, 0)))
        a.ask({"cmd": "flush", "model": m}, "flush")
        freecad_save(m, add=12)
        noticed = wait_outside(a, m)
        rl = a.ask({"cmd": "reload", "model": m, "outdir": m + "-out"}, "reload")
        was = {e["id"]: e["mesh"] for e in before_rn["result"]["boards"]}
        now = {e["id"]: e["mesh"] for e in rl["boards"]}
        check("after a reload, the mesh files of unchanged boards keep their names",
              noticed and was.keys() == now.keys() == {"b1", "b2"} and now["b2"] == was["b2"] and now["b1"] != was["b1"]
              and sorted(os.listdir(os.path.join(m + "-out", "meshes"))) == sorted(now.values()), (was, now))

        m = saved_model(a, "keep_idle")
        ours = width(m)
        theirs = raw(saved_model(Window(own.port), "other_file", 555))
        put(m, theirs)
        noticed = wait_outside(a, m)
        kept = a.ask({"cmd": "keep_mine", "model": m}, "keep_mine")
        check("Keep Napkin's writes over FreeCAD's save even with nothing unsaved, and keeps FreeCAD's aside",
              noticed and noticed["ok"] is True and kept["ok"] is True and width(m) == ours
              and kept["aside"] and raw(kept["aside"]) == theirs, (noticed, kept, width(m)))

        # Vanishing window mid-request on the same long-idle worker.
        mo = saved_model(b, "bystander", 500)
        sync(b, mo, board_ops(510))
        mv = saved_model(a, "vanishing")
        a.send({"cmd": "sync", "model": mv, "outdir": mv + "-out", "delay_ms": 250,
                "oplog": {"units": "mm", "ops": board_ops(480)}})
        time.sleep(0.05)
        a.drop()
        time.sleep(0.35)
        fl = b.ask({"cmd": "flush"}, "flush", timeout=5)
        check("a window that dies mid-request doesn't take the worker, or another window's unsaved work, with it",
              own.proc.poll() is None and fl and fl["ok"] and width(mo) == 510 and width(mv) == 480,
              (own.proc.poll(), fl, width(mo), width(mv)))
        b.drop()
    finally:
        own.stop()

    f_bw = prestart("bw", SERVE_IDLE_SAVE_S="0.4", SERVE_WATCH_S="60", SERVE_MAX_UNSAVED_S="0.6")
    tw = f_tw.result()
    try:
        a = Window(tw.port)
        m = saved_model(a, "just_before")
        theirs = raw(saved_model(Window(tw.port), "other_two", 556))
        sync(a, m, board_ops(410))
        put(m, theirs)
        noticed = wait_outside(a, m)
        time.sleep(0.4)
        check("a FreeCAD save that lands just before Napkin's autosave is not written over",
              noticed and noticed["unsaved"] and raw(m) == theirs, (noticed, width(m)))

        m = saved_model(a, "quiet")
        sync(a, m, board_ops(420))
        for _ in range(5):
            time.sleep(0.1)
            a.ask({"cmd": "hello"}, "hello")
        busy = width(m)
        landed = a.wait("saved", timeout=2, model=m)
        a.send({"cmd": "sync", "model": m, "outdir": m + "-out", "delay_ms": 450,
                "oplog": {"units": "mm", "ops": board_ops(430)}})
        a.wait("sync")
        early = a.wait("saved", timeout=0.3, model=m, fixed=True)
        late = a.wait("saved", timeout=2, model=m)
        check("autosave waits for a quiet moment, counted from the last reply",
              busy == 300 and landed and landed["ok"] is True and early is None and late and width(m) == 430,
              (busy, landed, early, late))

        m = saved_model(a, "retry_on_change")
        with read_only(os.path.dirname(m)):
            sync(a, m, board_ops(440))
            failed = a.wait("save_failed", timeout=2, model=m)
        sync(a, m, board_ops(450))
        again = a.wait("saved", timeout=2, model=m)
        check("after a failed save, the next change is saved by itself",
              failed and failed["ok"] is False and again and width(m) == 450, (failed, again, width(m)))
        a.drop()
    finally:
        tw.stop()

    f_ex = prestart("ex", SERVE_IDLE_SAVE_S="0.05", SERVE_WATCH_S="0.1", SERVE_IDLE_EXIT="0.25")
    bw = f_bw.result()
    try:
        a = Window(bw.port)
        busy = Window(bw.port)
        m = saved_model(a, "held_off")
        sync(a, m, board_ops(470))
        landed = None
        start = time.monotonic()
        while landed is None and time.monotonic() - start < 3:     # another window never lets the worker go quiet
            busy.ask({"cmd": "hello"}, "hello")
            time.sleep(0.1)
            landed = a.wait("saved", timeout=0.01, model=m, fixed=True)
        took = time.monotonic() - start
        check("a busy window doesn't hold another model's save off past SERVE_MAX_UNSAVED_S",
              landed and landed["ok"] is True and width(m) == 470 and 0.5 <= took < 2.0, (landed, width(m), took))
        a.drop()
        busy.drop()
    finally:
        bw.stop()

    f_kw0 = prestart("kw0", SERVE_IDLE_SAVE_S="0.05", SERVE_WATCH_S="0.1", SERVE_BOARDS_FILE="1")
    ex = f_ex.result()
    try:
        a = Window(ex.port)
        m = saved_model(a, "last_try")
        with read_only(os.path.dirname(m)):
            sync(a, m, board_ops(470))
            failed = a.wait("save_failed", timeout=2, model=m)
            a.drop()
            time.sleep(0.1)
        still = width(m)
        code = Deadline(5).retry(ex.proc.wait)
        check("a worker stopping with no windows left tries a failed save once more first",
              failed and still == 300 and code == 0 and width(m) == 470, (failed, still, code, width(m)))
    finally:
        if ex.proc.poll() is None:
            ex.kill()

    # Outside-save watcher checks + H590: Keep Napkin's after losing the original worker (T271)
    kw = f_kw0.result()
    f_kw1 = prestart("kw1", SERVE_IDLE_SAVE_S="0.05", SERVE_WATCH_S="0.1", SERVE_BOARDS_FILE="1")
    try:
        a = Window(kw.port)
        m = saved_model(a, "touched")
        os.utime(m, (time.time() + 5, time.time() + 5))
        noticed = wait_outside(a, m, timeout=0.25, fixed=True)
        sync(a, m, board_ops(460))
        landed = a.wait("saved", timeout=2, model=m)
        check("a file touched but unchanged is not a FreeCAD save, and Napkin goes on saving",
              noticed is None and landed and width(m) == 460, (noticed, landed))

        m = saved_model(a, "keep_fails")
        put(m, raw(saved_model(Window(kw.port), "third_file", 559)))
        noticed = wait_outside(a, m)
        os.remove(m)
        with read_only(os.path.dirname(m)):
            kept = a.ask({"cmd": "keep_mine", "model": m}, "keep_mine")
        sync(a, m, board_ops(400))
        waiting = a.wait("saved", timeout=0.2, model=m, fixed=True)
        check("a Keep Napkin's that can't save says why, and no autosave follows: the model goes on waiting",
              noticed and not kept["ok"] and "read-only" in kept["error"] and waiting is None
              and not os.path.exists(m), (noticed, kept, waiting))

        m = saved_model(a, "being_written")
        versions = [raw(saved_model(Window(kw.port), f"version_{n}", 557 + n)) for n in (0, 1)]
        early = None
        for n in range(10):
            put(m, versions[n % 2])
            early = early or wait_outside(a, m, timeout=0.02, fixed=True)
        noticed = wait_outside(a, m)
        check("a file still being written isn't reported until it holds still",
              early is None and noticed is not None, (early, noticed))
        a.drop()

        # Control: same worker keeps 18 mm b1 and copies FreeCAD's 30 mm save aside
        w_ctrl = Window(kw.port)
        m_ctrl = fresh_model("keep_ctrl")
        out_ctrl = m_ctrl + "-out"
        os.makedirs(out_ctrl, exist_ok=True)
        w_ctrl.ask({"cmd": "open", "model": m_ctrl, "fresh": True}, "open")
        sync(w_ctrl, m_ctrl, board_ops(300))
        w_ctrl.ask({"cmd": "flush", "model": m_ctrl}, "flush")
        check("H590 control starts at 18 mm", thickness(out_ctrl, "b1") == 18.0, thickness(out_ctrl, "b1"))
        freecad_save(m_ctrl, add=12)
        fc_ctrl_sha = sha(m_ctrl)
        ev_ctrl = wait_outside(w_ctrl, m_ctrl)
        k_ctrl = w_ctrl.ask({"cmd": "keep_mine", "model": m_ctrl, "outdir": out_ctrl}, "keep_mine")
        sync(w_ctrl, m_ctrl, board_ops(300) + second(200))
        w_ctrl.ask({"cmd": "flush", "model": m_ctrl}, "flush")
        aside_ctrl = (k_ctrl or {}).get("aside") or ""
        check("H590 control Keep Napkin's stays 18 mm, keeps b2 and copies FreeCAD's save aside",
              ev_ctrl and k_ctrl and k_ctrl["ok"] and aside_ctrl and sha(aside_ctrl) == fc_ctrl_sha
              and thickness(out_ctrl, "b1") == 18.0 and thickness(out_ctrl, "b2") == 18.0,
              (k_ctrl, thickness(out_ctrl, "b1"), thickness(out_ctrl, "b2")))
        w_ctrl.drop()

        # Crash case: worker killed during outside-save wait, replacement worker cannot recover original 18 mm base
        w_cr = Window(kw.port)
        m_cr2 = fresh_model("keep_crash")
        out_cr2 = m_cr2 + "-out"
        os.makedirs(out_cr2, exist_ok=True)
        o_cr0 = w_cr.ask({"cmd": "open", "model": m_cr2, "fresh": True}, "open")
        old_cr_sid = o_cr0["session_id"]
        sync(w_cr, m_cr2, board_ops(300))
        w_cr.ask({"cmd": "flush", "model": m_cr2}, "flush")
        check("H590 crash case starts at 18 mm", thickness(out_cr2, "b1") == 18.0, thickness(out_cr2, "b1"))
        freecad_save(m_cr2, add=12)
        fc_cr_sha = sha(m_cr2)
        wait_outside(w_cr, m_cr2)
        kw.kill()
        w_cr.drop()
        kw = f_kw1.result()
        f_kw2 = prestart("kw2", SERVE_IDLE_SAVE_S="0.05", SERVE_WATCH_S="0.1", SERVE_BOARDS_FILE="1")
        w_cr = Window(kw.port)
        k_cr = w_cr.ask({"cmd": "keep_mine", "model": m_cr2, "outdir": out_cr2,
                         "session_id": old_cr_sid, "keep_token": "tok-crash-1", "retry": False}, "keep_mine")
        asides_cr = [n for n in os.listdir(os.path.dirname(m_cr2)) if n.startswith("keep_crash.freecad-")]
        check("H590 replacement worker refuses Keep Napkin's before writing and leaves FreeCAD's file intact",
              k_cr and not k_cr["ok"] and k_cr.get("recoverable") is False and k_cr.get("uncertain") is False
              and "FreeCAD’s file is unchanged." in k_cr.get("error", "")
              and sha(m_cr2) == fc_cr_sha and asides_cr == [], (k_cr, asides_cr))

        # Replacement worker with path already opened from FreeCAD's file
        o_cr = w_cr.ask({"cmd": "open", "model": m_cr2}, "open")
        k_opened = w_cr.ask({"cmd": "keep_mine", "model": m_cr2, "outdir": out_cr2,
                             "session_id": old_cr_sid, "keep_token": "tok-crash-2", "retry": False}, "keep_mine")
        asides_opened = [n for n in os.listdir(os.path.dirname(m_cr2)) if n.startswith("keep_crash.freecad-")]
        check("H590 replacement worker with path already opened from FreeCAD's file still refuses Keep Napkin's",
              o_cr and o_cr["ok"] and o_cr["external"] is True
              and k_opened and not k_opened["ok"] and k_opened.get("recoverable") is False
              and sha(m_cr2) == fc_cr_sha and asides_opened == [], (k_opened, asides_opened))
        w_cr.drop()

        # Real lost reply: send keep_mine with keep_token, kill worker after disk write without reading reply;
        # retry with the same keep_token proves completion without overwriting or adding a second aside.
        w_done = Window(kw.port)
        m_done = fresh_model("keep_after_save")
        out_done = m_done + "-out"
        os.makedirs(out_done, exist_ok=True)
        o_done = w_done.ask({"cmd": "open", "model": m_done, "fresh": True}, "open")
        old_done_sid = o_done["session_id"]
        sync(w_done, m_done, board_ops(300))
        w_done.ask({"cmd": "flush", "model": m_done}, "flush")
        put(m_done, raw(m_cr2))
        fc_done_sha = sha(m_done)
        wait_outside(w_done, m_done)
        w_done.send({"cmd": "keep_mine", "model": m_done, "outdir": out_done,
                     "session_id": old_done_sid, "keep_token": "tok-lost-reply", "retry": False})
        end_write = time.monotonic() + 10
        while sha(m_done) == fc_done_sha and time.monotonic() < end_write:
            time.sleep(0.02)
        saved_sha = sha(m_done)
        kw.kill()                                           # real lost reply: never read keep_mine's response
        w_done.drop()
        kw = f_kw2.result()
        f_kw3 = prestart("kw3", SERVE_IDLE_SAVE_S="0.05", SERVE_WATCH_S="0.1", SERVE_BOARDS_FILE="1")
        w_done = Window(kw.port)
        k_retry = w_done.ask({"cmd": "keep_mine", "model": m_done, "outdir": out_done,
                              "session_id": old_done_sid, "keep_token": "tok-lost-reply", "retry": True}, "keep_mine")
        asides_done = [n for n in os.listdir(os.path.dirname(m_done)) if n.startswith("keep_after_save.freecad-")]
        check("H590 real lost reply retry proves exact keep_token on disk without overwriting or adding a second aside",
              k_retry and k_retry["ok"] and k_retry["aside"] is None and k_retry["rev"] == 2
              and sha(m_done) == saved_sha and len(asides_done) == 1,
              (k_retry, asides_done))

        # Now FreeCAD saves again, and a second replacement worker gets a retry with the old keep_token:
        # must report uncertain (never claim unchanged) and not overwrite the newer outside save.
        put(m_done, raw(m_cr2))
        newer_fc_sha = sha(m_done)
        kw.kill()
        w_done.drop()
        kw = f_kw3.result()
        f_kw4 = prestart("kw4", SERVE_IDLE_SAVE_S="0.05", SERVE_WATCH_S="0.1", SERVE_BOARDS_FILE="1")
        w_done = Window(kw.port)
        k_newer = w_done.ask({"cmd": "keep_mine", "model": m_done, "outdir": out_done,
                              "session_id": old_done_sid, "keep_token": "tok-lost-reply", "retry": True}, "keep_mine")
        check("H590 uncertain retry on replacement worker does not overwrite a newer outside save or claim unchanged",
              k_newer and not k_newer["ok"] and k_newer.get("recoverable") is False and k_newer.get("uncertain") is True
              and "unchanged" not in k_newer.get("error", "") and sha(m_done) == newer_fc_sha, k_newer)

        # Missing/corrupt file on replacement worker does not claim FreeCAD's file is unchanged
        m_corrupt = m_done + ".corrupt.FCStd"
        with open(m_corrupt, "wb") as cf:
            cf.write(b"not a zip")
        k_corrupt = w_done.ask({"cmd": "keep_mine", "model": m_corrupt, "keep_token": "tok-corrupt"}, "keep_mine")
        check("H590 corrupt disk file on replacement worker reports the read error instead of claiming unchanged",
              k_corrupt and not k_corrupt["ok"] and k_corrupt.get("recoverable") is not False
              and "unchanged" not in k_corrupt.get("error", ""), k_corrupt)

        # Different valid Napkin document with rev > base_rev placed at the same path after crash:
        # must be refused both with no session and after reopening.
        m_foreign_hi = fresh_model("keep_foreign_hi")
        w_done.ask({"cmd": "open", "model": m_foreign_hi, "fresh": True}, "open")
        sync(w_done, m_foreign_hi, board_ops(555))
        w_done.ask({"cmd": "flush", "model": m_foreign_hi}, "flush")
        sync(w_done, m_foreign_hi, board_ops(556))
        w_done.ask({"cmd": "flush", "model": m_foreign_hi}, "flush")
        foreign_hi_bytes = raw(m_foreign_hi)

        m_foreign_same = fresh_model("keep_foreign_same")
        w_done.ask({"cmd": "open", "model": m_foreign_same, "fresh": True}, "open")
        sync(w_done, m_foreign_same, board_ops(557))
        w_done.ask({"cmd": "flush", "model": m_foreign_same}, "flush")
        foreign_same_bytes = raw(m_foreign_same)

        m_swap = fresh_model("keep_swap_hi")
        o_swap0 = w_done.ask({"cmd": "open", "model": m_swap, "fresh": True}, "open")
        old_swap_sid = o_swap0["session_id"]
        sync(w_done, m_swap, board_ops(300))
        w_done.ask({"cmd": "flush", "model": m_swap}, "flush")
        kw.kill()
        w_done.drop()
        put(m_swap, foreign_hi_bytes)
        swap_hi_sha = sha(m_swap)
        kw = f_kw4.result()
        f_kw5 = prestart("kw5", SERVE_IDLE_SAVE_S="0.05", SERVE_WATCH_S="0.1", SERVE_BOARDS_FILE="1")
        w_done = Window(kw.port)
        k_swap_nosess = w_done.ask({"cmd": "keep_mine", "model": m_swap,
                                    "session_id": old_swap_sid, "keep_token": "tok-swap-hi", "retry": True}, "keep_mine")
        asides_swap = [n for n in os.listdir(os.path.dirname(m_swap)) if n.startswith("keep_swap_hi.freecad-")]
        check("H590 different valid Napkin doc with rev > base_rev (no session) is refused without writing",
              k_swap_nosess and not k_swap_nosess["ok"] and k_swap_nosess.get("recoverable") is False
              and k_swap_nosess.get("uncertain") is True and "unchanged" not in k_swap_nosess.get("error", "")
              and sha(m_swap) == swap_hi_sha and asides_swap == [], (k_swap_nosess, asides_swap))

        o_swap = w_done.ask({"cmd": "open", "model": m_swap}, "open")
        k_swap_opened = w_done.ask({"cmd": "keep_mine", "model": m_swap,
                                    "session_id": old_swap_sid, "keep_token": "tok-swap-hi", "retry": True}, "keep_mine")
        asides_swap2 = [n for n in os.listdir(os.path.dirname(m_swap)) if n.startswith("keep_swap_hi.freecad-")]
        check("H590 different valid Napkin doc with rev > base_rev (after reopen) is refused without writing",
              o_swap and o_swap["ok"] and o_swap["rev"] == 2 and o_swap["external"] is False
              and k_swap_opened and not k_swap_opened["ok"] and k_swap_opened.get("recoverable") is False
              and k_swap_opened.get("uncertain") is True and "unchanged" not in k_swap_opened.get("error", "")
              and sha(m_swap) == swap_hi_sha and asides_swap2 == [], (k_swap_opened, asides_swap2))

        # Same-rev replacement after reopen on replacement worker
        m_same = fresh_model("keep_swap_same")
        o_same0 = w_done.ask({"cmd": "open", "model": m_same, "fresh": True}, "open")
        old_same_sid = o_same0["session_id"]
        sync(w_done, m_same, board_ops(300))
        w_done.ask({"cmd": "flush", "model": m_same}, "flush")
        kw.kill()
        w_done.drop()
        put(m_same, foreign_same_bytes)
        swap_same_sha = sha(m_same)
        kw = f_kw5.result()
        f_pw1 = prestart("pw1", SERVE_IDLE_SAVE_S="0.1", SERVE_PROJECT_SAVE_S="10")
        w_done = Window(kw.port)
        o_same = w_done.ask({"cmd": "open", "model": m_same}, "open")
        k_same_opened = w_done.ask({"cmd": "keep_mine", "model": m_same,
                                    "session_id": old_same_sid, "keep_token": "tok-swap-same", "retry": False}, "keep_mine")
        asides_same = [n for n in os.listdir(os.path.dirname(m_same)) if n.startswith("keep_swap_same.freecad-")]
        check("H590 same-rev replacement doc after reopen on replacement worker is refused without writing",
              o_same and o_same["ok"] and o_same["rev"] == 1 and o_same["external"] is False
              and k_same_opened and not k_same_opened["ok"] and k_same_opened.get("recoverable") is False
              and sha(m_same) == swap_same_sha and asides_same == [], (k_same_opened, asides_same))
        w_done.drop()
    finally:
        if kw.proc.poll() is None:
            kw.kill()

    # H815: pause crash recovery, FreeCAD edit during pause, failed-write retry, and quit ordering.
    p_root = os.path.join(tmp, "H815Proj")
    p_model = os.path.join(p_root, ".napkin", "H815Proj.FCStd")
    os.makedirs(os.path.dirname(p_model))
    pw1 = f_pw1.result()
    f_pw2 = prestart("pw2", SERVE_IDLE_SAVE_S="0.1", SERVE_PROJECT_SAVE_S="0.6")
    try:
        wc = Window(pw1.port)
        wc.ask({"cmd": "open", "model": p_model, "fresh": True}, "open")
        sync(wc, p_model, board_ops(300))
        saved_ev = wc.wait("saved", timeout=10, model=p_model)
        asm_file = os.path.join(p_root, "H815Proj.FCStd")
        part_file = os.path.join(p_root, "parts", "Board 1.FCStd")
        check("H815 model saves without waiting for the pause to write parts/Assembly",
              saved_ev is not None and not os.path.exists(asm_file) and not os.path.exists(part_file), saved_ev)
        wc.drop()
        pw1.kill()
    finally:
        if pw1.proc.poll() is None:
            pw1.kill()

    pw2 = f_pw2.result()
    f_pw3 = prestart("pw3", SERVE_IDLE_SAVE_S="0.1", SERVE_PROJECT_SAVE_S="30")
    try:
        wc2 = Window(pw2.port)
        wc2.ask({"cmd": "open", "model": p_model}, "open")
        ev_reopen = wc2.wait("project_written", timeout=10, model=p_model)
        check("H815 after a kill during the pause, opening with no edit catches up parts and Assembly",
              ev_reopen is not None and ev_reopen["ok"]
              and sorted(ev_reopen["project"]["written"]) == ["H815Proj.FCStd", "parts/Board 1.FCStd"]
              and os.path.isfile(asm_file) and os.path.isfile(part_file), ev_reopen)

        # Edit a part file outside Napkin during the pause: must be set aside, not written over.
        sync(wc2, p_model, board_ops(350))
        wc2.wait("saved", timeout=10, model=p_model)
        with open(part_file, "ab") as f:
            f.write(b"\0")
        ev_aside = wc2.wait("project_written", timeout=10, model=p_model)
        check("H815 a part edited outside Napkin during the pause is set aside, not written over",
              ev_aside is not None and ev_aside["ok"] and len(ev_aside["project"]["set_aside"]) == 1
              and os.path.isfile(os.path.join(p_root, ev_aside["project"]["set_aside"][0])), ev_aside)

        # Failed project write: reported once, NOT retried every pause by the timer, retried on flush.
        parts_dir = os.path.join(p_root, "parts")
        with read_only(parts_dir):
            sync(wc2, p_model, board_ops(400))
            wc2.wait("saved", timeout=10, model=p_model)
            ev_fail = wc2.wait("project_written", timeout=10, model=p_model)
            ev_spam = wc2.wait("project_written", timeout=1.5, model=p_model)
        check("H815 a failed project write is reported once and not retried by the timer",
              ev_fail is not None and not ev_fail["ok"] and "error" in ev_fail["project"] and ev_spam is None,
              (ev_fail, ev_spam))
        fl_ok = wc2.ask({"cmd": "flush", "model": p_model}, "flush")
        ev_retry = wc2.wait("project_written", timeout=5, model=p_model)
        check("H815 flush retries the failed project write once the folder is writable",
              fl_ok is not None and fl_ok["ok"] and ev_retry is not None and ev_retry["ok"]
              and "parts/Board 1.FCStd" in ev_retry["project"]["written"], (fl_ok, ev_retry))
        wc2.close()
    finally:
        if pw2.proc.poll() is None:
            pw2.kill()

    # quit writes pending project files BEFORE answering quit.
    pw3 = f_pw3.result()
    try:
        wc3 = Window(pw3.port)
        wc3.ask({"cmd": "open", "model": p_model}, "open")
        before_sha = sha(part_file)
        sync(wc3, p_model, board_ops(450))
        wc3.wait("saved", timeout=10, model=p_model)
        q_resp = wc3.ask({"cmd": "quit"}, "quit")
        after_sha = sha(part_file)
        check("H815 quit writes pending project files before answering quit",
              q_resp is not None and q_resp["ok"] and q_resp.get("stopped") is True and after_sha != before_sha,
              (q_resp, before_sha == after_sha))
        wc3.drop()
    finally:
        if pw3.proc.poll() is None:
            pw3.kill()
        pool.shutdown(wait=False)

finally:
    if worker.proc.poll() is None:
        worker.kill()
    try:
        if _fc_proc.poll() is None:
            _fc_proc.stdin.write(json.dumps({"cmd": "quit"}) + "\n")
            _fc_proc.stdin.flush()
            Deadline(10).retry(_fc_proc.wait)
    except Exception:
        if _fc_proc.poll() is None:
            _fc_proc.kill()

sys.exit(checks.done())

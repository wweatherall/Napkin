# runner: python3 (it starts freecadcmd itself)
"""One FreeCAD worker serving several windows (W13): run with plain python3 (it starts freecadcmd itself).
  python3 worker/test_serve.py   (TESTDIR=<folder> for its files; FREECAD=<freecadcmd> to override)"""
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from test_link import (freecad_command, Checks, Window, board_ops, freecad_save, fresh_model, missing,
                       read_only, start_worker, sync, unreadable)

tmp = os.path.abspath(os.environ.get("TESTDIR") or tempfile.mkdtemp(prefix="napkin-serve-"))
os.makedirs(tmp, exist_ok=True)
checks = Checks("SERVE")
check = checks.check
with open(os.path.join(HERE, "..", "tests", "known_failures.txt")) as f:
    KNOWN = {line.split("#")[0].strip() for line in f if line.startswith("[serve] ")}


def check_known(label, cond, detail=""):
    """A check of a bug not fixed yet: while tests/known_failures.txt lists it, its failure is shown, not counted."""
    if not cond and f"[serve] {label}" in KNOWN:
        print(f"KNOWN {label}  {detail}", flush=True)
    else:
        check(label, cond, detail)


# Events can arrive before the command reply, under load or in the same socket read.
reader, writer = socket.socketpair()
queued = Window.__new__(Window)
queued.sock, queued.buf, queued.extra, queued.seq = reader, b"", [], 0
try:
    writer.sendall(b'{"cmd":"saved","model":"one"}\n{"cmd":"saved","model":"two"}\n'
                   b'{"cmd":"focus"}\n{"cmd":"sync"}\n')
    check("a command reply can follow unsolicited events", queued.wait("sync") == {"cmd": "sync"})
    check("waiting retrieves saved and focus events already buffered before the reply",
          queued.wait("saved", model="two") == {"cmd": "saved", "model": "two"}
          and queued.wait("saved", model="one") == {"cmd": "saved", "model": "one"}
          and queued.wait("focus") == {"cmd": "focus"}
          and queued.extra == [])
finally:
    reader.close()
    writer.close()


worker = start_worker(tmp)
check("a worker started on port 0 binds a free port itself and reports it in SERVE_PORT_FILE (T47)",
      worker.port > 0 and f"listening on 127.0.0.1:{worker.port}" in open(worker.log).read(), worker.port)
try:
    m1, m2 = os.path.join(tmp, "one.FCStd"), os.path.join(tmp, "two.FCStd")
    a, b = Window(worker.port), Window(worker.port)
    ha, hb = a.ask({"cmd": "hello", "seq": 11}, "hello"), b.ask({"cmd": "hello", "seq": None}, "hello")
    check("both windows reach the same worker, which says who it is",
          ha and hb and ha["app"] == "napkin" and ha["pid"] == hb["pid"] and len(ha["worker"]) == 32, (ha, hb))
    with open(os.path.join(HERE, "serve.py")) as f:
        version = int(re.search(r"^PROTOCOL_VERSION = (\d+)$", f.read(), re.M).group(1))
    with open(os.path.join(HERE, "..", "viewport", "main.gd")) as f:
        window_version = int(re.search(r"^const PROTOCOL_VERSION := (\d+)$", f.read(), re.M).group(1))
    check("hello carries the protocol version (serve.py PROTOCOL_VERSION), the same main.gd checks for",
          ha.get("protocol") == version == window_version and isinstance(ha.get("protocol"), int),
          (ha.get("protocol"), version, window_version))
    rp_unknown = a.ask({"cmd": "replay", "model": m1, "seq": 10}, "replay")
    check("replay command is rejected as an unknown command (H176)",
          rp_unknown and not rp_unknown["ok"] and rp_unknown.get("cmd") == "replay"
          and "unknown cmd 'replay'" in rp_unknown.get("error", ""), rp_unknown)
    check("hello echoes its seq (T70)", ha and ha.get("seq") == 11 and "seq" in hb and hb["seq"] is None, (ha, hb))
    oa = a.ask({"cmd": "open", "model": m1, "fresh": True, "seq": 12}, "open")
    ob = b.ask({"cmd": "open", "model": m2, "fresh": True}, "open")
    check("each window opens its own model", oa["ok"] and ob["ok"], (oa, ob))
    check("an open reply echoes its seq and model, so a late one can be told apart (T70)",
          oa.get("seq") == 12 and oa["model"] == os.path.abspath(m1), oa)
    ops_b = board_ops(500) + board_ops(200, "r2", "b2", (0, 150, 0))
    ops_b.append({"id": "hd1", "type": "hide", "targets": ["b2"], "hidden": True})
    sa, sb = sync(a, m1, board_ops(300)), sync(b, m2, ops_b)
    boards_a, boards_b = [r.get("result", {}).get("boards", []) for r in (sa, sb)]
    vols = [boards[0]["volume_mm3"] if boards else 0 for boards in (boards_a, boards_b)]
    check("both get their own board, in their own document", sa["ok"] and sb["ok"] and vols == [300 * 100 * 18, 500 * 100 * 18],
          (sa.get("error"), sb.get("error"), vols))
    check("a sync reply carries every board, and no bodies.json is written",
          {entry["id"]: entry["hidden"] for entry in boards_b} == {"b1": False, "b2": True}
          and all(os.path.isfile(os.path.join(m2 + "-out", "meshes", entry["mesh"])) for entry in boards_b)
          and not any(os.path.exists(os.path.join(m + "-out", "bodies.json")) for m in (m1, m2)),
          boards_b)
    check("serve-mode sync without SERVE_STATUS_FILE writes no status.json (H172)",
          not os.path.exists(os.path.join(m1 + "-out", "status.json"))
          and not os.path.exists(os.path.join(m2 + "-out", "status.json")),
          (os.listdir(m1 + "-out"), os.listdir(m2 + "-out")))
    saved = a.wait("saved", timeout=10, model=m1)
    check("the window that owns a model hears when it's saved", saved is not None and saved["model"] == m1, saved)
    ob2 = b.ask({"cmd": "open", "model": m1, "seq": 13}, "open")
    focus = a.wait("focus", timeout=5, model=m1)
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
    # T79: a save that fails (a read-only folder) stays pending, the window is told, flush answers not ok
    ro = os.path.join(tmp, "readonly")
    os.makedirs(ro, exist_ok=True)
    m3 = os.path.join(ro, "three.FCStd")
    b.ask({"cmd": "open", "model": m3, "fresh": True}, "open")
    sync(b, m3, board_ops(200))
    first = b.wait("saved", timeout=10, model=m3)
    with read_only(ro):
        sync(b, m3, board_ops(250))
        bad = b.wait("save_failed", timeout=10, model=m3)
        check("a save that fails tells the window that owns the model (save_failed: model, rev, error)",
              bad is not None and bad["model"] == m3 and first and bad["rev"] == first["rev"] + 1
              and bad.get("error") == "PermissionError: the folder readonly is read-only",
              (first, bad))
        time.sleep(1.0)                         # the timer doesn't keep retrying a failed save
        fl2 = b.ask({"cmd": "flush", "seq": 17}, "flush")
        tries = [m for m in b.extra if m.get("cmd") == "save_failed"]     # only flush's own retry (sent before its reply)
        check("the timer doesn't retry a failed save; flush does, and answers not ok with what failed",
              len(tries) == 1 and fl2 and not fl2["ok"] and fl2.get("seq") == 17 and fl2["saved"] == []
              and [f["rev"] for f in fl2["failed"]] == [bad["rev"]] and "three.FCStd" in fl2.get("error", ""),
              (len(tries), fl2))
    fl3 = b.ask({"cmd": "flush", "seq": 18}, "flush")
    landed = next((m for m in reversed(b.extra) if m.get("cmd") == "saved"), None)    # sent before flush's reply
    import zipfile, xml.etree.ElementTree as ET
    with zipfile.ZipFile(m3) as z:
        root = ET.fromstring(z.read("Document.xml"))
    meta = {i.get("key"): i.get("value") for i in root.findall("./Properties/Property[@name='Meta']/Map/Item")}
    jr = json.loads(meta["NapkinJournal"])
    check("once the folder is writable again the retry saves the same revision, and flush answers ok",
          fl3 and fl3["ok"] and fl3["saved"] == [{"model": m3, "rev": bad["rev"]}] and fl3["failed"] == []
          and landed and landed["rev"] == bad["rev"] and jr["rev"] == bad["rev"] and len(jr["ops"]) == 2
          and not os.path.exists(os.path.join(ro, "three.napkin.json")),
          (fl3, landed, jr.get("rev")))
    fl4 = b.ask({"cmd": "flush", "seq": 19}, "flush")
    check("a flush with nothing pending saves nothing and answers ok", fl4["ok"] and fl4["saved"] == [], fl4)
    q = b.ask({"cmd": "quit", "seq": 16}, "quit")
    check("quit from the last window stops the worker", q["stopped"] and q.get("seq") == 16 and worker.proc.wait(timeout=20) == 0, q)
    # idle exit: a fresh worker stops by itself after its last window disconnects
    worker = worker.restart()
    c = Window(worker.port)
    c.ask({"cmd": "hello"}, "hello")
    c.close()
    t1 = time.time()
    try:
        code = worker.proc.wait(timeout=20)
    except subprocess.TimeoutExpired:
        code = None
    check("a worker stops by itself after the last window leaves (SERVE_IDLE_EXIT)", code == 0 and time.time() - t1 < 10,
          (code, round(time.time() - t1, 1)))

    # T110: each failure-path helper in worker/test_link.py proves itself once
    worker = worker.restart()
    h = Window(worker.port)
    mh = fresh_model(tmp, "helper_ro")
    h.ask({"cmd": "open", "model": mh, "fresh": True}, "open")
    sync(h, mh, board_ops(200))
    h.ask({"cmd": "flush", "model": mh}, "flush")
    h.extra.clear()
    with read_only(os.path.dirname(mh)):
        sync(h, mh, board_ops(260))
        fl_ro = h.ask({"cmd": "flush", "model": mh}, "flush")
        sf_ro = h.wait("save_failed", timeout=5, model=mh)
    fl_ok = h.ask({"cmd": "flush", "model": mh}, "flush")
    check("helper read_only fails a flush with the read-only message and restores writes after",
          fl_ro and not fl_ro["ok"] and sf_ro and "read-only" in sf_ro.get("error", "")
          and fl_ok and fl_ok["ok"] and len(fl_ok["saved"]) == 1, (fl_ro, sf_ro, fl_ok))
    h.ask({"cmd": "bye"}, "bye")
    h.drop()

    mf = fresh_model(tmp, "helper_file")
    w_file = Window(worker.port)
    w_file.ask({"cmd": "open", "model": mf, "fresh": True}, "open")
    sync(w_file, mf, board_ops(300))
    w_file.ask({"cmd": "flush", "model": mf}, "flush")
    w_file.ask({"cmd": "bye"}, "bye")
    w_file.drop()

    w_bad = Window(worker.port)
    with unreadable(mf):
        o_unr = w_bad.ask({"cmd": "open", "model": mf}, "open")
    o_unr_after = w_bad.ask({"cmd": "open", "model": mf}, "open")
    check("helper unreadable makes opening fail with an error reply and restores the file after",
          o_unr and not o_unr["ok"] and o_unr_after and o_unr_after["ok"] and len(o_unr_after["ops"]) == 2,
          (o_unr, o_unr_after))
    w_bad.ask({"cmd": "bye"}, "bye")
    w_bad.drop()

    w_miss = Window(worker.port)
    with missing(mf):
        r_miss = w_miss.ask({"cmd": "reload", "model": mf, "outdir": mf + "-out"}, "reload")
    o_miss_after = w_miss.ask({"cmd": "open", "model": mf}, "open")
    check("helper missing moves the file aside (reload fails) and restores it so open succeeds after",
          r_miss and not r_miss["ok"] and o_miss_after and o_miss_after["ok"] and len(o_miss_after["ops"]) == 2,
          (r_miss, o_miss_after))

    # Window.drop: closing the socket without bye leaves the worker alive for another window
    w_drop = Window(worker.port)
    w_drop.ask({"cmd": "hello"}, "hello")
    w_drop.drop()
    w_other = Window(worker.port)
    h_other = w_other.ask({"cmd": "hello"}, "hello")
    check("helper Window.drop closes without bye while the worker keeps answering another window",
          worker.proc.poll() is None and h_other and h_other.get("ok"), h_other)

    # Worker.kill and Worker.restart: wait returns None on a killed worker, restart answers hello
    worker.kill()
    gone = w_other.wait("hello", timeout=5)
    w_other.drop()
    w_miss.drop()
    worker = worker.restart()
    w_re = Window(worker.port)
    h_re = w_re.ask({"cmd": "hello"}, "hello")
    w_re.drop()
    check("helper Worker.kill ends the link (wait returns None) and restart gives a worker answering hello",
          gone is None and h_re and h_re.get("ok") and h_re.get("app") == "napkin", (gone, h_re))
    # T125, H249: a drawing sync writes views.json before its reply even when the model can't be saved, leaves no
    # TechDraw or .FCBak, and the next ordinary edit doesn't make views again
    import zipfile
    md = fresh_model(tmp, "drawing_serve")
    md_dir = os.path.dirname(md)
    md_out = md + "-out"
    wd = Window(worker.port)
    wd.ask({"cmd": "open", "model": md, "fresh": True}, "open")
    sync(wd, md, board_ops(300))
    wd.ask({"cmd": "flush", "model": md}, "flush")
    views_file = os.path.join(md_out, "views.json")
    with read_only(md_dir):
        dr_ro = wd.ask({"cmd": "sync", "model": md, "oplog": {"units": "mm", "ops": board_ops(320)},
                        "outdir": md_out, "drawing": True}, "sync")
        views_ro = os.path.exists(views_file)
        with open(os.path.join(md_out, "bodies.json")) as f:
            drawing_boards = json.load(f)
        failed_ro = wd.wait("save_failed", timeout=10, model=md)
    fl_draw_ok = wd.ask({"cmd": "flush", "model": md}, "flush")
    has_td = "TechDraw" in zipfile.ZipFile(md).read("Document.xml").decode()
    baks = [n for n in os.listdir(md_dir) if ".FCBak" in n]
    check("a drawing sync writes views.json even when the model can't be saved, and the save is retried after",
          dr_ro and dr_ro["ok"] and views_ro and failed_ro is not None and fl_draw_ok and fl_draw_ok["ok"]
          and drawing_boards == dr_ro["result"]["boards"] and not has_td and not baks,
          (dr_ro, views_ro, failed_ro, fl_draw_ok, has_td, baks))
    os.remove(views_file)
    sync(wd, md, board_ops(350))
    wd.ask({"cmd": "flush", "model": md}, "flush")
    check("next ordinary edit+save after drawing export in serve does not re-generate views.json",
          not os.path.exists(views_file) and not [n for n in os.listdir(md_dir) if ".FCBak" in n],
          os.path.exists(views_file))
    wd.ask({"cmd": "bye"}, "bye")
    wd.drop()

    worker.stop()

    # H172: serve mode with SERVE_STATUS_FILE=1 writes status.json (the full test compares it); H249: the one-off
    # replay doesn't (nothing reads it)
    status_fields = {"oplog", "total_ms", "export_ms", "how", "ops", "rev", "model", "drawing_owners"}
    st_dir = os.path.join(tmp, "status_serve")
    w_st = start_worker(st_dir, SERVE_STATUS_FILE="1")
    try:
        ms = fresh_model(st_dir, "status_serve")
        ws = Window(w_st.port)
        ws.ask({"cmd": "open", "model": ms, "fresh": True}, "open")
        ss = sync(ws, ms, board_ops(220))
        st_path = os.path.join(ms + "-out", "status.json")
        st_data = json.load(open(st_path)) if os.path.exists(st_path) else None
        check("SERVE_STATUS_FILE=1 records sync status for suite comparison (H172)",
              ss["ok"] and st_data == {key: value for key, value in ss["result"].items() if key != "boards"}
              and set(st_data) == status_fields and st_data["drawing_owners"] == {"r1": ""},
              (st_data, ss.get("result")))
        ss_no_name = ws.ask({"cmd": "sync", "model": ms, "outdir": ms + "-out",
                             "oplog": {"format": "oplog/0.1", "units": "mm", "ops": board_ops(230)}}, "sync")
        check("sync without nested oplog.name works and defaults result.oplog to live (H176)",
              ss_no_name and ss_no_name["ok"] and ss_no_name["result"]["oplog"] == "live", ss_no_name)
        ws.ask({"cmd": "bye"}, "bye")
        ws.drop()
    finally:
        w_st.stop()

    from journal_file import read_journal
    rp_dir = os.path.join(tmp, "replay_status")
    rp_out = os.path.join(rp_dir, "out")
    os.makedirs(rp_out, exist_ok=True)
    rp_log = os.path.join(rp_dir, "ops.json")
    json.dump({"units": "mm", "ops": board_ops(240)}, open(rp_log, "w"))
    rp_env = {k: v for k, v in os.environ.items() if k not in ("SERVE_PORT", "SERVE_PORT_FILE", "SERVE_STATUS_FILE")}
    rp_env.update({"OPLOG": rp_log, "OUTDIR": rp_out})
    rp_proc = subprocess.run(freecad_command(tmp, os.path.join(HERE, "replay.py")), env=rp_env, capture_output=True, text=True, timeout=60)
    rp_j = read_journal(os.path.join(rp_out, "model.FCStd"))
    check("one-off replay builds model.FCStd with its journal and views.json, and writes no status.json (H249)",
          rp_proc.returncode == 0 and "REPLAY: 2/2 ops ok" in rp_proc.stdout and rp_j is not None
          and [st["status"] for st in rp_j["status"]] == ["ok", "ok"]
          and os.path.exists(os.path.join(rp_out, "views.json"))
          and not os.path.exists(os.path.join(rp_out, "status.json")),
          (rp_proc.returncode, rp_proc.stdout[-400:], rp_proc.stderr[-400:], rp_j))

    # T200: who may write a model, and when. One named check per rule; the workers' timers are set so that only the
    # path under test can save.
    own_dir = os.path.join(tmp, "ownership")

    def width(model):
        j = read_journal(model) if os.path.exists(model) else None
        return j["ops"][0]["size"][0] if j else None

    def raw(model):
        with open(model, "rb") as f:
            return f.read()

    def put(model, data):                          # another program's save: whole, atomic
        with open(model + ".new", "wb") as f:
            f.write(data)
        os.replace(model + ".new", model)

    def saved_model(w, name, mm=300):
        """A model this window has open, with an mm wide board saved in its file."""
        m = fresh_model(own_dir, name)
        w.ask({"cmd": "open", "model": m, "fresh": True}, "open")
        sync(w, m, board_ops(mm))
        w.ask({"cmd": "flush", "model": m}, "flush")
        w.extra.clear()
        return m

    def hung_up(w):
        w.sock.settimeout(5)
        try:
            return w.sock.recv(65536) == b""
        except socket.timeout:
            return False
        except OSError:
            return True

    def opens(w, model):
        return w.ask({"cmd": "open", "model": model}, "open")

    # No autosave: a model is saved only by leaving it
    own = start_worker(own_dir, SERVE_IDLE_SAVE_S="60", SERVE_WATCH_S="0.1")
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
        deadline = time.monotonic() + 10       # wait on the file: asking while it leaves can trip the bug below
        while width(m) != 350 and time.monotonic() < deadline:
            time.sleep(0.05)
        got = opens(b, m)
        check("a window that vanishes without bye has its model saved and freed for another window",
              got["ok"] and got["ops"][0]["size"][0] == 350 and width(m) == 350, (got, width(m)))

        a = Window(own.port)
        m1, m2 = saved_model(a, "switch_one"), None
        sync(a, m1, board_ops(360))
        m2 = fresh_model(own_dir, "switch_two")
        a.ask({"cmd": "open", "model": m2, "fresh": True}, "open")
        left_saved = width(m1)
        got = opens(b, m1)
        check("a window that moves to another model saves the one it left and frees it",
              left_saved == 360 and got["ok"], (left_saved, got))
        sync(b, m1, board_ops(370))
        bye = a.ask({"cmd": "bye"}, "bye")
        check("a window's leaving doesn't save a model it left earlier, now another window's",
              bye and m1 not in [x["model"] for x in bye["saved"]] and width(m1) == 360, (bye, width(m1)))
        a.drop()

        a = Window(own.port)
        m = saved_model(a, "refused")
        on_disk = raw(m)
        out = m + "-out"
        asks = {"open": {"fresh": True}, "sync": {"outdir": out, "oplog": {"units": "mm", "ops": board_ops(999)}},
                "reload": {"outdir": out}, "keep_mine": {}, "set_units": {"units": "in"},
                "inspect_properties": {"request_id": "q7", "body": "b1"}}
        replies = {c: b.ask(dict(extra, cmd=c, model=m), c) for c, extra in asks.items()}
        focus = a.wait("focus", timeout=5, model=m)
        a.ask({"cmd": "flush"}, "flush")
        check("every request for a model another window has is refused and changes nothing, inspect included",
              all(r and not r["ok"] for r in replies.values())
              and all(re.search("another window|already_open", r["error"]) for r in replies.values())
              and replies["inspect_properties"].get("request_id") == "q7" and focus and focus["ok"] is True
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

        # FreeCAD's saves against Napkin's
        a = Window(own.port)
        m = saved_model(a, "reopen_held")
        freecad_save(m, add=12)
        noticed = a.wait("outside_save", timeout=10, model=m)
        got = opens(a, m)
        sy = sync(a, m, got["ops"] + board_ops(200, "r2", "b2", origin=(0, 300, 0)))
        fl = a.ask({"cmd": "flush", "model": m}, "flush")
        check("opening a waiting model again takes FreeCAD's file, and saving goes on with no copy aside",
              noticed and got["ok"] and got["external"] and fl["ok"] and len(fl["saved"]) == 1
              and "aside" not in fl["saved"][0] and len(read_journal(m)["ops"]) == 4, (noticed, sy, fl))

        m = saved_model(a, "reload_drops")
        sync(a, m, board_ops(390))
        freecad_save(m, add=12)
        noticed = a.wait("outside_save", timeout=10, model=m)
        theirs = raw(m)
        rl = a.ask({"cmd": "reload", "model": m, "outdir": m + "-out"}, "reload")
        fl = a.ask({"cmd": "flush", "model": m}, "flush")
        check("after taking FreeCAD's version, the actions Napkin hadn't saved are never written over it",
              noticed and noticed["unsaved"] and rl["ok"] and fl["ok"] and fl["saved"] == [] and raw(m) == theirs,
              (noticed, rl, fl))

        m = saved_model(a, "reload_names")
        before = sync(a, m, board_ops(300) + board_ops(200, "r2", "b2", origin=(0, 300, 0)))
        a.ask({"cmd": "flush", "model": m}, "flush")
        freecad_save(m, add=12)                             # thickens b1 only
        noticed = a.wait("outside_save", timeout=10, model=m)
        rl = a.ask({"cmd": "reload", "model": m, "outdir": m + "-out"}, "reload")
        was = {e["id"]: e["mesh"] for e in before["result"]["boards"]}
        now = {e["id"]: e["mesh"] for e in rl["boards"]}
        check("after a reload, the mesh files of unchanged boards keep their names",
              noticed and was.keys() == now.keys() == {"b1", "b2"} and now["b2"] == was["b2"] and now["b1"] != was["b1"]
              and sorted(os.listdir(os.path.join(m + "-out", "meshes"))) == sorted(now.values()), (was, now))

        m = saved_model(a, "keep_idle")
        ours = width(m)
        theirs = raw(saved_model(Window(own.port), "other_file", 555))
        put(m, theirs)
        noticed = a.wait("outside_save", timeout=10, model=m)
        kept = a.ask({"cmd": "keep_mine", "model": m}, "keep_mine")
        check("Keep Napkin's writes over FreeCAD's save even with nothing unsaved, and keeps FreeCAD's aside",
              noticed and noticed["ok"] is True and kept["ok"] is True and width(m) == ours
              and kept["aside"] and raw(kept["aside"]) == theirs, (noticed, kept, width(m)))

        a.drop()
        b.drop()
    finally:
        own.stop()

    # The autosave timer, with the file watch effectively off
    tw = start_worker(own_dir, SERVE_IDLE_SAVE_S="1", SERVE_WATCH_S="60")
    try:
        a = Window(tw.port)
        m = saved_model(a, "just_before")
        theirs = raw(saved_model(Window(tw.port), "other_two", 556))
        sync(a, m, board_ops(410))
        put(m, theirs)
        noticed = a.wait("outside_save", timeout=10, model=m)
        time.sleep(1.5)
        check("a FreeCAD save that lands just before Napkin's autosave is not written over",
              noticed and noticed["unsaved"] and raw(m) == theirs, (noticed, width(m)))

        m = saved_model(a, "quiet")
        sync(a, m, board_ops(420))
        for _ in range(7):
            time.sleep(0.3)
            a.ask({"cmd": "hello"}, "hello")
        busy = width(m)
        landed = a.wait("saved", timeout=10, model=m)
        a.send({"cmd": "sync", "model": m, "outdir": m + "-out", "delay_ms": 1500,
                "oplog": {"units": "mm", "ops": board_ops(430)}})
        a.wait("sync")
        early = a.wait("saved", timeout=0.4, model=m)
        late = a.wait("saved", timeout=10, model=m)
        check("autosave waits for a quiet moment, counted from the last reply",
              busy == 300 and landed and landed["ok"] is True and early is None and late and width(m) == 430,
              (busy, landed, early, late))

        m = saved_model(a, "retry_on_change")
        with read_only(os.path.dirname(m)):
            sync(a, m, board_ops(440))
            failed = a.wait("save_failed", timeout=10, model=m)
        sync(a, m, board_ops(450))
        again = a.wait("saved", timeout=10, model=m)
        check("after a failed save, the next change is saved by itself",
              failed and failed["ok"] is False and again and width(m) == 450, (failed, again, width(m)))
        a.drop()
    finally:
        tw.stop()

    # A file being written, and a file only touched
    wt = start_worker(own_dir, SERVE_WATCH_S="0.5")
    try:
        a = Window(wt.port)
        m = saved_model(a, "touched")
        os.utime(m, (time.time() + 5, time.time() + 5))
        noticed = a.wait("outside_save", timeout=2, model=m)
        sync(a, m, board_ops(460))
        landed = a.wait("saved", timeout=10, model=m)
        check("a file touched but unchanged is not a FreeCAD save, and Napkin goes on saving",
              noticed is None and landed and width(m) == 460, (noticed, landed))

        m = saved_model(a, "keep_fails")
        put(m, raw(saved_model(Window(wt.port), "third_file", 559)))
        noticed = a.wait("outside_save", timeout=10, model=m)
        os.remove(m)                               # nothing to copy aside, so it's our save that fails
        with read_only(os.path.dirname(m)):
            kept = a.ask({"cmd": "keep_mine", "model": m}, "keep_mine")
        sync(a, m, board_ops(400))
        waiting = a.wait("saved", timeout=1.5, model=m)
        check("a Keep Napkin's that can't save says why, and no autosave follows: the model goes on waiting",
              noticed and not kept["ok"] and "read-only" in kept["error"] and waiting is None
              and not os.path.exists(m), (noticed, kept, waiting))
        m = saved_model(a, "being_written")
        versions = [raw(saved_model(Window(wt.port), f"version_{n}", 557 + n)) for n in (0, 1)]
        early = None
        for n in range(30):
            put(m, versions[n % 2])
            early = early or a.wait("outside_save", timeout=0.05, model=m)
        noticed = a.wait("outside_save", timeout=10, model=m)
        check("a file still being written isn't reported until it holds still",
              early is None and noticed is not None, (early, noticed))
        a.drop()
    finally:
        wt.stop()

    # A window that dies while the worker is still answering it (known bug, T200: SIGPIPE isn't ignored in freecadcmd)
    vw = start_worker(own_dir, SERVE_IDLE_SAVE_S="60")
    try:
        a, b = Window(vw.port), Window(vw.port)
        mo = saved_model(b, "bystander", 500)
        sync(b, mo, board_ops(510))
        m = saved_model(a, "vanishing")
        a.send({"cmd": "sync", "model": m, "outdir": m + "-out", "delay_ms": 700,
                "oplog": {"units": "mm", "ops": board_ops(480)}})
        time.sleep(0.2)
        a.drop()
        time.sleep(2)
        fl = b.ask({"cmd": "flush"}, "flush", timeout=10)
        check_known("a window that dies mid-request doesn't take the worker, or another window's unsaved work, with it",
              vw.proc.poll() is None and fl and fl["ok"] and width(mo) == 510 and width(m) == 480,
              (vw.proc.poll(), fl, width(mo), width(m)))
        b.drop()
    finally:
        if vw.proc.poll() is None:
            vw.kill()

    # The worker's own exit
    ex = start_worker(own_dir, SERVE_IDLE_EXIT="3")
    try:
        a = Window(ex.port)
        m = saved_model(a, "last_try")
        with read_only(os.path.dirname(m)):
            sync(a, m, board_ops(470))
            failed = a.wait("save_failed", timeout=10, model=m)
            a.drop()
            time.sleep(0.8)
        still = width(m)
        code = ex.proc.wait(timeout=20)
        check("a worker stopping with no windows left tries a failed save once more first",
              failed and still == 300 and code == 0 and width(m) == 470, (failed, still, code, width(m)))
    finally:
        if ex.proc.poll() is None:
            ex.kill()
finally:
    if worker.proc.poll() is None:
        worker.kill()
sys.exit(checks.done())

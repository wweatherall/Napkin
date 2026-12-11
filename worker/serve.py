"""The connection loop: one worker serving every window (W13), and the one-off replay (main).

Select-based multi-client loop executing geometry serially; single-window ownership by absolute path; `WATCH_S`
(0.25 s, override `SERVE_WATCH_S`) outside-save stat watch; `save_pending` (0.25 s quiet, override
`SERVE_IDLE_SAVE_S`, skips held or failed models); `SERVE_PORT=0` / `SERVE_PORT_FILE`; `SERVE_IDLE_EXIT`;
`SERVE_STATUS_FILE=1` and `SERVE_BOARDS_FILE=1` (suite comparison). Self-checking saves (H281): the newest save of
each model is reopened by save_check.py in its own background process once the person has paused
`SERVE_SAVE_CHECK_IDLE_S` (20 s) and the 1-minute load is below `SERVE_SAVE_CHECK_LOAD` (0.5) of the cores; any
message from a window stops it until the next pause; the answer goes to the model's window as `save_check`.
A sync with `drawing` also writes views.json and bodies.json for drawing.py and saves the model before its reply.
Entry points: handle, claim, let_go, release, save_pending, session_for."""
import hashlib
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
import save_check
from common import HERE, OpError
from op_contracts import contract_paths
from shared_facts import FACTS
from hole import HOLE_PRESETS
from profiles import PRESETS
from session import Session, atomic_json, file_rev
from naming import ModelNames
import length_input
from protocol_spec import MESSAGES, MessageCheck

# The window <-> worker protocol's version (docs/protocol.md): bump it when a message or shared-file field changes.
# Reported in hello; a window whose PROTOCOL_VERSION (viewport/main.gd) differs starts its own worker.
PROTOCOL_VERSION = 61
OP_CONTRACTS = contract_paths()


def run_sync(session, req):
    ops = req["oplog"]["ops"] if "oplog" in req else req["ops"]
    if req.get("oplog", {}).get("units", "mm") != "mm":
        raise OpError("only mm supported")
    oplog = req.get("oplog", {})
    how, ms = session.sync(ops, oplog.get("reserved_ids", []), removed=oplog.get("removed", []))
    outdir = req.get("outdir") or os.path.dirname(session.path)
    drawing = req.get("drawing", False)
    boards, export_ms = session.export(outdir, write_boards=drawing or os.environ.get("SERVE_BOARDS_FILE") == "1")
    if drawing:                             # drawing.py runs when the reply arrives: views.json first (H249)
        session.write_views(outdir)
    result = {"oplog": req.get("name", "live"), "total_ms": ms, "export_ms": export_ms, "how": how,
              "ops": session.status(), "rev": session.rev + (1 if session.dirty else 0), "model": session.path,
              "drawing_owners": session.model.drawing_owners()}
    result["level_paths"] = ModelNames(session.model, session.applied).paths()
    if os.environ.get("SERVE_STATUS_FILE") == "1":     # tools/fulltest.sh compares it with tests/reference (H172)
        atomic_json(os.path.join(outdir, "status.json"), result)
    result["boards"] = boards
    return result, outdir


def worker_files(folder=HERE):
    """The worker's own scripts: every .py beside replay.py except the tests, in name order."""
    return sorted(n for n in os.listdir(folder) if n.endswith(".py") and not n.startswith("test_"))


def worker_identity():
    """What a window compares before sharing this worker: the scripts it runs (same contents = same worker).
    MD5 of the worker_files() one after another."""
    h = hashlib.md5()
    for name in worker_files():
        with open(os.path.join(HERE, name), "rb") as f:
            h.update(f.read())
    return h.hexdigest()


def open_reply(s, seq):
    """The open reply for a session."""
    resp = {"ok": True, "cmd": "open", "model": s.path, "rev": s.rev, "ops": [e["op"] for e in s.applied],
            "undo_floor": s.undo_floor, "external": s.external, "seq": seq,
            "reserved_ids": sorted(s.ids.reserved), "tree": s.tree}
    if s.units is not None:
        resp["units"] = s.units
    return resp


def serve(port):
    """Long-running worker serving Napkin windows over localhost TCP (one worker per protocol version, W13).
    Wire messages, request/reply fields, events and save lifecycle are documented in docs/protocol.md."""
    # A write to a window that has gone must fail with an error, not kill the worker and every other window's
    # unsaved work (freecadcmd leaves SIGPIPE at its default; send() already catches OSError).
    signal.signal(signal.SIGPIPE, signal.SIG_IGN)
    import select
    import socket
    sessions = {}
    to_save = {}          # session path -> (session, outdir)
    failed = set()        # paths in to_save whose last save failed: retried on the next sync or flush, not by the timer
    owners = {}           # model path -> the connection (window) that has it open
    clients = {}          # connection -> {"buf": bytes, "models": set of paths}
    IDLE_SAVE_S = float(os.environ.get("SERVE_IDLE_SAVE_S", "0.25") or 0.25)
    WATCH_S = float(os.environ.get("SERVE_WATCH_S", "0.25") or 0.25)  # how often each open model's file is looked at for an outside save (A36)
    held = {}             # model path -> the outside save it waits on: {"rev", "since"} (nothing saves over it)
    settling = {}         # model path -> the changed file's (mtime, size) last look: it must hold still one look
    idle_exit = float(os.environ.get("SERVE_IDLE_EXIT", "0") or 0)
    me = worker_identity()
    clock = {"active": time.monotonic(), "alone": None}
    SAVE_CHECK_IDLE_S = float(os.environ.get("SERVE_SAVE_CHECK_IDLE_S", "20") or 20)   # tunable (H281)
    SAVE_CHECK_LOAD = float(os.environ.get("SERVE_SAVE_CHECK_LOAD", "0.5") or 0.5)    # tunable: of the cores
    SAVE_CHECK_MAX_S = 600.0    # a check still running after this is given up (it never holds up the next save)
    unchecked = {}        # model path -> its newest save not yet checked: {"rev", "sha256"}
    checking = {}         # the one running check: {"proc", "path", "rev", "sha256", "folder", "since"}

    message_check = MessageCheck()

    def send(conn, obj):
        message_check.check(obj, "reply")
        try:
            conn.sendall((json.dumps(obj) + "\n").encode())
        except OSError:
            pass

    def hold(path, sess):
        """FreeCAD saved this model: nothing saves over it until its window says what to do (A36)."""
        held[path] = {"rev": file_rev(path), "since": time.monotonic()}
        settling.pop(path, None)
        print(f"WORKER outside save of {os.path.basename(path)} (rev {held[path]['rev']}): held, "
              f"{'with' if path in to_save else 'no'} unsaved actions", flush=True)
        if owners.get(path) in clients:
            send(owners[path], {"ok": True, "cmd": "outside_save", "model": path, "rev": held[path]["rev"],
                                "unsaved": path in to_save})

    def outside(path, sess, settle=True):
        """Has FreeCAD saved this model? settle: only once the file has held still for one look (the timer);
        without, at once (just before a save of ours)."""
        if path in held:
            return True
        sig = sess.outside_sig()
        if sig is None:
            settling.pop(path, None)
            return False
        if settle and settling.get(path) != sig:
            settling[path] = sig
            return False
        if sess.same_bytes(sig):
            settling.pop(path, None)
            return False
        hold(path, sess)
        return True

    def watch():
        for path in list(owners):
            if path in sessions and owners[path] in clients:
                try:                                # one unreadable file mustn't stop the worker for every window
                    outside(path, sessions[path])
                except Exception as e:
                    print(f"WORKER couldn't look at {os.path.basename(path)}: {type(e).__name__}: {e}", flush=True)

    def keep_both(path, sess):
        """'Keep Napkin's' (A36): FreeCAD's file aside first, then ours may go over it."""
        sig = sess.disk_sig()
        aside = sess.copy_outside_aside() if sig is not None else None
        if sess.disk_sig() != sig:
            raise OpError("FreeCAD's file changed while it was being copied")
        sess.clear_autosaves()
        held.pop(path, None)
        sess.file_sig = sig                         # seen: the save that follows writes over it, once
        if aside is not None:
            print(f"WORKER kept both: FreeCAD's save of {os.path.basename(path)} copied aside as "
                  f"{os.path.basename(aside)}", flush=True)
        return aside

    def save_pending(paths=None, retry=True):
        """Save what's pending (only `paths`, if given). retry=False (the timer) skips saves that last failed, and
        held models (A36); an explicit save (flush, bye, quit) of a held model keeps both (keep_both).
        Returns {"saved": [{model, rev, aside?}], "failed": [{model, rev, error}]}; a failure stays pending (T79)."""
        out = {"saved": [], "failed": []}
        for path, (sess, od) in list(to_save.items()):
            if paths is not None and path not in paths:
                continue
            if not retry and path in failed:
                continue
            aside = None
            try:                                    # the outside check reads the file too: its failure is a save's
                if outside(path, sess, settle=False):
                    if not retry:
                        continue
                    aside = keep_both(path, sess)
                save_ms = sess.save(od)
                if path not in owners:
                    sess.clear_autosaves()
            except Exception as e:
                err = f"{type(e).__name__}: {e}"
                print(f"WORKER save failed: {err}", flush=True)
                failed.add(path)
                msg = {"model": sess.path, "rev": sess.rev + 1, "error": err}
                out["failed"].append(msg)
                if owners.get(path) in clients:
                    send(owners[path], dict(msg, ok=False, cmd="save_failed"))
                continue
            print(f"WORKER saved rev {sess.rev} in {save_ms} ms", flush=True)
            to_save.pop(path, None)
            failed.discard(path)
            if checking.get("path") == path:
                stop_check("saved again")     # the newest save is the one to check
            unchecked[path] = {"rev": sess.rev, "sha256": sess.file_sha}
            out["saved"].append(dict({"model": sess.path, "rev": sess.rev}, **({"aside": aside} if aside else {})))
            if owners.get(path) in clients:
                send(owners[path], {"ok": True, "cmd": "saved", "model": sess.path, "rev": sess.rev})
        return out

    def stop_check(why=""):
        """Stop the running check, if any; its save stays unchecked and is checked at the next pause."""
        if not checking:
            return
        proc = checking["proc"]
        if proc.poll() is None:
            proc.kill()
            proc.wait()
            if why:
                print(f"WORKER save check of {os.path.basename(checking['path'])} stopped: {why}", flush=True)
        shutil.rmtree(checking["folder"], ignore_errors=True)
        checking.clear()

    def start_check(now):
        """After a pause, on a free machine, reopen one model's newest save in a background process (H281)."""
        if checking or not unchecked or to_save or now - clock["active"] < SAVE_CHECK_IDLE_S:
            return
        if os.getloadavg()[0] >= SAVE_CHECK_LOAD * (os.cpu_count() or 1):
            return
        path, saved = next(iter(unchecked.items()))
        sess = sessions.get(path)
        if (sess is None or sess.doc is None or sess.dirty or path in held or sess.rev != saved["rev"]
                or sess.file_sha != saved["sha256"]):
            unchecked.pop(path)             # the document isn't the saved one any more: a newer save, or a reload
            return
        folder = tempfile.mkdtemp(prefix="napkin-save-check-")
        try:
            job = os.path.join(folder, "job.json")
            # The document is exactly what was saved (same rev, nothing since): its summary is the saved one's.
            # Taken here, not in every save: 190 ms on 200 boards would hold up each autosave (G01).
            with open(job, "w") as f:
                json.dump({"path": path, "rev": saved["rev"], "sha256": saved["sha256"],
                           "objects": save_check.summarize(sess.doc)}, f)
            env = dict(os.environ, SAVE_CHECK_JOB=job, SAVE_CHECK_OUT=os.path.join(folder, "result.json"))
            env.pop("SAVE_CHECK_RAN", None)
            proc = subprocess.Popen(save_check.command(folder), env=env, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            shutil.rmtree(folder, ignore_errors=True)
            unchecked.pop(path)
            print(f"WORKER save check of {os.path.basename(path)} couldn't start: {type(e).__name__}: {e}", flush=True)
            return
        checking.update(proc=proc, path=path, folder=folder, since=now, **saved)
        print(f"WORKER save check of {os.path.basename(path)} rev {saved['rev']} started", flush=True)

    def finish_check(now):
        """The running check's answer: a difference goes to the model's window (G09); a pass only to the log."""
        if not checking:
            return
        path, rev = checking["path"], checking["rev"]
        if checking["proc"].poll() is None:
            if now - checking["since"] > SAVE_CHECK_MAX_S:
                stop_check(f"still running after {SAVE_CHECK_MAX_S:g} s")
                unchecked.pop(path, None)
            return
        try:
            with open(os.path.join(checking["folder"], "result.json")) as f:
                res = json.load(f)
        except (OSError, ValueError) as e:
            res = {"differences": [f"the check left no answer ({type(e).__name__})"]}
        stop_check()
        if unchecked.get(path, {}).get("rev") == rev:
            unchecked.pop(path)
        if path in held:                    # FreeCAD saved it meanwhile: that's the outside save's business (A36)
            return
        diffs = res.get("differences", [])
        print(f"WORKER save check of {os.path.basename(path)} rev {rev}: "
              f"{'; '.join(diffs) if diffs else 'reopens the same'} ({res.get('ms')} ms)", flush=True)
        if owners.get(path) in clients:
            send(owners[path], {"ok": not diffs, "cmd": "save_check", "model": path, "rev": rev,
                                "differences": diffs, "ms": res.get("ms")})

    def answer(conn, cmd, seq, saves, **extra):
        """flush / bye / quit's reply: what was saved and what couldn't be (ok only when nothing failed)."""
        resp = dict({"ok": not saves["failed"], "cmd": cmd, "seq": seq}, **saves, **extra)
        if saves["failed"]:
            resp["error"] = "; ".join(f"couldn't save {os.path.basename(f['model'])}: {f['error']}" for f in saves["failed"])
        send(conn, resp)

    def session_for(path, fresh=False, reload=False, outside_reload=False):
        path = os.path.abspath(path)
        if path in sessions and (fresh or (reload and sessions[path].changed_on_disk())):
            sessions.pop(path).close()
            held.pop(path, None)                    # opened afresh from the file on disk: nothing left to wait on
            settling.pop(path, None)
        if path not in sessions:
            sessions[path] = Session(path, fresh=fresh, outside_reload=outside_reload)
        return sessions[path]

    def let_go(conn, paths):
        saves = save_pending(set(paths))            # whatever it changed is saved before anyone else can open it
        for p in paths:
            if p in sessions:
                sessions[p].clear_autosaves()
            held.pop(p, None)                       # nothing of ours unsaved: FreeCAD's file stays, opened as external
            clients[conn]["models"].discard(p)
            if owners.get(p) is conn:
                owners.pop(p)
        return saves

    def release(conn):
        if conn in clients:
            let_go(conn, list(clients[conn]["models"]))
            clients.pop(conn)
        try:
            conn.close()
        except OSError:
            pass
        if not clients:
            clock["alone"] = time.monotonic()

    def claim(conn, path):
        """This window takes the model (leaving the one it had). Returns the other window if it's taken."""
        other = owners.get(path)
        if other is not None and other is not conn and other in clients:
            return other
        let_go(conn, [p for p in clients[conn]["models"] if p != path])
        owners[path] = conn
        clients[conn]["models"].add(path)
        return None

    def handle(conn, line):
        t0 = time.perf_counter()
        after = None
        seq = cmd = None
        try:
            try:
                req = json.loads(line)
            except ValueError:
                message_check.check(None, "request")
                raise
            message_check.check(req, "request")
            cmd = req.get("cmd")
            seq = req.get("seq")
            if cmd == "length":                     # typed lengths with arithmetic, evaluated by FreeCAD (T32, I35)
                send(conn, length_input.handle(req))
                return None
            if cmd == "hello":
                send(conn, {"ok": True, "cmd": "hello", "seq": seq, "app": "napkin", "protocol": PROTOCOL_VERSION,
                            "worker": me, "pid": os.getpid(), "facts": FACTS, "messages": MESSAGES,
                            "op_contracts": OP_CONTRACTS, "profiles": PRESETS, "holes": HOLE_PRESETS})
                return None
            if cmd == "quit":
                if len(clients) > 1:                # other windows still use this worker: only this one leaves
                    answer(conn, "quit", seq, let_go(conn, list(clients[conn]["models"])), stopped=False)
                    release(conn)
                    return None
                answer(conn, "quit", seq, save_pending(), stopped=True)
                return "stop"
            if cmd == "bye":
                answer(conn, "bye", seq, let_go(conn, list(clients[conn]["models"])))
                release(conn)
                return None
            if cmd == "flush":              # save now (tests, closing a window: "model" saves just that one)
                only = {os.path.abspath(req["model"])} if req.get("model") else None
                answer(conn, "flush", seq, save_pending(only))
                return None
            if req.get("delay_ms"):        # test hook: simulate a slow FreeCAD calculation
                time.sleep(float(req["delay_ms"]) / 1000.0)
            if cmd == "open":
                path = os.path.abspath(req["model"])
                other = claim(conn, path)
                if other is not None:
                    send(other, {"ok": True, "cmd": "focus", "model": path})
                    resp = {"ok": False, "cmd": "open", "error": "already_open", "model": path, "seq": seq}
                else:
                    s = session_for(path, fresh=req.get("fresh", False), reload=True)
                    resp = open_reply(s, seq)
            elif cmd == "reload":                   # take FreeCAD's save as the model (A36)
                path = os.path.abspath(req["model"])
                if claim(conn, path) is not None:
                    raise OpError(f"{os.path.basename(path)} is open in another window")
                resumed = path not in sessions
                outdir = req.get("outdir") or os.path.dirname(path)
                s = session_for(path, outside_reload=True)
                info = s.reload_outside(outdir, previous_boards=req.get("previous_boards") if resumed else None,
                                        write_boards=os.environ.get("SERVE_BOARDS_FILE") == "1")
                held.pop(path, None)
                settling.pop(path, None)
                to_save.pop(path, None)             # what wasn't saved is in the journal's dropped list now
                failed.discard(path)
                resp = dict(open_reply(s, seq), cmd="reload", outdir=outdir,
                            level_paths=ModelNames(s.model, s.applied).paths(), **info)
                print(f"WORKER reloaded {os.path.basename(path)}: changed {info['changed']}, removed "
                      f"{info['removed']}, dropped {len(info['dropped'])} actions", flush=True)
            elif cmd == "keep_mine":                # keep Napkin's version over FreeCAD's save (A36)
                path = os.path.abspath(req["model"])
                if claim(conn, path) is not None:
                    raise OpError(f"{os.path.basename(path)} is open in another window")
                s = session_for(path)
                outside(path, s, settle=False)
                notice = held.get(path)
                aside = keep_both(path, s)                                 # always: a new worker may not know
                od = to_save.get(path, (s, req.get("outdir")))[1]
                to_save[path] = (s, od)             # ours goes over it now, even with nothing new to save
                saves = save_pending({path})
                if saves["failed"]:
                    if notice is not None:
                        held[path] = notice
                    raise OpError(saves["failed"][0]["error"])
                resp = {"ok": True, "cmd": "keep_mine", "model": path, "aside": aside, "rev": s.rev, "seq": seq}
            elif cmd == "set_units":                # display units saved in the model's Meta (I57, I62)
                path = os.path.abspath(req["model"])
                if claim(conn, path) is not None:
                    raise OpError(f"{os.path.basename(path)} is open in another window")
                s = session_for(path)
                changed = s.set_units(req.get("units"))
                next_rev = s.rev + (1 if s.dirty else 0)
                resp = {"ok": True, "cmd": "set_units", "model": path, "units": s.units, "rev": next_rev, "seq": seq}
                if changed or s.dirty:
                    od = to_save.get(path, (s, None))[1]
                    after = (s, od)
            elif cmd == "inspect_properties":         # the Properties panel's snapshot of one piece (T46)
                model = os.path.abspath(req["model"])
                if claim(conn, model) is not None:
                    raise OpError("Model is open in another window")
                s = session_for(model)
                from object_properties import inspect
                resp = {"ok": True, "cmd": cmd, "seq": seq, "model": model,
                        "request_id": req["request_id"], "properties": inspect(s.model, req["body"], req.get("group"), applied=s.applied)}
            elif cmd == "sync":
                model = os.path.abspath(req.get("model") or os.path.join(req["outdir"], "model.FCStd"))
                if claim(conn, model) is not None:
                    raise OpError(f"{os.path.basename(model)} is open in another window")
                s = session_for(model)
                res, outdir = run_sync(s, req)
                if req.get("drawing") and s.dirty:     # drawing.py reads the ops from the file's journal (H249)
                    to_save[s.path] = (s, outdir)
                    failed.discard(s.path)
                    save_pending([s.path], retry=False)
                    res["rev"] = s.rev + (1 if s.dirty else 0)
                resp = {"ok": True, "cmd": "sync", "result": res, "outdir": outdir,
                        "seq": seq, "wall_ms": round((time.perf_counter() - t0) * 1000, 1)}
                if s.dirty:
                    after = (s, outdir)
            else:
                raise OpError(f"unknown cmd '{cmd}'")
        except Exception as e:
            resp = {"ok": False, "cmd": cmd, "error": f"{type(e).__name__}: {e}", "seq": seq}
        if cmd == "inspect_properties":
            resp["request_id"] = req.get("request_id")
        send(conn, resp)
        if after:
            to_save[after[0].path] = after
            failed.discard(after[0].path)           # a new change: the timer tries its save again (T79)
        print(f"WORKER {cmd} seq={seq} {resp.get('wall_ms')} ms "
              f"{resp.get('result', {}).get('how', '') if resp.get('ok') else resp.get('error')}"
              f"  [{len(clients)} window{'s' if len(clients) != 1 else ''}]", flush=True)
        return None

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", port))          # port 0: the system picks a free one (T47), reported below
    srv.listen(16)
    port = srv.getsockname()[1]
    print(f"WORKER listening on 127.0.0.1:{port}" + (f" (exits {idle_exit:g} s after the last window)" if idle_exit else ""),
          flush=True)
    if os.environ.get("SERVE_PORT_FILE"):     # whoever started us learns the port from this file (written whole,
        tmp = os.environ["SERVE_PORT_FILE"] + ".tmp"     # after the line above, so its log already says so)
        with open(tmp, "w") as f:
            f.write(f"{port}\n")
        os.replace(tmp, os.environ["SERVE_PORT_FILE"])
    clock["watch"] = 0.0
    while True:
        readable, _, _ = select.select([srv] + list(clients), [], [], min(IDLE_SAVE_S, WATCH_S))
        now = time.monotonic()
        if now - clock["watch"] >= WATCH_S:          # a stat per open model: has FreeCAD saved one? (A36)
            clock["watch"] = now
            watch()
        if not readable:
            if to_save and now - clock["active"] >= IDLE_SAVE_S:
                save_pending(retry=False)
            finish_check(now)
            start_check(now)
            if idle_exit and not clients and clock["alone"] is not None and now - clock["alone"] >= idle_exit:
                save_pending()
                stop_check("stopping")
                print("WORKER no windows left: stopping", flush=True)
                return
            continue
        for sock in readable:
            if sock is srv:
                conn, _ = srv.accept()
                clients[conn] = {"buf": b"", "models": set()}
                clock["alone"] = None
                continue
            if sock not in clients:
                continue
            try:
                chunk = sock.recv(65536)
            except OSError:
                chunk = b""
            if not chunk:                   # the window went away: its last change still gets saved
                release(sock)
                continue
            clock["active"] = now
            stop_check("the person acted")          # never while they work: again at the next pause
            st = clients[sock]
            st["buf"] += chunk
            while sock in clients and b"\n" in st["buf"]:
                line, st["buf"] = st["buf"].split(b"\n", 1)
                if line.strip() and handle(sock, line) == "stop":
                    stop_check("stopping")
                    return
            clock["active"] = time.monotonic()     # the quiet before an autosave counts from the last reply


def main():
    if os.environ.get("SERVE_PORT"):
        serve(int(os.environ["SERVE_PORT"]))
        return
    oplog_path = os.environ["OPLOG"]
    with open(oplog_path) as f:
        log = json.load(f)
    outdir = os.environ["OUTDIR"]
    s = Session(os.path.join(outdir, "model.FCStd"), fresh=True)
    res, _ = run_sync(s, {"oplog": log, "outdir": outdir, "drawing": True, "name": os.path.basename(oplog_path)})
    s.save(outdir)
    ok = sum(1 for e in res["ops"] if e["status"] == "ok")
    print(f"REPLAY: {ok}/{len(res['ops'])} ops ok in {res['total_ms']} ms")
    for e in res["ops"]:
        if e["status"] != "ok":
            print(f"REPLAY FAILED {e['id']}: {e['message']}")
    s.close()

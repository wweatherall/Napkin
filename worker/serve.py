"""The connection loop: one worker serving every window (W13), and the one-off replay (main).

Select-based multi-client loop executing geometry serially; single-window ownership by absolute path; `WATCH_S`
(0.25 s, override `SERVE_WATCH_S`) FreeCAD-save stat watch; `save_pending` (0.25 s quiet, override
`SERVE_IDLE_SAVE_S`, skips models waiting on FreeCAD's save or failed saves); `SERVE_PORT=0` / `SERVE_PORT_FILE`; `SERVE_IDLE_EXIT`;
`SERVE_STATUS_FILE=1` and `SERVE_BOARDS_FILE=1` (suite comparison). Self-checking saves (H281): the newest save of
each model is reopened by save_check.py in its own background process once the person has paused
`SERVE_SAVE_CHECK_IDLE_S` (20 s) and the 1-minute load is below `SERVE_SAVE_CHECK_LOAD` (0.5) of the cores; any
message from a window stops it until the next pause; the answer goes to the model's window as `save_check`.
A sync with `drawing` also writes views.json and bodies.json for drawing.py and saves the model before its reply.
`Worker` holds the state (models, owners, pending saves) and needs no socket; `HANDLERS` maps each request cmd
to its handler; serve() is the socket loop. Entry points: Worker.handle, claim, let_go, release, save_pending,
session_for."""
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
from op_contracts import contract_paths, ready_made
from shared_facts import FACTS
from hole import HOLE_PRESETS
from profiles import PRESETS
from session import Session, atomic_json, file_rev, inspect_disk_state, lengths_in
import length_input
import project_files
from protocol_spec import MESSAGES, MessageCheck

# The window <-> worker protocol's version (docs/protocol.md). PROTOCOL_BASE is main's number: only the merge tool
# (tools/number_protocol.py) changes it. A job that changes a message adds docs/protocol-pending/<job>.md (one line:
# what changed) and never touches the number; until it merges its version is the base plus one per pending file.
# Reported in hello; the window refuses a worker older than its MIN_PROTOCOL (worker_process.gd).
PROTOCOL_BASE = 141
PROTOCOL_PENDING_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "protocol-pending")
PROTOCOL_VERSION = PROTOCOL_BASE + (len([n for n in os.listdir(PROTOCOL_PENDING_DIR) if n.endswith(".md")])
                                    if os.path.isdir(PROTOCOL_PENDING_DIR) else 0)
OP_CONTRACTS = contract_paths()


def run_sync(session, req, progress=None):
    ops = req["oplog"]["ops"] if "oplog" in req else req["ops"]
    if req.get("oplog", {}).get("units", "mm") != "mm":
        raise OpError("only mm supported")
    oplog = req.get("oplog", {})
    how, ms = session.sync(ops, oplog.get("reserved_ids", []), removed=oplog.get("removed", []),
                           groups=oplog.get("groups"))
    outdir = req.get("outdir") or os.path.dirname(session.path)
    drawing = req.get("drawing", False)
    # The ties sync just collected, from the same document: export doesn't read them twice (H464).
    boards, export_ms = session.export(outdir, write_boards=drawing or os.environ.get("SERVE_BOARDS_FILE") == "1",
                                       ties=session._live_ties)
    if drawing:                             # drawing.py runs when the reply arrives: views.json first (H249)
        session.write_views(outdir, progress)
        try:                                # keep/embed native TechDraw Plans page in model.FCStd (I106, H574)
            session.prepare_plans()
        except OpError:
            pass
    result = {"oplog": req.get("name", "live"), "total_ms": ms, "export_ms": export_ms, "how": how,
              "ops": session.status(), "rev": session.rev + (1 if session.dirty else 0), "model": session.path,
              "drawing_owners": session.model.drawing_owners()}
    result["level_paths"] = session.level_paths()
    if os.environ.get("SERVE_STATUS_FILE") == "1":     # tools/fulltest.sh compares it with tests/reference (H172)
        atomic_json(os.path.join(outdir, "status.json"), result)
    result["boards"] = boards
    return result, outdir


def worker_files(folder=HERE):
    """The worker's own scripts: every .py beside replay.py except the tests, in name order."""
    return sorted(n for n in os.listdir(folder) if n.endswith(".py") and not n.startswith("test_"))


def _compute_worker_identity():
    """MD5 of the worker_files() one after another."""
    ready = ready_made()
    if ready:
        return ready["identity"]
    h = hashlib.md5()
    for name in worker_files():
        with open(os.path.join(HERE, name), "rb") as f:
            h.update(f.read())
    return h.hexdigest()


_WORKER_IDENTITY = _compute_worker_identity()


def worker_identity():
    """What a window compares before sharing this worker: the scripts it runs (same contents = same worker).
    Worked out once when the worker starts, so later edits on disk don't make a running worker claim a new hash."""
    return _WORKER_IDENTITY


def saved_fields(sess, project=None):
    """The `saved` event's fields; a Napkin Assembly project's also says which of its files it wrote (project_files)."""
    fields = {"model": sess.path, "rev": sess.rev}
    if project is not None:
        fields["project"] = project
    return fields


def open_reply(s, seq):
    """The open reply for a session."""
    resp = {"ok": True, "cmd": "open", "model": s.path, "rev": s.rev, "ops": [e["op"] for e in s.applied],
            "undo_floor": s.undo_floor, "external": s.external, "seq": seq,
            "reserved_ids": sorted(s.ids.reserved), "tree": s.tree, "session_id": s.session_id,
            "in_freecad": sorted(s.in_freecad)}
    if s.units is not None:
        resp["units"] = s.units
    if s.hyphens is not None:
        resp["hyphens"] = s.hyphens
    folder = project_files.project_folder(s.path)
    if folder is not None:                  # Napkin Assembly (A62): its files changed outside Napkin
        resp["project"] = {"folder": folder, "changed_outside": project_files.changed_outside(folder)}
    return resp


def reply_seq(req):
    """The seq a reply echoes (T70): the request's own, as sent, or None. The worker never judges a seq stale:
    the window does (document.gd), so a late reply must carry exactly the seq of the request it answers."""
    return req.get("seq") if isinstance(req, dict) else None


def error_reply(cmd, req, e):
    """The reply to a request that raised: the generic error envelope (an ask's also echoes request_id)."""
    resp = {"ok": False, "cmd": cmd, "error": f"{type(e).__name__}: {e}", "seq": reply_seq(req)}
    if cmd in ("inspect_properties", "face_grid", "drawing_at", "without_step", "set_units"):
        resp["request_id"] = req.get("request_id")
    return resp


class Worker:
    """Everything the worker keeps between messages: the open models, which window owns each, what waits to be
    saved and the save check. Nothing here needs a socket: a connection is anything with sendall (tests: a list)."""

    def __init__(self):
        self.sessions = {}
        self.to_save = {}         # session path -> (session, outdir)
        self.project_pending = {} # session path -> due monotonic time (parts + Assembly written after a pause, H815)
        self.project_failed = set()  # paths in project_pending whose last write failed: retried on next save or flush
        self.unsaved_since = {}   # path in to_save -> when it first had unsaved work (H513: no window's work holds it off forever)
        self.failed = set()       # paths in to_save whose last save failed: retried on the next sync or flush, not by the timer
        self.owners = {}          # model path -> the connection (window) that has it open
        self.clients = {}         # connection -> {"buf": bytes, "models": set of paths}
        self.IDLE_SAVE_S = float(os.environ.get("SERVE_IDLE_SAVE_S") or "0.25")  # tunable [IDLE_SAVE_S]: Seconds of quiet before the worker autosaves. (A24)
        self.PROJECT_SAVE_S = float(os.environ.get("SERVE_PROJECT_SAVE_S") or "5")  # tunable [PROJECT_SAVE_S]: Seconds of quiet before an Assembly project writes its part files and Assembly after saving its model. (A64, H815)
        self.MAX_UNSAVED_S = float(os.environ.get("SERVE_MAX_UNSAVED_S") or "5")  # tunable: longest a model's unsaved work waits for a quiet moment across all windows before the worker saves it anyway (G09, H513)
        self.WATCH_S = float(os.environ.get("SERVE_WATCH_S") or "0.25")  # tunable [WATCH_S]: How often the worker looks at each open model's file for a FreeCAD save (one stat per model); a change must hold still for one look. (A36)
        self.freecad_saves = {}   # model path -> FreeCAD's save waiting for the window's choice (nothing saves over it)
        self.settling = {}        # model path -> changed file's (mtime, size) last look: must hold still one look
        self.idle_exit = float(os.environ.get("SERVE_IDLE_EXIT") or "0")  # tunable: Seconds to stay alive after the last client leaves. Zero disables the timer. (W13)
        self.me = worker_identity()
        self.clock = {"active": time.monotonic(), "alone": None}
        self.SAVE_CHECK_IDLE_S = float(os.environ.get("SERVE_SAVE_CHECK_IDLE_S") or "20")  # tunable: how long nobody has sent anything before the newest save is reopened and checked (G09, T228)
        self.SAVE_CHECK_LOAD = float(os.environ.get("SERVE_SAVE_CHECK_LOAD") or "0.5")  # tunable: the 1-minute load average must be below this fraction of the cores for a save check to start (G09, T228)
        self.SAVE_CHECK_MAX_S = 600.0  # tunable: Maximum seconds a background save check can run. (T228, H281)
        self.unchecked = {}       # model path -> its newest save not yet checked: {"rev", "sha256"}
        self.checking = {}        # the one running check: {"proc", "path", "rev", "sha256", "folder", "since"}
        self.message_check = MessageCheck()

    def send(self, conn, obj):
        self.message_check.check(obj, "reply")
        try:
            conn.sendall((json.dumps(obj) + "\n").encode())
        except OSError:
            pass

    def export_progress(self, conn, what, seq, done, total):     # an event: boards meshed (H521) or, for a drawing, parts drawn (H793) so far, while an export runs; `seq` is the request's (H887)
        self.send(conn, {"ok": True, "cmd": "export_progress", "what": what, "done": done, "total": total, "seq": seq})

    def owned(self, path):
        """The window that owns this model, if it's still connected."""
        conn = self.owners.get(path)
        return conn if conn in self.clients else None

    def note_freecad_save(self, path, sess):
        """FreeCAD saved this model: nothing saves over it until its window says what to do (A36)."""
        info = sess.freecad_save_info()
        is_fc = info is not None
        branch = bool(info and (info["drawings_only"] or not info["unchanged"] or path in self.to_save))
        self.freecad_saves[path] = {"rev": file_rev(path), "since": time.monotonic(), "freecad": is_fc, "branch": branch}
        self.settling.pop(path, None)
        print(f"WORKER FreeCAD save of {os.path.basename(path)} (rev {self.freecad_saves[path]['rev']}): waiting, "
              f"{'with' if path in self.to_save else 'no'} unsaved actions", flush=True)
        if self.owned(path):
            self.send(self.owners[path], {"ok": True, "cmd": "outside_save", "model": path,
                                          "rev": self.freecad_saves[path]["rev"], "unsaved": path in self.to_save,
                                          "freecad": is_fc, "branch": branch})

    def check_freecad_save(self, path, sess, settle=True):
        """Has FreeCAD saved this model? settle: only once the file has held still for one look (the timer);
        without, at once (just before a save of ours)."""
        if path in self.freecad_saves:
            return True
        sig = sess.outside_sig()
        if sig is None:
            self.settling.pop(path, None)
            return False
        if settle and self.settling.get(path) != sig:
            self.settling[path] = sig
            return False
        if sess.same_bytes(sig):
            self.settling.pop(path, None)
            return False
        self.note_freecad_save(path, sess)
        return True

    def watch(self):
        for path in list(self.owners):
            if path in self.sessions and self.owned(path):
                try:                                # one unreadable file mustn't stop the worker for every window
                    self.check_freecad_save(path, self.sessions[path])
                except Exception as e:
                    print(f"WORKER couldn't look at {os.path.basename(path)}: {type(e).__name__}: {e}", flush=True)

    def keep_both(self, path, sess):
        """'Keep Napkin's' (A36): FreeCAD's file aside first, then ours may go over it."""
        sig = sess.disk_sig()
        aside = sess.copy_outside_aside() if sig is not None else None
        if sess.disk_sig() != sig:
            raise OpError("FreeCAD's file changed while it was being copied")
        sess.drop_session_restore_points()
        self.freecad_saves.pop(path, None)
        sess.file_sig = sig                         # seen: the save that follows writes over it, once
        if aside is not None:
            print(f"WORKER kept both: FreeCAD's save of {os.path.basename(path)} copied aside as "
                  f"{os.path.basename(aside)}", flush=True)
        return aside

    def overdue(self, now):
        """Paths that have waited MAX_UNSAVED_S for a quiet moment (not failed ones: the timer doesn't retry those)."""
        return {p for p in self.to_save if p not in self.failed and now - self.unsaved_since.get(p, now) >= self.MAX_UNSAVED_S}

    def save_pending(self, paths=None, retry=True, keep_tokens=None):
        """Save what's pending (only `paths`, if given). retry=False (the timer) skips saves that last failed, and
        held models (A36); an explicit save (flush, bye, quit) of a held model keeps both (keep_both).
        Returns {"saved": [{model, rev, aside?}], "failed": [{model, rev, error}]}; a failure stays pending (T79)."""
        out = {"saved": [], "failed": []}
        tokens = keep_tokens or {}
        for path, (sess, od) in list(self.to_save.items()):
            if paths is not None and path not in paths:
                continue
            if not retry and path in self.failed:
                continue
            aside = None
            started = time.perf_counter()
            try:                                    # the FreeCAD-save check reads the file too: its failure is a save's
                recorded_native = False
                if self.check_freecad_save(path, sess, settle=False):
                    if not retry:
                        continue
                    notice = self.freecad_saves[path]
                    if notice.get("freecad") and sess.plans_page() is not None:
                        if not notice.get("recorded") or sess.outside_sig():
                            notice["recorded"] = sess.record_freecad_save(od)
                        recorded_native = not sess.dirty
                    else:
                        aside = self.keep_both(path, sess)
                if not recorded_native:
                    sess.save(od, keep_token=tokens.get(path))
                save_ms = round((time.perf_counter() - started) * 1000, 1)
                if path not in self.owners:
                    sess.drop_session_restore_points()
            except Exception as e:
                err = f"{type(e).__name__}: {e}"
                print(f"WORKER save failed: {err}", flush=True)
                self.failed.add(path)
                msg = {"model": sess.path, "rev": sess.rev + 1, "error": err}
                out["failed"].append(msg)
                if self.owned(path):
                    self.send(self.owners[path], dict(msg, ok=False, cmd="save_failed"))
                continue
            print(f"WORKER saved rev {sess.rev} in {save_ms} ms", flush=True)
            if not recorded_native and project_files.project_folder(path) is not None:
                # The model is saved; its part files and Assembly follow together after a pause (H815).
                self.project_pending[path] = time.monotonic() + self.PROJECT_SAVE_S
                self.project_failed.discard(path)
            self.to_save.pop(path, None)
            self.unsaved_since.pop(path, None)
            self.failed.discard(path)
            if self.checking.get("path") == path:
                self.stop_check("saved again")     # the newest save is the one to check
            self.unchecked[path] = {"rev": sess.rev, "sha256": sess.file_sha}
            out["saved"].append(dict({"model": sess.path, "rev": sess.rev}, **({"aside": aside} if aside else {})))
            if self.owned(path):
                self.send(self.owners[path], {"ok": True, "cmd": "saved", **saved_fields(sess)})
        return out

    def write_projects(self, paths=None, force=False):
        """Write pending Assembly project files and Assemblies together as one matching set (H815)."""
        now = time.monotonic()
        for path, due in list(self.project_pending.items()):
            if paths is not None and path not in paths:
                continue
            if not force and (now < due or path in self.project_failed):
                continue
            if path in self.to_save or path in self.freecad_saves:
                continue
            sess = self.sessions.get(path)
            if sess is None or sess.doc is None or project_files.project_folder(path) is None:
                self.project_pending.pop(path, None)
                self.project_failed.discard(path)
                continue
            try:
                project = project_files.write_project(sess)
                print(f"WORKER project files: {project}", flush=True)
                self.project_pending.pop(path, None)
                self.project_failed.discard(path)
                if project is not None and self.owned(path):
                    self.send(self.owners[path], {"ok": True, "cmd": "project_written",
                                                  "model": sess.path, "project": project})
            except Exception as e:
                err = f"{type(e).__name__}: {e}"
                print(f"WORKER project files not written: {err}", flush=True)
                self.project_failed.add(path)
                if self.owned(path):
                    self.send(self.owners[path], {"ok": False, "cmd": "project_written",
                                                  "model": sess.path, "project": {"error": err}})

    def stop_check(self, why=""):
        """Stop the running check, if any; its save stays unchecked and is checked at the next pause."""
        checking = self.checking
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

    def start_check(self, now):
        """After a pause, on a free machine, reopen one model's newest save in a background process (H281)."""
        if (self.checking or not self.unchecked or self.to_save
                or now - self.clock["active"] < self.SAVE_CHECK_IDLE_S):
            return
        if os.getloadavg()[0] >= self.SAVE_CHECK_LOAD * (os.cpu_count() or 1):
            return
        path, saved = next(iter(self.unchecked.items()))
        sess = self.sessions.get(path)
        if (sess is None or sess.doc is None or sess.dirty or path in self.freecad_saves or sess.rev != saved["rev"]
                or sess.file_sha != saved["sha256"]):
            self.unchecked.pop(path)        # the document isn't the saved one any more: a newer save, or a reload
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
            self.unchecked.pop(path)
            print(f"WORKER save check of {os.path.basename(path)} couldn't start: {type(e).__name__}: {e}", flush=True)
            return
        self.checking.update(proc=proc, path=path, folder=folder, since=now, **saved)
        print(f"WORKER save check of {os.path.basename(path)} rev {saved['rev']} started", flush=True)

    def finish_check(self, now):
        """The running check's answer: a difference goes to the model's window (G09); a pass only to the log."""
        checking = self.checking
        if not checking:
            return
        path, rev = checking["path"], checking["rev"]
        if checking["proc"].poll() is None:
            if now - checking["since"] > self.SAVE_CHECK_MAX_S:
                self.stop_check(f"still running after {self.SAVE_CHECK_MAX_S:g} s")
                self.unchecked.pop(path, None)
            return
        try:
            with open(os.path.join(checking["folder"], "result.json")) as f:
                res = json.load(f)
        except (OSError, ValueError) as e:
            res = {"differences": [f"the check left no answer ({type(e).__name__}, exit {checking['proc'].returncode})"]}
        self.stop_check()
        if self.unchecked.get(path, {}).get("rev") == rev:
            self.unchecked.pop(path)
        if path in self.freecad_saves:      # FreeCAD saved it meanwhile: handled as FreeCAD's save (A36)
            return
        diffs = res.get("differences", [])
        print(f"WORKER save check of {os.path.basename(path)} rev {rev}: "
              f"{'; '.join(diffs) if diffs else 'reopens the same'} ({res.get('ms')} ms)", flush=True)
        if self.owned(path):
            self.send(self.owners[path], {"ok": not diffs, "cmd": "save_check", "model": path, "rev": rev,
                                          "differences": diffs, "ms": res.get("ms")})

    def answer(self, conn, cmd, seq, saves, **extra):
        """flush / bye / quit's reply: what was saved and what couldn't be (ok only when nothing failed)."""
        resp = dict({"ok": not saves["failed"], "cmd": cmd, "seq": seq}, **saves, **extra)
        if saves["failed"]:
            resp["error"] = "; ".join(f"couldn't save {os.path.basename(f['model'])}: {f['error']}" for f in saves["failed"])
        self.send(conn, resp)

    def session_for(self, path, fresh=False, reload=False, outside_reload=False):
        path = os.path.abspath(path)
        if path in self.sessions and (fresh or (reload and self.sessions[path].changed_on_disk())):
            self.sessions.pop(path).close()
            project_files.forget(path)
            self.project_pending.pop(path, None)
            self.project_failed.discard(path)
            self.freecad_saves.pop(path, None)      # opened afresh from the file on disk: nothing left to wait on
            self.settling.pop(path, None)
        if path not in self.sessions:
            self.sessions[path] = Session(path, fresh=fresh, outside_reload=outside_reload)
        return self.sessions[path]

    # Ownership (W13): one window per model.
    def connect(self, conn):
        """A new window."""
        self.clients[conn] = {"buf": b"", "models": set()}
        self.clock["alone"] = None

    def let_go(self, conn, paths):
        for path in paths:
            sess = self.sessions.get(path)
            if (sess and sess.plans_page() is not None and self.check_freecad_save(path, sess, settle=False)
                    and self.freecad_saves[path].get("freecad")):
                self.to_save.setdefault(path, (sess, None))
        saves = self.save_pending(set(paths))       # whatever it changed is saved before anyone else can open it
        self.write_projects(set(paths), force=True)
        for p in paths:
            if p in self.sessions:
                self.sessions[p].drop_session_restore_points()
            self.freecad_saves.pop(p, None)         # nothing of ours unsaved: FreeCAD's file stays for the next open
            self.clients[conn]["models"].discard(p)
            if self.owners.get(p) is conn:
                self.owners.pop(p)
        return saves

    def release(self, conn):
        if conn in self.clients:
            self.let_go(conn, list(self.clients[conn]["models"]))
            self.clients.pop(conn)
        try:
            conn.close()
        except OSError:
            pass
        if not self.clients:
            self.clock["alone"] = time.monotonic()

    def claim(self, conn, path):
        """This window takes the model (leaving the one it had). Returns the other window if it's taken."""
        other = self.owners.get(path)
        if other is not None and other is not conn and other in self.clients:
            return other
        self.let_go(conn, [p for p in self.clients[conn]["models"] if p != path])
        self.owners[path] = conn
        self.clients[conn]["models"].add(path)
        return None

    def claim_or_refuse(self, conn, path, error=None):
        """claim, raising OpError when another window has the model (every request on a model but open)."""
        if self.claim(conn, path) is not None:
            raise OpError(error or f"{os.path.basename(path)} is open in another window")

    def handle(self, conn, line):
        """One request line: parse, check, look up its handler, reply. Returns "stop" when the worker should stop."""
        t0 = time.perf_counter()
        req, cmd, after = None, None, None
        try:
            try:
                req = json.loads(line)
            except ValueError:
                self.message_check.check(None, "request")
                raise
            self.message_check.check(req, "request")
            cmd = req.get("cmd")
            resp, after = HANDLERS.get(cmd, unknown)(self, conn, req, t0)
            if resp is None or resp == STOP:        # it answered itself (and asked to stop, or not)
                return resp
        except Exception as e:
            resp = error_reply(cmd, req, e)
        self.send(conn, resp)
        if after:
            self.to_save[after[0].path] = after
            self.unsaved_since.setdefault(after[0].path, time.monotonic())
            self.failed.discard(after[0].path)      # a new change: the timer tries its save again (T79)
        print(f"WORKER {cmd} seq={reply_seq(req)} {resp.get('wall_ms')} ms "
              f"{resp.get('result', {}).get('how', '') if resp.get('ok') else resp.get('error')}"
              f"  [{len(self.clients)} window{'s' if len(self.clients) != 1 else ''}]", flush=True)
        return None


# The handlers: one per request cmd, handler(w, conn, req, t0) -> (resp, after). resp is the reply handle() sends,
# or None when the handler has answered itself (STOP: and the worker stops); after is (session, outdir) to save
# once the reply is out, or None.
STOP = "stop"


def model_handler(fn):
    """A handler on a model: the test hook delay_ms (a slow FreeCAD calculation) runs first."""
    def handler(w, conn, req, t0):
        if req.get("delay_ms"):
            time.sleep(float(req["delay_ms"]) / 1000.0)
        return fn(w, conn, req, t0)
    handler.__name__ = fn.__name__
    return handler


def on_length(w, conn, req, t0):            # typed lengths with arithmetic, evaluated by FreeCAD (T32, I35)
    w.send(conn, length_input.handle(req))
    return None, None


def on_hello(w, conn, req, t0):
    w.send(conn, {"ok": True, "cmd": "hello", "seq": reply_seq(req), "app": "napkin", "protocol": PROTOCOL_VERSION,
                  "worker": w.me, "pid": os.getpid(), "facts": FACTS, "messages": MESSAGES,
                  "op_contracts": OP_CONTRACTS, "profiles": PRESETS, "holes": HOLE_PRESETS})
    return None, None


def on_quit(w, conn, req, t0):
    seq = reply_seq(req)
    if len(w.clients) > 1:                  # other windows still use this worker: only this one leaves
        w.answer(conn, "quit", seq, w.let_go(conn, list(w.clients[conn]["models"])), stopped=False)
        w.release(conn)
        return None, None
    saves = w.save_pending()
    w.write_projects(force=True)
    w.answer(conn, "quit", seq, saves, stopped=True)
    return STOP, None


def on_bye(w, conn, req, t0):
    w.answer(conn, "bye", reply_seq(req), w.let_go(conn, list(w.clients[conn]["models"])))
    w.release(conn)
    return None, None


def on_flush(w, conn, req, t0):             # save now (tests, closing a window: "model" saves just that one)
    only = {os.path.abspath(req["model"])} if req.get("model") else None
    saves = w.save_pending(only)
    w.write_projects(only, force=True)
    w.answer(conn, "flush", reply_seq(req), saves)
    return None, None


@model_handler
def on_open(w, conn, req, t0):
    path, seq = os.path.abspath(req["model"]), reply_seq(req)
    other = w.claim(conn, path)
    if other is not None:
        w.send(other, {"ok": True, "cmd": "focus", "model": path})
        return {"ok": False, "cmd": "open", "error": "already_open", "model": path, "seq": seq}, None
    s = w.session_for(path, fresh=req.get("fresh", False), reload=True)
    restored = s.dirty and s.path not in w.to_save       # a project rebuilt from its files: save its model again
    if not restored and project_files.needs_write(s):
        w.project_pending[s.path] = time.monotonic() + w.PROJECT_SAVE_S
        w.project_failed.discard(s.path)
    return open_reply(s, seq), ((s, None) if restored else None)


@model_handler
def on_reload(w, conn, req, t0):            # take FreeCAD's save as the model (A36, A74)
    path = os.path.abspath(req["model"])
    w.claim_or_refuse(conn, path)
    resumed = path not in w.sessions
    outdir = req.get("outdir") or os.path.dirname(path)
    write_boards = os.environ.get("SERVE_BOARDS_FILE") == "1"
    oplog = req.get("oplog")
    if req.get("merge_branch"):
        s = w.session_for(path, outside_reload=True)
        info = s.merge_freecad_branch(req["merge_branch"], outdir, write_boards=write_boards)
    elif req.get("branch") and resumed and not oplog:
        raise ValueError("The worker restarted before it could record the two open versions")
    elif req.get("branch") and not resumed:
        s = w.session_for(path, outside_reload=True)
        if oplog:
            s.catch_up(oplog)
        recorded = w.freecad_saves.get(path, {}).get("recorded")
        if recorded and s.outside_sig() is None:      # save_pending recorded it already: the file is Napkin's own now
            if recorded["plans_merged"]:
                info = dict(recorded)
                info["boards"], _ = s.export(outdir, write_boards=write_boards)
            else:
                info = s.compare_freecad_branch(recorded["branch_id"], outdir, write_boards)
        else:
            info = s.record_freecad_save(outdir, write_boards, analyze=True)
    else:                                   # a restarted worker has only FreeCAD's version: that, and Napkin's beside it
        s = w.session_for(path, outside_reload=True)
        info = s.reload_outside(outdir, previous_boards=req.get("previous_boards") if resumed else None,
                                write_boards=write_boards, oplog=oplog)
    w.freecad_saves.pop(path, None)
    w.settling.pop(path, None)
    w.to_save.pop(path, None)               # what wasn't saved is in the journal's dropped list now
    w.failed.discard(path)
    w.unsaved_since.pop(path, None)
    resp = dict(open_reply(s, reply_seq(req)), cmd="reload", outdir=outdir,
                level_paths=s.level_paths(), **info)
    if "in_freecad" in info:
        resp["in_freecad"] = sorted(s.in_freecad)
    print(f"WORKER reloaded {os.path.basename(path)}: changed {info['changed']}, removed "
          f"{info['removed']}, dropped {len(info['dropped'])} actions"
          f"{' (' + info['merge_kind'] + ')' if info.get('merge_kind') else ''}", flush=True)
    # our rebuild, the ties that followed (I133), or the window's actions, a branch the file doesn't have yet (H885)
    save = "in_freecad" in info or info.get("ties_moved") or (oplog and info["dropped"])
    return resp, ((s, outdir) if save else None)


UNRECOVERABLE_KEEP_MSG = (
    "Napkin couldn’t recover its original model. FreeCAD’s file is unchanged. "
    "Your pending edits are still in this window."
)
UNCERTAIN_KEEP_MSG = (
    "Napkin lost the FreeCAD worker while saving your version and can’t confirm "
    "whether the file on disk was updated. Your pending edits are still in this window."
)


@model_handler
def on_keep_mine(w, conn, req, t0):         # keep Napkin's version over FreeCAD's save (A36)
    path = os.path.abspath(req["model"])
    w.claim_or_refuse(conn, path)
    req_sid = req.get("session_id")
    keep_token = req.get("keep_token")
    is_retry = bool(req.get("retry", False))
    s = w.sessions.get(path)
    live_session = False
    if s is not None:
        if req_sid is not None:
            live_session = s.session_id == req_sid
        else:
            live_session = path in w.freecad_saves or w.check_freecad_save(path, s, settle=False)
    if not live_session:
        disk = inspect_disk_state(path)
        if keep_token and not disk["external"] and disk.get("keep_token") == keep_token:
            s = w.session_for(path, reload=True)
            return {"ok": True, "cmd": "keep_mine", "model": path, "aside": None,
                    "rev": s.rev, "session_id": s.session_id, "seq": reply_seq(req)}, None
        if is_retry:
            return {"ok": False, "cmd": "keep_mine", "error": UNCERTAIN_KEEP_MSG,
                    "recoverable": False, "uncertain": True, "seq": reply_seq(req)}, None
        return {"ok": False, "cmd": "keep_mine", "error": UNRECOVERABLE_KEEP_MSG,
                "recoverable": False, "uncertain": False, "seq": reply_seq(req)}, None
    if is_retry and keep_token and path not in w.freecad_saves and not w.check_freecad_save(path, s, settle=False):
        disk = inspect_disk_state(path)
        if not disk["external"] and disk.get("keep_token") == keep_token:
            return {"ok": True, "cmd": "keep_mine", "model": path, "aside": None,
                    "rev": s.rev, "session_id": s.session_id, "seq": reply_seq(req)}, None
    w.check_freecad_save(path, s, settle=False)
    notice = w.freecad_saves.get(path)
    aside = w.keep_both(path, s)
    od = w.to_save.get(path, (s, req.get("outdir")))[1]
    w.to_save[path] = (s, od)               # ours goes over it now, even with nothing new to save
    saves = w.save_pending({path}, keep_tokens={path: keep_token} if keep_token else None)
    if saves["failed"]:
        if notice is not None:
            w.freecad_saves[path] = notice
        raise OpError(saves["failed"][0]["error"])
    return {"ok": True, "cmd": "keep_mine", "model": path, "aside": aside,
            "rev": s.rev, "session_id": s.session_id, "seq": reply_seq(req)}, None


@model_handler
def on_set_units(w, conn, req, t0):         # display units saved in the model's Meta (I57, I62)
    path = os.path.abspath(req["model"])
    w.claim_or_refuse(conn, path)
    s = w.session_for(path)
    changed = s.set_units(req.get("units"), req.get("hyphens"))
    next_rev = s.rev + (1 if s.dirty else 0)
    resp = {"ok": True, "cmd": "set_units", "model": path, "units": s.units, "hyphens": s.hyphens, "rev": next_rev,
            "seq": reply_seq(req), "request_id": req.get("request_id")}
    after = (s, w.to_save.get(path, (s, None))[1]) if changed or s.dirty else None
    return resp, after


@model_handler
def on_inspect_properties(w, conn, req, t0):    # the Properties panel's snapshot of one piece (T46)
    model = os.path.abspath(req["model"])
    w.claim_or_refuse(conn, model, "Model is open in another window")
    s = w.session_for(model)
    from object_properties import inspect
    resp = {"ok": True, "cmd": "inspect_properties", "seq": reply_seq(req), "model": model,
            "request_id": req["request_id"],
            "properties": inspect(s.model, req["body"], req.get("group"), applied=s.applied,
                                  frames=s.frame_cache)}
    if req.get("edge_step"):
        from export import edge_preview
        step = dict(req["edge_step"], body=req["body"])
        return {**resp, "edge_preview": edge_preview(s.model, step, req["outdir"])}, None
    return resp, None


@model_handler
def on_face_grid(w, conn, req, t0):    # the frame a screw grid on a curved face is measured in (H627, T400)
    model = os.path.abspath(req["model"])
    w.claim_or_refuse(conn, model, "Model is open in another window")
    s = w.session_for(model)
    from face_grid import face_grid
    grid = face_grid(s.model, {"body": req["body"], "normal": req["normal"], "point": req["point"]})
    return {"ok": True, "cmd": "face_grid", "seq": reply_seq(req), "model": model, "request_id": req["request_id"],
            "frame": grid["frame"], "reason": grid["reason"], "draw_refused": grid["draw_refused"]}, None


@model_handler
def on_drawing_at(w, conn, req, t0):    # the drawing a face was made from, or a step's (H864)
    model = os.path.abspath(req["model"])
    w.claim_or_refuse(conn, model, "Model is open in another window")
    s = w.session_for(model)
    from edit_drawing import drawing_at
    face = {"normal": req["normal"], "point": req["point"]} if req.get("point") else None
    found = drawing_at(s.model, req["body"], face, req.get("object", ""))
    return {"ok": True, "cmd": "drawing_at", "seq": reply_seq(req), "model": model, "request_id": req["request_id"],
            "drawing": found["drawing"], "step": found["step"], "reason": lengths_in(s.units, found["reason"])}, None


@model_handler
def on_without_step(w, conn, req, t0):    # what a board would be with one step deleted, for the window's draft (H867)
    model = os.path.abspath(req["model"])
    w.claim_or_refuse(conn, model, "Model is open in another window")
    s = w.session_for(model)
    found = s.preview({"type": "delete_step", "body": req["body"], "object": req["object"], "of": req["of"]}, req["outdir"])
    return {"ok": True, "cmd": "without_step", "seq": reply_seq(req), "model": model, "request_id": req["request_id"],
            "refused": found["refused"], "boards": found["boards"], "gone": found["gone"]}, None


def export_progress(w, conn, req, what):
    """A callback(done, total) that tells the window how far an export is (H521)."""
    return lambda done, total: w.export_progress(conn, what, reply_seq(req), done, total)


@model_handler
def on_export_plans(w, conn, req, t0):
    path = os.path.abspath(req["model"])
    w.claim_or_refuse(conn, path)
    s = w.session_for(path)
    if w.check_freecad_save(path, s, settle=False):
        raise ValueError("FreeCAD's last save is still being recorded")
    page = s.prepare_plans()
    folder = req["outdir"]
    os.makedirs(folder, exist_ok=True)
    w.to_save[path] = (s, folder)
    saves = w.save_pending({path}, retry=False)
    if not saves["saved"]:
        raise ValueError(saves["failed"][0]["error"] if saves["failed"] else "The model has a pending save")
    from export import plans_macro
    macro, receipt = plans_macro(folder, path, page.Name)
    return {"ok": True, "cmd": "export_plans", "seq": reply_seq(req), "model": path,
            "macro": macro, "receipt": receipt}, None


@model_handler
def on_export_3mf(w, conn, req, t0):        # a 3MF of the boards for a slicer; changes nothing in the model (H507)
    model = os.path.abspath(req["model"])
    w.claim_or_refuse(conn, model)
    s = w.session_for(model)
    outdir = req["outdir"]
    os.makedirs(outdir, exist_ok=True)
    from export import print_file_name, write_3mf
    path = print_file_name(model, outdir)
    made = write_3mf(s.model, path, req.get("targets"), export_progress(w, conn, req, "3mf"))
    return {"ok": True, "cmd": "export_3mf", "seq": reply_seq(req), "model": model, "path": path,
            "objects": len(made), "boards": made}, None


@model_handler
def on_export_web(w, conn, req, t0):        # a folder with model.glb and an index.html that shows it; changes nothing (H508)
    model = os.path.abspath(req["model"])
    w.claim_or_refuse(conn, model)
    s = w.session_for(model)
    name = os.path.splitext(os.path.basename(model))[0]
    folder = os.path.join(req["outdir"], name + "_web")
    from export import write_web_model
    count = write_web_model(s.model, folder, name, export_progress(w, conn, req, "web"))
    return {"ok": True, "cmd": "export_web", "seq": reply_seq(req), "model": model, "folder": folder,
            "page": os.path.join(folder, "index.html"), "objects": count}, None


@model_handler
def on_export_glb(w, conn, req, t0):        # model.glb as the model is now, for Blender (an autosave's may be older or missing); changes nothing (H509)
    model = os.path.abspath(req["model"])
    w.claim_or_refuse(conn, model)
    s = w.session_for(model)
    os.makedirs(req["outdir"], exist_ok=True)
    path = os.path.join(req["outdir"], "model.glb")
    from export import write_glb
    count = write_glb(s.model, path, export_progress(w, conn, req, "glb"))
    if not count:
        raise ValueError("no boards to render")
    return {"ok": True, "cmd": "export_glb", "seq": reply_seq(req), "model": model, "path": path, "objects": count}, None


@model_handler
def on_sync(w, conn, req, t0):
    model = os.path.abspath(req.get("model") or os.path.join(req["outdir"], "model.FCStd"))
    w.claim_or_refuse(conn, model)
    s = w.session_for(model)
    res, outdir = run_sync(s, req, export_progress(w, conn, req, "drawing"))
    if req.get("drawing") and s.dirty:     # drawing.py reads the ops from the file's journal (H249)
        w.to_save[s.path] = (s, outdir)
        w.unsaved_since.setdefault(s.path, time.monotonic())
        w.failed.discard(s.path)
        w.save_pending([s.path], retry=False)
        res["rev"] = s.rev + (1 if s.dirty else 0)
    resp = {"ok": True, "cmd": "sync", "result": res, "outdir": outdir,
            "seq": reply_seq(req), "wall_ms": round((time.perf_counter() - t0) * 1000, 1)}
    return resp, ((s, outdir) if s.dirty else None)


@model_handler
def unknown(w, conn, req, t0):
    raise OpError(f"unknown cmd '{req.get('cmd')}'")


HANDLERS = {"length": on_length, "hello": on_hello, "quit": on_quit, "bye": on_bye, "flush": on_flush,
            "open": on_open, "reload": on_reload, "keep_mine": on_keep_mine, "set_units": on_set_units,
            "inspect_properties": on_inspect_properties, "face_grid": on_face_grid, "drawing_at": on_drawing_at,
            "without_step": on_without_step,
            "export_3mf": on_export_3mf, "export_web": on_export_web,
            "export_plans": on_export_plans, "export_glb": on_export_glb, "sync": on_sync}


def serve(port):
    """Long-running worker serving Napkin windows over localhost TCP (one worker per protocol version, W13).
    Wire messages, request/reply fields, events and save lifecycle are documented in docs/protocol.md."""
    # A write to a window that has gone must fail with an error, not kill the worker and every other window's
    # unsaved work (freecadcmd leaves SIGPIPE at its default; send() already catches OSError).
    signal.signal(signal.SIGPIPE, signal.SIG_IGN)
    import select
    import socket
    w = Worker()
    clock = w.clock
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", port))          # port 0: the system picks a free one (T47), reported below
    srv.listen(16)
    port = srv.getsockname()[1]
    print(f"WORKER listening on 127.0.0.1:{port}" + (f" (exits {w.idle_exit:g} s after the last window)" if w.idle_exit else ""),
          flush=True)
    if os.environ.get("SERVE_PORT_FILE"):     # whoever started us learns the port from this file (written whole,
        tmp = os.environ["SERVE_PORT_FILE"] + ".tmp"     # after the line above, so its log already says so)
        with open(tmp, "w") as f:
            f.write(f"{port}\n")
        os.replace(tmp, os.environ["SERVE_PORT_FILE"])
    clock["watch"] = 0.0
    while True:
        readable, _, _ = select.select([srv] + list(w.clients), [], [], min(w.IDLE_SAVE_S, w.WATCH_S))
        now = time.monotonic()
        if now - clock["watch"] >= w.WATCH_S:        # a stat per open model: has FreeCAD saved one? (A36)
            clock["watch"] = now
            w.watch()
        if w.to_save and readable and (late := w.overdue(now)):       # busy windows don't hold a model's save off for ever
            w.save_pending(late, retry=False)
        if not readable:
            if w.to_save and now - clock["active"] >= w.IDLE_SAVE_S:
                w.save_pending(retry=False)
            if w.project_pending and now - clock["active"] >= w.PROJECT_SAVE_S:
                w.write_projects()
            w.finish_check(now)
            w.start_check(now)
            if w.idle_exit and not w.clients and clock["alone"] is not None and now - clock["alone"] >= w.idle_exit:
                w.save_pending()
                w.write_projects(force=True)
                w.stop_check("stopping")
                print("WORKER no windows left: stopping", flush=True)
                return
            continue
        for sock in readable:
            if sock is srv:
                conn, _ = srv.accept()
                w.connect(conn)
                continue
            if sock not in w.clients:
                continue
            try:
                chunk = sock.recv(65536)
            except OSError:
                chunk = b""
            if not chunk:                   # the window went away: its last change still gets saved
                w.release(sock)
                continue
            clock["active"] = now
            w.stop_check("the person acted")        # never while they work: again at the next pause
            st = w.clients[sock]
            st["buf"] += chunk
            while sock in w.clients and b"\n" in st["buf"]:
                line, st["buf"] = st["buf"].split(b"\n", 1)
                if line.strip() and w.handle(sock, line) == STOP:
                    w.stop_check("stopping")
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

"""serve.py's handler table, ownership and seq echo, called directly: no socket, no worker process (H433).

A window here is a FakeWindow (sendall keeps the replies). Covers: every request cmd has a handler; an unknown cmd
gets the generic error reply; a second window opening an owned model is refused with already_open and the owner is
told to focus; a request on a model another window owns is refused (and inspect_properties keeps its request_id);
a window that asks for a free model takes it and lets go of the one it had; a stale seq comes back exactly as sent
(the window judges freshness, T70), a missing one as null; bye lets go of the window's models.
  freecadcmd worker/test_serve_dispatch.py"""
import json
import os
import sys
import tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_load  # noqa: F401,E402
from protocol_spec import MESSAGES  # noqa: E402
from serve import HANDLERS, Worker, reply_seq  # noqa: E402

passed = failed = 0


def check(label, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {label}", flush=True)
    else:
        failed += 1
        print(f"FAIL {label}: {detail}", flush=True)


class FakeWindow:
    def __init__(self, name):
        self.name, self.lines, self.closed = name, [], False

    def sendall(self, data):
        self.lines += [json.loads(x) for x in data.decode().splitlines()]

    def close(self):
        self.closed = True

    def take(self):
        out, self.lines = self.lines, []
        return out


def ask(w, win, req):
    w.handle(win, json.dumps(req).encode())
    return win.take()


folder = tempfile.mkdtemp(prefix="napkin-dispatch-")
m1, m2 = os.path.join(folder, "one.FCStd"), os.path.join(folder, "two.FCStd")
w = Worker()
a, b = FakeWindow("a"), FakeWindow("b")
w.connect(a)
w.connect(b)

check("every request in protocol_spec has a handler, and every handler a request",
      set(HANDLERS) == set(MESSAGES["requests"]), sorted(set(HANDLERS) ^ set(MESSAGES["requests"])))

# Unknown cmd: today's generic error reply.
got = ask(w, a, {"cmd": "frobnicate", "seq": 4})
check("an unknown cmd gets the generic error reply with its cmd and seq",
      got == [{"ok": False, "cmd": "frobnicate", "error": "OpError: unknown cmd 'frobnicate'", "seq": 4}], got)
got = ask(w, a, {"seq": 4})
check("a request without cmd gets the generic error reply, cmd null",
      got == [{"ok": False, "cmd": None, "error": "OpError: unknown cmd 'None'", "seq": 4}], got)
w.handle(a, b"{not json")
got = a.take()
check("a line that isn't JSON gets an error with cmd and seq null",
      len(got) == 1 and got[0]["ok"] is False and got[0]["cmd"] is None and got[0]["seq"] is None
      and got[0]["error"].startswith("JSONDecodeError"), got)

# Ownership, directly.
check("a window claims a free model", w.claim(a, m1) is None and w.owners[m1] is a, w.owners)
check("a second window claiming an owned model gets the owner back, and nothing changes",
      w.claim(b, m1) is a and w.owners[m1] is a and m1 not in w.clients[b]["models"], w.owners)
try:
    w.claim_or_refuse(b, m1)
    refused = None
except Exception as e:
    refused = f"{type(e).__name__}: {e}"
check("claim_or_refuse names the model another window has",
      refused == "OpError: one.FCStd is open in another window", refused)
check("the owner claiming its own model again keeps it", w.claim(a, m1) is None and w.owners[m1] is a)

# Ownership through the table.
got_b = ask(w, b, {"cmd": "open", "model": m1, "seq": 9})
check("a second window opening an owned model is refused with already_open",
      got_b == [{"ok": False, "cmd": "open", "error": "already_open", "model": m1, "seq": 9}], got_b)
got_a = a.take()
check("and the owning window is told to come forward",
      got_a == [{"ok": True, "cmd": "focus", "model": m1}], got_a)
check("the refused open made no session", m1 not in w.sessions, list(w.sessions))
got = ask(w, b, {"cmd": "sync", "model": m1, "seq": 10, "oplog": {"format": "oplog/0.1", "units": "mm", "ops": []}})
check("a sync on a model the window doesn't own (another has it) is refused",
      got == [{"ok": False, "cmd": "sync", "error": "OpError: one.FCStd is open in another window", "seq": 10}], got)
for cmd, extra in (("reload", {}), ("keep_mine", {}), ("set_units", {"units": "mm:1", "request_id": 8})):
    got = ask(w, b, dict({"cmd": cmd, "model": m1, "seq": 11}, **extra))
    check(f"{cmd} on another window's model is refused",
          got == [{"ok": False, "cmd": cmd, "error": "OpError: one.FCStd is open in another window", "seq": 11,
                   **({"request_id": 8} if "request_id" in extra else {})}], got)
got = ask(w, b, {"cmd": "inspect_properties", "model": m1, "body": "b1", "request_id": "r7", "seq": 12})
check("inspect_properties on another window's model is refused, keeping its request_id",
      got == [{"ok": False, "cmd": "inspect_properties", "error": "OpError: Model is open in another window",
               "seq": 12, "request_id": "r7"}], got)
check("no refusal moved the model", w.owners == {m1: a} and w.clients[b]["models"] == set(), w.owners)

check("a window taking a free model lets go of the one it had",
      w.claim(a, m2) is None and w.owners == {m2: a} and w.clients[a]["models"] == {m2}, w.owners)
check("and the model it left is free for another window", w.claim(b, m1) is None and w.owners[m1] is b, w.owners)

# Seq: echoed as sent, never judged (the window does, T70).
check("reply_seq echoes the request's seq", reply_seq({"seq": 3}) == 3)
check("reply_seq is null without one, or without a request", reply_seq({}) is None and reply_seq(None) is None)
newest = ask(w, a, {"cmd": "hello", "seq": 50})
stale = ask(w, a, {"cmd": "hello", "seq": 5})
check("a stale seq comes back exactly as sent, after a newer one",
      newest[0]["seq"] == 50 and stale[0]["seq"] == 5, (newest, stale))
got = ask(w, a, {"cmd": "hello"})
check("a request without seq is answered with seq null", got[0]["seq"] is None and got[0]["ok"], got)
got = ask(w, a, {"cmd": "frobnicate", "seq": 2})
check("an error reply echoes a stale seq too", got[0]["seq"] == 2, got)

# Leaving.
got = ask(w, b, {"cmd": "bye", "seq": 13})
check("bye answers with nothing to save and lets go of the window's models",
      got == [{"ok": True, "cmd": "bye", "seq": 13, "saved": [], "failed": []}] and b.closed
      and m1 not in w.owners and b not in w.clients, (got, w.owners))
got = ask(w, a, {"cmd": "quit", "seq": 14})
check("the last window's quit stops the worker",
      got == [{"ok": True, "cmd": "quit", "seq": 14, "saved": [], "failed": [], "stopped": True}], got)
check("quit asks the loop to stop", w.handle(a, json.dumps({"cmd": "quit"}).encode()) == "stop")

print(f"SERVE DISPATCH TESTS: {passed} passed, {failed} failed", flush=True)
if failed:
    raise SystemExit(1)

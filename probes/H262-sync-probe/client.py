"""H262 client: talks to the instrumented worker as the app does and times each sync round trip.
python3 client.py <tag> [N]: writes res_<tag>.json (client side) beside worker_<tag>.jsonl (worker side)."""
import hashlib, json, os, shutil, socket, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "../.."))
FC = "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"
TAG = sys.argv[1]
N = int(sys.argv[2]) if len(sys.argv) > 2 else 8
ONLY = sys.argv[3].split(",") if len(sys.argv) > 3 else None
run = os.path.join(HERE, "run_" + TAG)
shutil.rmtree(run, ignore_errors=True)
os.makedirs(run)
model = os.path.join(run, "m.FCStd")
shutil.copy(os.path.join(HERE, "source200.FCStd"), model)
wlog = os.path.join(HERE, f"worker_{TAG}.jsonl")
if os.path.exists(wlog):
    os.remove(wlog)
env = dict(os.environ, PROBE_FIX=os.environ.get("PROBE_FIX", "0"), SERVE_PORT="0", SERVE_PORT_FILE=os.path.join(run, "port"), SERVE_IDLE_EXIT="5",
           PROBE_REPO=REPO, PROBE_LOG=wlog)
proc = subprocess.Popen([FC, "-u", os.path.join(run, "u.cfg"), "-s", os.path.join(run, "s.cfg"),
                         os.path.join(HERE, "tworker.py")], env=env, stdout=open(os.path.join(run, "worker.log"), "w"),
                        stderr=subprocess.STDOUT)
for _ in range(600):
    p = os.path.join(run, "port")
    if os.path.exists(p) and open(p).read().strip():
        break
    time.sleep(0.05)
sock = socket.create_connection(("127.0.0.1", int(open(p).read())))
buf = b""
seq = 0


def ask(req, want):
    """Send; return (reply, round-trip ms, first-byte ms, parse ms)."""
    global buf, seq
    seq += 1
    req["seq"] = seq
    t0 = time.perf_counter()
    sock.sendall((json.dumps(req) + "\n").encode())
    first = None
    while True:
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            t1 = time.perf_counter()
            msg = json.loads(line)
            t2 = time.perf_counter()
            if msg.get("cmd") == want and msg.get("seq") == seq:
                return msg, (t2 - t0) * 1000, (first - t0) * 1000, (t2 - t1) * 1000, t2
        chunk = sock.recv(1 << 20)
        if first is None:
            first = time.perf_counter()
        if not chunk:
            raise SystemExit("worker gone")
        buf += chunk


import re
PROTO = int(re.search(r"PROTOCOL_VERSION = (\d+)", open(os.path.join(REPO, "worker", "serve.py")).read()).group(1))
ask({"cmd": "hello", "protocol": PROTO}, "hello")
op_reply = ask({"cmd": "open", "model": model}, "open")[0]
BASE = op_reply["ops"]
outdir = os.path.join(run, "out")
os.makedirs(outdir)


def sync(ops):
    return ask({"cmd": "sync", "model": model, "outdir": outdir,
                "oplog": {"format": "oplog/0.1", "units": "mm", "ops": ops}}, "sync")


DX = 700.0 * 39
S = "_39"
face = lambda body, n, p: {"face": {"body": body + S, "normal": n, "point": [p[0] + DX, p[1], p[2]]}}  # noqa
SCEN = {
    "nothing": [],
    "push_plain": [{"id": "x_pp", "type": "push_pull", "distance": 5, "target": face("bottom", [0, 0, -1], [100, 100, 0])}],
    "push_chain": [{"id": "x_pc", "type": "push_pull", "distance": 5, "target": face("left", [-1, 0, 0], [0, 200, 100])}],
    "move": [{"id": "x_mv", "type": "move", "targets": ["shelf" + S], "vector": [0, 0, 10]}],
    "copy": [{"id": "x_cp", "type": "move", "targets": ["bottom" + S], "vector": [0, 0, -100], "copy": True,
              "new_ids": ["x_bcopy"]}],
    "array": [{"id": "x_ar", "type": "move", "targets": ["shelf" + S], "vector": [0, 60, 0], "copy": True,
               "count": 3, "new_ids": ["x_row1", "x_row2", "x_row3"]}],
    "rect": [{"id": "x_r", "type": "rect", "plane": {"on": {"body": "bottom" + S, "normal": [0, 0, 1],
              "point": [100 + DX, 100, 18]}}, "size": [30, 30]}],
    "hole": None,   # rect in the base, the through push measured
    "paint": [{"id": "x_pt", "type": "set_material", "targets": ["shelf" + S], "material": "white-oak"}],
    "hide": [{"id": "x_hd", "type": "hide", "targets": ["left" + S], "hidden": True}],
}
res = {"tag": TAG, "base_ops": len(BASE), "load_start": os.getloadavg(), "rows": []}
sync(BASE)   # warm: nothing to do
for name, extra in SCEN.items():
    if ONLY and name not in ONLY:
        continue
    base = BASE
    if name == "hole":
        base = BASE + SCEN["rect"]
        extra = [{"id": "x_h", "type": "push_pull", "distance": -18, "through": True, "target": {"rect": "x_r"}}]
        sync(base)
    for i in range(N + 2):
        for phase, ops in (("do", base + extra), ("undo", base)):
            if name == "nothing" and phase == "undo":
                continue
            msg, rt, first, parse, tend = sync(ops)
            r = msg["result"]
            bad = [o for o in r["ops"] if o["status"] != "ok"]
            row = {"scen": name, "phase": phase, "i": i, "rt": rt, "first_byte": first, "parse": parse,
                   "wall_ms": msg["wall_ms"], "how": r["how"], "bad": [b.get("message") for b in bad][:2],
                   "boards": len(r.get("boards", [])), "boards_sha": hashlib.sha1(json.dumps([{k: v for k, v in b.items() if k != "mesh"} for b in r.get("boards", [])], sort_keys=True).encode()).hexdigest()[:12], "t_end": time.time(), "load1": os.getloadavg()[0]}
            res["rows"].append(row)
            time.sleep(0.05)
res["load_end"] = os.getloadavg()
sock.sendall((json.dumps({"cmd": "quit", "seq": 9999}) + "\n").encode())
proc.wait(timeout=60)
json.dump(res, open(os.path.join(HERE, f"res_{TAG}.json"), "w"), indent=1)
print("done", TAG, len(res["rows"]), "rows; load", res["load_start"], res["load_end"])

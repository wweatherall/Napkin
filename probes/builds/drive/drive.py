#!/usr/bin/env python3
"""Drive one Napkin test window by mouse and keyboard, a step or a few at a time (H780). See README.md here."""
import json, os, shlex, shutil, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(REPO, "tools"))
from find_programs import godot
GODOT = godot()
DIR = os.path.abspath(os.environ.get("DRIVE_DIR", os.path.join(REPO, "scratch", "drive")))
STATE = os.path.join(DIR, "state.json")
SUITE = os.path.join(REPO, "viewport", "tests", "suites", "drive.gd")


def state():
    with open(STATE) as f:
        return json.load(f)


def alive(pid):
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()[:1] != "Z"


def wait_reply(n, pid, limit=180):
    path = os.path.join(DIR, "reply-%d.json" % n)
    end = time.time() + limit
    while time.time() < end:
        if os.path.exists(path):
            with open(path) as f:
                return json.load(f)
        if not alive(pid):
            sys.exit("the window is gone (see %s/engine.out); `drive.py start` reopens the saved model" % DIR)
        time.sleep(0.1)
    sys.exit("no answer in %d s; the window may have hung: `drive.py stop`, then `drive.py start`" % limit)


def show(r):
    print("picture: %s  (%dx%d, coordinates for move/click are its pixels)" % (r["shot"], *r["size"]))
    print("tool: %s | status: %s" % (r["tool"], r["status"]))
    for key in ("hint", "tip", "typed"):
        if r[key]:
            print("%s: %s" % (key, r[key]))
    for note in r["notes"]:
        print("  " + note)
    errors = []
    with open(os.path.join(DIR, "engine.out"), errors="replace") as f:
        for line in f:
            if "SCRIPT ERROR" in line or "USER ERROR" in line:
                errors.append(line.strip())
    if errors:
        print("engine errors so far: %d, last: %s" % (len(errors), errors[-1]))


def start(args):
    if os.path.exists(STATE) and alive(state()["pid"]):
        sys.exit("a window is already open (drive.py stop)")
    os.makedirs(DIR, exist_ok=True)
    for name in os.listdir(DIR):
        if name.startswith(("cmd-", "reply-")) or name.endswith(".png"):
            os.remove(os.path.join(DIR, name))
    size = args[0] if args else "2560x1600"
    shutil.copy(os.path.join(HERE, "drive.gd"), SUITE)
    try:
        out = open(os.path.join(DIR, "engine.out"), "w")
        proc = subprocess.Popen(
            [GODOT, "--path", os.path.join(REPO, "viewport"), "--audio-driver", "Dummy", "--resolution", size,
             "--position", "0,0", "--", "--drivetest", "--out=" + DIR, "--drive-dir=" + DIR,
             "--model=" + os.path.join(DIR, "blank.FCStd"), "--worker-log=" + os.path.join(DIR, "worker.log"),
             "-ApplePersistenceIgnoreState", "YES"],
            stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        with open(STATE, "w") as f:
            json.dump({"pid": proc.pid, "n": 1}, f)
        show(wait_reply(0, proc.pid))
    finally:
        for path in (SUITE, SUITE + ".uid"):
            if os.path.exists(path):
                os.remove(path)


def send(steps):
    s = state()
    if not alive(s["pid"]):
        sys.exit("no window (drive.py start)")
    n = s["n"]
    with open(os.path.join(DIR, "cmd.tmp"), "w") as f:
        json.dump(steps, f)
    os.replace(os.path.join(DIR, "cmd.tmp"), os.path.join(DIR, "cmd-%d.json" % n))
    s["n"] = n + 1
    with open(STATE, "w") as f:
        json.dump(s, f)
    with open(os.path.join(DIR, "steps.log"), "a") as f:
        f.write("%d %s\n" % (n, json.dumps(steps)))
    show(wait_reply(n, s["pid"]))


def parse(text):
    """One step, as typed: `click 100 200 shift`, `type 60,30\\n`, `menu File > Export`."""
    verb, _, rest = text.strip().partition(" ")
    if verb in ("type", "menu", "key", "keydown", "keyup", "lefthand", "place", "placedown", "placeup"):
        if verb == "type":
            rest = rest.replace("\\n", "\n").replace("\\t", "\t")
        return [verb, rest] if rest else [verb]
    out = [verb]
    for word in shlex.split(rest):
        try:
            out.append(float(word))
        except ValueError:
            out.append(word)
    return out


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "start":
        start(args)
    elif cmd == "stop":
        if os.path.exists(STATE):
            pid = state()["pid"]
            if alive(pid):
                n = state()["n"]
                with open(os.path.join(DIR, "cmd-%d.json" % n), "w") as f:
                    json.dump([["quit"]], f)
                for _ in range(50):
                    if not alive(pid):
                        break
                    time.sleep(0.1)
                if alive(pid):
                    os.killpg(pid, signal.SIGKILL)   # only the window this script started
            os.remove(STATE)
    elif cmd == "do":
        send([parse(a) for a in args])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()

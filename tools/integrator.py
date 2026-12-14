#!/usr/bin/env python3
"""Who is the integrator (P19): one lock, shared by every worktree (it lives in git's common folder, untracked).

  python3 tools/integrator.py status              who holds it, since when, when last active
  python3 tools/integrator.py take <name>          take it: <name> is your session's name (ListAgents shows it,
                                                   e.g. napkin-73). Refused while another session holds it.
  python3 tools/integrator.py take <name> --william [--archive <ID> [--commit | --push]]
                                                   William said this session is the integrator: take it over
                                                   (after a context clear, a crash, or a hand-over); logged.
                                                   With --archive <ID>, also archive that pre-/clear note once
                                                   the lock is taken (--commit stages+commits; --push also pushes main)
  python3 tools/integrator.py touch <name>         mark it still in use (merges, answers and returns do this)
  python3 tools/integrator.py release <name>       give it up
  python3 tools/integrator.py note "<line>"        append one line to the integrator's Log (personal space, T134)
  python3 tools/integrator.py after-clear          for comitatus/.claude's SessionStart hook: if this agent process
                                                   took the lock, say so, so a /clear doesn't lose the role

A session takes the lock only when William has told it, in that session, that it is the integrator. Holding the
lock is what lets tools/integrate.py merge; a session that isn't the holder is a worker."""
import contextlib
import fcntl
import json
import os
import subprocess
import sys
import time

SEEN_FORMAT = "%Y-%m-%d %H:%M:%S"


def lock_path(cwd=None):
    common = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=cwd, capture_output=True, text=True).stdout.strip()
    common = os.path.abspath(os.path.join(cwd or os.getcwd(), common))
    return os.path.join(common, "napkin-integrator.lock")


def journal_path(cwd=None):
    return os.path.join(os.path.dirname(lock_path(cwd)), "napkin-integrator-journal.log")


def note(path, text, limit=20, out=print):
    line = " ".join(text.split())
    if not line:
        out("note cannot be empty")
        return False
    existing = []
    if os.path.isfile(path):
        existing = [l.rstrip() for l in open(path, encoding="utf-8").read().splitlines() if l.strip()]
    entry = f"{stamp()} {line}"
    kept = (existing + [entry])[-limit:]
    tmp = path + ".tmp"
    open(tmp, "w", encoding="utf-8").write("\n".join(kept) + "\n")
    os.replace(tmp, path)
    out(entry)
    return True


def log_note(text, root=None, out=print):
    """A note goes to the integrator's Log in its personal space (T134), found from the checkout at `root` (a test
    repo has none); without one, to the old journal file in that checkout's .git."""
    try:
        import personal_space
        import startup
        main = personal_space.main_root(root or os.getcwd())
        if personal_space.path_of(startup.INTEGRATOR_SPACE, "log", main) is not None:
            return personal_space.add(startup.INTEGRATOR_SPACE, "log", text, root=main, out=out)
    except ImportError:
        pass
    return note(journal_path(root), text, out=out)


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def write(path, data):
    tmp = path + ".tmp"
    json.dump(data, open(tmp, "w", encoding="utf-8"), indent=1)
    os.replace(tmp, path)


def stamp():
    return time.strftime("%Y-%m-%d %H:%M")


def seen_timestamp(held):
    """Read the lock's last activity, including locks written with minute precision."""
    seen = (held or {}).get("seen")
    if isinstance(seen, str):
        for fmt in (SEEN_FORMAT, "%Y-%m-%d %H:%M"):
            try:
                return time.mktime(time.strptime(seen.strip(), fmt))
            except (ValueError, OverflowError, OSError):
                continue
    return None


def recent_age(now, since, quiet_minutes):
    if type(since) in (int, float) and 0 <= now - since < quiet_minutes * 60:
        return now - since
    return None


@contextlib.contextmanager
def _lock_update(path):
    """Serialize holder checks and writes even though the JSON file is replaced."""
    with open(path + ".guard", "w") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX)
        yield


AGENT_NAMES = ("claude", "codex", "gemini")   # the agent CLIs whose process holds a session across /clear


def agent_process(pid=None, ps=None):
    """The nearest ancestor agent CLI process as {"pid", "started"} (None if not run under one). /clear keeps the
    process but starts a new session, so the process is how the integrator is recognised after one (William,
    2026-12-13). `started` guards against a reused pid."""
    ps = ps or (lambda p: subprocess.run(["ps", "-o", "ppid=,lstart=,comm=", "-p", str(p)],
                                         capture_output=True, text=True).stdout.split())
    pid = os.getppid() if pid is None else pid
    for _ in range(12):
        if pid <= 1:
            return None
        fields = ps(pid)
        if len(fields) < 7:
            return None
        ppid, started, comm = int(fields[0]), " ".join(fields[1:6]), " ".join(fields[6:])
        if os.path.basename(comm).lstrip("-") in AGENT_NAMES:
            return {"pid": pid, "started": started}
        pid = ppid
    return None


def after_clear(path, agent=None, out=print):
    """SessionStart hook (source clear): remind a cleared session that it is still the integrator."""
    held = read(path) or {}
    agent = agent_process() if agent is None else agent
    if not agent or not held.get("holder") or held.get("agent") != agent:
        return False
    name = held["holder"]
    out(f"You are the integrator, {name}: this agent process took the integrator lock before William's /clear. "
        f"Before anything else run `python3 IM_THE_INTEGRATOR.py {name}` in /Users/Will/Sites/comitatus outside "
        f"the sandbox and follow it (it says what needs you; re-arm the hopper wait).")
    return True


def take(path, name, william=False, hopper=False, state_file=None, out=print, now=None):
    with _lock_update(path):
        return _take(path, name, william, hopper, state_file, out, now)


def _take(path, name, william, hopper, state_file, out, now):
    now = time.time() if now is None else now
    if hopper:
        sf = state_file or os.path.join(os.path.dirname(path), "napkin-jobs.json")
        launched = (read(sf) or {}).get("integrator_launched")
        if not launched or launched.get("session") != name:
            out("refused: --hopper requires a session started by the hopper")
            return False
    held = read(path)
    if hopper and held and held.get("holder") and held["holder"] != name:
        import hopper_settings
        quiet = hopper_settings.load()["integrator"]["integrator_quiet_minutes"]
        age = recent_age(now, seen_timestamp(held), quiet)
        if age is not None:
            out(f"refused: {held['holder']} was active {int(age // 60)} min ago; standing down")
            return False
    if held and held.get("holder") != name and not william and not hopper:
        out(f"refused: {held['holder']} is the integrator (since {held['since']}, last active {held['seen']}). "
            f"Only William can hand it over: ask him, then run take {name} --william.")
        return False
    log = (held or {}).get("log", [])
    if hopper:
        prev = f" (was {held['holder']})" if held and held.get("holder") != name else ""
        log.append(f"{stamp()} {name} took lock by hopper (P74){prev}")
    elif held and held.get("holder") != name:
        log.append(f"{stamp()} William handed it from {held['holder']} to {name}")
    write(path, {"holder": name, "since": stamp() if not held or held.get("holder") != name else held["since"],
                 "seen": time.strftime(SEEN_FORMAT, time.localtime(now)), "log": log[-20:],
                 "agent": agent_process()})
    out(f"{name} is the integrator")
    return True


def touch(path, name=None, out=print, now=None):
    """Mark activity. Queue actions without a session name refresh the current holder, if any."""
    with _lock_update(path):
        held = read(path)
        holder = (held or {}).get("holder")
        if not holder or (name is not None and holder != name):
            if name is not None:
                out(f"refused: {name} doesn't hold the integrator lock ({holder + ' does' if holder else 'free'})")
            return False
        now = time.time() if now is None else now
        held["seen"] = time.strftime(SEEN_FORMAT, time.localtime(now))
        write(path, held)
        return True


def release(path, name, out=print):
    with _lock_update(path):
        held = read(path)
        if not held or held.get("holder") != name:
            out(f"refused: {name} doesn't hold the integrator lock")
            return False
        os.remove(path)
    out(f"{name} released the integrator lock")
    return True


def status_line(path):
    held = read(path)
    if not held:
        return "Integrator: nobody (free; William names one)"
    return f"Integrator: {held['holder']} (since {held['since']}, last active {held['seen']})"


def parse_take_args(argv):
    """Parse flags after `take <name>` -> (william, hopper, archives, commit, push, error)."""
    william, hopper, archives, commit, push, i = False, False, [], False, False, 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--william":
            william = True
            i += 1
        elif arg == "--hopper":
            hopper = True
            i += 1
        elif arg == "--archive":
            if i + 1 >= len(argv) or argv[i + 1].startswith("-"):
                return False, False, [], False, False, "take --archive needs a handoff ID (e.g. H134)"
            archives.append(argv[i + 1])
            i += 2
        elif arg == "--commit":
            commit = True
            i += 1
        elif arg == "--push":
            push = True
            i += 1
        else:
            return False, False, [], False, False, f"unknown flag for take: {arg}"
    if william and hopper:
        return False, False, [], False, False, "cannot combine --william and --hopper"
    if (commit or push) and not archives:
        return False, False, [], False, False, "--commit / --push require --archive <ID>"
    return william, hopper, archives, commit or push, push, None


def take_and_archive(path, name, william=False, hopper=False, archives=(), commit=False, push=False, root=None, out=print):
    """Take the integrator lock, then (only if granted) archive any listed state notes."""
    if not take(path, name, william=william, hopper=hopper, out=out):
        return False
    if not archives:
        return True
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import handoff
    repo = root or os.path.normpath(os.path.join(here, ".."))
    for idx, hid in enumerate(archives):
        head, sha, pushed = handoff.archive_and_commit(repo, hid, commit=commit or push, push=push and idx == len(archives) - 1)
        out(f"archived {head}")
        if sha:
            out(f"committed {sha} Archive {head}")
        if pushed:
            out("pushed main")
    return True


def main(argv):
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    path = lock_path()
    if not argv or argv[0] == "status":
        print(status_line(path))
        return 0
    if argv[0] == "after-clear":
        after_clear(path)
        return 0
    if len(argv) < 2 or argv[0] not in ("take", "touch", "release", "note"):
        print(__doc__)
        return 2
    cmd, name = argv[0], argv[1]
    try:
        if cmd == "note":
            ok = log_note(" ".join(argv[1:]))
        elif cmd == "take":
            william, hopper, archives, commit, push, err = parse_take_args(argv[2:])
            if err:
                print(err)
                print(__doc__)
                return 2
            ok = take_and_archive(path, name, william=william, hopper=hopper, archives=archives, commit=commit, push=push)
        else:
            ok = {"touch": lambda: touch(path, name), "release": lambda: release(path, name)}[cmd]()
    except PermissionError as exc:
        print(f"cannot write integrator lock: {exc} (re-run outside sandbox)")
        return 1
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

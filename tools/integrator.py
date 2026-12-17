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
  python3 tools/integrator.py handover <name> "<why>" "<next>"
                                                   record a short handover why and next action (holder only)
  python3 tools/integrator.py handover <name> --clear
                                                   clear the handover note (current holder only)
  python3 tools/integrator.py after-clear          for comitatus/.claude's SessionStart hook: if this agent process
                                                   took the lock, say so, so a /clear doesn't lose the role

A session takes the lock only when William has told it, in that session, that it is the integrator. Holding the
lock is what lets tools/integrate.py merge; a session that isn't the holder is a worker."""
import contextlib
import fcntl
import json
import os
from pathlib import Path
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


def handover_path(cwd=None):
    return os.path.join(os.path.dirname(lock_path(cwd)), "napkin-integrator-handover.json")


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
    """A note goes to the integrator's Log in its personal space (T134, T373), found from the checkout at `root`
    (a test repo has none); without one, to the old journal file in that checkout's .git."""
    try:
        import personal_space
        main = personal_space.main_root(root or os.getcwd())
        space = personal_space.integrator_space(main)
        if personal_space.path_of(space, "log", main) is not None:
            return personal_space.add(space, "log", text, root=main, out=out)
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


def agent_kind(pid=None, ps=None, env=None):
    """Return 'claude', 'codex', or 'gemini' for the nearest ancestor agent CLI process (or env), else None."""
    ps = ps or (lambda p: subprocess.run(["ps", "-o", "ppid=,lstart=,comm=", "-p", str(p)],
                                         capture_output=True, text=True).stdout.split())
    cur = os.getppid() if pid is None else pid
    for _ in range(12):
        if cur <= 1:
            break
        fields = ps(cur)
        if len(fields) < 7:
            break
        ppid, comm = int(fields[0]), " ".join(fields[6:])
        name = os.path.basename(comm).lstrip("-")
        if name in AGENT_NAMES:
            return name
        cur = ppid
    environ = os.environ if env is None else env
    if environ.get("CLAUDECODE") or environ.get("CLAUDE_CODE_SESSION_ID"):
        return "claude"
    if any(k.startswith("CODEX") for k in environ):
        return "codex"
    if environ.get("ANTIGRAVITY_AGENT") or environ.get("ANTIGRAVITY_CONVERSATION_ID"):
        return "gemini"
    return None


def _process_tty_and_cmd(pid):
    """Return (tty_path_or_None, command_args) for pid, or (None, '') if unavailable."""
    try:
        r = subprocess.run(["ps", "-o", "tty=,args=", "-p", str(pid)], capture_output=True, text=True)
    except OSError:
        return None, ""
    line = r.stdout.strip()
    if not line:
        return None, ""
    parts = line.split(None, 1)
    raw_tty = parts[0]
    cmd = parts[1] if len(parts) > 1 else ""
    tty = "/dev/" + raw_tty if raw_tty not in ("", "?", "??") else None
    return tty, cmd


def _is_shared_daemon_cmd(cmd):
    """True for shared agent daemons (like `codex app-server --managed-daemon`) whose PID serves many conversations."""
    low = (cmd or "").lower()
    return "app-server" in low or "--managed-daemon" in low


def session_id_for(agent, env=None):
    """Return the conversation/thread identifier from environment for `agent`, or None."""
    environ = os.environ if env is None else env
    if agent == "codex":
        val = environ.get("CODEX_THREAD_ID") or environ.get("CODEX_SESSION_ID")
    elif agent == "claude":
        val = environ.get("CLAUDE_CODE_SESSION_ID")
    elif agent == "gemini":
        val = environ.get("ANTIGRAVITY_CONVERSATION_ID")
    else:
        return None
    val = val.strip() if isinstance(val, str) else ""
    return val or None


def session_identity(agent=None, proc=None, env=None, proc_info=None):
    """Capture conversation-level identity for the integrator lock (H613):
    {session_id, tty, shared_daemon}. A shared daemon PID alone never identifies a conversation."""
    agent = agent_kind(env=env) if agent is None else agent
    proc = agent_process() if proc is None else proc
    sid = session_id_for(agent, env=env)
    tty, cmd = (None, "")
    if isinstance(proc, dict) and proc.get("pid"):
        tty, cmd = (proc_info or _process_tty_and_cmd)(proc["pid"])
    shared_daemon = _is_shared_daemon_cmd(cmd)
    if shared_daemon:
        tty = None
    return {"session_id": sid, "tty": tty, "shared_daemon": shared_daemon}


def _latest_file(paths):
    best, best_mtime = None, -1.0
    for p in paths:
        try:
            mt = p.stat().st_mtime
        except OSError:
            continue
        if mt > best_mtime:
            best, best_mtime = p, mt
    return best


def _model_from_claude(path):
    model = None
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if "model" not in line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("type") == "assistant" and isinstance(row.get("message"), dict):
                    m = row["message"].get("model")
                    if isinstance(m, str) and m and m != "<synthetic>":
                        model = m
    except OSError:
        return None
    return model


def _model_from_codex(path):
    model = None
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if "model" not in line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("type") in ("session_meta", "turn_context"):
                    m = (row.get("payload") or {}).get("model")
                    if isinstance(m, str) and m:
                        model = m
    except OSError:
        return None
    return model


def _model_from_gemini(path):
    model = None
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if "PLANNER_RESPONSE" not in line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("type") == "PLANNER_RESPONSE":
                    m = row.get("model")
                    if isinstance(m, str) and m:
                        model = m
    except OSError:
        return None
    return model


def lookup_model(agent, session=None, *, claude_dir=None, codex_dir=None, gemini_dir=None, env=None):
    """Read the running session's model from the agent's transcript directory, or None if unavailable."""
    environ = os.environ if env is None else env
    if agent == "claude":
        base = Path(claude_dir).expanduser() if claude_dir is not None else Path.home() / ".claude" / "projects"
        if not base.is_dir():
            return None
        sid = session or environ.get("CLAUDE_CODE_SESSION_ID")
        paths = list(base.glob(f"*/{sid}.jsonl")) if sid else list(base.glob("*/*.jsonl"))
        target = _latest_file(paths)
        return _model_from_claude(target) if target else None
    if agent == "codex":
        default_codex = environ.get("CODEX_SESSIONS_DIR") or str(Path.home() / ".codex" / "sessions")
        base = Path(codex_dir if codex_dir is not None else default_codex).expanduser()
        if not base.is_dir():
            return None
        sid = session or environ.get("CODEX_SESSION_ID") or environ.get("CODEX_THREAD_ID")
        paths = list(base.rglob("rollout-*.jsonl"))
        if sid:
            matched = [p for p in paths if sid in p.name]
            if not matched:
                for p in paths:
                    try:
                        first = json.loads(p.open(encoding="utf-8", errors="replace").readline())
                        if (first.get("payload") or {}).get("id") == sid:
                            matched.append(p)
                            break
                    except (OSError, ValueError):
                        continue
            paths = matched
        target = _latest_file(paths)
        return _model_from_codex(target) if target else None
    if agent == "gemini":
        default_gemini = environ.get("AGY_BRAIN_DIR") or str(Path.home() / ".gemini" / "antigravity-cli" / "brain")
        base = Path(gemini_dir if gemini_dir is not None else default_gemini).expanduser()
        if not base.is_dir():
            return None
        sid = session or environ.get("ANTIGRAVITY_CONVERSATION_ID")
        if sid:
            target = base / sid / ".system_generated" / "logs" / "transcript.jsonl"
            return _model_from_gemini(target) if target.is_file() else None
        target = _latest_file(base.glob("*/.system_generated/logs/transcript.jsonl"))
        return _model_from_gemini(target) if target else None
    return None


def after_clear(path, agent=None, out=print, env=None):
    """SessionStart hook (source clear): remind a cleared session that it is still the integrator."""
    held = read(path) or {}
    agent = agent_process() if agent is None else agent
    if not agent or not held.get("holder") or held.get("agent") != agent:
        return False
    sess = held.get("session") if isinstance(held.get("session"), dict) else {}
    if sess.get("shared_daemon"):
        # A shared daemon PID serves many conversations: require matching conversation id.
        sid = sess.get("session_id")
        if not sid or session_id_for(held.get("holder_agent"), env=env) != sid:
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
    since = stamp() if not held or held.get("holder") != name else held["since"]
    now_stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(now))
    holder_agent = agent_kind()
    proc = agent_process()
    sess = session_identity(holder_agent, proc)
    model = lookup_model(holder_agent) if holder_agent else None
    holders = list((held or {}).get("holders") or [])
    if not holders or holders[-1].get("holder") != name or holders[-1].get("model") != model:
        if holders and holders[-1].get("until") is None:
            holders[-1] = {**holders[-1], "until": now_stamp}
        holders.append({"holder": name, "agent": holder_agent, "model": model, "since": since, "until": None})
    write(path, {"holder": name, "since": since,
                 "seen": time.strftime(SEEN_FORMAT, time.localtime(now)), "log": log[-20:],
                 "agent": proc, "holder_agent": holder_agent, "model": model, "session": sess,
                 "holders": holders[-20:]})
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
        if name is not None and name == holder:
            cur_agent = agent_kind()
            if cur_agent and (not held.get("holder_agent") or held.get("holder_agent") == cur_agent):
                cur_proc = agent_process()
                cur_sess = session_identity(cur_agent, cur_proc)
                prev = held.get("session") if isinstance(held.get("session"), dict) else {}
                merged = {
                    "session_id": cur_sess.get("session_id") or prev.get("session_id"),
                    "tty": cur_sess.get("tty") if cur_sess.get("tty") else (None if cur_sess.get("shared_daemon") else prev.get("tty")),
                    "shared_daemon": bool(cur_sess.get("shared_daemon")) if cur_proc else bool(prev.get("shared_daemon")),
                }
                if not held.get("holder_agent"):
                    held["holder_agent"] = cur_agent
                if cur_proc and not held.get("agent"):
                    held["agent"] = cur_proc
                held["session"] = merged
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


def _short_main_rev(cwd=None):
    for ref in ("main", "HEAD"):
        r = subprocess.run(["git", "rev-parse", "--short", ref], cwd=cwd, capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    return ""


def _last_relevant_main_change(cwd=None):
    for ref in ("main", "HEAD"):
        r = subprocess.run(["git", "log", "-n", "10", "--format=%h%x00%s", ref], cwd=cwd, capture_output=True, text=True)
        if r.returncode != 0 or not r.stdout.strip():
            continue
        rows = [line.split("\x00", 1) for line in r.stdout.splitlines() if "\x00" in line]
        if not rows:
            continue
        chosen = next(((sha, subj) for sha, subj in rows if not subj.startswith("Record job metrics:")), rows[0])
        sha, subj = chosen
        subj = " ".join(subj.split())
        if len(subj) > 80:
            subj = subj[:77] + "..."
        return f"{sha} {subj}"
    return ""


def set_handover(path, name, why, next_action, root=None, out=print, now=None):
    """Record an explicit handover why and next action atomically in git's common dir (holder only)."""
    why_clean = " ".join((why or "").split())
    next_clean = " ".join((next_action or "").split())
    if not why_clean or not next_clean:
        out("handover requires non-empty why and next action")
        return False
    with _lock_update(path):
        held = read(path)
        holder = (held or {}).get("holder")
        if not holder or holder != name:
            out(f"refused: {name} doesn't hold the integrator lock ({holder + ' does' if holder else 'free'})")
            return False
        now = time.time() if now is None else now
        note_file = os.path.join(os.path.dirname(path), "napkin-integrator-handover.json")
        write(note_file, {
            "author": name,
            "why": why_clean,
            "next": next_clean,
            "time": time.strftime("%Y-%m-%d %H:%M", time.localtime(now)),
            "rev": _short_main_rev(root or os.path.dirname(os.path.dirname(path))),
        })
    out(f"{name} recorded handover note")
    return True


def clear_handover(path, name, out=print):
    """Clear the handover note (current holder only)."""
    with _lock_update(path):
        held = read(path)
        holder = (held or {}).get("holder")
        if not holder or holder != name:
            out(f"refused: {name} doesn't hold the integrator lock ({holder + ' does' if holder else 'free'})")
            return False
        note_file = os.path.join(os.path.dirname(path), "napkin-integrator-handover.json")
        try:
            os.remove(note_file)
        except FileNotFoundError:
            pass
    out(f"{name} cleared handover note")
    return True


def handover_lines(root=None):
    """Short shared handover summary computed on demand from checkout state (no personal Logs/Journals)."""
    root = root or os.getcwd()
    lines = []
    last = _last_relevant_main_change(root)
    if last:
        lines.append(f"Last change   {last}")
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        import startup
        live = startup.collect_live_jobs(root)
    except Exception:
        live = []
    if live:
        items = [
            f"{jid} ({info.get('state', '?')}, {info['agent']})" if info.get("agent")
            else f"{jid} ({info.get('state', '?')})"
            for jid, info in live[:5]
        ]
        if len(live) > 5:
            lines.append(f"Active jobs   {', '.join(items)} (+{len(live) - 5} more; python3 tools/CHECK_THE_JOB_BOARD.py)")
        else:
            lines.append(f"Active jobs   {', '.join(items)} (BOARD.md)")
    else:
        lines.append("Active jobs   none (BOARD.md)")
    note_data = read(handover_path(root))
    if isinstance(note_data, dict):
        why = " ".join(str(note_data.get("why") or "").split()) if isinstance(note_data.get("why"), str) else ""
        nxt = " ".join(str(note_data.get("next") or "").split()) if isinstance(note_data.get("next"), str) else ""
        if why or nxt:
            author = " ".join(str(note_data.get("author") or "?").split()) if isinstance(note_data.get("author"), str) else "?"
            when = " ".join(str(note_data.get("time") or "").split()) if isinstance(note_data.get("time"), str) else ""
            rev = " ".join(str(note_data.get("rev") or "").split()) if isinstance(note_data.get("rev"), str) else ""
            meta = ", ".join(p for p in (when, rev) if p)
            attr = f"{author} ({meta})" if meta else author
            if why:
                lines.append(f"From {attr}: {why}")
            if nxt:
                lines.append(f"Next          {nxt}")
    return lines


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
    if len(argv) < 2 or argv[0] not in ("take", "touch", "release", "note", "handover"):
        print(__doc__)
        return 2
    cmd, name = argv[0], argv[1]
    try:
        if cmd == "note":
            ok = log_note(" ".join(argv[1:]))
        elif cmd == "handover":
            rest = argv[2:]
            if rest == ["--clear"]:
                ok = clear_handover(path, name)
            elif len(rest) == 2 and not rest[0].startswith("--") and not rest[1].startswith("--"):
                ok = set_handover(path, name, rest[0], rest[1])
            else:
                print(__doc__)
                return 2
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

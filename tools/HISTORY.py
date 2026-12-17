#!/usr/bin/env python3
"""What happened lately on the Hopper and among integrators, newest first (T387, H615). Read-only.

  python3 tools/HISTORY.py [--limit N] [--job H0NN]

Merges three records that already exist: the queue's events (git-common-dir/napkin-jobs.json, last 100), every
integrator's Log (comitatus/04_Personal_Space/*-integrator/Log.md) and the old journal file a checkout without
personal spaces keeps (git-common-dir/napkin-integrator-journal.log). The same action in two records shows once; a
batch's merges show as one line; questions, returns and failures always show. Personal Journals stay out.

A merge says "pushed" only when origin/main holds its commit; it says "not pushed" when it doesn't, and nothing when
the record names no commit. Missing, old, mixed or truncated records are skipped, never fatal.

startup_lines(root, member) is the integrator's start-up block: one line of live Hopper counts and waiter state,
then the three newest actions, then how to see more.
"""
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

DEFAULT_LIMIT = 20
STARTUP_ACTIONS = 3
ROUTINE = re.compile(r"^(told\b|wake acknowledged\b|acknowledged the hopper's wake)")  # kept, but not at start-up
SAME_ACTION = 15 * 60       # seconds: a Log line and a queue event this close, same kind and job, are one action
BATCH_GAP = 60              # seconds: one-job merge lines by one session this close are one batch (older batches
                            # wrote a line per job in the same second; a gated single merge takes minutes)
WAKE_REPEAT = 30 * 60      # seconds: the same wake line again within this shows once, with a count
WIDTH = 160
QUIET_KINDS = {"passed_over", "taken"}            # every poll or launch: noise, not an action
LABELS = {"window_close_failed": "window cleanup failed", "relaunch_failed": "relaunch failed"}
SHORT_KINDS = {"told", "answered", "waiting", "withdrawn"}  # prompts and answers: the gist only
FAILURES = re.compile(r"\b(fail|failed|refused|stopped|rollback|reset main|undeliverable|died|conflict)", re.I)
JOB = re.compile(r"\bH\d{3,}\b")
SECRET = re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{16,}|xox[a-z]-[A-Za-z0-9-]{10,}"
                    r"|[A-Za-z0-9+/_-]{40,})")
SHA = re.compile(r"\bat ([0-9a-f]{7,40})\b")
DATED = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2})(?::\d{2})? (.*)$")


def _git(root, *args):
    try:
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None


def _common(root):
    r = _git(root, "rev-parse", "--git-common-dir")
    if not r or r.returncode:
        return None
    c = r.stdout.strip()
    return os.path.realpath(c if os.path.isabs(c) else os.path.join(root, c))


def main_root(cwd=None):
    common = _common(cwd or os.getcwd())
    return os.path.dirname(common) if common else (cwd or os.getcwd())


def _clean(text, kind=""):
    text = SECRET.sub("…", " ".join(str(text or "").split()))
    limit = 60 if kind in SHORT_KINDS else WIDTH
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def _action(at, who, kind, text, jobs=None, source="log"):
    jobs = list(dict.fromkeys(jobs if jobs is not None else JOB.findall(text or "")))
    return {"at": float(at), "who": who, "kind": kind, "text": text or "", "jobs": jobs, "source": source}


def queue_actions(root):
    """The queue's events, read without its lock and without writing (a truncated file reads as none)
    -> (actions, queue state)."""
    common = _common(root)
    if not common:
        return [], {}
    try:
        st = json.load(open(os.path.join(common, "napkin-jobs.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return [], {}
    out = []
    for ev in (st.get("events") if isinstance(st, dict) else None) or []:
        if not isinstance(ev, dict) or ev.get("kind") in QUIET_KINDS:
            continue
        try:
            at = float(ev.get("at"))
        except (TypeError, ValueError):
            continue
        kind, jid = str(ev.get("kind") or "?"), str(ev.get("job") or "")
        text = str(ev.get("text") or "")
        if kind == "merged":
            line = f"merged {jid}" + (f" ({text})" if text else "")
        elif kind == "waiting":
            line = f"{jid} asked: {text}"
        elif kind == "done":
            line = text or f"{jid} done"
        elif kind == "wake":
            line = text
        elif kind in LABELS:
            line = f"{LABELS[kind]} {jid}: {text}" if jid and jid not in text else f"{LABELS[kind]}: {text}"
        elif text.lower().startswith(kind):
            line = text
        else:
            line = f"{kind} {jid}: {text}" if jid and jid not in text else f"{kind}: {text}"
        out.append(_action(at, "queue", kind, line, [jid] if jid else None, source="queue"))
    return out, (st if isinstance(st, dict) else {})


def _dated_lines(path):
    try:
        rows = open(path, encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        return []
    out = []
    for row in rows:
        m = DATED.match(row.strip())
        if not m:
            continue
        try:
            at = time.mktime(time.strptime(m.group(1), "%Y-%m-%d %H:%M"))
        except (ValueError, OverflowError):
            continue
        out.append((at, m.group(2).strip()))
    return out


def _kind_of(text):
    word = (text.split() or [""])[0].lower().rstrip(":")
    if word in ("merged", "answered", "returned", "reassigned", "relaunched", "told", "push"):
        return "push_failed" if word == "push" else word
    if FAILURES.search(text):
        return "failure"
    return "note"


def log_actions(root):
    """Every integrator's Log (Journals stay personal), then the old journal file of a checkout without spaces."""
    out = []
    try:
        import personal_space
        spaces = personal_space.spaces_dir(root)
    except Exception:
        spaces = None
    if spaces and os.path.isdir(spaces):
        for name in sorted(os.listdir(spaces)):
            folder = os.path.join(spaces, name)
            if not name.endswith("-integrator") or os.path.islink(folder):
                continue
            for at, text in _dated_lines(os.path.join(folder, "Log.md")):
                out.append(_action(at, name, _kind_of(text), text))
    common = _common(root)
    if common:
        for at, text in _dated_lines(os.path.join(common, "napkin-integrator-journal.log")):
            out.append(_action(at, "journal", _kind_of(text), text))
    return out


def _dedupe(actions):
    """A Log line and a queue event for the same kind and job close in time are one action: keep the Log's (it names
    who did it)."""
    logged = [a for a in actions if a["source"] == "log" and a["jobs"]]
    keep = []
    for a in actions:
        if a["source"] == "queue" and a["jobs"] and any(
                b["kind"] == a["kind"] and set(a["jobs"]) <= set(b["jobs"]) and abs(b["at"] - a["at"]) <= SAME_ACTION
                for b in logged):
            continue
        keep.append(a)
    return keep


def _collapse(actions):
    """Newest first in; merges by one session close together with nothing else of theirs between -> one batch line.
    The same wake line repeated within WAKE_REPEAT shows once, at its newest, with a count."""
    out = []
    for a in actions:
        last = out[-1] if out else None
        single = lambda x: len(x["jobs"]) == 1 and " as a batch" not in x["text"]
        if (last and a["kind"] == "merged" and single(a) and (last["kind"] == "batch" or (last["kind"] == "merged"
                and single(last))) and a["who"] == last["who"] and last["at"] - a["at"] <= BATCH_GAP):
            merged = last.setdefault("merged", [last])
            merged.append(a)
            last["kind"] = "batch"
            last["jobs"] = list(dict.fromkeys(j for m in merged for j in m["jobs"]))
            last["at"] = max(m["at"] for m in merged)
            continue
        same = a["kind"] == "wake" and next((w for w in reversed(out) if w["kind"] == "wake" and w["text"] == a["text"]
                                             and w["at"] - a["at"] <= WAKE_REPEAT), None)
        if same:
            same["times"] = same.get("times", 1) + 1
            continue
        out.append(dict(a))
    return out


def _pushed(root, text):
    m = SHA.search(text)
    if not m:
        return ""
    r = _git(root, "merge-base", "--is-ancestor", m.group(1), "refs/remotes/origin/main")
    if r is None or r.returncode not in (0, 1):
        return ""
    return " (pushed)" if r.returncode == 0 else " (not pushed)"


def _since(a, jobs_state):
    """A failure whose jobs are all merged now: say so, so a stale failure doesn't read as current."""
    if a["kind"] not in ("failure", "push_failed", "relaunch_failed") or not a["jobs"]:
        return ""
    if all((jobs_state.get(j) or {}).get("state") == "merged" for j in a["jobs"]):
        return "; since merged"
    return ""


def render(a, root, jobs_state, member=None):
    stamp = time.strftime("%m-%d %H:%M", time.localtime(a["at"]))
    who = "" if a["who"] in (member, "journal") else f"[{a['who']}] "
    if a["kind"] == "batch":
        group = a["merged"]
        shas = [_pushed(root, m["text"]) for m in group]
        state = shas[0] if shas and all(s == shas[0] for s in shas) else ""
        text = f"merged {len(a['jobs'])} jobs as a batch: {', '.join(sorted(a['jobs']))}{state}"
    else:
        text = a["text"] + (_pushed(root, a["text"]) if a["kind"] == "merged" else "")
        if a.get("times", 1) > 1:
            text += f" (x{a['times']})"
        text += _since(a, jobs_state)
    return f"  {stamp} {who}{_clean(text, a['kind'])}"


def actions(root, job=None):
    """All known actions, newest first, deduplicated and with batches collapsed -> (actions, queue state)."""
    qa, st = queue_actions(root)
    every = _dedupe(qa + log_actions(root))
    every.sort(key=lambda a: a["at"], reverse=True)       # stable: same-minute Log lines keep file order reversed
    every = _collapse(every)
    if job:
        every = [a for a in every if job in a["jobs"] or job in a["text"]]
    return every, st


def history_lines(root, limit=DEFAULT_LIMIT, job=None, member=None):
    found, st = actions(root, job)
    jobs_state = st.get("jobs") or {}
    return [render(a, root, jobs_state, member) for a in found[:max(0, limit)]]


def hopper_line(root, st):
    """Live counts from the queue and the waiter's state, as the tick reads them (read-only)."""
    jobs = st.get("jobs") or {}
    count = lambda s: sum(1 for j in jobs.values() if isinstance(j, dict) and j.get("state") == s)
    parts = [f"{count('in progress')} working", f"{count('waiting')} asking", f"{count('done')} done"]
    try:
        import job as jobmod
        waiter = jobmod.hopper_waiter_status(root)["state"]
        hopper = "stopped" if st.get("hopper_stopped") else (
            "running" if jobmod._running_pid(jobmod.hopper_pid_path(root)) else "not running")
        pending = jobmod.pending_integrator_wake(root)
    except Exception:
        waiter, hopper, pending = "unknown", "unknown", None
    tail = f"; hopper {hopper}, waiter {waiter}"
    if pending:
        tail += f"; wake {pending.get('status') or 'pending'}, not acknowledged"
    return "  Hopper now: " + ", ".join(parts) + tail


def startup_lines(root, member=None, n=STARTUP_ACTIONS):
    """Five lines for IM_THE_INTEGRATOR.py: Hopper now, the n newest actions, how to see more."""
    found, st = actions(root)
    jobs_state = st.get("jobs") or {}
    lines = [hopper_line(root, st)]
    picked = [a for a in found if not ROUTINE.match(a["text"])][:n]
    lines += [render(a, root, jobs_state, member) for a in picked] or ["  (no recorded actions)"]
    lines.append("  More: python3 tools/HISTORY.py [--limit N] [--job H0NN]")
    return lines


def main(argv):
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    limit, job = DEFAULT_LIMIT, None
    try:
        if "--limit" in argv:
            limit = int(argv[argv.index("--limit") + 1])
        if "--job" in argv:
            job = argv[argv.index("--job") + 1].upper()
    except (IndexError, ValueError):
        print("usage: python3 tools/HISTORY.py [--limit N] [--job H0NN]")
        return 2
    root = main_root()
    member = None
    try:
        import personal_space
        member = personal_space.integrator_space(root)
    except Exception:
        pass
    lines = history_lines(root, limit=limit, job=job, member=member)
    print(f"Recent actions, newest first{' for ' + job if job else ''}:")
    print("\n".join(lines) or "  (none recorded)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

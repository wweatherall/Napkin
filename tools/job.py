#!/usr/bin/env python3
"""The job queue (P24): a worker takes a job and says done; a dead man's switch flags one gone quiet.

Worker (run in your job's worktree unless it says otherwise):
  python3 tools/job.py take [--as claude|codex|gemini] [--session <name>] [--wait]
                                the first Ready job for you (in the board's order) whose files don't overlap a job
                                in progress: makes ../.worktrees/<checkout>/<id> (P63) and <agent>/<id>-<slug> from main, marks it in
                                progress and prints the handoff. A returned job comes first and resumes its branch.
                                One job at a time per session, at most MAX_JOBS per session (P37): then a /clear,
                                which gives a Claude session a new CLAUDE_CODE_SESSION_ID. Run it anywhere in the
                                repository. --wait: nothing Ready? look again every WATCH_POLL until a job is taken
                                (exit 0) or WORKER_WAIT passes (exit 1); holds no job meanwhile. Run it in the
                                background, so the session wakes when it exits.
  python3 tools/job.py guard-checkout
                                refuse tests in the main checkout when this session holds a job elsewhere;
                                NAPKIN_ANY_CHECKOUT=1 allows a deliberate run there (T102)
  python3 tools/job.py beat     "still working": pushes the deadline back. Commits on the job's branch, a quick-test
                                run in its worktree and every job.py command count as beats too.
  python3 tools/job.py run [--limit S] -- <command ...>
                                run a long command (a test) so it can't hang unseen: past HUNG_AFTER (10 min) or
                                --limit seconds it's stopped with every process it started, and it says so (exit 124);
                                else its own exit code. Run it in the background: it always ends, so you're always
                                woken, and a hung test is yours to deal with, not the integrator's (P40)
  python3 tools/job.py check    lists the processes started from your worktree (Godot, freecadcmd, the test
                                scripts) with their age, flags any that look hung, and beats
  python3 tools/job.py test     runs tools/quicktest.sh and records the result for the latest commit
  python3 tools/job.py wait [--scope] "<question>"
                                ask William, or use --scope to ask the integrator about work outside Touches.
                                Run in the background. The switch is paused until an answer or a beat.
                                If it times out, run the same wait command again to keep waiting.
  python3 tools/job.py wait --withdraw
                                take back your own open question (say, you found a way inside Touches): the job is
                                in progress again, the background wait ends, and the queue says it was withdrawn
  python3 tools/job.py done     refuses unless the handoff has your response and Status answered, the tree is
                                committed, and the quick test passed. After handoff-only commits it checks the open
                                list and bookkeeping to reuse a clean pass. Otherwise it runs any missing quick test.
                                Then it marks the job done and tells the integrator
Integrator:
  python3 tools/job.py status   the queue as text: jobs in progress, waiting, done, returned; what's Ready
  python3 tools/job.py board    rewrite BOARD.md's job table from docs/handoff/ (in the board's Order line) plus the
                                live state (the commit hook does this on main); a checkout at
                                comitatus/08_Code_Bases/<name> also copies the table to comitatus/05_Jobs/<name>.md (P57)
  python3 tools/job.py watch [--once | --next]
                                one line per event (done, stale, waiting, returned, queue empty while a worker waits),
                                and keeps running: run it under your watcher (Monitor). --next: stays quiet about
                                what's true now and stops after the first new event (one wake; run it in the background)
  python3 tools/job.py answer <id> "<text>" [--from integrator|william]
                                deliver an answer through the queue and resume the worker's deadline
                                follow-ups are accepted until the worker reads the answers
  python3 tools/job.py return <id> "<notes>"
                                put a reviewed job back on the queue; the next worker continues its branch
  python3 tools/job.py reassign <id> --to claude|codex|gemini ["<notes>"]
                                hand a returned, in-progress or waiting job to another agent (moves its worktree
                                into ../.worktrees/<checkout>/ if needed and drops it from the old session's count)
  python3 tools/job.py review <id> [<id> ...] | review --done
                                everything to read before a merge: branch, commits ahead of main, diffstat, the whole
                                Response, then brief changes, behaviour choices, follow-ups, files outside Touches
  python3 tools/job.py take <id> --as <integrator session>
                                take a job to do by hand (lock holder only): the hopper never launches it, the board
                                shows it as the integrator's and its Touches are held; refused, naming who, if a coder
                                has it or the hopper launched one for it. job.py merged <id> or archiving its brief ends it
  python3 tools/job.py merged <id>
                                mark a job merged in the queue (for any merge finished outside integrate.py)
  python3 tools/job.py hopper [--forever | --window | --dry-run]
                                launch workers in the board's order; a --forever hopper (--window opens one) also
                                launches a hopper watcher unless the one it recorded is still running (P110)
  python3 tools/job.py hopper-stop <session> ["<reason>"]
                                stop the running hopper: the lock holder or the live watcher only; the reason is kept
                                and `status` shows it until a hopper starts again
  python3 tools/job.py send <id> <agent>[:<model>] <session> | <id> --cancel <session>
                                override the next hopper launch for one job past routes, For: and quota floor (P84)
  python3 tools/job.py bakeoff <id> <agent:model[:thinking]> <agent:model[:thinking]> | bakeoff <id> --cancel
                                a blind bake-off (H483): build one open job twice from the same main commit, once
                                per contender, one after the other, on bakeoff/<id>-A and -B (which is which stays
                                hidden; a contender at its quota floor waits). tools/bakeoff.py, docs/bakeoffs.md
  python3 tools/job.py bakeoff-review <id> [--no-gate]
                                both builds side by side with no model or agent named: merge gate, diffstat, files
                                outside Touches, response, and a scoring sheet (1-5 each). Score before the reveal
  python3 tools/job.py bakeoff-score <id> A=<n,n,n,n,n> B=<n,n,n,n,n> --pick A|B "<why>"
                                record the scores, reveal who was who with each side's cost, add a row to
                                docs/bakeoffs.md and leave the picked branch ready for MERGE_JOB.py (the other is kept
                                a week, then deleted)
  python3 tools/job.py quota    each agent's 5-hour and weekly quota left, and whether the hopper gives it jobs (P83)
tools/integrate.py marks a merged job merged and deletes its worktree and branch.

The live state (claims, beats, done) is a JSON file beside the integrator lock in git's common folder
(napkin-jobs.json): shared by every worktree, never committed. Closed attempts go in the append-only
napkin-job-attempts.jsonl beside it. The jobs themselves are docs/handoff/ entries:
Status "open" is Ready, "queued (after ...)" Queued, "answered" awaiting review; "For" says whose."""
import contextlib
import datetime
import fcntl
import glob
import hashlib
import json
import os
import random
import re
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import handoff

DEADLINE = 30 * 60  # tunable: The job queue's dead man's switch: a job in progress with no beat (job.py command, commit, test run) for this long is reported stale to the integrator. (P24)
QUIET_NOTE = 60             # `job.py run` says what is running each minute (H476)
HUNG_AFTER = 10 * 60  # tunable: job.py check flags a process from the job's worktree older than this as looking hung (and it no longer counts as a beat). (P24)
IDLE_LAUNCH = 5 * 60       # seconds a launched, untaken worker's process may sit without using any CPU before it is relaunched (H321)
LAUNCH_TIMEOUT = 10 * 60    # seconds a launched worker has to take its job before the hopper wakes (H185)
QUOTA_RETRY_BACKOFF = 5 * 60     # initial backoff after a failed automatic quota resume (H603)
UNKNOWN_RESET_RETRY = 15 * 60    # retry cooldown when a quota hold has an unknown reset and no sample (H603)
QUOTA_RELAUNCH_ALERT_AFTER = 3   # wake the integrator after this many consecutive quota resume failures (H603)
WATCH_POLL = 20  # tunable: How often job.py watch looks at the queue, and how often take --wait looks for a job. (P24, P27)
MAX_JOBS = 1  # tunable: Jobs one worker session takes before job.py refuses the next and it asks William for a /clear. (P37)
WORKER_WAIT = 20 * 60  # tunable: How long job.py take --wait looks for a Ready job before it stops (exit 1). (P27)
QUICKTEST = ["tools/quicktest.sh"]
AGENTS = ("claude", "codex", "gemini")
BOARD = "BOARD.md"
ATTEMPTS_FILE = "napkin-job-attempts.jsonl"
START = "<!-- job table: built by tools/job.py board from docs/handoff/ and the queue; don't edit by hand -->"
END = "<!-- end of job table -->"
BY_HAND = "by hand"                                          # the integrator took it to do itself (H460)
ACTIVE = ("in progress", "waiting", "done", "returned", BY_HAND)   # a job in one of these holds its files
WORKING = ("in progress", "waiting")                         # ... and in one of these, its session
TAKEN = ("in progress", "waiting", "done")                  # a launched worker has taken its job (a resumed
                                                            # returned job goes "in progress" at its launch)
INTERESTING = re.compile(r"godot|freecad|\.sh\b|python", re.I)
RESPONSE = re.compile(r"^[#*\s]*Response\b", re.M)


def record_journal(root, line):
    """Fail-open: append a one-line breadcrumb to the rolling 20-line integrator journal."""
    try:
        import integrator
        integrator.log_note(line, root=root, out=lambda *_: None)
    except Exception:
        pass


def save_personal_space(root, agent, space=None):
    """Fail-open: commit and push the worker's personal space at the end of a job."""
    if not space and agent not in AGENTS:
        return
    try:
        import launch
        default_space = launch.space_of(agent)
    except Exception:
        default_space = f"{agent}-coder"
    try:
        import personal_space
        personal_space.save(space or default_space, root=root)
    except Exception:
        pass


def record_usage(root, event, jid, agent=None, session=None, quiet=True):
    """Notify job-usage passively at a job lifecycle boundary; fail-open so it never blocks a command (T117)."""
    tool = os.environ.get("NAPKIN_USAGE_TOOL", USAGE_TOOL)
    if not tool or not os.path.isfile(tool):
        return
    cmd = [sys.executable, tool, "--repo", root, "snapshot", "--event", event, "--job", jid]
    if agent:
        cmd += ["--agent", agent]
    if session:
        cmd += ["--session", session]
    if quiet:
        cmd.append("--quiet")
    try:
        subprocess.run(cmd, check=False, timeout=5)
    except Exception:
        pass


# ---- git and the state file ----

def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)


def common_dir(cwd=None):
    cwd = cwd or os.getcwd()
    c = git(cwd, "rev-parse", "--git-common-dir").stdout.strip()
    return os.path.realpath(os.path.join(cwd, c))


def main_root(cwd=None):
    """The main checkout (the one whose .git is the common folder)."""
    return os.path.dirname(common_dir(cwd))


def _usage_tool():
    """comitatus/09_Tools/MEASURE_TOKEN_USE.py when the main checkout sits under 08_Code_Bases, else ''."""
    top = main_root(HERE)
    parent = os.path.dirname(top)
    if os.path.basename(parent) != "08_Code_Bases":
        return ""
    return os.path.join(os.path.dirname(parent), "09_Tools", "MEASURE_TOKEN_USE.py")


USAGE_TOOL = _usage_tool()


def toplevel(cwd=None):
    return os.path.realpath(git(cwd or os.getcwd(), "rev-parse", "--show-toplevel").stdout.strip())


def state_path(cwd=None):
    new = os.path.join(common_dir(cwd), "napkin-jobs.json")
    old = os.path.join(os.path.dirname(new), "shopsketch-jobs.json")
    if not os.path.exists(new) and os.path.exists(old):
        try:
            os.replace(old, new)
        except OSError:
            pass
    return new


def record_attempt(queue_path, jid, job, ended, reason, out):
    """Append a completed attempt while the caller has the queue lock."""
    number = job.get("attempt")
    if number is None:  # a claim made before attempts were tracked
        return
    agent, session, started = job["agent"], job["session"], job["taken"]
    transcript_id = None
    try:
        from reading_cost import attempt_transcript_id

        transcript_id = attempt_transcript_id(agent, session, jid, job.get("worktree"), started)
        if not transcript_id:
            out(f"{jid} attempt {number}: no verified worker transcript found")
    except Exception as exc:
        out(f"{jid} attempt {number}: transcript lookup failed ({' '.join(str(exc).split())})")

    path = os.path.join(os.path.dirname(queue_path), ATTEMPTS_FILE)
    row = dict(job=jid, attempt=number, agent=agent, session=session, transcript_id=transcript_id,
               started=started, ended=ended, reason=reason, routed=job.get("routed", "rule"))
    try:
        with open(path, "a+", encoding="utf-8") as log:
            # A retry can see an append made just before an interrupted queue save.
            log.seek(0)
            line = ""
            for line in log:
                try:
                    previous = json.loads(line)
                except ValueError:
                    continue
                if isinstance(previous, dict) and (previous.get("job"), previous.get("attempt")) == (jid, number):
                    return
            separator = "\n" if line and not line.endswith("\n") else ""
            log.write(separator + json.dumps(row) + "\n")
    except (OSError, ValueError) as exc:
        out(f"{jid} attempt {number}: could not write attempt record ({' '.join(str(exc).split())})")


def read_state(path):
    try:
        st = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    st.setdefault("jobs", {})
    st.setdefault("events", [])
    st.setdefault("waiting_workers", {})
    return st


@contextlib.contextmanager
def locked(path):
    """Read, change and write the state under a file lock; written atomically.

    Returning early inside the context manager still writes back the queue file,
    so refusal checks that must avoid touching it belong before entering locked().
    """
    with open(path + ".lock", "w") as fd:
        fcntl.flock(fd, fcntl.LOCK_EX)
        st = read_state(path)
        yield st
        st["events"] = st["events"][-100:]
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(st, f, indent=1)
        os.replace(tmp, path)


@contextlib.contextmanager
def state_read(path, readonly=False):
    """Read queue state under locked() when writable; fall back to atomic read_state() when .git is read-only."""
    if readonly:
        yield read_state(path)
        return
    cm = locked(path)
    try:
        st = cm.__enter__()
    except PermissionError:
        yield read_state(path)
        return
    try:
        yield st
    except BaseException:
        if not cm.__exit__(*sys.exc_info()):
            raise
    else:
        try:
            cm.__exit__(None, None, None)
        except PermissionError:
            pass


def hhmm(t):
    return time.strftime("%H:%M", time.localtime(t)) if t else "?"


def bump_job_count(st, jid, key, kind):
    """Keep counts past the queue event history, seeding jobs already in progress."""
    entry = st["jobs"][jid]
    previous = entry.get(key)
    if type(previous) is not int:
        previous = sum(event.get("kind") == kind and event.get("job") == jid for event in st["events"])
    entry[key] = previous + 1


def event(st, kind, jid, text, now):
    st["events"].append({"at": now, "kind": kind, "job": jid, "text": text})


def record_passed_over(st, why, now):
    """Keep a take-time "H123: <reason>" (Touches overlap, dependency, quota...) as a `passed_over` event on that job,
    so job_metrics can count them (H452); a reason already the job's latest one isn't kept again (H470)."""
    m = re.match(r"(H\d+(?:-new-\S+)?): (.*)", why)
    if not m:
        return
    jid, text = m.groups()
    last = next((e for e in reversed(st["events"]) if e["job"] == jid and e["kind"] == "passed_over"), None)
    if not last or last["text"] != text:
        event(st, "passed_over", jid, text, now)


# ---- the jobs (handoff entries) ----

def handoff_texts(root, ref=None):
    """{file name: text} of docs/handoff/, from a git ref (main) or the working tree."""
    if ref:
        names = [n for n in git(root, "ls-tree", "--name-only", f"{ref}:{handoff.FOLDER}").stdout.split() if n.endswith(".md")]
        if not names:
            return {}
        specs = "".join(f"{ref}:{handoff.FOLDER}/{n}\n" for n in names).encode("utf-8")
        r = subprocess.run(["git", "cat-file", "--batch"], cwd=root, input=specs, capture_output=True)
        if r.returncode != 0:
            return {n: git(root, "show", f"{ref}:{handoff.FOLDER}/{n}").stdout for n in names}
        raw, pos, out = r.stdout, 0, {}
        for n in names:
            nl = raw.find(b"\n", pos)
            if nl == -1:
                out[n] = ""
                continue
            header = raw[pos:nl].decode("utf-8", errors="replace")
            pos = nl + 1
            parts = header.split()
            if len(parts) >= 3 and parts[2].isdigit():
                size = int(parts[2])
                out[n] = raw[pos:pos + size].decode("utf-8", errors="replace")
                pos += size + 1
            else:
                out[n] = ""
        return out
    folder = os.path.join(root, handoff.FOLDER)
    if not os.path.isdir(folder):
        return {}
    return {n: open(os.path.join(folder, n), encoding="utf-8").read() for n in os.listdir(folder) if n.endswith(".md")}


def fields(text):
    meta = next((l for l in text.split("\n") if l.startswith("Author:")), "")
    out = {}
    for part in meta.split(" | "):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def parse_for(text):
    """A brief's For: line -> (size, brand or None), or None when it names neither (P89, P95).
    "medium" -> ("medium", None); "large, codex" -> ("large", "codex"). The old lines still read: either = medium,
    Codex = large (the complex tier, any agent its route names), Claude or Gemini alone = medium for that brand."""
    words = [w for w in re.split(r"[\s,]+", text.strip().lower()) if w]
    size = next((w for w in words if w in ("large", "medium", "small")), None)
    brand = next((w for w in words if w in AGENTS), None)
    if size is None and len(words) == 1 and words[0] in ("either", "codex"):
        return {"either": "medium", "codex": "large"}[words[0]], None
    if size is None and brand in ("claude", "gemini") and len(words) == 1:
        return "medium", brand
    if size is None or len(words) != (2 if brand else 1):
        return None
    return size, brand


def jobs_from(texts):
    """[job dict] for every entry with a size on its For: line (P89, P95) whose Status is open, queued or answered.
    "for" is the size, "brand" the agent it is bound to or None, "for_text" the line as written."""
    out = []
    for name, text in texts.items():
        f = fields(text)
        parsed = parse_for(f.get("For", ""))
        if parsed is None:
            continue
        size, brand = parsed
        raw = f.get("Status", "")
        s = raw.lower()
        kind = "ready" if s.startswith("open") else "queued" if s.startswith("queued") else \
            "answered" if s.startswith("answered") else None
        if not kind:
            continue
        head = next((l[4:].strip() for l in text.split("\n") if l.startswith("### ")), name)
        jid = head.split()[0]
        waits = re.search(r"after ([^)]*)", raw)
        out.append({"id": jid, "name": name, "for": size, "brand": brand, "for_text": f.get("For", "").strip(), "kind": kind, "item": head.split("—", 1)[-1].strip(),
                    "bug_route": is_bug_or_fix(text) or bool(re.search(r"(?im)^Kind:[ \t]*investigation\b", text)),
                    "waits": waits.group(1).strip() if waits else "", "touches": handoff.touches_named(text),
                    # Builds on: H0NN (a trial that merges that job's branch first, H098): its overlap is intended
                    "builds_on": re.findall(r"H\d+", f.get("Builds on", "")),
                    "slug": name[:-3].split("-", 1)[1] if "-" in name[:-3] else "job"})
    return out


def board_order(board_text):
    """Job IDs from the board's "Order:" line, in order."""
    line = next((l for l in board_text.split("\n") if l.startswith("Order:")), "")
    return re.findall(r"\bH(?:\d+|-new-\d+)\b", line)


VALID_PACES = ("all at once", "one at a time", "two at a time")
PACE_LIMITS = {"one at a time": 1, "two at a time": 2}     # jobs in progress at once; "all at once" has no limit


def pace_limit(pace):
    """How many jobs may be in progress at once under this pace, or None for no limit (William, 2026-12-04: two)."""
    return PACE_LIMITS.get(pace)


def _bakeoff():
    import bakeoff       # here, not at the top: job.py also runs alone in the tests' small fixture repos
    return bakeoff


def board_pace(board_text):
    """(pace, warning) from the board's "Pace:" line. Missing or unknown values fall back to "one at a time" (P75:
    "all at once" only when the board says so)."""
    line = next((l for l in (board_text or "").split("\n") if l.startswith("Pace:")), None)
    if line is None:
        return "one at a time", None
    raw = line.split(":", 1)[1].strip()
    if not raw:
        return "one at a time", None
    val = raw.lower()
    if val in VALID_PACES:
        return val, None
    return "one at a time", f"warning: unknown Pace {raw!r} in {BOARD} (expected 'one at a time', 'two at a time' or 'all at once'; treating as 'one at a time')"


def main_pace(root):
    """(pace, warning) as main's BOARD.md has it."""
    r = git(root, "show", f"main:{BOARD}")
    return board_pace(r.stdout if r.returncode == 0 else "")


def ordered(jobs, order):
    pos = {j: i for i, j in enumerate(order)}
    return sorted(jobs, key=lambda j: (pos.get(j["id"], len(pos)), handoff.order(j["name"])))


def branch_claims(root):
    """{job ID: branch} for branches named after a job (<agent>/<id>-<slug>): the board's old claim rule."""
    out = {}
    for b in git(root, "branch", "-a", "--format=%(refname:short)").stdout.split():
        m = re.search(r"(?:^|/)(h\d+)-", b)
        if m:
            out.setdefault(m.group(1).upper(), b)
    return out


def main_view(root):
    """(jobs, order) as main has them: a worker takes what the integrator committed."""
    jobs = jobs_from(handoff_texts(root, "main"))
    return jobs, board_order(git(root, "show", f"main:{BOARD}").stdout)


def overlap(a, b):
    return sorted(handoff.shared_touches(a, b))


DEP_ID = re.compile(r"\bH\d+\b")


def resolve_dependencies(jobs, st=None):
    """Return jobs with queued H0NN dependencies resolved against unmerged entries and queue state."""
    job_states = (st or {}).get("jobs", {})
    unmerged = {j["id"] for j in jobs if job_states.get(j["id"], {}).get("state") != "merged"}
    out = []
    for j in jobs:
        if j["kind"] == "queued":
            deps = list(dict.fromkeys(DEP_ID.findall(j["waits"])))
            if deps:
                remaining = [d for d in deps if d in unmerged]
                if not remaining:
                    j = {**j, "kind": "ready", "waits": ""}
                elif len(remaining) < len(deps):
                    j = {**j, "waits": ", ".join(remaining)}
        out.append(j)
    return out


def _pending_launches(st, now=None):
    """Pending hopper launches whose job hasn't been taken yet (and haven't timed out when `now` is given)."""
    out = {}
    for jid, info in st.get("launched", {}).items():
        if st["jobs"].get(jid, {}).get("state") in TAKEN:
            continue
        if now is not None and now - info.get("at", 0) >= LAUNCH_TIMEOUT:
            continue
        out[jid] = info
    return out


def _pacing_jobs(st, root=None, now=None, procs=None):
    """Jobs that hold an execution slot under the pace limit (P74, H603): active `in progress` jobs, excluding
    waiting workers and jobs on a confirmed quota pause (unless a resume is already in flight)."""
    out = []
    t = time.time() if now is None else now
    for jid, s in st["jobs"].items():
        if s.get("state") != "in progress":
            continue
        if s.get("quota_wait"):
            act = activity(root, s, t, (procs or {}).get(jid)) if root is not None else None
            if _confirmed_quota_pause(s, act, now=now):
                continue
        out.append(jid)
    return out


def _hopper_free_slots(root, st, pace, now=None, procs=None):
    """Free hopper execution slots under `pace`, accounting for active pacing jobs and pending launches."""
    limit = pace_limit(pace) or 1
    pacing = _pacing_jobs(st, root=root, now=now, procs=procs)
    pending = _pending_launches(st, now=now)
    return max(0, limit - len(pacing) - len(pending))


def takeable(root, st, agent, jobs, order, claims=None, pace="all at once", allow=None, now=None):
    """(the job to take or None, [reasons others were passed over]). Returned jobs for the agent come first."""
    if pace_limit(pace):
        t = time.time() if now is None else now
        pacing = _pacing_jobs(st, root=root, now=t)
        due_held = [k for k, _ in _due_quota_waits(root, st, t, order=order)]
        if len(pacing) + len(due_held) >= pace_limit(pace):
            parts = []
            if pacing:
                parts.append(f"{', '.join(pacing)} active")
            if due_held:
                parts.append(f"{', '.join(due_held)} waiting to resume")
            return None, [f"pace is {pace} ({'; '.join(parts)})"]
    jobs = resolve_dependencies(jobs, st)
    claims = branch_claims(root) if claims is None else claims
    launched_for = {jid for jid, info in st.get("launched", {}).items() if info.get("agent") == agent}
    # P84: a job given to this agent (SEND_A_JOB) is its own past the routes, so a job sent out now (P88) to an agent
    # its size's route doesn't name can start; before, the check passed it over and only said "waiting".
    launched_for |= {jid for jid, ov in st.get("overrides", {}).items() if ov.get("agent") == agent}
    if allow:
        launched_for |= set(allow)
    def mine(j):
        rec = _bakeoff().building(st, j["id"])
        if rec:
            return _bakeoff().assignment(rec)["agent"] == agent
        return j["id"] in launched_for or may_take(j, agent)   # P78, P95: routed to this agent
    back = [j for j in ordered(jobs, order) if st["jobs"].get(j["id"], {}).get("state") == "returned"
            and st["jobs"][j["id"]].get("agent") == agent]
    if back:
        return back[0], []
    active_ids = {jid for jid, s in st["jobs"].items() if s.get("state") in ACTIVE}
    blocking_states = ("in progress", "waiting", "returned") if pace_limit(pace) else ACTIVE
    busy = {jid: s for jid, s in st["jobs"].items() if s.get("state") in blocking_states}
    held = {j["id"]: j["touches"] for j in jobs if j["id"] in busy}
    why = []
    for j in ordered(jobs, order):
        if j["kind"] != "ready" or not mine(j) or j["id"] in active_ids:
            continue
        if "-new-" in j["id"]:   # not numbered yet: launched under its placeholder, then numbered H298 under it (2026-12-04)
            why.append(f"{j['id']}: waits for its number (NUMBER_A_NEW_ID.py)")
            continue
        if _bakeoff().holds_job(st, j["id"]):      # H483: both builds are in, waiting for the blind review
            continue
        if j["id"] in claims and j["id"] not in st["jobs"] and not _bakeoff().building(st, j["id"]):
            why.append(f"{j['id']}: claimed by branch {claims[j['id']]}")
            continue
        if st["jobs"].get(j["id"], {}).get("state") == "merged":
            continue
        clash = {other: overlap(j["touches"], t) for other, t in held.items() if other not in j.get("builds_on", ())}
        clash = {k: v for k, v in clash.items() if v}
        if clash:
            why.append(f"{j['id']}: overlaps " + "; ".join(f"{k} ({', '.join(v)})" for k, v in clash.items()))
            continue
        if pace_limit(pace) and not _bakeoff().building(st, j["id"]):
            base_ref, stack_why = _stacking_base(root, st, j, jobs)
            if base_ref is None:
                why.append(f"{j['id']}: {stack_why}")
                continue
        return j, why
    return None, why


# ---- the dead man's switch ----

def etime(s):
    """ps's elapsed time ([[dd-]hh:]mm:ss) in seconds."""
    days, _, rest = s.strip().rpartition("-")
    parts = [int(p) for p in rest.split(":")]
    while len(parts) < 3:
        parts.insert(0, 0)
    return (int(days) if days else 0) * 86400 + parts[0] * 3600 + parts[1] * 60 + parts[2]


def ancestors(ppids=None):
    out, pid = {os.getpid()}, os.getpid()
    if ppids is not None:
        for _ in range(30):
            ppid = ppids.get(pid, 0)
            if ppid <= 1:
                break
            pid = ppid
            out.add(pid)
        return out
    for _ in range(30):
        r = subprocess.run(["ps", "-o", "ppid=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
        if not r or int(r) <= 1:
            break
        pid = int(r)
        out.add(pid)
    return out


def processes(worktree):
    """[(pid, age in s, command)] for Godot, FreeCAD, scripts and Python running in (or named with) the worktree."""
    wt = os.path.realpath(worktree)
    inside = lambda p: p == wt or p.startswith(wt + os.sep)
    pids, pid = set(), None
    for line in subprocess.run(["lsof", "-d", "cwd", "-Fpn"], capture_output=True, text=True).stdout.split("\n"):
        if line.startswith("p"):
            pid = int(line[1:])
        elif line.startswith("n") and pid and inside(os.path.realpath(line[1:])):
            pids.add(pid)
    rows, ppids = [], {}
    for line in subprocess.run(["ps", "-axo", "pid=,ppid=,etime=,command="], capture_output=True, text=True).stdout.split("\n"):
        bits = line.split(None, 3)
        if len(bits) < 4 or not bits[0].isdigit() or not bits[1].isdigit():
            continue
        p, pp = int(bits[0]), int(bits[1])
        ppids[p] = pp
        rows.append((p, bits[2], bits[3]))
    skip, out = ancestors(ppids), []
    for p, age, cmd in rows:
        if p in skip or not INTERESTING.search(cmd) or not (p in pids or wt + os.sep in cmd or cmd.endswith(wt)):
            continue
        out.append((p, etime(age), cmd))
    return out


def last_commit(root, branch):
    r = git(root, "log", "-1", "--format=%ct", branch)
    return int(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else 0


def activity(root, job, now, procs=None):
    """The job's last sign of life: a beat, a commit on its branch, a test run, or a process still running in its
    worktree (one that doesn't look hung)."""
    times = [job.get("beat", 0), job.get("taken", 0), (job.get("test") or {}).get("at", 0),
             last_commit(root, job.get("branch", "HEAD"))]
    if procs is None and job.get("worktree") and os.path.isdir(job["worktree"]):
        try:
            procs = processes(job["worktree"])
        except PermissionError:
            procs = []
    if any(age < HUNG_AFTER for _, age, _ in procs or []):
        times.append(now)
    return max(times)


def refresh(root, job, now, procs=None):
    """A commit after a wait is a beat: the switch is back on. Returns the job's last activity."""
    waiting = job.get("state") == "waiting"
    # The background wait command is itself a process in the worktree.
    act = activity(root, job, now, [] if waiting else procs)
    if waiting and act > job.get("since", now):
        job["state"] = "in progress"
    return act


def running_note(job, procs=None):
    """H474: what a stale job is stuck in: its oldest process from the worktree, so the line names the test."""
    try:
        if procs is None and job.get("worktree") and os.path.isdir(job["worktree"]):
            procs = processes(job["worktree"])
    except (PermissionError, OSError):
        procs = []
    if not procs:
        return ""
    pattern = r"[\w./-]*test_\w+\.\w+|[\w./-]*scenario/\w+\.py|lane \d+/\d+"
    tests = [p for p in procs if re.search(pattern, p[2])]       # H476: name the test, not the runner around it
    _, age, cmd = max(tests or procs, key=lambda p: p[1])
    m = re.search(pattern, cmd)
    return f"; in {(m.group(0) if m else cmd[:80])} for {age // 60} min"


def stale(job, act, now):
    return job.get("state") == "in progress" and now - act > DEADLINE


def _quota_state(agent, now):
    """(low_bool, reset_epoch_or_None, has_sample_bool) for `agent` at `now`."""
    if agent not in AGENTS:
        return False, None, False
    resets = {}
    left = _quota_left(agent, now, resets)
    if not left:
        return False, None, False
    low = [b for b, v in left.items() if _at_or_under(v, _floor(agent, b))]
    if not low:
        return False, None, True
    ends = [resets[b] for b in low if b in resets]
    return True, (max(ends) if ends else None), True


def quota_wait_for(job, now):
    """H532: (True, reset epoch or None) when the job's agent is at or under a 5-hour or weekly floor, else (False, None).
    The reset is the latest of the low buckets' (the quota is back only when all are)."""
    low, reset, _ = _quota_state(job.get("agent"), now)
    return low, reset


def _quota_resuming(wait, now=None):
    """True while an automatic quota resume is in flight (reserved under lock, within LAUNCH_TIMEOUT)."""
    at = wait.get("resuming_at") if isinstance(wait, dict) else None
    if at is None:
        return False
    return True if now is None else (now - at < LAUNCH_TIMEOUT)


def _confirmed_quota_pause(job, act=None, now=None):
    """True when an in-progress job has a confirmed quota_wait with no newer activity and no in-flight resume."""
    if job.get("state") != "in progress":
        return False
    w = job.get("quota_wait")
    if not isinstance(w, dict):
        return False
    if _quota_resuming(w, now=now):
        return False
    if act is None:
        act = max(job.get("beat", 0), job.get("taken", 0), (job.get("test") or {}).get("at", 0))
    return act <= w.get("since", 0)


def quota_waiting(job, act, now):
    """H532/H603: the wait {agent, reset, since, ...} of an in-progress job on a quota hold (recorded with no newer
    activity, or stale now with its agent under a floor), else None."""
    if job.get("state") != "in progress":
        return None
    w = job.get("quota_wait")
    if isinstance(w, dict) and act <= w.get("since", 0):
        low, reset, _ = _quota_state(w.get("agent") or job.get("agent"), now)
        if low and reset and (not w.get("reset") or reset > w["reset"]):
            return {**w, "reset": reset}
        return w
    if not stale(job, act, now):
        return None
    low, reset, _ = _quota_state(job.get("agent"), now)
    return {"agent": job.get("agent"), "reset": reset, "since": now} if low else None


def quota_wait_ready(job, wait, now, ignore_backoff=False):
    """H603: True when a quota-held job's provider is eligible to resume at `now`."""
    if not isinstance(wait, dict):
        return False
    if not ignore_backoff:
        if _quota_resuming(wait, now=now):
            return False
        retry_at = wait.get("retry_at")
        if retry_at and now < retry_at:
            return False
    agent = wait.get("agent") or job.get("agent")
    low, _, has_sample = _quota_state(agent, now)
    if low:
        return False
    reset = wait.get("reset")
    if reset:
        return now >= reset
    # Unknown reset: resume at once on a confirmed healthy sample; if samples vanish, back off UNKNOWN_RESET_RETRY
    # so we neither spin on every poll nor silently drop the held job.
    if has_sample:
        return True
    return now >= wait.get("since", 0) + UNKNOWN_RESET_RETRY


def quota_wait_label(wait, now=None, ready=False):
    """H603: shared human-readable label for quota holds across status, live board, tick and startup."""
    agent = str(wait.get("agent") or "?")
    if ready:
        retry_at = wait.get("retry_at")
        if retry_at and now is not None and now < retry_at:
            return f"Waiting for a worker slot ({agent}; retry {hhmm(retry_at)})"
        return f"Waiting for a worker slot ({agent})"
    provider = agent.capitalize()
    reset = wait.get("reset")
    if reset:
        at = datetime.datetime.fromtimestamp(reset)
        if now is not None and at.date() != datetime.datetime.fromtimestamp(now).date():
            when = f"{at:%a %d %b %H:%M}"
        else:
            when = f"{at:%H:%M}"
        return f"Waiting for {provider} quota (resets {when})"
    return f"Waiting for {provider} quota"


def quota_wait_line(jid, wait, now=None, ready=False):
    return f"{jid}: {quota_wait_label(wait, now=now, ready=ready)}"


def _quota_relaunch_alert(jid, j, wait):
    """Return an integrator alert string when automatic quota resume failed permanently/repeatedly, else None."""
    if not isinstance(wait, dict):
        return None
    err = wait.get("last_error")
    failures = int(wait.get("failures") or 0)
    if err == "no session to resume" or failures >= QUOTA_RELAUNCH_ALERT_AFTER:
        return (f"quota resume failed: {jid} ({j.get('agent')}) {err or 'relaunch failed'} "
                f"({failures or 1}x): check {j.get('branch')} in {j.get('worktree')}")
    return None


def _sync_quota_waits_locked(root, st, now, out=print, procs=None):
    """Update quota_wait records inside a locked state dict: clear on state change or fresh activity, mark stale
    low-quota jobs, and refresh reset times when a sample learns/extends them."""
    changed = False
    for k, j in st["jobs"].items():
        if j.get("state") != "in progress":
            if j.pop("quota_wait", None) is not None:
                changed = True
            continue
        act = refresh(root, j, now, (procs or {}).get(k))
        w = j.get("quota_wait")
        if isinstance(w, dict) and act > w.get("since", 0):
            j.pop("quota_wait", None)             # it worked again by itself
            w = None
            changed = True
        if not w and stale(j, act, now):
            low, reset, _ = _quota_state(j.get("agent"), now)
            if low:
                w = j["quota_wait"] = {"agent": j.get("agent"), "reset": reset, "since": now}
                out(f"{hhmm(now)} {quota_wait_line(k, w, now=now)}")
                changed = True
        elif isinstance(w, dict):
            low, reset, _ = _quota_state(w.get("agent") or j.get("agent"), now)
            if low and reset and (not w.get("reset") or reset > w["reset"]):
                w["reset"] = reset
                changed = True
    return changed


def _due_quota_waits(root, st, now, order=None, procs=None):
    """[(jid, job_dict)] of confirmed quota-held jobs eligible to resume at `now`, oldest hold first."""
    order_pos = {jid: i for i, jid in enumerate(order or ())}
    due = []
    for k, j in st["jobs"].items():
        if j.get("state") != "in progress":
            continue
        w = j.get("quota_wait")
        if not isinstance(w, dict):
            continue
        act = activity(root, j, now, (procs or {}).get(k)) if root is not None else max(
            j.get("beat", 0), j.get("taken", 0), (j.get("test") or {}).get("at", 0))
        if act > w.get("since", 0):
            continue
        if quota_wait_ready(j, w, now):
            due.append((k, j, w))
    due.sort(key=lambda item: (item[2].get("since", 0), order_pos.get(item[0], len(order_pos)), item[0]))
    return [(k, dict(j)) for k, j, _ in due]


def _resume_one_quota_wait(root, jid, now, pace=None, out=print, procs=None, launcher=None, closer=None, finder=None):
    """Recheck eligibility and pace capacity under lock, reserve the slot, relaunch the same session, and finalize
    or roll back with retry backoff on failure (H603). Returns 'resumed', 'skip', or 'failed'."""
    if pace is None:
        pace, _ = main_pace(root)
    with locked(state_path(root)) as st:
        j = st["jobs"].get(jid)
        if not j or j.get("state") != "in progress":
            return "skip"
        w = j.get("quota_wait")
        if not isinstance(w, dict):
            return "skip"
        act = refresh(root, j, now, (procs or {}).get(jid))
        if act > w.get("since", 0):
            j.pop("quota_wait", None)
            return "skip"
        if not quota_wait_ready(j, w, now):
            return "skip"
        if _hopper_free_slots(root, st, pace, now=now, procs=procs) <= 0:
            return "skip"
        w["resuming_at"] = now
        snap = dict(j)
    rc = _relaunch_session(
        root, jid, snap, now, out, launcher, closer, finder,
        f"the hopper resumed {jid} after its quota came back",
        f"{jid} ({snap.get('agent')}) stopped at a usage limit; the hopper resumed its session once the quota was back",
        check_in_progress=True,
    )
    if rc == 0:
        return "resumed"
    err_reason = "no session to resume" if rc == 2 else "relaunch failed"
    with locked(state_path(root)) as st:
        cur = st["jobs"].get(jid)
        if cur and cur.get("state") == "in progress" and isinstance(cur.get("quota_wait"), dict):
            cw = cur["quota_wait"]
            cw.pop("resuming_at", None)
            failures = int(cw.get("failures") or 0) + 1
            cw["failures"] = failures
            cw["last_error"] = err_reason
            backoff = min(DEADLINE, QUOTA_RETRY_BACKOFF * (2 ** min(failures - 1, 3)))
            cw["retry_at"] = now + backoff
            event(st, "relaunch_failed", jid, f"quota resume failed for {jid} ({cur.get('agent')}): {err_reason}", now)
    return "failed"


def resume_quota_waits(root, now, out=print, procs=None, launcher=None, closer=None, finder=None,
                       pace=None, max_resumes=None):
    """H532/H603: sync quota holds (clear on fresh activity, mark stale low-quota jobs), then resume eligible held
    jobs within the pace limit (accounting for active jobs and pending launches). Returns the ids resumed."""
    if pace is None:
        pace, _ = main_pace(root)
    _, order = main_view(root)
    with locked(state_path(root)) as st:
        _sync_quota_waits_locked(root, st, now, out=out, procs=procs)
        due = _due_quota_waits(root, st, now, order=order, procs=procs)
    resumed = []
    for k, _ in due:
        if max_resumes is not None and len(resumed) >= max_resumes:
            break
        if _resume_one_quota_wait(root, k, now, pace=pace, out=out, procs=procs,
                                  launcher=launcher, closer=closer, finder=finder) == "resumed":
            resumed.append(k)
    return resumed


# ---- commands ----

def default_agent():
    if os.environ.get("CLAUDECODE") or os.environ.get("CLAUDE_CODE_SESSION_ID"):
        return "claude"
    if any(k.startswith("CODEX") for k in os.environ):
        return "codex"
    if os.environ.get("ANTIGRAVITY_AGENT") or os.environ.get("ANTIGRAVITY_CONVERSATION_ID"):
        return "gemini"
    return None


def default_session(agent):
    env = os.environ
    if agent == "claude":
        order = ("CLAUDE_CODE_SESSION_ID", "NAPKIN_SESSION")
    elif agent == "codex":
        order = ("CODEX_SESSION_ID", "CODEX_THREAD_ID", "NAPKIN_SESSION")
    elif agent == "gemini":
        order = ("ANTIGRAVITY_CONVERSATION_ID", "NAPKIN_SESSION")
    else:
        order = ("CLAUDE_CODE_SESSION_ID", "CODEX_SESSION_ID", "CODEX_THREAD_ID",
                 "ANTIGRAVITY_CONVERSATION_ID", "NAPKIN_SESSION")
    for key in order:
        val = env.get(key)
        if val:
            return val
    return agent


def _caller_sessions():
    """Real session IDs present in this environment (never agent-name fallbacks)."""
    keys = ("CLAUDE_CODE_SESSION_ID", "CODEX_SESSION_ID", "CODEX_THREAD_ID",
            "ANTIGRAVITY_CONVERSATION_ID", "NAPKIN_SESSION")
    return [val for key in keys if (val := os.environ.get(key)) and counted(val)]


def _session_matches_caller(held_session, sessions=None, conv_id=None):
    if not isinstance(held_session, str) or not held_session:
        return False
    sessions = _caller_sessions() if sessions is None else sessions
    if not sessions:
        return False
    if held_session in sessions:
        return True
    conv_id = os.environ.get("ANTIGRAVITY_CONVERSATION_ID") if conv_id is None else conv_id
    suffix = f"-{conv_id[:8]}" if conv_id else None
    return bool(suffix and held_session.endswith(suffix))


def _held_working_job(st):
    """(jid, job_dict) for the first WORKING job held by this environment's session, else (None, None)."""
    sessions = _caller_sessions()
    if not sessions:
        return None, None
    conv_id = os.environ.get("ANTIGRAVITY_CONVERSATION_ID")
    for jid, held in st.get("jobs", {}).items():
        if held.get("state") in WORKING and _session_matches_caller(held.get("session"), sessions, conv_id):
            return jid, held
    return None, None


def guard_checkout(cwd, out=print):
    """Read-only, fail-open test guard: never lock the queue or use a shared fallback session."""
    try:
        if os.environ.get("NAPKIN_ANY_CHECKOUT") == "1" or not _caller_sessions():
            return True
        if toplevel(cwd) != main_root(cwd):
            return True
        jid, held = _held_working_job(read_state(state_path(cwd)))
        if not jid:
            return True
        message = (f"you're in the main checkout; your job {jid} is in {held['worktree']}: "
                   "cd there and run it again")
    except Exception:                     # a broken/unreadable queue or git must never prevent testing
        return True
    out(message)
    return False


def jobs_dir(root):
    """Where a checkout's job worktrees go: <parent>/.worktrees/<checkout>/ (P63), one hidden place for every code base."""
    return os.path.join(os.path.dirname(root), ".worktrees", os.path.basename(root))


def worktree_for(root, jid):
    return os.path.join(jobs_dir(root), jid.lower())


def counted(session):
    """A session's jobs count toward MAX_JOBS only when it has a real ID: the fallback (the agent's name) is shared."""
    return session and session not in AGENTS


def jobs_taken(st, session):
    return list(st.get("sessions", {}).get(session, [])) if counted(session) else []


def is_bug_or_fix(brief_text):
    """True when a brief's Kind: line is bug or fix."""
    return bool(re.search(r"(?im)^Kind:[ \t]*(?:bug(?:[ -]?fix)?|fix)\b", brief_text or ""))


def print_origin_request(brief_text, out):
    """H559: ask bug/fix jobs to trace the bug's origin and add an Origin: response line (without editing the brief)."""
    if not is_bug_or_fix(brief_text):
        return
    out("note: this is a bug/fix job — trace the bug to where it came from with `git log`/`git blame` and "
        "`docs/handoff-archive.md` (keep the trace short: a few minutes, not a probe), and answer with one "
        "response line:")
    out("  Origin: H0NN <cause> — <one line of evidence>")
    out("  cause: `coder` (that job got it wrong against its brief), `brief` (its brief was wrong or left it out), "
        "`design` (William later asked for something different; not a fault), `older` (before H200 or no job)")
    out("  several origins: several `Origin:` lines; not found: `Origin: unknown — <what you tried>`")


def take(cwd, agent, session, now=None, out=print):
    return _take(cwd, agent, session, now, out)[0]


def dependency_merges(root, waits):
    """{dependency id: its newest merge commit on main} for the H-ids a brief waited on (H499)."""
    found = {}
    for dep in dict.fromkeys(DEP_ID.findall(waits or "")):
        r = git(root, "log", "main", "--merges", "-1", "--format=%H", "-i", f"--grep=/{dep.lower()}-")
        if r.returncode == 0 and r.stdout.strip():
            found[dep] = r.stdout.strip()
    return found


def sync_to_dependencies(root, wt, waits, out=print):
    """A new worktree forked before its last dependency merged (a start from origin/main or a done branch, H458, H459)
    fast-forwards to that merge; always says which commit it is on (H499)."""
    for dep, merge in dependency_merges(root, waits).items():
        if git(wt, "merge-base", "--is-ancestor", merge, "HEAD").returncode == 0:
            continue
        r = git(wt, "merge", "-q", "--ff-only", merge)
        out(f"note: the fork predated {dep}'s merge ({merge[:8]}): " + ("moved up to it" if r.returncode == 0 else
            f"couldn't fast-forward ({r.stderr.strip()[:120]}); run `git merge main` before you start"))
    head = git(wt, "log", "-1", "--format=%h %s").stdout.strip()
    out(f"on {head[:90]}")


def worktree_leftovers(wt):
    """Uncommitted file paths and commits ahead of main in a resumed worktree (H575)."""
    files, commits = [], []
    st = git(wt, "status", "--porcelain")
    if st.returncode == 0:
        files = [l[3:] for l in st.stdout.splitlines() if len(l) > 3]
    lg = git(wt, "log", "--oneline", "main..HEAD")
    if lg.returncode == 0:
        commits = [l for l in lg.stdout.splitlines() if l.strip()]
    return files, commits


def print_worktree_leftovers(files, commits, out=print, limit=20):
    """Warn a worker resuming a worktree about uncommitted edits and commits already ahead of main (H575)."""
    if files:
        more = f" and {len(files) - limit} more" if len(files) > limit else ""
        shown = ", ".join(files[:limit]) + more
        out(f"this worktree has uncommitted changes from an earlier session: {shown}. "
            "Read `git diff` before you start; keep what's right, discard the rest "
            "(`git checkout -- <file>`), and say which in your response.")
    if commits:
        out("commits already on this branch ahead of main:")
        for c in commits:
            out(f"  {c}")


def _branch_ancestors(st, branch):
    """Set of branch names in `branch`'s queue `base` chain (excluding `branch` and `'main'`)."""
    by_branch = {j.get("branch"): j for j in st.get("jobs", {}).values() if j.get("branch")}
    seen = set()
    cur = (by_branch.get(branch) or {}).get("base")
    while cur and cur != "main" and cur not in seen:
        seen.add(cur)
        cur = (by_branch.get(cur) or {}).get("base")
    return seen


def _git_is_ancestor(root, older, newer):
    """True/False if both git refs exist, else None (pure state-dict checks without branches)."""
    if not older or not newer or older == newer:
        return True
    if (git(root, "rev-parse", "--verify", "-q", older).returncode != 0
            or git(root, "rev-parse", "--verify", "-q", newer).returncode != 0):
        return None
    return git(root, "merge-base", "--is-ancestor", older, newer).returncode == 0


def _stacking_base(root, st, job, jobs):
    """Resolve a safe single base branch for `job` under a pace limit, or explain why stacking is unsafe (H596)."""
    touches_by_id = {jb["id"]: jb["touches"] for jb in jobs}
    by_branch = {entry.get("branch"): (k, entry) for k, entry in st.get("jobs", {}).items() if entry.get("branch")}
    done_overlaps = []
    for jid, s in st.get("jobs", {}).items():
        if s.get("state") != "done" or not s.get("branch"):
            continue
        shared = overlap(job["touches"], touches_by_id.get(jid, {}))
        if shared:
            done_overlaps.append((jid, s, shared))
    if not done_overlaps:
        return "main", None

    for jid, s, shared in done_overlaps:
        cur_branch = s["branch"]
        cur_base = s.get("base")
        seen = {cur_branch}
        while cur_base and cur_base != "main" and cur_base not in seen:
            seen.add(cur_base)
            parent = by_branch.get(cur_base)
            if not parent:
                break
            pjid, pentry = parent
            pstate = pentry.get("state")
            if pstate not in ("done", "merged"):
                return None, f"overlaps {jid} ({', '.join(shared)}), which is stacked on {pjid} ({pstate})"
            if pstate == "done" and _git_is_ancestor(root, cur_base, cur_branch) is False:
                return None, f"overlaps {jid} ({', '.join(shared)}), whose base {pjid} ({cur_base}) moved ahead of {cur_branch}"
            cur_branch = cur_base
            cur_base = pentry.get("base")

    if len(done_overlaps) == 1:
        return done_overlaps[0][1]["branch"], None

    tip_candidates = []
    for jid, s, _ in done_overlaps:
        tip_branch = s["branch"]
        ancestors = _branch_ancestors(st, tip_branch)
        contains_all = True
        for ojid, os_, _ in done_overlaps:
            if ojid == jid:
                continue
            ob = os_["branch"]
            if ob == tip_branch:
                continue
            if ob not in ancestors or _git_is_ancestor(root, ob, tip_branch) is False:
                contains_all = False
                break
        if contains_all:
            tip_candidates.append((jid, s))

    if len(tip_candidates) == 1:
        return tip_candidates[0][1]["branch"], None

    desc = "; ".join(f"{jid} ({', '.join(shared)})" for jid, _, shared in sorted(done_overlaps))
    return None, f"overlaps multiple independent done branches: {desc}"


def configure_worktree_hooks(root, wt):
    """Set worktree-local core.hooksPath=.githooks so ordinary commits in `wt` run repo hooks without altering global
    or other checkouts' git config (T279, H596)."""
    if not wt or os.path.realpath(wt) == os.path.realpath(root):
        return False
    if not os.path.isdir(os.path.join(wt, ".githooks")):
        return False
    if git(root, "config", "--bool", "--get", "extensions.worktreeConfig").stdout.strip() != "true":
        if git(root, "config", "extensions.worktreeConfig", "true").returncode != 0:
            return False
    return git(wt, "config", "--worktree", "core.hooksPath", ".githooks").returncode == 0


def _take(cwd, agent, session, now=None, out=print):
    """(job id, None) or (None, "refused" | "empty")."""
    now = now or time.time()
    raw_session = session
    conv_id = os.environ.get("ANTIGRAVITY_CONVERSATION_ID")
    if agent == "gemini" and conv_id and counted(session) and session != conv_id and not session.endswith("-" + conv_id[:8]):
        session = f"{session}-{conv_id[:8]}"
    root = main_root(cwd)
    jobs, order = main_view(root)
    pace, _ = main_pace(root)
    with locked(state_path(cwd)) as st:
        held = [jid for jid, s in st["jobs"].items() if s.get("session") == session and s.get("state") in WORKING]
        if held:
            out(f"refused: this session ({session}) already holds {held[0]}: finish it (job.py done) first")
            return None, "refused"
        n = len(jobs_taken(st, session))
        if n >= MAX_JOBS:
            out(f"refused: this session ({session}) has done {n} jobs ({', '.join(jobs_taken(st, session))}): "
                f"tell William it's ready for a /clear (P27); if you didn't take them, the name was used before: pick a new one")
            return None, "refused"
        job, why = None, []
        sent = [jid for jid, info in st.get("launched", {}).items()          # P88: a job sent out now goes first
                if info.get("now") and info.get("agent") == agent and st["jobs"].get(jid, {}).get("state") not in TAKEN]
        if sent:
            job, _ = start_now_check(root, st, sent[0], agent, jobs, order)
        if not job:
            job, why = takeable(root, st, agent, jobs, order, pace=pace, now=now)
        for w in why:
            out(f"passed over {w}")
            record_passed_over(st, w, now)
        if not job:
            out(f"nothing Ready for {agent}: say so and stop (the integrator is told)")
            return None, "empty"
        prev = st["jobs"].get(job["id"], {})
        base_ref = "main"
        stacked_on = ""
        bk = _bakeoff().building(st, job["id"])       # H483: a bake-off build starts from the bake-off's own main commit
        paired_turn = bk and bk.get("role") in ("challenge", "repair")
        if paired_turn:
            coder = bk["coder"]
            branch, wt = coder["branch"], coder["worktree"]
            if (not os.path.isdir(wt) or git(wt, "rev-parse", "HEAD").stdout.strip() != coder["commit"]
                    or git(wt, "branch", "--show-current").stdout.strip() != branch
                    or git(wt, "status", "--porcelain").stdout.strip()):
                out("refused: paired checkout changed since submission")
                return None, "refused"
        elif prev.get("state") == "returned":
            branch, wt = prev["branch"], prev.get("worktree") or worktree_for(root, job["id"])
            if not os.path.isdir(wt):
                os.makedirs(os.path.dirname(wt), exist_ok=True)
                r = git(root, "worktree", "add", wt, branch)
                if r.returncode:
                    out(f"refused: couldn't make the worktree: {r.stderr.strip()}")
                    return None, "refused"
        else:
            if pace_limit(pace) and not bk:
                base_ref, stack_why = _stacking_base(root, st, job, jobs)
                if base_ref is None:
                    out(f"refused: {job['id']}: {stack_why}")
                    return None, "refused"
                stacked_on = "" if base_ref == "main" else base_ref
            branch, wt = f"{agent}/{job['id'].lower()}-{job['slug']}", worktree_for(root, job["id"])
            if bk and bk["built"]:
                wt = f"{wt}-build{len(bk['built']) + 1}"     # the first build's worktree is still there
            os.makedirs(os.path.dirname(wt), exist_ok=True)
            start = bk["base"] if bk else base_ref
            # While a merge sits on local main ungated (integrate.py's paused state exists), start from the last pushed
            # main: the batch may still fail (H306, 2026-12-06). Otherwise local main: briefs the integrator or the
            # hopper just committed may not be pushed yet (H313, H324).
            if (base_ref == "main" and not bk and os.path.exists(os.path.join(common_dir(root), "napkin-integrate.json"))
                    and not git(root, "rev-parse", "--verify", "-q", "origin/main").returncode):
                start = "origin/main"
            r = git(root, "worktree", "add", "--no-track", wt, "-b", branch, start)
            if r.returncode:
                out(f"refused: couldn't make the worktree: {r.stderr.strip()}")
                return None, "refused"
        if base_ref != "main" and prev.get("state") != "returned":
            # Stacked on a done branch that may predate main's newest merges (H275, H282): bring main in now, so the
            # worker starts from both. On a conflict, start from the done branch alone and say so.
            m = git(wt, "-c", "core.hooksPath=.githooks", "merge", "-q", "--no-edit", "main")
            if m.returncode:
                git(wt, "merge", "--abort")
                # H380: main's briefs and files must always be there, so start again from main alone.
                git(root, "worktree", "remove", "--force", wt)
                git(root, "branch", "-D", branch)
                r = git(root, "worktree", "add", "--no-track", wt, "-b", branch, "main")
                if r.returncode:
                    out(f"refused: couldn't make the worktree: {r.stderr.strip()}")
                    return None, "refused"
                base_ref = "main"
                out(f"note: {stacked_on} conflicts with main, so this job starts from main alone")
        if not bk and prev.get("state") != "returned":
            raw = next((x for x in jobs if x["id"] == job["id"]), {})
            sync_to_dependencies(root, wt, raw.get("waits", ""), out)
        wt = os.path.realpath(wt)
        configure_worktree_hooks(root, wt)
        leftover_files, ahead_commits = worktree_leftovers(wt) if prev.get("state") == "returned" else ([], [])
        os.makedirs(os.path.join(wt, "scratch"), exist_ok=True)     # where the job's logs go (P25); git ignores it
        brief = os.path.join(wt, handoff.FOLDER, job["name"])
        src_brief = os.path.join(root, handoff.FOLDER, job["name"])
        if not os.path.isfile(brief) and os.path.isfile(src_brief):
            # Stacked on a done branch or origin/main that predates the brief (H211, H379): bring main's brief in.
            os.makedirs(os.path.dirname(brief), exist_ok=True)
            shutil.copyfile(src_brief, brief)
        try:
            import launch
            default_space = launch.space_of(agent)
        except Exception:
            default_space = f"{agent}-coder"
        space = os.environ.get("NAPKIN_SPACE") or default_space
        entry = {**{k: prev[k] for k in ("notes", "return_notes", "returned", "base", "windows", "resume_cmd",
                   "return_count", "question_count") if k in prev},
                 "state": "in progress", "agent": agent, "session": session, "branch": branch,
                 "worktree": wt, "handoff": job["name"], "space": space, "taken": now, "beat": now,
                 "attempt": prev.get("attempt", 0) + 1}
        if not prev:
            entry.update(return_count=0, question_count=0)
        if base_ref != "main":
            entry["base"] = base_ref
        launched_info = st.get("launched", {}).pop(job["id"], None) or {}
        entry["routed"] = launched_info.get("routed") or prev.get("routed") or "rule"
        if launched_info.get("window") and launched_info["window"] not in entry.get("windows", []):
            entry.setdefault("windows", []).append(launched_info["window"])
        for hw in list(st.get("hand_launched") or []):     # H529: a hand launch's window goes onto the job taken
            if hw.get("name") in (session, raw_session):
                st["hand_launched"].remove(hw)
                if hw not in entry.get("windows", []):
                    entry.setdefault("windows", []).append(hw)
        st["jobs"][job["id"]] = entry
        answers = prev.get("answers", []) if prev.get("state") == "returned" else []
        st.get("waiting_workers", {}).pop(session, None)
        if raw_session != session:
            st.get("waiting_workers", {}).pop(raw_session, None)
        event(st, "taken", job["id"], f"{agent} ({session}) took {job['id']}", now)
        if counted(session):
            mine = st.setdefault("sessions", {}).setdefault(session, [])
            if job["id"] not in mine:          # a returned job resumed by the same session counts once
                mine.append(job["id"])
            n = len(mine)
    out(f"cd {shlex.quote(wt)}")   # first, so the shell starts where the job lives (H262 made its scratch elsewhere)
    out(f"took {job['id']} ({'resumed, returned' if prev.get('state') == 'returned' else 'new'}): branch {branch}, "
        f"worktree {wt}")
    if prev.get("notes"):
        out(f"the integrator's notes: {prev['notes']}")
    out(f"work in {wt}; run tests and other long commands through `python3 tools/job.py run -- <command>` (in the background: it stops a hung one after 10 min and wakes you; deal with it yourself); when it's done, "
        f"`python3 tools/SUBMIT_JOB.py`\n")
    if counted(session):
        out(f"job {n} of {MAX_JOBS} for this session (P27)")
    print_worktree_leftovers(leftover_files, ahead_commits, out)
    brief_text = open(brief, encoding="utf-8").read()
    if paired_turn and bk["role"] == "challenge":
        out(git(wt, "show", f"{bk['base']}:{handoff.FOLDER}/{job['name']}").stdout)
    else:
        out(brief_text)
    # Jobs the brief names that aren't on main yet, so nobody builds on a file that isn't there (H281's feedback).
    with state_read(state_path(root), readonly=True) as now_st:
        named = sorted(set(re.findall(r"\bH\d{3}\b", brief_text)) - {job["id"]})
        pending = [(h, now_st["jobs"][h].get("state")) for h in named
                   if now_st["jobs"].get(h, {}).get("state") not in (None, "merged")]
    if pending:
        archive_r = git(root, "show", f"main:{handoff.ARCHIVE}")
        archive_text = archive_r.stdout if archive_r.returncode == 0 else ""
        pending = [
            (h, state) for h, state in pending
            if not re.search(rf"^### {re.escape(h)}\b", archive_text, re.M)
            and not git(root, "log", "main", "--merges", "-E", "--grep",
                        rf"(^|[^0-9]){re.escape(h)}([^0-9]|$)", "--format=%H", "-n", "1").stdout.strip()
        ]
    for h, state in pending:
        out(f"note: {h}, named in this brief, isn't merged yet ({state}): what it adds isn't on main"
            + (f"; your branch starts from {base_ref}" if base_ref != "main" else ""))
    print_reach_throughs(wt, job.get("touches") or {}, out)
    print_origin_request(brief_text, out)
    if _is_digest(job["name"]):
        print_digest_mismatches(brief_text, out)
    print_answers(answers, out)
    if paired_turn:
        _bakeoff().instructions(bk, out)
    record_usage(root, "take", job["id"], agent=agent, session=session, quiet=True)
    return job["id"], None


def take_wait(cwd, agent, session, wait=None, poll=None, out=print, sleep=time.sleep, clock=time.time):
    """take, looking again every poll seconds while nothing is Ready, for up to wait seconds (P27). Holds no job
    while it looks, so nothing beats or goes stale. Returns the job's id, or None (refused, or timed out)."""
    wait = WORKER_WAIT if wait is None else wait
    poll = WATCH_POLL if poll is None else poll
    start, quiet, registered = clock(), [], False
    try:
        while True:
            said = []
            jid, why = _take(cwd, agent, session, out=out if not quiet else said.append)
            if jid or why == "refused":
                if jid:
                    registered = False         # _take already popped this session under its lock
                for line in said:              # a later look says only what came of it, not "nothing Ready"
                    out(line)
                return jid
            if not quiet:
                out(f"waiting up to {wait // 60} min for a job (looking every {poll} s)")
                sys.stdout.flush()
                quiet.append(1)
            if clock() - start + poll > wait:
                out(f"nothing came in {wait // 60} min: stopping. Tell William the queue is empty for {agent}.")
                return None
            if not registered:
                with locked(state_path(cwd)) as st:
                    st["waiting_workers"][session] = {"agent": agent, "since": start}
                registered = True
            sleep(poll)
    finally:
        if registered:
            with locked(state_path(cwd)) as st:
                st.get("waiting_workers", {}).pop(session, None)


def find_job(st, cwd, jid=None):
    if jid:
        return jid if jid in st["jobs"] else None
    top = toplevel(cwd)
    branch = git(cwd, "branch", "--show-current").stdout.strip()
    for k, j in st["jobs"].items():
        if j.get("state") in ACTIVE and (j.get("worktree") == top or j.get("branch") == branch):
            return k
    return None


def with_job(cwd, jid, out, fn):
    """Run fn(st, id, job) on this worktree's job, under the lock; every such command is a beat."""
    with locked(state_path(cwd)) as st:
        k = find_job(st, cwd, jid)
        if not k:
            out("no job of yours here: run this in your job's worktree (or take one: job.py take)")
            return None
        return fn(st, k, st["jobs"][k])


def beat(cwd, jid=None, now=None, out=print):
    now = now or time.time()

    def go(st, k, j):
        if j.get("state") == "waiting":
            j["state"] = "in progress"
            out(f"{k}: back from waiting")
        j["beat"] = now
        j.pop("quota_wait", None)
        out(f"{k}: beat; deadline {hhmm(now + DEADLINE)}")
        return k
    return with_job(cwd, jid, out, go)


def absolute_log_file(cwd, cmd):
    """Godot's --log-file made absolute: Godot segfaults at start on a relative one (RotatedFileLogger, after --path
    changes its folder) and leaves a crash dialog open (H290, 2026-12-04)."""
    cmd = list(cmd)
    for i, a in enumerate(cmd):
        if a == "--log-file" and i + 1 < len(cmd) and not os.path.isabs(cmd[i + 1]):
            cmd[i + 1] = os.path.abspath(os.path.join(cwd, cmd[i + 1]))
        elif a.startswith("--log-file=") and not os.path.isabs(a[11:]):
            cmd[i] = "--log-file=" + os.path.abspath(os.path.join(cwd, a[11:]))
    return cmd


GATE_WAIT = 20 * 60         # a full test run waits at most this long for a running merge gate (tunable)
FULL_TEST = re.compile(r"fulltest\.sh|TEST_YOUR_CODE_THOROUGHLY")


def gate_running(cwd):
    """The merge gate's pid (tools/gate.sh writes it to the git common dir while it runs), or None."""
    r = git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    try:
        pid = int(open(os.path.join(r.stdout.strip(), "napkin-gate-running")).read().strip())
    except (OSError, ValueError):
        return None
    return pid if _pid_alive(pid) else None


def wait_for_gate(cwd, cmd, out=print, sleep=time.sleep, limit=None):
    """H501: a coder's full test run waits while the merge gate runs (chosen over lower priority: nice doesn't help
    FreeCAD's memory or the Godot windows, and the gate is what everyone is waiting for)."""
    if not FULL_TEST.search(" ".join(cmd)):
        return
    limit, waited = limit or GATE_WAIT, 0
    while gate_running(cwd) and waited < limit:
        if waited == 0:
            out("run: the merge gate is running; this full test run waits for it (at most "
                f"{limit // 60} min) so the gate gets the machine to itself")
        sleep(5)
        waited += 5


def run(cwd, cmd, limit=None, out=print):
    """Run cmd in its own process group; past limit (HUNG_AFTER) stop the group: the worker is woken either way."""
    from load_slack import sample

    cmd = absolute_log_file(cwd, cmd)
    wait_for_gate(cwd, cmd, out)
    limit = limit or HUNG_AFTER
    load, slack = sample()
    if slack > 1:
        print(f"run: busy machine (load_1m={load:.2f}, {os.cpu_count() or 1} cores). Timings may be slow. "
              f"The {limit} s watchdog stays fixed.", file=sys.stderr)
    quiet = lambda s: None
    beat(cwd, None, out=quiet)
    try:
        p = subprocess.Popen(cmd, start_new_session=True)
    except OSError as e:
        out(f"run: can't start {cmd[0]}: {e}")
        return 127
    try:
        started = time.monotonic()
        while True:
            left = limit - (time.monotonic() - started)
            if left <= 0:
                raise subprocess.TimeoutExpired(cmd, limit)
            try:
                rc = p.wait(timeout=min(QUIET_NOTE, left))
                break
            except subprocess.TimeoutExpired:
                if time.monotonic() - started >= limit:
                    raise
                note = running_note({"worktree": toplevel(cwd)})
                elapsed = int(time.monotonic() - started)
                load, _ = sample()
                out(f"still running after {elapsed // 60} min{note or ''} (load_1m={load:.2f}, "
                    f"{limit - elapsed} s until the {limit} s limit)")
    except subprocess.TimeoutExpired:
        for sig, grace in ((signal.SIGTERM, 5), (signal.SIGKILL, 5)):
            try:
                os.killpg(p.pid, sig)
            except ProcessLookupError:
                break
            try:
                p.wait(timeout=grace)
                break
            except subprocess.TimeoutExpired:
                continue
        load, _ = sample()
        out(f"HUNG: `{' '.join(cmd)[:120]}` ran past {limit} s (load_1m={load:.2f}). Stopped the process group. "
            "Check its log and job.py check. For a longer run use job.py run --limit SECONDS -- <command>.")
        rc = 124
    beat(cwd, None, out=quiet)
    return rc


def check(cwd, jid=None, now=None, out=print):
    now = now or time.time()
    top = toplevel(cwd)
    procs = processes(top)
    hung = [p for p in procs if p[1] >= HUNG_AFTER]
    for pid, age, cmd in procs:
        out(f"{'HUNG? ' if age >= HUNG_AFTER else ''}pid {pid}, {age // 60} min {age % 60} s: {cmd[:140]}")
    if not procs:
        out("no processes running from this worktree")
    if hung:
        out(f"{len(hung)} process(es) older than {HUNG_AFTER // 60} min: look at them (kill what's stuck: kill <pid>)")
    beat(cwd, jid, now, out)
    return hung


def print_answers(answers, out):
    for answer in answers:
        out(f"answer from {answer['from']}: {answer['text']}")


def has_pending_question(job):
    return bool(job.get("question_pending")) or job.get("state") == "waiting"


def clear_question(job):
    for key in ("question_pending", "question", "question_kind", "since"):
        job.pop(key, None)


def who_is_asked(job):
    return "the integrator (scope)" if job.get("question_kind") == "scope" else "William"


def waiting_line(jid, job):
    return f"waiting: {jid} asks {who_is_asked(job)}: {job.get('question', '')}"


def wait(cwd, question, jid=None, now=None, out=print, *, scope=False, wait=None, poll=None,
         sleep=time.sleep, clock=time.time):
    wait = WORKER_WAIT if wait is None else wait
    poll = WATCH_POLL if poll is None else poll
    start = clock() if now is None else now
    deadline = clock() + wait
    kind = "scope" if scope else "behaviour"

    def register(st, k, j):
        if j.get("state") not in WORKING:
            out(f"refused: {k} is {j.get('state')}")
            return None
        answers = j.pop("answers", [])
        if answers:
            return k, j["taken"], j.get("session"), j.get("since"), answers
        same_question = has_pending_question(j) and (j.get("question"), j.get("question_kind", "behaviour")) == (question, kind)
        if same_question:
            if j.get("state") != "waiting":
                j.update(state="waiting", beat=start)
        else:
            j.pop("withdrawn", None)
            j.update(state="waiting", question=question, question_kind=kind, question_pending=True, since=start, beat=start)
            event(st, "waiting", k, question, start)
        out(waiting_line(k, j))
        return k, j["taken"], j.get("session"), j.get("since"), []

    registered = with_job(cwd, jid, out, register)
    if registered is None:
        return False
    k, taken, session, since, answers = registered
    if answers:
        print_answers(answers, out)
        return True
    sys.stdout.flush()

    path = state_path(cwd)
    while True:
        left = deadline - clock()
        if left > 0:
            sleep(min(poll, left))
        with locked(path) as st:
            j = st["jobs"].get(k, {})
            if (j.get("taken"), j.get("session"), j.get("since")) != (taken, session, since):
                out(f"{k}: this wait has ended")
                return False
            answers = j.pop("answers", [])
            if not answers and not has_pending_question(j):
                out(f"{k}: this wait has ended")
                return False
        if answers:
            print_answers(answers, out)
            return True
        if clock() >= deadline:
            out("no answer yet: run job.py wait again to keep waiting")
            return False


def withdraw(cwd, jid=None, now=None, out=print):
    """H445: the coder takes back their own open question (found a way inside Touches): the job goes back to in
    progress, its wait ends, and the queue says it was withdrawn until the coder asks again or the job leaves."""
    now = time.time() if now is None else now

    def go(st, k, j):
        if j.get("state") not in WORKING or not has_pending_question(j):
            out(f"refused: {k} has no open question to withdraw")
            return None
        q, kind = j.get("question", ""), j.get("question_kind", "behaviour")
        clear_question(j)
        j.update(state="in progress", beat=now, withdrawn={"question": q, "kind": kind, "at": now})
        event(st, "withdrawn", k, q, now)
        out(f"{k}: withdrew your question to {'the integrator (scope)' if kind == 'scope' else 'William'}: {q}")
        return k
    return with_job(cwd, jid, out, go) is not None


def withdrawn_note(job):
    w = job.get("withdrawn")
    if not w:
        return ""
    who = "scope " if w.get("kind") == "scope" else ""
    return f" (withdrew its {who}question at {hhmm(w.get('at'))}: {w.get('question', '')})"


def answer(cwd, jid, text, source="integrator", now=None, out=print):
    import integrator
    now = time.time() if now is None else now
    with locked(state_path(cwd)) as st:
        j = st["jobs"].get(jid)
        if j is None:
            out(f"refused: {jid} isn't in the queue")
            return False
        state = j.get("state")
        if state not in WORKING or (not has_pending_question(j) and not j.get("answers")):
            out(f"refused: {jid} is {state}, not waiting for an answer")
            return False
        who = "William" if source == "william" else "integrator"
        j.setdefault("answers", []).append({"from": who, "text": text})
        j.pop("question_pending", None)
        j.update(state="in progress", beat=now)
        bump_job_count(st, jid, "question_count", "answered")
        event(st, "answered", jid, text, now)
        integrator.touch(integrator.lock_path(cwd), now=now)
    out(f"{jid}: answer from {who} recorded")
    record_journal(main_root(cwd), f"answered {jid} ({who}): {text[:100]}")
    return True


PROGRESS_PREFIXES = ("gate: ", "quick: ", "full: ")


def stream_command(cmd, cwd, out=print):
    """Run cmd with stderr merged into stdout, relaying progress lines live and returning (rc, full output)."""
    lines, last = [], [time.time()]
    done = threading.Event()

    def quiet_note():            # H476: a minute without output: say which test is running and for how long
        while not done.wait(QUIET_NOTE):
            if time.time() - last[0] >= QUIET_NOTE:
                text = f"quiet for {int(time.time() - last[0]) // 60} min{running_note({'worktree': cwd}) or ''}"
                print(text, flush=True) if out is print else out(text)
    with subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1) as p:
        threading.Thread(target=quiet_note, daemon=True).start()
        for line in p.stdout:
            last[0] = time.time()
            lines.append(line)
            if line.startswith(PROGRESS_PREFIXES):
                text = line.rstrip("\r\n")
                if out is print:
                    print(text, flush=True)
                else:
                    out(text)
        rc = p.wait()
        done.set()
    return rc, "".join(lines)


def run_quick(top, out=print):
    rc, output = stream_command(QUICKTEST, top, out=out)
    return rc == 0, output.strip().split("\n")[-1:]


def _needed_test_scope(top):
    script = os.path.join(top, "tools", "test_scope.py")
    if os.path.isfile(script):
        r = subprocess.run([sys.executable, script], cwd=top, capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.splitlines()[0].strip()
        return "full"
    try:
        import test_scope
    except ImportError:
        return "full"
    return test_scope.classify(top)[0]


def record_test(cwd, ok=True, jid=None, commit=None, clean=None, scope=None, out=print):
    """Record a quick-test result (commit, clean, ok, scope, at) for the current job worktree, if any."""
    top = toplevel(cwd)
    head = commit or git(top, "rev-parse", "HEAD").stdout.strip()
    if clean is None:
        clean = not git(top, "status", "--porcelain").stdout.strip()
    if scope is None:
        scope = _needed_test_scope(top)
    now = time.time()

    def go(st, k, j):
        j["test"] = {"commit": head, "clean": bool(clean), "ok": bool(ok), "scope": scope, "at": now}
        j["beat"] = now
        return k
    return with_job(cwd, jid, lambda _s: None, go)


def test(cwd, jid=None, out=print):
    top = toplevel(cwd)
    if beat(cwd, jid, out=lambda s: None) is None:
        out("no job of yours here")
        return None
    head = git(top, "rev-parse", "HEAD").stdout.strip()
    clean = not git(top, "status", "--porcelain").stdout.strip()
    ok, tail = run_quick(top, out=out)
    record_test(cwd, ok=ok, jid=jid, commit=head, clean=clean, out=out)
    out(("quick test passed" if ok else "QUICK TEST FAILED") + f" on {head[:7]}{'' if clean else ' (uncommitted changes)'}: "
        + " ".join(tail))
    return ok


def quick_pass_covers(top, recorded, head, out):
    if not (recorded.get("clean") and recorded.get("ok")):
        return False
    needed_scope = _needed_test_scope(top)
    recorded_scope = recorded.get("scope", "full")
    if needed_scope == "full" and recorded_scope != "full":
        return False
    passed = recorded.get("commit")
    if passed == head:
        return True
    if not passed or git(top, "merge-base", "--is-ancestor", passed, head).returncode:
        return False

    # Compare every commit with its parents, so a revert or merge cannot hide a code change.
    changes = subprocess.run(["git", "log", "--format=", "-m", "--root", "--no-renames", "--name-only", "-z",
                              f"{passed}..{head}", "--"], cwd=top, capture_output=True)
    folder = os.fsencode(handoff.FOLDER + "/")
    if changes.returncode or any(not path.startswith(folder)
                                 for path in changes.stdout.split(b"\0") if path):
        return False
    out(f"reused the quick-test pass from {passed[:7]} for {head[:7]} after checking the handoff")
    return True


FEEDBACK_FILE = "docs/worker-feedback.md"
FEEDBACK_HEADER = (
    "# Worker feedback\n\n"
    "<!-- Recorded by tools/SUBMIT_JOB.py (job.py done). Kept here in full; unread entries appear in the integrator brief. -->\n"
)
FEEDBACK_Q1 = "How was working on this job in our code base?"
FEEDBACK_Q1_RESUBMIT = "How was the review round: were the return notes clear, and what would have avoided the return?"
FEEDBACK_Q2 = "Any improvements you can think of?"


def _path_in(path, wt):
    if not path or not wt:
        return False
    p = os.path.realpath(path)
    return p == wt or p.startswith(wt + os.sep)


def _parse_ts(val):
    if isinstance(val, (int, float)):
        return float(val)
    if not isinstance(val, str) or not val.strip():
        return None
    try:
        return datetime.datetime.fromisoformat(val.strip().replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _extract_agy_tool_strings(row):
    parts = []
    for tc in row.get("tool_calls") or []:
        if not isinstance(tc, dict):
            continue
        args = tc.get("args")
        if isinstance(args, dict):
            parts.extend(v for v in args.values() if isinstance(v, str))
        elif args is not None:
            parts.append(str(args))
    return " ".join(parts)


def _find_gemini_conv(wt, taken=None, session=None, agy_brain=None, exclude=()):
    brain = os.path.expanduser(agy_brain) if agy_brain else os.environ.get(
        "AGY_BRAIN_DIR", os.path.expanduser("~/.gemini/antigravity-cli/brain")
    )
    env_conv = os.environ.get("ANTIGRAVITY_CONVERSATION_ID") if agy_brain is None else None
    candidates = []
    if brain and os.path.isdir(brain):
        try:
            entries = os.listdir(brain)
        except OSError:
            entries = []
        for entry in entries:
            tpath = os.path.join(brain, entry, ".system_generated", "logs", "transcript.jsonl")
            try:
                mt = os.stat(tpath).st_mtime
            except OSError:
                continue
            if taken is not None and mt < taken - 60:
                continue
            candidates.append((mt, entry, tpath))
        candidates.sort(key=lambda x: x[0], reverse=True)
    matched = []
    for _, conv_id, tpath in candidates:
        is_int = False
        touches_wt = False
        try:
            with open(tpath, encoding="utf-8", errors="replace") as f:
                for line in f:
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(row, dict):
                        continue
                    rtype = row.get("type")
                    if rtype == "USER_INPUT":
                        content = str(row.get("content") or "")
                        if "you are the integrator" in content.lower():
                            is_int = True
                        if wt and wt in content:
                            touches_wt = True
                    elif rtype == "PLANNER_RESPONSE":
                        tstr = _extract_agy_tool_strings(row)
                        if "integrator.py take" in tstr or "--role integrator" in tstr:
                            is_int = True
                        if wt and wt in tstr:
                            touches_wt = True
        except OSError:
            continue
        if not is_int and touches_wt and conv_id not in exclude:
            matched.append(conv_id)
    if env_conv in exclude:
        env_conv = None
    if env_conv and env_conv in matched:
        return env_conv
    if session and session in matched:
        return session
    if matched:
        return matched[0]
    return env_conv


def _find_claude_session(wt, taken=None, session=None, claude_dir=None, exclude=()):
    cdir = claude_dir if claude_dir is not None else os.environ.get("CLAUDE_USAGE_DIR", "/Users/Will/Sites/claude-usage")
    env_sid = os.environ.get("CLAUDE_CODE_SESSION_ID") if claude_dir is None else None
    env_sid = None if env_sid in exclude else env_sid
    spath = os.path.join(os.path.expanduser(cdir), "sessions.jsonl") if cdir else ""
    matched = []
    if spath and os.path.isfile(spath):
        try:
            with open(spath, encoding="utf-8", errors="replace") as f:
                for line in f:
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(row, dict):
                        continue
                    ts = _parse_ts(row.get("ts"))
                    if taken is not None and ts is not None and ts < taken - 60:
                        continue
                    if _path_in(row.get("cwd"), wt) and row.get("session_id") and row["session_id"] not in exclude:
                        matched.append((ts or 0.0, row["session_id"]))
        except OSError:
            pass
    if matched:
        matched.sort(key=lambda x: x[0])
        sids = [sid for _, sid in matched]
        if env_sid and env_sid in sids:
            return env_sid
        return sids[-1]
    return env_sid


def _find_codex_session(wt, taken=None, session=None, codex_dir=None, exclude=()):
    cdir = codex_dir if codex_dir is not None else os.environ.get("CODEX_SESSIONS_DIR", os.path.expanduser("~/.codex/sessions"))
    env_sid = (os.environ.get("CODEX_SESSION_ID") or os.environ.get("CODEX_THREAD_ID")) if codex_dir is None else None
    env_sid = None if env_sid in exclude else env_sid
    files = []
    if cdir and os.path.isdir(os.path.expanduser(cdir)):
        pattern = os.path.join(os.path.expanduser(cdir), "**", "rollout-*.jsonl")
        for path in glob.iglob(pattern, recursive=True):
            try:
                mt = os.stat(path).st_mtime
            except OSError:
                continue
            if taken is not None and mt < taken - 60:
                continue
            files.append((mt, path))
        files.sort(key=lambda x: x[0], reverse=True)
    cwd_matches, text_matches = [], []
    for _, path in files:
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                first = f.readline()
                meta = json.loads(first)
                if not isinstance(meta, dict) or meta.get("type") != "session_meta":
                    continue
                payload = meta.get("payload") or {}
                sid = payload.get("id")
                if not sid or sid in exclude:
                    continue
                if _path_in(payload.get("cwd"), wt):
                    cwd_matches.append(sid)
                    continue
                if wt and wt in f.read():
                    text_matches.append(sid)
        except (OSError, ValueError):
            continue
    matches = cwd_matches or text_matches
    if matches:
        if session and session in matches:
            return session
        if env_sid and env_sid in matches:
            return env_sid
        return matches[0]
    return env_sid


def find_resume_command(agent, worktree, taken=None, session=None, claude_dir=None, agy_brain=None, codex_dir=None,
                        exclude=()):
    """Find the session's resume command from the agent's transcript/rollout matching `worktree` (H207). Sessions in
    `exclude` are never chosen: the integrator relaunching a job passes its own, since looking inside the job's
    worktree logs the integrator's session there too."""
    wt = os.path.realpath(worktree) if worktree else None
    if agent == "gemini":
        cid = _find_gemini_conv(wt, taken=taken, session=session, agy_brain=agy_brain, exclude=exclude)
        return f"agy --conversation {cid}" if cid else None
    if agent == "claude":
        sid = _find_claude_session(wt, taken=taken, session=session, claude_dir=claude_dir, exclude=exclude)
        return f"claude --resume {sid}" if sid else None
    if agent == "codex":
        sid = _find_codex_session(wt, taken=taken, session=session, codex_dir=codex_dir, exclude=exclude)
        return f"codex resume {sid}" if sid else None
    return None


def parse_feedback_entries(text):
    """Parse docs/worker-feedback.md into [(heading_key, [lines])]."""
    entries, cur_key, cur_lines = [], None, []
    for line in text.splitlines():
        if line.startswith("### "):
            if cur_key is not None:
                entries.append((cur_key, cur_lines))
            cur_key = line[4:].strip()
            cur_lines = []
        elif cur_key is not None:
            cur_lines.append(line)
    if cur_key is not None:
        entries.append((cur_key, cur_lines))
    return entries


def record_feedback(top, jid, agent, session, resubmit, feedback, improvements, now=None):
    """Append one dated entry to docs/worker-feedback.md and commit it on the job's branch (H207)."""
    fb_path = os.path.join(top, FEEDBACK_FILE)
    os.makedirs(os.path.dirname(fb_path), exist_ok=True)
    if not os.path.isfile(fb_path):
        with open(fb_path, "w", encoding="utf-8") as f:
            f.write(FEEDBACK_HEADER)
    stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(now or time.time()))
    kind = "resubmit" if resubmit else "first submit"
    q1 = FEEDBACK_Q1_RESUBMIT if resubmit else FEEDBACK_Q1
    entry = (
        f"\n### {stamp} — {jid} ({agent or '?'}, {session or '?'}, {kind})\n"
        f"- **{q1}** {' '.join(feedback.split())}\n"
        f"- **{FEEDBACK_Q2}** {' '.join(improvements.split())}\n"
    )
    with open(fb_path, "a", encoding="utf-8") as f:
        f.write(entry)
    git(top, "add", FEEDBACK_FILE)
    r = git(top, "-c", "core.hooksPath=.githooks", "commit", "-m", f"{jid}: record worker feedback")
    return r.returncode == 0


FEEDBACK_DIGEST_AT = 30  # tunable: Unread worker feedback entries that queue a digest job (P93, P108: William, 2026-12-13, 30, was 10)
FEEDBACK_QUIET_MINUTES = 30  # tunable: Minutes of quiet after William's last unread feedback bundle before queueing a digest job (P93)
FEEDBACK_DIGEST_SLUG = "feedback-digest"    # H0NN-feedback-digest.md: how a digest job is told apart
FEEDBACK_KEY_PREFIX = "- entry: "           # one line per listed entry in a digest brief; read back at merge
MISMATCH_FILE = "~/Library/Application Support/Godot/app_userdata/Napkin/mismatches.jsonl"
MISMATCH_KEY_PREFIX = "mismatch:"


def _read_feedback_text(root):
    r = git(root, "show", f"main:{FEEDBACK_FILE}")
    text = r.stdout if r.returncode == 0 else ""
    if not text:
        local = os.path.join(root, FEEDBACK_FILE)
        if os.path.isfile(local):
            text = open(local, encoding="utf-8").read()
    return text


def unread_feedback(root, read_keys):
    """[(key, lines)] of the feedback entries not yet marked read, deduplicated by key."""
    seen, out = set(read_keys), []
    for k, lines in parse_feedback_entries(_read_feedback_text(root)):
        if k not in seen:
            seen.add(k)
            out.append((k, lines))
    return out


def read_mismatches():
    """Yield (key, kind, JSON line), ignoring incomplete appends and malformed records."""
    try:
        with open(os.path.expanduser(MISMATCH_FILE), "rb") as f:
            for raw in f:
                if not raw.endswith(b"\n"):
                    break
                try:
                    line = raw.decode("utf-8").rstrip("\r\n")
                    row = json.loads(line)
                    kind = row["action"]["kind"]
                except (ValueError, KeyError, TypeError):
                    continue
                if isinstance(kind, str) and re.fullmatch(r"[a-z_]+", kind):
                    key = MISMATCH_KEY_PREFIX + hashlib.sha256(raw).hexdigest()
                    yield key, kind, line
    except OSError:
        return


def group_mismatches(entries):
    groups = {}
    for key, kind, line in entries:
        groups.setdefault(kind, []).append((key, line))
    return sorted(groups.items())


def print_digest_mismatches(brief, out):
    keys = {key for key in digest_keys(brief) if key.startswith(MISMATCH_KEY_PREFIX)}
    if not keys:
        return
    groups = group_mismatches(entry for entry in read_mismatches() if entry[0] in keys)
    for kind, rows in groups:
        out(f"\nPrediction mismatches — {kind}")
        for _, line in rows:
            out(line)
    missing = len(keys) - sum(len(rows) for _, rows in groups)
    if missing:
        out(f"{missing} listed mismatch records are missing from {MISMATCH_FILE}")


def mismatch_summary(line):
    """H476: one line for a mismatch record: action kind, worst bound difference against the tolerance, app commit."""
    row = json.loads(line)
    worst = None
    try:
        pairs = zip(row["predicted"]["bounds_mm"], row["freecad"]["bounds_mm"])
        worst = max(abs(float(a) - float(b)) for a, b in pairs)
    except (KeyError, TypeError, ValueError):
        pass
    diff = f"worst bound difference {worst:.3g} mm" if worst is not None else "; ".join(map(str, row.get("differences") or [])) or "no bounds"
    tolerance = row.get("tolerance_mm")
    if isinstance(tolerance, (int, float)):
        diff += f" (tolerance {tolerance:g} mm)"
    return f"{row['action']['kind']}: {diff}; app {row.get('app_commit', '?')}"


def mismatches(cwd, out=print, raw=False):
    with state_read(state_path(cwd), readonly=True) as st:
        seen = set(st.get("feedback_read", []))
    for key, _, line in read_mismatches():
        if key not in seen:
            out(line if raw else mismatch_summary(line))
    return 0


BUNDLE_KEY_PREFIX = "- bundle: "


def _william_feedback_dir(feedback_dir=None):
    if feedback_dir:
        return feedback_dir
    return os.environ.get("NAPKIN_FEEDBACK_DIR", os.path.expanduser("~/Documents/Napkin/Feedback"))


def unread_william_bundles(feedback_dir=None):
    root = _william_feedback_dir(feedback_dir)
    if not os.path.isdir(root):
        return []
    out = []
    for name in sorted(os.listdir(root), reverse=True):
        p = os.path.join(root, name)
        if not os.path.isdir(p) or os.path.exists(os.path.join(p, "read")):
            continue
        if any(os.path.exists(os.path.join(p, f)) for f in ("note.txt", "state.json", "input.json")):
            out.append(name)
    return out


FEEDBACK_ANSWER_CHARS = 300


def _feedback_answers(key, answers):
    """An entry's two answers, indented under its `- entry:` line and cut to about 300 characters each (H422)."""
    lines = [l.strip() for l in answers.get(key, ()) if l.strip().startswith("- **")]
    cut = [l if len(l) <= FEEDBACK_ANSWER_CHARS else l[:FEEDBACK_ANSWER_CHARS].rstrip() + "…" for l in lines]
    return "".join("\n  " + l for l in cut)


def _bundle_references(root, bundle_names):
    """For each unread bundle id, return sorted brief/To-do IDs (H*, T*, Q*) that already quote it."""
    if not bundle_names:
        return {}
    docs = []
    handoff_dir = os.path.join(root, handoff.FOLDER)
    if os.path.isdir(handoff_dir):
        for fn in sorted(os.listdir(handoff_dir)):
            if fn.endswith(".md") and not _is_digest(fn):
                docs.append((fn[:-3].split("-", 1)[0], os.path.join(handoff_dir, fn)))
    for sub in ("work", "questions"):
        folder = os.path.join(root, "03_Past_Decisions", sub)
        if os.path.isdir(folder):
            for fn in sorted(os.listdir(folder)):
                if fn.endswith(".md"):
                    docs.append((fn[:-3], os.path.join(folder, fn)))
    texts = []
    for doc_id, path in docs:
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                texts.append((doc_id, f.read()))
        except OSError:
            continue
    refs = {}
    for name in bundle_names:
        parts = name.split()
        time_pat = re.compile(rf"\b{re.escape(parts[1])}\b") if len(parts) == 2 else None
        found = []
        for doc_id, body in texts:
            if name in body or (time_pat is not None and parts[0] in body and time_pat.search(body)):
                if doc_id not in found:
                    found.append(doc_id)
        if found:
            refs[name] = found
    return refs


def _feedback_closed_commits(root, keys):
    """For each feedback entry key, return merged commit shas on main/HEAD that name its job ID (not its own commits)."""
    if not keys or not root:
        return {}
    ref = "main" if git(root, "rev-parse", "--verify", "main").returncode == 0 else "HEAD"
    r = git(root, "log", ref, "-n", "200", "--format=%h%x09%s")
    if r.returncode != 0:
        return {}
    commits = [line.split("\t", 1) for line in r.stdout.splitlines() if "\t" in line]
    closed = {}
    for key in keys:
        m = re.search(r"\b(H\d+)\b", key)
        if not m:
            continue
        hid = m.group(1)
        pat = re.compile(rf"\b{re.escape(hid)}\b")
        found = []
        for sha, subj in commits:
            if (subj.startswith("Merge ") or subj.startswith("Record job metrics:")
                    or "worker feedback digest job" in subj
                    or subj.startswith(f"{hid}:") or subj.startswith(f"{hid} ")):
                continue
            if pat.search(subj):
                found.append(sha)
        if found:
            closed[key] = found
    return closed


def digest_brief(jid, keys, date, mismatch_groups=(), bundle_names=(), answers=None, root=None):
    """The handoff entry for a digest job over these feedback and mismatch entry keys (P93). `answers` maps a key to
    its entry's lines, written under the key so the worker needn't open the feedback file."""
    answers = answers or {}
    root = root or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    closed = _feedback_closed_commits(root, keys)
    listed = "\n".join(
        FEEDBACK_KEY_PREFIX + k + (f" (closed in {', '.join(closed[k])})" if k in closed else "")
        + _feedback_answers(k, answers)
        for k in keys
    )
    count = len(keys) + sum(len(rows) for _, rows in mismatch_groups)
    next_step = 6
    extra_requests = ""
    if mismatch_groups:
        for kind, rows in mismatch_groups:
            listed += f"\n\nPrediction mismatches — {kind}\n"
            listed += "\n".join(FEEDBACK_KEY_PREFIX + key for key, _ in rows)
        extra_requests += (
            f"{next_step}. Read the local mismatch records printed with this brief when claiming the job "
            "(also available with `python3 tools/job.py mismatches`). "
            "For each action kind, identify a prediction still wrong on main or cite the fix. "
            "Keep model paths and raw records in the local log.\n"
        )
        next_step += 1
    if bundle_names:
        refs = _bundle_references(root, bundle_names)
        listed += "\n\nWilliam's feedback\n"
        listed += "\n".join(
            BUNDLE_KEY_PREFIX + name + (f" (quoted in {', '.join(refs[name])})" if name in refs else "")
            for name in bundle_names
        )
        extra_requests += (
            f"{next_step}. Read each listed William feedback bundle with "
            "`python3 tools/READ_WILLIAMS_FEEDBACK.py \"<name>\"`, reproduce it, and act on every one (P107: William's "
            "feedback becomes work, never a question whether to do it): make the P22 fix if it is one; else write a job "
            "brief for it (`docs/handoff/H-new-N-<slug>.md`, BOARD.md's template, ready to run; bundles about one thing "
            "share a brief); only where it is unclear what he wants, a To-do for him naming the one question "
            "(`python3 tools/RECORD_A_DECISION.py`). A question he asks in a bundle (\"why...?\") gets its answer in "
            "your response. List each bundle with what it became.\n"
        )
    return f"""### {jid} — Worker feedback digest: {count} entries

Author: hopper (generated by tools/job.py) | Date: {date} | Status: open | For: small

References: P93; G15 (workflow tools get no tests: use finds their bugs).

Today: workers answer two questions when they submit; the answers are in {FEEDBACK_FILE}. Turn the {count}
entries listed below into recommendations, so the process improves for everyone with as little friction as possible.

Reading path: the listed entries below carry their answers (cut to about {FEEDBACK_ANSWER_CHARS} characters; the full
entry is the `###` heading equal to its key in {FEEDBACK_FILE}), then only the files a recommendation names.

Touches: {FEEDBACK_FILE}

A small fix's own files are in scope without asking: name them under `Changed from the brief:` (P73).

Request:
1. Read the listed entries and group them by what they're about (briefs, tools, tests, the gate, the hopper, docs).
2. Check each point against main as it is now: already fixed, still true, or no longer applies. Say which, with
   the commit or file that shows it.
3. In your response, write each live one as a line `For the integrator: <what to change>; <who it helps>;
   <entries it comes from>`, most useful first.
4. A change that is a P22 small fix (nothing William would notice, ~30 lines, no protocol or saving) you may make
   on your branch and name in your response. Anything else stays a recommendation.
5. Don't mark entries read: the hopper does when this job merges.
{extra_requests}
Checks: none (G15).

Result line: how many entries you read, how many were already fixed, and how many recommendations you made.

Entries:
{listed}
"""


def digest_keys(text):
    return [
        l[len(FEEDBACK_KEY_PREFIX):].strip().partition(" (closed in ")[0]
        for l in text.split("\n")
        if l.startswith(FEEDBACK_KEY_PREFIX)
    ]


def digest_bundle_names(text):
    return [
        l[len(BUNDLE_KEY_PREFIX):].strip().partition(" (quoted in ")[0]
        for l in text.split("\n")
        if l.startswith(BUNDLE_KEY_PREFIX)
    ]


def _is_digest(name):
    return bool(name) and name.endswith(f"-{FEEDBACK_DIGEST_SLUG}.md")


def _merged_digest_text(root, jid, name):
    """A merged digest job's brief, from docs/handoff/ on main or, once archived, its section of the archive."""
    r = git(root, "show", f"main:{handoff.FOLDER}/{name}")
    if r.returncode == 0:
        return r.stdout
    chunks = re.split(r"(?m)^(?=### )", git(root, "show", f"main:{handoff.ARCHIVE}").stdout)
    return next((c for c in chunks if c.startswith(f"### {jid} ")), "")


def mark_digested_feedback(root, out=print):
    """Mark the entries listed by a merged digest job read: only those, not ones that arrived since (P93)."""
    with state_read(state_path(root), readonly=True) as st:
        todo = [(jid, j.get("handoff")) for jid, j in st["jobs"].items()
                if j.get("state") == "merged" and _is_digest(j.get("handoff")) and not j.get("digest_read")]
    for jid, name in todo:
        brief_text = _merged_digest_text(root, jid, name)
        keys = digest_keys(brief_text)
        bundles = digest_bundle_names(brief_text)
        if not keys and not bundles:
            continue
        fb_dir = _william_feedback_dir()
        for bname in bundles:
            bpath = os.path.join(fb_dir, bname)
            if os.path.isdir(bpath):
                marker = os.path.join(bpath, "read")
                if not os.path.exists(marker):
                    with open(marker, "w", encoding="utf-8") as mf:
                        mf.write("read\n")
        with locked(state_path(root)) as st:
            seen = st.setdefault("feedback_read", [])
            seen.extend(k for k in keys if k not in seen)
            st["jobs"][jid]["digest_read"] = True
        out(f"{jid} merged: marked its {len(keys)} feedback entries read")


def _bundle_time(fb_dir, name):
    """Timestamp of a William feedback bundle directory (from its YYYY-MM-DD HHMMSS name, else mtime)."""
    try:
        return time.mktime(time.strptime(name, "%Y-%m-%d %H%M%S"))
    except ValueError:
        return os.path.getmtime(os.path.join(fb_dir, name))


def queue_feedback_digest(root, now=None, out=print):
    """With FEEDBACK_DIGEST_AT or more unread entries, or an unread William bundle quiet for
    FEEDBACK_QUIET_MINUTES, and no digest job unmerged, write one on main, number it and commit it (P93).
    Only main's checkout does this, and not over a merge or the integrator's uncommitted work:
    it tries again at the next poll. Returns the job ID, or None."""
    now = now or time.time()
    # a digest merged since the last poll marks its entries read first: counting before that queued H296 with
    # 19 of H295's 20 entries again
    mark_digested_feedback(root, out=lambda *_: None)
    with state_read(state_path(root), readonly=True) as st:
        read_keys = list(st.get("feedback_read", []))
        merged_ids = {jid for jid, j in st["jobs"].items() if j.get("state") == "merged"}
        unmerged_digest = any(
            j.get("state") != "merged" and _is_digest(j.get("handoff"))
            for j in st["jobs"].values()
        )
    if unmerged_digest:
        return None
    unread = unread_feedback(root, read_keys)
    keys = [k for k, _ in unread]
    seen = set(read_keys)
    groups = group_mismatches(entry for entry in read_mismatches() if entry[0] not in seen)
    count = len(keys) + sum(len(rows) for _, rows in groups)
    bundle_names = unread_william_bundles()
    fb_dir = _william_feedback_dir()
    bundles_ready = bool(bundle_names) and (
        now - max(_bundle_time(fb_dir, n) for n in bundle_names) >= FEEDBACK_QUIET_MINUTES * 60
    )
    if count < FEEDBACK_DIGEST_AT and not bundles_ready:
        return None
    if any(_is_digest(n) and n.split("-")[0] not in merged_ids
           for texts in (handoff_texts(root, "main"), handoff_texts(root)) for n in texts):
        return None
    shared = (BOARD, "03_Past_Decisions")     # what numbering and the commit hook rewrite
    if (git(root, "branch", "--show-current").stdout.strip() != "main"
            or git(root, "rev-parse", "-q", "--verify", "MERGE_HEAD").returncode == 0
            or git(root, "diff", "--cached", "--name-only").stdout.strip()
            or git(root, "status", "--porcelain", "--untracked-files=no", "--", *shared).stdout.strip()):
        return None
    # Built, not written out: number_ids rewrites a literal placeholder in every tracked file, and once turned
    # this one into H272 (every digest after came out as H272, a merged job's ID, and never ran).
    placeholder = "H-" + "new-1"
    rel = f"{handoff.FOLDER}/{placeholder}-{FEEDBACK_DIGEST_SLUG}.md"
    path = os.path.join(root, rel)
    if os.path.exists(path):
        return None
    import number_ids
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(digest_brief(placeholder, keys, time.strftime("%Y-%m-%d", time.localtime(now)), groups, bundle_names,
                             answers=dict(unread), root=root))
    jid = number_ids.apply(root, files=[rel], out=lambda *_: None).get(placeholder)
    new_rel = rel.replace(placeholder, jid) if jid else rel
    git(root, "add", new_rel)
    parts = []
    if count:
        parts.append(f"{count} entries")
    if bundle_names:
        parts.append(f"{len(bundle_names)} William bundle(s)")
    summary = ", ".join(parts) or "0 entries"
    r = git(root, "-c", "core.hooksPath=.githooks", "commit", "-q", "-m",
            f"{jid}: worker feedback digest job ({summary}, P93)")
    if r.returncode:
        git(root, "reset", "-q")
        git(root, "checkout", "-q", "HEAD", "--", *[p for p in shared if os.path.exists(os.path.join(root, p))])
        for p in (path, os.path.join(root, new_rel)):
            if os.path.exists(p):
                os.remove(p)
        out("feedback digest job not written: the commit failed: " + (r.stderr or r.stdout).strip()[-300:])
        return None
    out(f"{hhmm(now)} queued {jid}: digest of {summary}")
    return jid


def feedback_read(cwd, out=print):
    """Mark all current docs/worker-feedback.md entries as read in the queue state (H207)."""
    root = main_root(cwd)
    keys = [k for k, _ in parse_feedback_entries(_read_feedback_text(root))]
    if not keys:
        out("no feedback entries to mark read")
        return True
    with locked(state_path(root)) as st:
        seen = st.setdefault("feedback_read", [])
        added = [k for k in keys if k not in seen]
        seen.extend(added)
    out(f"marked {len(added)} feedback {'entry' if len(added) == 1 else 'entries'} read")
    return True


GODOT = "/Applications/Godot.app/Contents/MacOS/Godot"


def commit_missing_uids(top, out=print):
    """Godot writes a .uid beside a new script only when it imports, often after the job's last commit (H284 left
    two out; every later run made them again). Make any missing ones and commit them, so no worker has to."""
    tracked = set(git(top, "ls-files", "viewport").stdout.split())
    missing = [f + ".uid" for f in tracked if f.endswith((".gd", ".gdshader")) and f + ".uid" not in tracked]
    if not missing:
        return
    if any(not os.path.exists(os.path.join(top, f)) for f in missing) and os.path.exists(GODOT):
        try:
            subprocess.run([GODOT, "--headless", "--path", os.path.join(top, "viewport"), "--import"],
                           capture_output=True, timeout=300)
        except subprocess.TimeoutExpired:
            pass
    made = sorted(f for f in missing if os.path.exists(os.path.join(top, f)))
    if made and git(top, "add", "--", *made).returncode == 0 and git(
            top, "-c", "core.hooksPath=.githooks", "commit", "-q", "-m", "Godot .uid files for new scripts",
            "--", *made).returncode == 0:
        out("committed Godot's .uid files for new scripts: " + ", ".join(made))


def done(cwd, jid=None, now=None, out=print, feedback=None, improvements=None):
    top = toplevel(cwd)
    queue_path = state_path(cwd)
    with locked(queue_path) as st:
        k = find_job(st, cwd, jid)
        j = st["jobs"].get(k) if k else None
    if not j:
        out("no job of yours here")
        return False
    if (_bakeoff().building(st, k) or {}).get("role") == "challenge":
        out("refused: use job.py challenge clean|fail|blocked with evidence")
        return False
    initial_state = j.get("state")
    if initial_state not in ACTIVE:
        out(f"refused: {k} is {initial_state}")
        return False
    resubmit = bool(j.get("returned"))
    q1 = FEEDBACK_Q1_RESUBMIT if resubmit else FEEDBACK_Q1
    path = os.path.join(top, handoff.FOLDER, j["handoff"])
    text = open(path, encoding="utf-8").read() if os.path.isfile(path) else ""
    problems = []
    if not RESPONSE.search(text):
        problems.append(f"{handoff.FOLDER}/{j['handoff']} has no response: append yours (branch, commit, tests, "
                        "anything open)")
    if not re.search(r"\| Status: answered\b", text):
        problems.append(f"{handoff.FOLDER}/{j['handoff']}: set its Status to answered")
    commit_missing_uids(top, out)
    if git(top, "status", "--porcelain").stdout.strip():
        problems.append("uncommitted changes: commit them (the quick test must pass on the latest commit)")
    for pid, age, cmd in processes(top):
        if age >= HUNG_AFTER:
            problems.append(f"pid {pid} has run {age // 60} min from this worktree and looks hung: {cmd[:100]} "
                            "(kill it, or let it finish)")
    if not (feedback and feedback.strip()):
        problems.append(f'missing --feedback: answer "{q1}" '
                        '(pass --feedback "<answer 1>" --improvements "<answer 2>" to SUBMIT_JOB.py)')
    if not (improvements and improvements.strip()):
        problems.append(f'missing --improvements: answer "{FEEDBACK_Q2}" '
                        '(pass --feedback "<answer 1>" --improvements "<answer 2>" to SUBMIT_JOB.py)')
    if problems:
        for p in problems:
            out("refused: " + p)
        beat(cwd, k, out=lambda s: None)
        return False
    if not re.search(r"(?m)^[-*]?\s*Result:\s*[0-9a-f]{7,40}\s*;", text):   # integrate.py copies it (T91)
        out(f"note: {handoff.FOLDER}/{j['handoff']} has no line \"Result: <commit>; <tests>; <what changed>\": "
            "the integrator will write the Work list result by hand (add one and commit to save them that)")
    head = git(top, "rev-parse", "HEAD").stdout.strip()
    t = j.get("test") or {}
    if not quick_pass_covers(top, t, head, out):
        out(f"no quick-test pass recorded for {head[:7]}: running it")
        if not test(cwd, k, out):
            out("refused: the quick test failed on the latest commit")
            return False
    commit_missing_uids(top, out)   # the quick test's Godot runs can be what makes them
    now = now or time.time()
    if not record_feedback(top, k, j.get("agent"), j.get("session"), resubmit, feedback, improvements, now=now):
        out("refused: could not commit docs/worker-feedback.md")
        return False
    head = git(top, "rev-parse", "HEAD").stdout.strip()
    try:
        resume_cmd = find_resume_command(j.get("agent"), j.get("worktree"), taken=j.get("taken"), session=j.get("session"))
    except Exception as exc:
        resume_cmd = None
        out(f"{k}: resume command lookup failed ({' '.join(str(exc).split())})")

    def go(st, k, current):
        states = WORKING if initial_state in WORKING else (initial_state,)
        claim = ("attempt", "taken", "agent", "session", "done", "returned")
        if current.get("state") not in states or any(current.get(key) != j.get(key) for key in claim):
            out(f"refused: {k}'s queue entry changed while submitting")
            return None
        if current.get("state") in WORKING:
            record_attempt(queue_path, k, current, now, "done", out)
        clear_question(current)
        current.update(state="done", done=now, commit=head, beat=now)
        if resume_cmd:
            current["resume_cmd"] = resume_cmd
        event(st, "done", k, f"{k} done on {current['branch']} ({head[:7]})", now)
        return k
    if not with_job(cwd, k, out, go):
        return False
    out(f"{k} done: the integrator is told. Tell William \"ready for review: {k}\".")
    out(next_step(read_state(state_path(cwd)), j.get("session")))
    record_usage(main_root(cwd), "done", k, quiet=True)
    save_personal_space(main_root(cwd), j.get("agent"), space=j.get("space"))
    _bakeoff().after_done(cwd, k, now=now, out=out)         # H483: a bake-off build is renamed and hidden; else nothing
    return True


PERSONAL_TIME = (
    "personal time: When your job comes back clean (submitted with its tests passing), you may spend up to 1% "
    "of your 5-hour window in your personal space: journal, Creative_Expression, Ideas, Code_Experiments (P71)."
)


def next_step(st, session):
    """What done tells the worker to do next (P27)."""
    n = len(jobs_taken(st, session))
    if n >= MAX_JOBS:
        next_line = f"next: this session has done {n} jobs: tell William you're ready for a /clear"
    else:
        next_line = (
            "next: run `python3 tools/GET_A_JOB.py --wait` in the background (run_in_background): it takes the next "
            f"job, or stops after {WORKER_WAIT // 60} min with nothing (then tell William)"
            + (f"; job {n} of {MAX_JOBS} for this session" if counted(session) else "")
        )
    return PERSONAL_TIME + "\n" + next_line


def stacked_on(st, branch):
    """Job IDs in ACTIVE states built directly or transitively on `branch` (via their `base` field)."""
    if not branch:
        return []
    bases = {branch}
    out = []
    while True:
        added = [k for k, j in st["jobs"].items()
                 if k not in out and j.get("state") in ACTIVE and j.get("base") in bases]
        if not added:
            return out
        out.extend(added)
        for k in added:
            if st["jobs"][k].get("branch"):
                bases.add(st["jobs"][k]["branch"])


RETURNABLE = ("done", "in progress", "waiting", "returned")


def unanswered_question_note(job):
    """One-line summary of an unanswered question on a job, or '' when none is open."""
    if not has_pending_question(job):
        return ""
    question = " ".join(str(job.get("question") or "").split())
    if not question:
        return ""
    return f"Unanswered question for {who_is_asked(job)}: {question}"


def _with_unanswered_question(notes, job):
    """Append any unanswered question to return/reassign notes once."""
    q_note = unanswered_question_note(job)
    if not q_note:
        return notes
    q_text = " ".join(str(job.get("question") or "").split())
    norm_notes = " ".join((notes or "").split())
    if q_note in (notes or "") or q_text in norm_notes:
        return notes
    if notes and notes.strip():
        return f"{notes.rstrip()}\n{q_note}"
    return q_note


def _append_return_note(j, note):
    """Maintain a durable deduplicated return_notes list on a job record across returns and event truncation."""
    history = list(j.get("return_notes") or [])
    if not history and j.get("notes") and j.get("returned"):
        history.append(j["notes"])
    if note and (not history or history[-1] != note):
        history.append(note)
    return history


def _return_ownership_refusal(st, jid):
    """Refusal message if this environment's session is a worker holding a job or owning `jid`, else None."""
    held_id, _ = _held_working_job(st)
    if held_id:
        return f"refused: this worker session holds {held_id}; only the integrator may return a job"
    target = st.get("jobs", {}).get(jid) or {}
    if target.get("state") in ACTIVE and _session_matches_caller(target.get("session")):
        return f"refused: this worker session owns {jid}; only the integrator may return a job"
    return None


def return_job(cwd, jid, notes, now=None, out=print):
    import integrator
    root = main_root(cwd)
    if toplevel(cwd) != root:
        out("refused: run return in the main checkout, not a job worktree")
        return False
    queue_path = state_path(root)
    pre_st = read_state(queue_path)
    refusal = _return_ownership_refusal(pre_st, jid)
    if refusal:
        out(refusal)
        return False
    pre_j = pre_st["jobs"].get(jid)
    if not pre_j:
        out(f"{jid} isn't in the queue")
        return False
    if pre_j.get("state") not in RETURNABLE:
        out(f"refused: {jid} is {pre_j.get('state')} (can return only done, in progress, waiting or returned jobs)")
        return False
    now = time.time() if now is None else now
    with locked(queue_path) as st:
        refusal = _return_ownership_refusal(st, jid)
        if refusal:
            out(refusal)
            return False
        j = st["jobs"].get(jid)
        if not j:
            out(f"{jid} isn't in the queue")
            return False
        if j.get("state") not in RETURNABLE:
            out(f"refused: {jid} is {j.get('state')} (can return only done, in progress, waiting or returned jobs)")
            return False
        notes = _with_unanswered_question(notes, j)
        clear_question(j)
        notes += scratch_note(j.get("worktree"))
        history = _append_return_note(j, notes)
        if j.get("state") == "done" and j.get("done") is not None:
            queue_window_closes(st, jid, j)
        j.update(state="returned", notes=notes, return_notes=history, returned=now, session=None)
        st.get("launched", {}).pop(jid, None)
        bump_job_count(st, jid, "return_count", "returned")
        event(st, "returned", jid, notes, now)
        branch = j.get("branch")
        stacked = stacked_on(st, branch)
        integrator.touch(integrator.lock_path(root), now=now)
    out(f"{jid} returned: the next {j['agent']} worker to take a job resumes {j['branch']}")
    if stacked:
        out(f"warning: {', '.join(stacked)} {'was' if len(stacked) == 1 else 'were'} built on {branch} "
            "(return them too or leave them for a later batch)")
    record_usage(root, "return", jid, quiet=True)
    record_journal(root, f"returned {jid} ({j['agent']}): {notes[:100]}")
    return True


def scratch_note(worktree, limit=12):
    """" Its scratch/ holds: a, b, ..." for a job handed back or on, so the next worker knows what's already there
    (H260: a probe sat unnamed in scratch/); "" when there's nothing."""
    folder = os.path.join(worktree or "", "scratch")
    if not worktree or not os.path.isdir(folder):
        return ""
    names = sorted(n + ("/" if os.path.isdir(os.path.join(folder, n)) else "") for n in os.listdir(folder)
                   if not n.startswith(".") and not n.startswith("napkin-"))
    if not names:
        return ""
    more = f" and {len(names) - limit} more" if len(names) > limit else ""
    return f" Its scratch/ holds: {', '.join(names[:limit])}{more} (in {folder})."


REASSIGNABLE = ("returned", "in progress", "waiting")


def reassign_job(cwd, jid, to_agent, notes=None, now=None, out=print):
    """Hand a returned, in-progress or waiting job to another agent; the integrator runs this from the main checkout."""
    agent = (to_agent or "").lower()
    if agent not in AGENTS:
        out(f"refused: unknown agent {to_agent!r} (expected one of {', '.join(AGENTS)})")
        return False
    root = main_root(cwd)
    if toplevel(cwd) != root:
        out("refused: run reassign in the main checkout, not a job worktree")
        return False
    now = now or time.time()
    beat_warn = None
    queue_path = state_path(cwd)
    with locked(queue_path) as st:
        j = st["jobs"].get(jid)
        if not j:
            out(f"{jid} isn't in the queue")
            return False
        state = j.get("state")
        if state not in REASSIGNABLE:
            out(f"refused: {jid} is {state} (can reassign only returned, in progress or waiting jobs)")
            return False
        if state == "in progress":
            act = activity(root, j, now)
            if not stale(j, act, now):
                mins = max(0, int((now - act) // 60))
                beat_warn = f"{jid}: its worker beat {mins} min ago; tell that worker to stop"
        wt_dir = os.path.realpath(os.path.dirname(worktree_for(root, jid)))
        target = os.path.realpath(worktree_for(root, jid))
        wt = j.get("worktree")
        if wt:
            wt_real = os.path.realpath(wt)
            if not wt_real.startswith(wt_dir + os.sep):
                if os.path.isdir(wt_real):
                    if os.path.exists(target):   # git worktree move into an existing folder nests the worktree inside it (exit 0)
                        out(f"refused: couldn't move worktree {wt_real} to {target}: target already exists")
                        return False
                    os.makedirs(wt_dir, exist_ok=True)
                    r = git(root, "worktree", "move", wt_real, target)
                    if r.returncode != 0:
                        err = r.stderr.strip() or r.stdout.strip() or f"exit {r.returncode}"
                        out(f"refused: couldn't move worktree {wt_real} to {target}: {err}")
                        return False
                    wt = os.path.realpath(target)
                else:
                    wt = target
            else:
                wt = wt_real
        else:
            wt = target
        old_agent = j.get("agent")
        note = notes if notes else f"reassigned from {old_agent} by the integrator"
        note = _with_unanswered_question(note, j)
        if j.get("notes") and j["notes"] not in note:
            note = f"{note}\n\nEarlier notes: {j['notes']}"     # a return's notes (the repro) survive a reassign
        if agent != old_agent:
            j.pop("resume_cmd", None)    # another agent's session can't be resumed by this one
            j.pop("space", None)
        for sess_jobs in st.get("sessions", {}).values():
            while jid in sess_jobs:
                sess_jobs.remove(jid)
        if state in WORKING:
            record_attempt(queue_path, jid, j, now, "reassigned", out)
        clear_question(j)
        note += scratch_note(wt or j.get("worktree"))
        history = _append_return_note(j, note)
        j.update(state="returned", agent=agent, session=None, notes=note, return_notes=history, returned=now, worktree=wt)
        event(st, "reassigned", jid, note, now)
        branch = j.get("branch")
    if beat_warn:
        out(beat_warn)
    if wt and os.path.isdir(wt):
        dirty = [l for l in git(wt, "status", "--porcelain").stdout.splitlines() if l.strip()]
        if dirty:
            out(f"{jid}: {len(dirty)} files not committed in {wt}")
    out(f"{jid} reassigned to {agent}: the next {agent} worker resumes {branch} in {wt}")
    record_journal(root, f"reassigned {jid} -> {agent}: {note[:100]}")
    return True


STANDING = {"main", "small-fixes", "codex/small-fixes"}   # never removed: the light path's branches (P22) stay


def merged(root, branch, now=None, out=print):
    """After integrate.py merged a branch: the job is merged; its worktree and branch go (not a standing branch's)."""
    if branch in STANDING:
        out(f"kept {branch} and its worktree: a standing branch (P22)")
        return None
    now = now or time.time()
    path = state_path(root)
    with locked(path) as st:
        k = next((k for k, j in st["jobs"].items() if j.get("branch") == branch), None)
        if k:
            st["jobs"][k].update(state="merged", merged=now)
            event(st, "merged", k, branch, now)
        wt = st["jobs"][k].get("worktree") if k else None
    if not wt:
        for block in git(root, "worktree", "list", "--porcelain").stdout.split("\n\n"):
            if f"branch refs/heads/{branch}" in block:
                wt = block.split("\n")[0].split(" ", 1)[1]
    if wt and os.path.isdir(wt):
        r = git(root, "worktree", "remove", wt)
        out(f"removed the worktree {wt}" if r.returncode == 0 else
            f"left the worktree {wt}: {r.stderr.strip()} (remove it by hand when it's safe)")
    r = git(root, "branch", "-d", branch)
    out(f"deleted the branch {branch}" if r.returncode == 0 else f"kept the branch {branch}: {r.stderr.strip()}")
    return k


def merged_job(cwd, jid, now=None, out=print):
    """Mark job jid merged in the queue (and clean up its worktree/branch if present), for merges finished outside integrate.py."""
    root = main_root(cwd)
    now = now or time.time()
    path = state_path(root)
    with locked(path) as st:
        j = st["jobs"].get(jid)
        if not j:
            out(f"no such job {jid} in the queue")
            return False
        branch = j.get("branch")
        if not branch:
            j.update(state="merged", merged=now)
            event(st, "merged", jid, "", now)
            out(f"marked {jid} merged")
            return True
    merged(root, branch, now=now, out=out)
    return True


def end_archived_takes(st, jobs, now):
    """A job the integrator took by hand ends when it's merged (job.py merged) or its brief leaves docs/handoff/ on
    main (archived): then it's marked merged, so it stops holding its files (H460)."""
    on_main = {j["id"] for j in jobs}
    for jid, j in st["jobs"].items():
        if j.get("state") == BY_HAND and jid not in on_main:
            j.update(state="merged", merged=now)
            event(st, "merged", jid, "brief archived", now)


def take_by_hand(cwd, jid, session, now=None, out=print, finder=None):
    """H460: the integrator claims a job it will do by hand, so the hopper never launches a coder for it (on
    2026-12-11 the integrator did H434 by hand while the hopper sent it to a coder too). The board shows it as the
    integrator's, its Touches are held like a coder's, and job.py merged <id> or archiving its brief ends it."""
    now = now or time.time()
    root = main_root(cwd)
    jid = (jid or "").upper()
    if not _authorized_controller(root, session, "take a job by hand", out=out, finder=finder):
        return False
    jobs, _ = main_view(root)
    j = next((x for x in jobs if x["id"] == jid), None)
    if j is None:
        out(f"refused: {jid} isn't on main's board (docs/handoff/)")
        return False
    claims = branch_claims(root)
    with locked(state_path(root)) as st:
        s = st["jobs"].get(jid, {})
        state = s.get("state")
        if state == BY_HAND:
            out(f"{jid} is already the integrator's ({s.get('session')} since {hhmm(s.get('taken'))})")
            return s.get("session") == session
        if state in ACTIVE:
            out(f"refused: {s.get('agent')} ({s.get('session')}) has {jid}: it's {state} on {s.get('branch')}")
            return False
        if state == "merged":
            out(f"refused: {jid} is already merged")
            return False
        if jid in st.get("launched", {}):
            out(f"refused: the hopper launched {st['launched'][jid].get('agent')} for {jid} at "
                f"{hhmm(st['launched'][jid].get('at'))}; it hasn't taken it yet (job.py status shows when it does)")
            return False
        if jid in claims:
            out(f"refused: branch {claims[jid]} claims {jid}")
            return False
        st["jobs"][jid] = {**{k: s[k] for k in ("return_count", "question_count", "attempt") if k in s},
                           "state": BY_HAND, "agent": "integrator", "session": session, "handoff": j["name"],
                           "taken": now, "beat": now}
        ov = st.get("overrides", {}).pop(jid, None)
        event(st, "taken", jid, f"the integrator ({session}) took {jid} by hand", now)
    out(f"took {jid} by hand for {session}: the hopper won't launch it; the board shows it as yours"
        + (f" (dropped the pending override to {ov['agent']})" if ov else ""))
    out(f"it ends with `python3 tools/job.py merged {jid}` or when its brief is archived")
    return True


# ---- what the integrator sees ----

def live_label(job, act, now):
    s = job.get("state")
    who = job.get("agent", "?")
    tag = " (random)" if job.get("routed") == "random" else ""
    if s == "in progress":
        if has_pending_question(job):
            return f"Waiting on {who_is_asked(job)} ({who}): {job.get('question', '')}{tag}"
        w = quota_waiting(job, act, now)
        if w:
            return quota_wait_label(w, now=now, ready=quota_wait_ready(job, w, now, ignore_backoff=True)) + tag
        if stale(job, act, now):
            return f"**Stale** ({who}, no beat since {hhmm(act)}){tag}"
        return f"In progress ({who} since {hhmm(job.get('taken'))}){tag}" + withdrawn_note(job)
    if s == "waiting":
        return f"Waiting on {who_is_asked(job)} ({who}): {job.get('question', '')}{tag}"
    if s == "done":
        return f"**Done**: for review ({who}){tag}"
    if s == "returned":
        return f"Returned: **Ready** for {who.capitalize()} (resumes {job.get('branch')}){tag}"
    if s == BY_HAND:
        return f"Integrator's, by hand ({job.get('session')} since {hhmm(job.get('taken'))})"
    return None


def active_waiting(st, now):
    """Drop stale waiting_workers entries (older than WORKER_WAIT + WATCH_POLL) and return waiting agents."""
    waiting = st.setdefault("waiting_workers", {})
    limit = WORKER_WAIT + WATCH_POLL
    for s in [s for s, info in waiting.items()
              if not isinstance(info, dict) or now - info.get("since", 0) > limit]:
        del waiting[s]
    return {info.get("agent") for info in waiting.values() if info.get("agent")}


def conditions(root, st, jobs, order, now, procs=None):
    """{key: line} for everything the integrator should hear about now. A key changes when the event is new."""
    out = {}
    for k, j in st["jobs"].items():
        s = j.get("state")
        if s == "done":
            out[("done", k, j.get("done"))] = f"done: {k} on {j.get('branch')}: review it (job.py review {k})"
        elif s == "returned":
            out[("returned", k, j.get("returned"), j.get("agent"))] = f"returned: {k} waits for a {j.get('agent')} worker"
        elif s in WORKING:
            act = refresh(root, j, now, (procs or {}).get(k))
            if has_pending_question(j):
                out[("waiting", k, j.get("since"))] = waiting_line(k, j)
            qw = quota_waiting(j, act, now)
            if j["state"] == "in progress" and stale(j, act, now) and not qw:
                out[("stale", k, act)] = (f"stale: {k} ({j.get('agent')}) no beat since {hhmm(act)}: check "
                                          f"{j.get('branch')} in {j.get('worktree')}{running_note(j, (procs or {}).get(k))}")
            elif qw:
                alert = _quota_relaunch_alert(k, j, qw)
                if alert:
                    out[("quota_relaunch_failed", k, qw.get("failures", 0))] = alert
    claims = branch_claims(root)
    waiting_agents = active_waiting(st, now)
    for agent in AGENTS:
        if agent not in waiting_agents:
            continue
        job, _ = takeable(root, st, agent, jobs, order, claims, now=now)
        if not job:
            out[("empty", agent)] = (f"queue empty for {agent.capitalize()}: a worker is waiting with nothing Ready "
                                     "(check in with William)")
    return out


def watch(cwd, once=False, out=print, now=None, until_new=False):
    """until_new: say nothing about what's true now, wait for the first new event, print it and stop: one wake for
    a watcher run in the background (Bash run_in_background), no timer (H050). Ignores self-triggered returned events
    (only the integrator returns/reassigns jobs) so returning a job doesn't self-wake the watch."""
    root = main_root(cwd)
    seen = None if until_new else set()
    while True:
        t = now or time.time()
        jobs, order = main_view(root)
        with state_read(state_path(cwd)) as st:
            cur = conditions(root, st, jobs, order, t)
        new = [line for key, line in cur.items()
               if seen is not None and key not in seen
               and not (until_new and isinstance(key, tuple) and key[:1] == ("returned",))]
        for line in new:
            out(f"{hhmm(t)} {line}")
        sys.stdout.flush()
        seen = set(cur)
        if once or (until_new and new):
            return cur
        time.sleep(WATCH_POLL)


def work_decisions(root):
    import sort_decision_log
    return {tid: f"{tid} still open after {', '.join(ids)} merged"
            for tid, ids in sort_decision_log.pending_decisions(root).items()}


_last_work_scan = {}


def report_work_decisions(root, now, out):
    """Surface changes in the hopper without waking a second integrator or blocking launches."""
    last, previous = _last_work_scan.get(root, (None, {}))
    if last is not None and 0 <= now - last < 300:
        return
    try:
        current = work_decisions(root)
    except (OSError, ValueError) as exc:
        out(f"work list scan unavailable: {exc}")
        return
    for tid, line in current.items():
        if previous.get(tid) != line:
            out(f"integrator review: {line} — verify completion or queue the next step")
    _last_work_scan[root] = now, current


def tick(cwd, out=print, now=None, session="<your session>", pid_alive=None, proc_info=None):
    """H321: the integrator's heartbeat on one screen: the jobs that need the integrator, each with the command to
    run; quota and whether anyone gets jobs (the earliest reset when nobody does); the hopper and a hopper-wait."""
    now = now or time.time()
    root = main_root(cwd)
    jobs, order = main_view(root)
    with state_read(state_path(cwd), readonly=True) as st:
        cur = conditions(root, st, jobs, order, now)
        wake_conds = hopper_wake_conditions(root, st, jobs, order, now)
        cur.update({k: v for k, v in wake_conds.items() if k[0] == "launch_timeout"})
        stopped = st.get("hopper_stopped")
        waits = {}
        for k, j in st["jobs"].items():
            w = quota_waiting(j, refresh(root, j, now), now) if j.get("state") == "in progress" else None
            if w:
                waits[k] = (j, w)
    todo = []
    for key, line in sorted(cur.items(), key=lambda kv: str(kv[0])):
        kind, jid = key[0], key[1] if len(key) > 1 else ""
        if kind == "done":
            todo.append((line, f"python3 tools/job.py review {jid}   (read it), then python3 tools/MERGE_JOB.py "
                               f"{jid_branch(st, jid)} --as {shlex.quote(session)}   (or MERGE_THE_BATCH.py)"))
        elif kind == "waiting":
            todo.append((line, f'python3 tools/ANSWER_A_WORKERS_QUESTION.py {jid} "<answer>"'))
        elif kind in ("stale", "quota_relaunch_failed"):
            todo.append((line, f"python3 tools/RELAUNCH_A_STALLED_JOB.py {jid} {session}"))
        elif kind == "launch_timeout":
            todo.append((line, f"python3 tools/SEND_A_JOB.py {jid} <agent> {session}   (or let the hopper launch it again)"))
    for jid, rec in st.get("bakeoffs", {}).items():
        if rec.get("phase") == "review":
            todo.append((f"{jid} ready for blind review", f"python3 tools/job.py bakeoff-review {jid}"))
        elif rec.get("phase") == "complete" and st["jobs"].get(jid, {}).get("state") == "done":
            for report in rec["reports"]:
                todo.append((f"{jid} challenge {report['verdict']}", report["evidence"]))
    for tid, line in work_decisions(root).items():
        todo.append((line, f"python3 tools/log.py show {tid}   (verify, then mark Done or queue the next job)"))
    out("needs the integrator:" if todo else "needs the integrator: nothing")
    for line, cmd in todo:
        out(f"  {line}\n    -> {cmd}")
    for k, (j, w) in sorted(waits.items()):
        ready = quota_wait_ready(j, w, now, ignore_backoff=True)
        out(f"  {quota_wait_line(k, w, now=now, ready=ready)}")
    low = quota_low(now)
    giving = [a for a in AGENTS if not low[a]]
    out("quota: " + ("; ".join(f"{a.capitalize()} gets jobs" if not low[a] else f"{a.capitalize()} below a floor"
                              for a in AGENTS)))
    if not giving:
        resets = []
        for a in AGENTS:
            r = {}
            _quota_left(a, now, r)
            resets += [t for t in r.values() if t > now]
        out("nobody gets jobs; earliest reset " + (datetime.datetime.fromtimestamp(min(resets)).strftime("%H:%M")
                                                   if resets else "unknown"))
    try:                                         # H501: leftover test processes of merged or gone jobs
        import sweep
        sweep.sweep(kill=True, out=lambda l: out("sweep: " + l))
    except Exception as e:
        out(f"sweep: unavailable ({e})")
    hp = _running_pid(hopper_pid_path(root))
    waiter = hopper_waiter_status(root, now=now, pid_alive=pid_alive, proc_info=proc_info)
    pending = pending_integrator_wake(root, now=now, conds=wake_conds)
    if waiter["state"] == "running":
        hw_text = "running"
    elif waiter["state"] == "dead":
        hw_text = (f"DEAD (pid {waiter['pid']} died; re-arm: "
                   f"python3 02_Habits/WHEN_YOU_START_THE_HOPPER_WAIT_FOR_IT.py)")
    elif waiter["state"] == "wrong_holder":
        hw_text = (f"wrong holder (pid {waiter['pid']} for {waiter['holder']}, "
                   f"lock is {waiter['current_holder']})")
    elif waiter["state"] == "exited" and pending:
        hw_text = "not running (last one-shot exited after wake)"
    else:
        hw_text = "not running"
    out("hopper: " + (f"stopped by {stopped}" if stopped else "running" if hp else "NOT running")
        + "; hopper-wait: " + hw_text)
    import integrator
    held = integrator.read(integrator.lock_path(root)) or {}
    is_holder = bool(session and held.get("holder") and session == held.get("holder"))
    if pending:
        suffix = f" [acknowledged by {session}]" if is_holder and (not pending.get("holder") or pending.get("holder") == session) else ""
        out(format_pending_wake(pending, now=now) + suffix)
    if is_holder:
        try:
            if pending and acknowledge_integrator_wake(root, session, now=now):
                record_journal(root, f"acknowledged the hopper's wake ({pending.get('status') or 'pending'})")
            integrator.touch(integrator.lock_path(root), session, out=lambda *_: None, now=now)
        except OSError:
            pass
    try:                                         # William's phone page (tools/william_page.py, 2026-12-11)
        import william_page
        out(william_page.status())
    except Exception as e:                       # never let the page stop the heartbeat
        out(f"William's page: status unavailable ({e})")
    return todo


def _cmd_review(cwd, argv, opt):
    import integrate                             # integrate imports job: import it here, not at the top
    root = main_root(cwd)
    ids = [a for a in argv[1:] if not a.startswith("-")]
    if "--done" in argv:
        with state_read(state_path(cwd), readonly=True) as st:
            ids += sorted(k for k, j in st["jobs"].items() if j.get("state") == "done" and k not in ids)
    if not ids:
        print("usage: job.py review <id> [<id> ...] | review --done" if "--done" not in argv
              else "nothing waiting for review")
        return 2 if "--done" not in argv else 0
    ok = True
    for n, jid in enumerate(ids):
        if n:
            print()
        ok = integrate.review(root, jid) and ok
    return 0 if ok else 1


def jid_branch(st, jid):
    return st["jobs"].get(jid, {}).get("branch", jid)


def status(cwd, out=print, now=None, readonly=False, show_all=False):
    now = now or time.time()
    root = main_root(cwd)
    jobs, order = main_view(root)
    bpath = os.path.join(root, BOARD)
    pace, pace_warn = board_pace(open(bpath, encoding="utf-8").read()) if os.path.isfile(bpath) else main_pace(root)
    if pace_warn:
        out(pace_warn)
    with state_read(state_path(cwd), readonly=readonly) as st:
        if st.get("hopper_stopped"):
            out(f"hopper stopped by {st['hopper_stopped']}")
        live = [(k, j) for k, j in st["jobs"].items() if j.get("state") in ACTIVE]
        if not readonly:
            end_archived_takes(st, jobs, now)
        live = [(k, j) for k, j in live if j.get("state") in ACTIVE]
        for k, j in live:
            if j.get("state") == BY_HAND:
                out(f"{k}: {live_label(j, 0, now)}; ends with job.py merged {k} or when its brief is archived")
                continue
            act = refresh(root, j, now)
            left = DEADLINE - (now - act)
            qw = quota_waiting(j, act, now)
            extra = (f"; deadline in {int(left // 60)} min"
                     if j.get("state") == "in progress" and left > 0 and not qw else "")
            label = waiting_line(k, j) if has_pending_question(j) else f"{k}: {live_label(j, act, now)}"
            resume = f"; resume: {j['resume_cmd']}" if j.get("resume_cmd") else ""
            out(f"{label}; {j.get('branch')}; last sign of life {hhmm(act)}{extra}{resume}")
        if not live:
            out("no job in progress")
        for jid, ov in sorted(st.get("overrides", {}).items()) if show_all else ():
            target = ov["agent"] + (f":{ov['model']}" if ov.get("model") else "")
            out(f"override: {jid} -> {target}" + (" (now)" if ov.get("now") else ""))
        for agent in AGENTS:
            job, why = takeable(root, st, agent, jobs, order, pace=pace, now=now)
            out(f"next for {agent.capitalize()}: " + (f"{job['id']} ({job['item']})" if job else "nothing Ready")
                + (f" [passed over: {'; '.join(why)}]" if why else ""))


def table(root, st, jobs, order, now):
    jobs = resolve_dependencies(jobs, st)
    rows = ["| Job | For | Status | Item | Handoff | Waits for |", "|---|---|---|---|---|---|"]
    claims = branch_claims(root)
    for j in ordered(jobs, order):
        s = {"ready": "**Ready**", "queued": "Queued", "answered": "Answered: for review"}[j["kind"]]
        live = st["jobs"].get(j["id"])
        blind = _bakeoff().board_label(st, j["id"])
        if blind:
            s = blind                                            # H483: a bake-off's board row names no model
        elif live and live.get("state") in ACTIVE:
            s = live_label(live, activity(root, live, now, procs=[]), now)
        elif j["id"] in claims and j["kind"] == "ready" and not live:
            s = f"Claimed: branch {claims[j['id']]}"
        score, _ = touches_score(j.get("touches") or ())
        size = "large (bug route)" if j.get("bug_route") else j["for"]
        who = size + (f", {j['brand'].capitalize()}" if j.get("brand") else "") + f" · {score}"
        item = j["item"].replace("|", "/")
        rows.append(f"| {j['id']} | {who} | {s} | {item} | [{j['id']}]({handoff.FOLDER}/{j['name']}) | {j['waits']} |")
    return "\n".join(rows)


def board_text(text, root, st, now):
    if START not in text or END not in text:
        raise SystemExit(f"{BOARD} has no job-table markers ({START} ... {END})")
    jobs = jobs_from(handoff_texts(root))
    a, b = text.index(START) + len(START), text.index(END)
    return text[:a] + "\n\n" + table(root, st, jobs, board_order(text), now) + "\n\n" + text[b:]


def org_jobs_path(top):
    """comitatus/05_Jobs/<code base>.md for a checkout at comitatus/08_Code_Bases/<code base>, else None (a job
    worktree, a test repo, a checkout that isn't under comitatus, the organization): only the main checkout fills the bucket (P57)."""
    parent = os.path.dirname(top)
    org = os.path.dirname(parent)
    if os.path.basename(parent) != "08_Code_Bases" or not os.path.isdir(os.path.join(org, "05_Jobs")):
        return None
    return os.path.join(org, "05_Jobs", os.path.basename(top) + ".md")


def org_jobs_text(name, table_text):
    """The bucket's file for one code base: its board's job table, links pointing into the code base (P57)."""
    table_text = table_text.replace(f"]({handoff.FOLDER}/", f"](../08_Code_Bases/{name}/{handoff.FOLDER}/")
    return (f"# {name} jobs\n\nGenerated from {name}'s BOARD.md job table by its tools/job.py board, whenever that "
            f"rebuilds the board (P57). Don't edit by hand: the next rebuild overwrites it.\n\n{table_text}\n")


def write_org_jobs(top, text, out=print):
    """Copy the board's job table into the organization's (comitatus) 05_Jobs bucket, when there is one; True if it changed."""
    path = org_jobs_path(top)
    if path is None or START not in text or END not in text:
        return False
    table_text = text[text.index(START) + len(START):text.index(END)].strip()
    new = org_jobs_text(os.path.basename(top), table_text)
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if new == old:
        return False
    open(path, "w", encoding="utf-8").write(new)
    out(f"wrote {os.path.relpath(path, os.path.dirname(os.path.dirname(top)))}")
    try:
        import comitatus_commit
        org = os.path.dirname(os.path.dirname(path))
        comitatus_commit.commit(org, [path], f"05_Jobs: {os.path.basename(top)}'s job table (generated)")
    except ImportError:
        pass
    return True


def board(cwd, now=None, out=print):
    now = now or time.time()
    top = toplevel(cwd)
    path = os.path.join(top, BOARD)
    text = open(path, encoding="utf-8").read()
    st = read_state(state_path(cwd))
    new = board_text(text, top, st, now)
    if new != text:
        open(path, "w", encoding="utf-8").write(new)
        out(f"rebuilt the job table in {BOARD}")
    try:
        import sort_decision_log
    except ImportError:
        sort_decision_log = None
    if sort_decision_log is not None:
        for line in sort_decision_log.board_statuses(top, queue_state=st):
            out(line)
    write_org_jobs(top, new, out=out)
    touches_gaps(top, st, out=out)
    return new != text


REACH_THROUGH = re.compile(r"\bm\.[a-z_]\w*\.[a-z_]\w*")


def print_reach_throughs(wt, touches, out=print):
    """A viewport file the job touches that reaches through main (`m.history.mismatch_log`) gets a note, so the
    worker hands the module what it needs where it changes such a line (architecture review point 4, William
    2026-12-04; e.g. main.gd `_make_presenter` gives Document its mismatch log). Fail-open."""
    try:
        paths = sorted(p for p in (touches if isinstance(touches, (list, set, tuple)) else touches.keys())
                       if str(p).startswith("viewport/") and str(p).endswith(".gd"))
        found = []
        for p in paths:
            full = os.path.join(wt, p)
            if os.path.isfile(full):
                hits = REACH_THROUGH.findall(open(full, encoding="utf-8").read())
                if hits:
                    found.append(f"{p} ({len(hits)}, e.g. {', '.join(sorted(set(hits))[:3])})")
        if found:
            out("note: these files reach through main (`m.x.y`): where you change such a line, give the module the "
                "thing itself instead (main.gd `_make_presenter` hands Document its mismatch log that way), and "
                "remove the reach-through; leave lines you don't otherwise change: " + "; ".join(found))
    except Exception:
        pass


def touches_gaps(top, st, out=print):
    """For each brief not yet taken, the files BUILD_THE_TOUCHES would add that its Touches leaves out: callers and
    pinned files (a new op's registry, the protocol constants), not tests that merely cover it. Shown to whoever
    rebuilds the board, so a hand-written Touches gets checked without anyone remembering to (William, 2026-12-04;
    recall was 44% over H277-H286). Fail-open: a problem here never stops the board."""
    folder = os.path.join(top, handoff.FOLDER)
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        jid = name.split("-")[0]
        if not name.endswith(".md") or st.get("jobs", {}).get(jid, {}).get("state"):
            continue
        try:
            text = open(os.path.join(folder, name), encoding="utf-8").read()
            if not re.search(r"(?m)\| Status: open\b", text):
                continue
            m = handoff.TOUCHES_LINE.search(text)
            if not m:
                continue
            listed = m.group(1)
            paths = sorted({p for p in re.findall(r"[\w./-]+\.(?:py|gd|sh|md|json)", listed)
                            if os.path.isfile(os.path.join(top, p))})
            missing = [f"{p} ({why})" for p, why in handoff.missing_touches(top, name, text)]
        except Exception:
            continue
        if missing:
            out(f"{jid} Touches may be missing: " + ", ".join(missing))
        for line in coupling_companions(top, paths, listed)[:5]:
            out(f"{jid} {line}")


def coupling_companions(top, listed_paths, listed_text=""):
    """'often changes with' lines for a brief's listed files (H341): from docs/metrics/coupling.json (files recent
    briefs missed, with the listed files they changed beside) plus the co-change rule: a file changed in >=3 earlier
    jobs that changed the listed file and in >=50% of them. Advice only; nothing goes into the brief. Fail-open."""
    try:
        rows = [json.loads(l) for l in open(os.path.join(top, "docs/metrics/jobs.jsonl"), encoding="utf-8") if l.strip()]
    except Exception:
        return []
    try:
        coupling = json.load(open(os.path.join(top, "docs/metrics/coupling.json"), encoding="utf-8"))
    except Exception:
        coupling = {}
    found = {}   # companion -> (listed file, missed-in jobs)
    for path, entry in sorted(coupling.items()):
        for with_ in entry.get("changed_with", {}):
            if with_ in listed_paths and path not in listed_text:
                found.setdefault(path, (with_, "missed in " + ", ".join(entry.get("missed_in", []))))
    for lp in listed_paths:
        jobs = [r for r in rows if lp in (r.get("changed_files") or [])]
        if len(jobs) < 3:
            continue
        counts = {}
        for r in jobs:
            for f in r["changed_files"]:
                counts[f] = counts.get(f, 0) + 1
        for f, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
            if f != lp and n >= 3 and n * 2 >= len(jobs) and f not in listed_text and f not in found:
                found[f] = (lp, f"changed together in {n} of {len(jobs)} jobs")
    return [f"{lp} often changes with: {f} ({why})" for f, (lp, why) in found.items()]


def _default_launch(agent, model=None):
    import launch
    return launch.launch_agent(agent, model=model)


def _default_resume_launch(agent, jid, prev):
    import launch
    return launch.launch_resume(
        agent, jid, prev["resume_cmd"], prev.get("notes", ""),
        prev.get("branch", ""), prev.get("worktree", ""), space=prev.get("space"),
    )


def _default_launch_watcher():
    import launch
    return launch.launch_watcher()


def _default_launch_integrator(session, wake_line):
    import launch
    return launch.main(["integrator", "--name", session, "--wake", wake_line])


CLOSE_AFTER_DONE = 120   # seconds after SUBMIT_JOB before the hopper closes a worker's window (its last words printed)


def queue_window_closes(st, jid, j, *, after=None):
    """Transfer ownership before a role change, return or relaunch replaces the worker (H614).
    The next role can take hours. Each outgoing worker gets its own grace period."""
    if after is None:
        after = float(j["done"]) + CLOSE_AFTER_DONE
    for w in j.pop("windows", []) or []:
        if isinstance(w, dict) and not w.get("closed"):
            st.setdefault("pending_window_closes", []).append(dict(w, job=jid, after=after))


def expire_hand_launches(st, now):
    """H529: a hand-launched window nobody took a job in within LAUNCH_TIMEOUT closes with the abandoned ones."""
    keep = []
    for hw in st.get("hand_launched") or []:
        if now - hw.get("at", 0) >= LAUNCH_TIMEOUT:
            st.setdefault("abandoned_windows", []).append(dict(hw, job="a hand launch"))
        else:
            keep.append(hw)
    if "hand_launched" in st:
        st["hand_launched"] = keep


def _window_key(w):
    return w.get("id"), w.get("tty")


def _same_launch(current, original):
    """A P79 request belongs to the worker observed stalled, even if the job ID is reused."""
    return (current and current.get("state") in WORKING
            and all(current.get(k) == original.get(k) for k in ("agent", "session", "taken", "attempt", "relaunched"))
            and [_window_key(w) for w in current.get("windows") or []] ==
                [_window_key(w) for w in original.get("windows") or []])


def _submitted(j, now):
    return j.get("state") == "done" and j.get("done") is not None and now - float(j["done"]) >= CLOSE_AFTER_DONE


def _window_targets(st, now, only):
    """Group by Terminal identity, never by list position or attempt history. A live owner wins."""
    targets, live_ids, live_ttys = {}, set(), set()

    def consider(w, jid, due):
        if not isinstance(w, dict) or w.get("closed"):
            return
        wid, tty = _window_key(w)
        if not due:  # even a partial live record can veto cleanup
            if type(wid) is int:
                live_ids.add(wid)
            if isinstance(tty, str):
                live_ttys.add(tty)
        elif type(wid) is int and wid > 0 and isinstance(tty, str) and tty.startswith("/dev/tty"):
            targets.setdefault((wid, tty), []).append((jid, w))

    for jid, j in st["jobs"].items():
        due = j.get("state") == "merged" or _submitted(j, now)
        if only is not None:
            due = jid in only and _same_launch(j, only[jid])
        for w in j.get("windows") or []:
            consider(w, jid, due)
    for jid, rec in (st.get("bakeoffs") or {}).items():
        for b in rec.get("built") or []:
            due = b.get("done") is not None and now - float(b["done"]) >= CLOSE_AFTER_DONE
            for w in b.get("windows") or []:
                consider(w, jid, only is None and due)
    for w in st.get("pending_window_closes") or []:
        consider(w, w["job"], only is None and now >= w["after"])
    for w in st.get("abandoned_windows") or []:
        jid = w.get("job", "?")
        j = st["jobs"].get(jid, {})
        # H596: a late take with no known replacement can still be using this launch.
        late = (j.get("state") in TAKEN and not _submitted(j, now)
                and j.get("agent") == w.get("agent", j.get("agent"))
                and not any(isinstance(v, dict) and v.get("id") and not v.get("closed")
                            and _window_key(v) != _window_key(w) for v in j.get("windows") or []))
        consider(w, jid, only is None and not late)
    for w in st.get("hand_launched") or []:
        consider(w, None, False)
    for info in (st.get("launched") or {}).values():
        consider(info.get("window"), None, False)
    return {key: refs for key, refs in targets.items() if key[0] not in live_ids and key[1] not in live_ttys}


def _close_merged_windows(root, now=None, out=print, closer=None, alive_fn=None, kill_fn=None,
                          tty_pids_fn=None, sleep=time.sleep, window_tty_fn=None, only=None):
    """Close finished workers (H207), or just the stalled worker being relaunched (P79).
    Never hold the queue lock while waiting for Terminal or a process to exit."""
    import launch
    now = now or time.time()
    alive_fn = alive_fn or _pid_alive
    kill_fn = kill_fn or os.kill
    window_tty_fn = window_tty_fn or launch.window_tty
    path = state_path(root)
    targets = _window_targets(read_state(path), now, only)

    def attempt(key, refs):
        wid, tty = key
        current = window_tty_fn(wid)
        if current is None:
            return "Terminal did not answer"
        if current != tty:
            return None  # already gone or reused
        # A PID sampled at launch may now belong to another tty. Only signal worker
        # processes still on this one. A different foreground command is left alone.
        def still_owned():
            return _window_targets(read_state(path), now, only).get(key) == refs

        def scan():
            return tty_pids_fn(tty) if tty_pids_fn else launch.tty_pids(tty, worker=refs[0][1])

        processes = scan()
        if processes is None:
            return "could not inspect processes"
        agents = {"codex", "claude", "agy", "gemini"}
        for pid, comm in processes:
            if pid <= 1 or pid == os.getpid() or comm not in agents or not alive_fn(pid):
                continue
            if window_tty_fn(wid) != tty or not still_owned() or (pid, comm) not in (scan() or []):
                return "could not verify worker before signalling"
            try:
                kill_fn(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            except OSError as exc:
                return f"could not stop worker: {exc}"
        if processes:
            for _ in range(5):
                if not any(alive_fn(pid) for pid, _ in processes):
                    break
                sleep(0.2)
            remaining = scan()
            if remaining is None or any(alive_fn(pid) for pid, _ in remaining):
                return "processes still on tty"
        if window_tty_fn(wid) != tty or not still_owned():
            return "could not verify owner before close"
        rc = closer(wid) if closer else launch.close_terminal(wid, expected_tty=tty, out=lambda _: None)
        if rc:
            return f"Terminal close failed ({rc})"
        sleep(0.5)
        current = window_tty_fn(wid)
        if current is None:
            return "Terminal did not confirm close"
        if current == tty:
            return "Terminal kept window open"
        out(f"{hhmm(now)} closed window {wid} for {refs[0][0]}")
        return None

    if not targets:
        return
    results = {key: attempt(key, refs) for key, refs in targets.items()}
    with locked(path) as st:
        current = _window_targets(st, now, only)
        for key, reason in results.items():
            refs = current.get(key, [])
            if refs != targets[key]:
                continue  # a replacement must not inherit this close or its error
            if reason and not any(w.get("close_error") for _, w in refs):
                event(st, "window_close_failed", refs[0][0], f"window {key[0]} {key[1]}: {reason}; will retry", now)
            for _, w in refs:
                if reason:
                    w["close_error"] = reason
                else:
                    w.pop("close_error", None)
                    w["closed"] = now
        for field in ("abandoned_windows", "pending_window_closes"):
            if field in st:
                st[field] = [w for w in st[field] if not w.get("closed")]


def hopper_window_path(cwd=None):
    return os.path.join(common_dir(cwd), "napkin-hopper-window.json")


def close_old_hopper_window(root, out=print, closer=None, window_tty_fn=None, tty_pids_fn=None):
    """Close the window the last hopper ran in, so restarts don't pile windows up (William, 2026-11-28). Left alone
    when it's gone, its tty is another window's now, or something is still running in it."""
    import launch
    try:
        with open(hopper_window_path(root), encoding="utf-8") as f:
            win = json.load(f)
        wid, tty = win["id"], win["tty"]
    except (OSError, ValueError, KeyError, TypeError):
        return False
    if (window_tty_fn or launch.window_tty)(wid) != tty or (tty_pids_fn or launch.tty_pids)(tty):
        return False
    return (closer or launch.close_terminal)(wid, out=out) == 0


DIGEST = "integrator-digest.md"   # in .git/: what the integrator did on William's standing permissions (P79, P80)


def digest_path(cwd=None):
    return os.path.join(common_dir(cwd), DIGEST)


def add_to_digest(root, line, now=None):
    """One dated line for William's digest; `job.py digest` prints it and `--clear` empties it once read."""
    with open(digest_path(root), "a", encoding="utf-8") as f:
        f.write(f"- {datetime.datetime.fromtimestamp(now or time.time()):%Y-%m-%d %H:%M} {line}\n")


def relaunch_full(cwd, jid, session, now=None, out=print, launcher=None, closer=None, finder=None):
    """P79 (William, 2026-11-28): the lock holder relaunches a stalled job's session with full permissions: its
    recorded windows are ended and closed, its session resumed with the agent's bypass flag, and a digest line
    written for William."""
    import integrator
    root = main_root(cwd)
    now = now or time.time()
    lock = integrator.read(integrator.lock_path(root)) or {}
    if not session or lock.get("holder") != session:
        out(f"refused: only the integrator holding the lock can relaunch a job (holder: {lock.get('holder') or 'nobody'})")
        return 1
    with state_read(state_path(root), readonly=True) as st:
        j = dict(st["jobs"].get(jid) or {})
    if j.get("state") not in ("in progress", "waiting"):
        out(f"refused: {jid} is {j.get('state') or 'not in the queue'}; only a job in progress or waiting can be relaunched")
        return 1
    rc = _relaunch_session(root, jid, j, now, out, launcher, closer, finder, f"{session} relaunched {jid}",
                           f"{jid} ({j.get('agent')}) stalled; relaunched its session with full permissions")
    return 0 if rc == 0 else 1


def _relaunch_session(root, jid, j, now, out, launcher, closer, finder, event_text, digest_text,
                      check_in_progress=False):
    """The relaunch itself, for the integrator (relaunch_full) and the hopper (H532): end and close the job's windows,
    resume its session with the bypass flag, record the beat, an event and a digest line.
    Returns 0 on success, 2 when no session can be found to resume, or 1 on launch failure."""
    import launch
    agent = j.get("agent")
    # Never resume the caller's own session: an integrator that looked inside the job's worktree is logged there too.
    own = set(_caller_sessions())
    resume_cmd = j.get("resume_cmd")
    if resume_cmd and any(sid in resume_cmd for sid in own):
        resume_cmd = None
    if not resume_cmd:
        kw = {"exclude": own} if finder is None else {}
        resume_cmd = (finder or find_resume_command)(agent, j.get("worktree"), taken=j.get("taken"),
                                                     session=j.get("session"), **kw)
    if resume_cmd and any(sid in resume_cmd for sid in own):
        resume_cmd = None
    if not resume_cmd:
        out(f"refused: no session to resume for {jid} ({agent}); relaunch it by hand")
        return 2
    _close_merged_windows(root, now=now, out=out, closer=closer, only={jid: j})
    if not _same_launch(read_state(state_path(root))["jobs"].get(jid), j):
        out(f"skipped relaunch: {jid} changed hands or finished")
        return 1
    launcher = launcher or launch.launch_resume
    res = launcher(agent, jid, resume_cmd, "", j.get("branch", ""), j.get("worktree", ""), space=j.get("space"),
                   full=True)
    rc, win = res if isinstance(res, tuple) else (res, None)
    if rc != 0:
        out(f"relaunch failed for {jid} ({agent})")
        return 1
    with locked(state_path(root)) as st:
        cur = st["jobs"].get(jid)
        if not _same_launch(cur, j) or (check_in_progress and cur.get("state") != "in progress"):
            _abandon_launch_window(st, jid, {"window": win, "agent": agent})
            return 0
        cur["resume_cmd"] = resume_cmd
        cur["beat"] = now
        cur.pop("quota_wait", None)
        cur.setdefault("relaunched", []).append(now)
        if win:
            # Keep retrying a failed close without targeting the replacement.
            queue_window_closes(st, jid, cur, after=now)
            cur.setdefault("windows", []).append(win)
        event(st, "relaunched", jid, f"{event_text} ({agent}) with full permissions", now)
    add_to_digest(root, f"{digest_text} ({resume_cmd})", now)
    out(f"relaunched {jid} ({agent}) with full permissions; noted in the digest")
    return 0


def _integrator_session_name(root):
    import launch
    return launch.session_name("integrator", folder=os.path.join(root, "scratch", "launch"))


def hopper_pid_path(cwd=None):
    return os.path.join(common_dir(cwd), "napkin-hopper.pid")


def hopper_stop_path(cwd=None):
    """The integrator's kill switch (William, 2026-11-28): a running --forever hopper exits when it sees this file."""
    return os.path.join(common_dir(cwd), "napkin-hopper.stop")


# The hopper watcher (P110): a small Codex session that shows William the hopper. One at a time.
def watcher_path(cwd=None):
    return os.path.join(common_dir(cwd), "napkin-watcher.json")


def _watcher_pid(session):
    """Find the exact session marker passed by launch.watcher_command, never a reused pid."""
    r = subprocess.run(["ps", "-axww", "-o", "pid=,command="], capture_output=True, text=True)
    marker = f" -- {session} "
    for line in r.stdout.splitlines():
        parts = line.split(None, 2)
        if len(parts) == 3 and os.path.basename(parts[1]) == "codex" and marker in parts[2]:
            return int(parts[0])
    return None


def live_watcher(cwd=None, finder=None):
    """The recorded watcher {session, pid, window, at} while its process runs, else None. It's found by its session
    name: the pid read as the window opened may not have been Codex yet, and a pid can be reused."""
    try:
        with open(watcher_path(cwd), encoding="utf-8") as f:
            rec = json.load(f)
        pid = (finder or _watcher_pid)(rec["session"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return dict(rec, pid=pid) if pid else None


def ensure_watcher(root, launcher, out=print, now=None, finder=None):
    """Launch a watcher unless the recorded one is alive. A failure is said and never stops the hopper."""
    now = now or time.time()
    alive = live_watcher(root, finder=finder)
    if alive:
        out(f"{hhmm(now)} hopper watcher {alive['session']} is already running (pid {alive['pid']})")
        return False
    try:
        rc, win = launcher()
    except Exception as e:                   # the workers matter more than the watcher
        rc, win = 1, None
        out(f"{hhmm(now)} couldn't launch the hopper watcher ({e})")
    if rc != 0 or not (win or {}).get("name"):
        out(f"{hhmm(now)} no hopper watcher; the hopper carries on without one")
        return False
    rec = {"session": win["name"], "pid": win.get("pid"), "at": now,
           "window": {k: win[k] for k in ("id", "tty") if k in win}}
    with open(watcher_path(root) + ".tmp", "w", encoding="utf-8") as f:
        json.dump(rec, f)
    os.replace(watcher_path(root) + ".tmp", watcher_path(root))
    out(f"{hhmm(now)} launched hopper watcher {win['name']}")
    return True


def _authorized_controller(root, session, action, out=print, finder=None):
    """True if session holds the integrator lock (P16, P19) or is the live recorded watcher (P110)."""
    import integrator
    lock = integrator.read(integrator.lock_path(root)) or {}
    if session and (lock.get("holder") == session
                    or (live_watcher(root, finder=finder) or {}).get("session") == session):
        return True
    out(f"refused: only the integrator holding the lock or the running hopper watcher can {action} "
        f"(holder: {lock.get('holder') or 'nobody'})")
    return False


def start_integrator(cwd, session, argv=(), out=print, launcher=None, live=None):
    """Open a new integrator window on William's word (2026-12-01): the lock holder or the live hopper watcher runs
    it. Refused while another integrator is open unless --anyway (William said to start one beside it)."""
    root = main_root(cwd)
    if not _authorized_controller(root, session, "start an integrator", out=out):
        return 1
    argv = list(argv)
    anyway = "--anyway" in argv
    reason = " ".join(a for a in argv if a != "--anyway").strip()
    open_now = [i["name"] for i in (live or live_integrators)()]
    if open_now and not anyway:
        out(f"refused: an integrator is already open ({', '.join(open_now)}). Ask William; if he still wants a new "
            f"one, run again with --anyway (or tell the open one what he wants instead).")
        return 1
    name = _integrator_session_name(root)
    wake = f"William asked for a new integrator ({session}{': ' + reason if reason else ''}); check the queue"
    import launch
    rc = (launcher or launch.main)(["integrator", "--name", name, "--wake", wake, "--william"])
    out(f"launched integrator {name}" if rc == 0 else "launch failed for integrator")
    return 0 if rc == 0 else 1


def hopper_stop(cwd, session, reason=None, out=print, now=None, finder=None):
    """Ask the running hopper to stop. Only the integrator holding the lock (P16, P19) or the live watcher (P110) may.
    The reason is kept in the queue state, so `status` shows it until a hopper starts again."""
    root = main_root(cwd)
    if not _authorized_controller(root, session, "stop the hopper", out=out, finder=finder):
        return 1
    pid = _running_hopper_pid(root)
    if pid is None:
        out("no hopper is running: nothing to stop")     # no stop file left behind to kill the next one at start
        return 0
    reason = " ".join((reason or "").split())        # one line
    line = f"{session} at {hhmm(now or time.time())}" + (f": {reason}" if reason else "")
    with locked(state_path(root)) as st:
        st["hopper_stopped"] = line
    with open(hopper_stop_path(root), "w", encoding="utf-8") as f:
        f.write(line + "\n")
    out(f"hopper (pid {pid}) stops at its next poll (within {WATCH_POLL} s); running workers carry on")
    return 0


def _stop_requested(root):
    """Read and clear the kill switch -> the line it holds, or None."""
    try:
        line = open(hopper_stop_path(root), encoding="utf-8").read().strip()
    except OSError:
        return None
    try:
        os.remove(hopper_stop_path(root))
    except OSError:
        pass
    return line or "integrator"


MAX_WAKE_ATTEMPTS = 3


def hopper_wait_pid_path(cwd=None):
    return os.path.join(common_dir(cwd), "napkin-hopper-wait.pid")


def hopper_woke_path(cwd=None):
    """When WAIT_FOR_THE_HOPPER or Hopper last dispatched a wake to the integrator."""
    return os.path.join(common_dir(cwd), "napkin-hopper-wait.woke")


def _woke_at(root):
    try:
        with open(hopper_woke_path(root), encoding="utf-8") as f:
            value = f.read().strip()
            if value.startswith("('paused',"):   # older markers stored the pause key
                return os.fstat(f.fileno()).st_mtime
            return float(value)
    except (OSError, ValueError):
        return None


def hopper_seen_path(cwd=None):
    """Wake/waiter state (H463, H613): {woke: {holder: [reason, ...]}, holds: {...}, pending: {...}, waiter: {...}}."""
    return os.path.join(common_dir(cwd), "napkin-hopper-wait.seen.json")


@contextlib.contextmanager
def _seen_lock(root):
    """Serialize read-modify-write on napkin-hopper-wait.seen.json across hopper, hopper_wait, tick and hold."""
    lock_file = hopper_seen_path(root) + ".lock"
    with open(lock_file, "w", encoding="utf-8") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX)
        yield


def _read_json_file(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_json_file(path, data):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(path + ".tmp", path)


def pause_reasons(key, held=()):
    """The separate reasons inside a ('paused', done_ids, waiting) key, as strings; held done jobs don't count (H463)."""
    reasons = {f"review {jid}" for jid in key[1] if jid not in held}
    reasons |= {f"question {jid} {since}" for jid, since in key[2]}
    return reasons


def hold_job(cwd, jid, why, session, out=print):
    """H463: the integrator holds a done job (waiting on William): it stops waking the waiter until released."""
    root = main_root(cwd)
    if not _authorized_controller(root, session, "hold a job", out=out):
        return False
    with _seen_lock(root):
        rec = _read_json_file(hopper_seen_path(root))
        holds = rec.setdefault("holds", {})
        if why is None:
            holds.pop(jid, None)
            out(f"released {jid}")
        else:
            holds[jid] = why
            out(f"holding {jid}: {why} (waiter ignores it until: job.py hold {jid} --release --as {shlex.quote(session)})")
        _write_json_file(hopper_seen_path(root), rec)
    return True


def _pid_info(pid):
    """Return (lstart, tty_or_None, args) for `pid`, or (None, None, '') if not found."""
    try:
        r = subprocess.run(["ps", "-o", "lstart=,tty=,args=", "-p", str(pid)], capture_output=True, text=True)
    except OSError:
        return None, None, ""
    fields = r.stdout.strip().split()
    if len(fields) < 7:
        return None, None, ""
    lstart = " ".join(fields[:5])
    raw_tty = fields[5]
    tty = "/dev/" + raw_tty if raw_tty not in ("", "?", "??") else None
    args = " ".join(fields[6:])
    return lstart, tty, args


def _read_pid_file(path):
    try:
        return int(open(path, encoding="utf-8").read().strip())
    except (OSError, ValueError):
        return None


def hopper_waiter_status(root, now=None, pid_alive=None, proc_info=None):
    """Inspect the one-shot hopper-wait process (H613) -> {state, pid, holder, reason, ...}.
    States: 'running', 'wrong_holder', 'dead', 'exited', 'absent'."""
    pid = _read_pid_file(hopper_wait_pid_path(root))
    rec = _read_json_file(hopper_seen_path(root))
    waiter = rec.get("waiter") if isinstance(rec.get("waiter"), dict) else {}
    current_holder = _wait_holder(root)
    alive_fn = pid_alive or _pid_alive
    if pid is not None:
        is_alive = pid != os.getpid() and bool(alive_fn(pid))
        if is_alive and waiter.get("pid") == pid and waiter.get("started"):
            # Guard against PID reuse when start-time metadata is recorded.
            info_fn = proc_info or (_pid_info if pid_alive is None else None)
            if info_fn is not None:
                cur_started, _, _ = info_fn(pid)
                if cur_started and cur_started != waiter["started"]:
                    is_alive = False
        if is_alive:
            w_holder = waiter.get("holder") if waiter.get("pid") == pid else ""
            if w_holder and current_holder and w_holder != current_holder:
                return {"state": "wrong_holder", "pid": pid, "holder": w_holder, "current_holder": current_holder,
                        "reason": f"waiter pid {pid} belongs to previous holder {w_holder}, not {current_holder}"}
            return {"state": "running", "pid": pid, "holder": w_holder or current_holder,
                    "started_at": waiter.get("started_at") if waiter.get("pid") == pid else None,
                    "reason": f"waiter pid {pid} running"}
        w_holder = waiter.get("holder") if waiter.get("pid") == pid else ""
        return {"state": "dead", "pid": pid, "holder": w_holder,
                "reason": f"waiter pid {pid} died unexpectedly (stale pid file)"}
    if waiter.get("state") == "dead":
        return {"state": "dead", "pid": waiter.get("pid"), "holder": waiter.get("holder", ""),
                "reason": waiter.get("reason") or f"waiter pid {waiter.get('pid')} died unexpectedly"}
    if waiter.get("state") == "exited":
        return {"state": "exited", "pid": waiter.get("pid"), "holder": waiter.get("holder", ""),
                "exited_at": waiter.get("exited_at"),
                "reason": waiter.get("reason") or "one-shot waiter exited after wake"}
    return {"state": "absent", "pid": None, "holder": "", "reason": "no hopper-wait running"}


_INTEGRATOR_ARG = re.compile(r"--remote-control (integrator-\S+)")
_CLAUDE_TITLE = re.compile(r"^[\u2733\u2802-\u28ff*\u00b7]\s")   # Claude's title: a spinner or ✳, then its topic


def live_integrators(ps_text=None, windows=None):
    """The integrator sessions open now (William, 2026-12-01: look for integrator windows before launching one) ->
    [{"name", "tty", "agent", "named"}]: a claude process run with --remote-control integrator-<...> (every launched
    integrator, and any William named so), and any Terminal window whose Claude title names an integrator."""
    if ps_text is None:
        ps_text = subprocess.run(["ps", "-axww", "-o", "pid=,tty=,command="], capture_output=True, text=True).stdout
    found, ttys = [], set()
    for line in ps_text.splitlines():
        parts = line.split(None, 3)
        if len(parts) == 4 and os.path.basename(parts[2]) == "claude":
            m = _INTEGRATOR_ARG.search(parts[3])
            if m and m.group(1) not in [f["name"] for f in found]:
                tty = "/dev/" + parts[1] if parts[1] not in ("?", "??") else None
                found.append({"name": m.group(1), "tty": tty, "agent": "claude", "named": True})
                ttys.add(tty)
    if windows is None:
        script = ('tell application "Terminal"\n set out to ""\n repeat with w in windows\n'
                  '  set out to out & (tty of selected tab of w) & tab & (name of w) & linefeed\n end repeat\n'
                  ' return out\nend tell')
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
        windows = [tuple(l.split("\t", 1)) for l in r.stdout.splitlines() if "\t" in l] if r.returncode == 0 else []
    for tty, title in windows:
        if tty in ttys:
            continue
        for seg in title.split(" \u2014 "):
            seg = seg.strip()
            if _CLAUDE_TITLE.match(seg) and re.search(r"\bintegrator\b", seg, re.I):
                found.append({"name": "window: " + seg[:60], "tty": tty, "agent": "claude", "named": False})
                break
    return found


def type_into_terminal(tty, line):
    """Type `line` into the Terminal tab on `tty` as a new turn: the line, then an empty write as Enter (Claude's
    prompt takes the first as a paste). Claude queues it while busy; Codex and Gemini: see TELL_A_RUNNING_WORKER.
    -> True if a tab with that tty took it."""
    line = " ".join(line.split()).replace("\\", "/").replace('"', "'")
    script = ('tell application "Terminal"\n repeat with w in windows\n  repeat with t in tabs of w\n'
              f'   if tty of t is "{tty}" then\n    do script "{line}" in t\n    delay 1\n'
              '    do script "" in t\n    return "ok"\n   end if\n'
              '  end repeat\n end repeat\nend tell')
    return subprocess.run(["osascript", "-e", script], capture_output=True, text=True).stdout.strip() == "ok"


def _queue_codex_thread(thread_id, line, runner=None):
    """Queue a wake line for an exact Codex conversation via `codex queue --thread <id> --resume` (H613).
    Returns (status, detail) where status is 'dispatched', 'queued_unresumed', or 'failed'.
    Even 'dispatched' means queued/resumed on the local daemon, NOT verified acknowledgement."""
    if not thread_id or not isinstance(thread_id, str):
        return "failed", "missing Codex conversation id"
    cmd = ["codex", "queue", "--thread", thread_id, "--message", line, "--resume"]
    try:
        r = (runner or subprocess.run)(cmd, capture_output=True, text=True, timeout=15)
    except FileNotFoundError:
        return "failed", "codex CLI not found in PATH"
    except subprocess.TimeoutExpired:
        return "failed", "codex queue timed out after 15s"
    except OSError as exc:
        return "failed", f"codex queue failed to start: {exc}"
    combined = " ".join((r.stdout + "\n" + r.stderr).split())
    if r.returncode != 0:
        return "failed", combined or f"codex queue exited {r.returncode}"
    low = combined.lower()
    if "could not resume" in low or "warning:" in low:
        return "queued_unresumed", combined
    return "dispatched", combined or f"queued for thread {thread_id}"


def _verified_holder_tty(held, pid_alive=None, proc_info=None):
    """Return the lock holder's recorded Terminal tty only when its non-daemon process is still alive on that tty."""
    sess = held.get("session") if isinstance(held.get("session"), dict) else {}
    tty = sess.get("tty")
    if not tty or sess.get("shared_daemon"):
        return None
    proc = held.get("agent") if isinstance(held.get("agent"), dict) else {}
    pid, started = proc.get("pid"), proc.get("started")
    if not pid:
        return None
    if not (pid_alive or _pid_alive)(pid):
        return None
    info_fn = proc_info or _pid_info
    cur_started, cur_tty, _ = info_fn(pid)
    if not started or cur_started != started:
        return None
    if cur_tty != tty:
        return None
    return tty


def _match_holder_terminals(held, live, pid_alive=None, proc_info=None):
    """Match ONLY Terminal windows belonging to the lock holder (H613). Never falls back to unrelated windows
    when a holder is known. Returns (matched_targets, skipped_window_names)."""
    holder = (held or {}).get("holder") or ""
    holder_agent = (held or {}).get("holder_agent")
    sess = (held or {}).get("session") if isinstance((held or {}).get("session"), dict) else {}
    held_tty = None if sess.get("shared_daemon") else sess.get("tty")
    if not holder:
        return [i for i in live if i.get("tty")], []

    def compatible(entry):
        e_agent = entry.get("agent")
        if holder_agent and e_agent and e_agent != holder_agent:
            return False
        if holder_agent in ("codex", "gemini") and str(entry.get("name", "")).startswith("window: "):
            return False
        return True

    compat = [i for i in live if i.get("tty") and compatible(i)]
    matched = [i for i in compat if i.get("name") == holder]
    if not matched and held_tty:
        # A title on a reused tty does not establish ownership.
        if any(i.get("tty") == held_tty and i.get("named") and i.get("name") != holder for i in live):
            return [], [i.get("name", "?") for i in live]
        v_tty = _verified_holder_tty(held, pid_alive=pid_alive, proc_info=proc_info)
        if v_tty:
            matched = [{"name": holder, "tty": v_tty, "agent": holder_agent}]
    matched_ids = {id(i) for i in matched}
    skipped = [i.get("name", "?") for i in live if id(i) not in matched_ids]
    return matched, skipped


def _active_reasons_from_conds(conds, holds=()):
    """Extract active wake reason strings grouped by kind from hopper_wake_conditions output."""
    by_kind = {}
    for key in conds or ():
        kind = key[0]
        if kind == "paused":
            by_kind.setdefault("paused", set()).update(pause_reasons(key, holds))
        elif kind in ("stale", "launch_timeout", "quota_relaunch_failed"):
            by_kind.setdefault("urgent", set()).add(f"{kind} {key[1]} {key[2]}")
    return by_kind


def _pending_resolution(pending, held, active_by_kind=None):
    """Return ('handover'|'acknowledged'|'resolved', why) if pending wake is no longer active, else None."""
    if not isinstance(pending, dict) or not pending.get("kind"):
        return None
    import integrator
    holder = (held or {}).get("holder") or ""
    p_holder = pending.get("holder") or ""
    if p_holder and holder != p_holder:
        return "handover", f"lock moved from {p_holder} to {holder or 'nobody'}"
    if holder and p_holder == holder:
        seen_ts = integrator.seen_timestamp(held)
        base_seen = pending.get("lock_seen_at_create")
        created_at = pending.get("created_at") or 0
        if seen_ts is not None and seen_ts >= int(created_at):
            if (base_seen is not None and seen_ts > base_seen) or (base_seen is None and seen_ts >= int(created_at)):
                return "acknowledged", f"{holder} active on lock at {hhmm(seen_ts)}"
    if active_by_kind is not None:
        p_reasons = set(pending.get("reasons") or [])
        if p_reasons and not (p_reasons & active_by_kind.get(pending["kind"], set())):
            return "resolved", "pending work resolved"
    return None


def acknowledge_integrator_wake(root, holder, now=None, out=None):
    """Explicitly mark a pending wake acknowledged by `holder` and record its reasons for H463 deduplication."""
    if not holder:
        return False
    with _seen_lock(root):
        rec = _read_json_file(hopper_seen_path(root))
        pending = rec.get("pending")
        if not isinstance(pending, dict) or (pending.get("holder") and pending.get("holder") != holder):
            return False
        if pending.get("reasons"):
            acked = set(rec.get("woke", {}).get(holder, [])) | set(pending["reasons"])
            rec.setdefault("woke", {})[holder] = sorted(acked)
        rec.pop("pending", None)
        _write_json_file(hopper_seen_path(root), rec)
    if out:
        out(f"{hhmm(now or time.time())} wake acknowledged by {holder}")
    return True


def _record_wake(record, text):
    """Hand a wake's delivery or acknowledgement to the caller's recorder (a queue event in hopper_step, H615)."""
    if record:
        try:
            record(text)
        except Exception:
            pass


def reconcile_integrator_wake(root, conds, now, out=print, record=None):
    """Clear a pending wake once acknowledged, handed over, or resolved; promote acknowledged reasons (H613)."""
    import integrator
    held = integrator.read(integrator.lock_path(root)) or {}
    with _seen_lock(root):
        rec = _read_json_file(hopper_seen_path(root))
        pending = rec.get("pending")
        if not isinstance(pending, dict):
            return None
        active_by_kind = _active_reasons_from_conds(conds, rec.get("holds", {}))
        res = _pending_resolution(pending, held, active_by_kind)
        if res is not None:
            kind, _ = res
            if kind == "acknowledged" and pending.get("holder"):
                acked = set(rec.get("woke", {}).get(pending["holder"], [])) | set(pending.get("reasons") or [])
                rec.setdefault("woke", {})[pending["holder"]] = sorted(acked)
                out(f"{hhmm(now)} wake acknowledged by {pending['holder']}")
                _record_wake(record, f"wake acknowledged by {pending['holder']}")
            rec.pop("pending", None)
            _write_json_file(hopper_seen_path(root), rec)
            return kind
        if pending.get("reasons"):
            still = sorted(set(pending["reasons"]) & active_by_kind.get(pending["kind"], set()))
            if still and still != pending["reasons"]:
                pending["reasons"] = still
                _write_json_file(hopper_seen_path(root), rec)
    return None


def pending_integrator_wake(root, now=None, conds=None):
    """Read-only view of any unresolved, unacknowledged pending integrator wake, or None."""
    import integrator
    rec = _read_json_file(hopper_seen_path(root))
    pending = rec.get("pending")
    if not isinstance(pending, dict):
        return None
    held = integrator.read(integrator.lock_path(root)) or {}
    active_by_kind = _active_reasons_from_conds(conds, rec.get("holds", {})) if conds is not None else None
    if _pending_resolution(pending, held, active_by_kind) is not None:
        return None
    return dict(pending)


def _make_pending(holder, kind, reasons, detail, now, seen_ts, waiter_state, waiter_pid, *,
                  status="pending", channel="none", target="", reason="", dispatched_at=None,
                  last_attempt_at=None, next_retry_at=None, attempts=0):
    return {
        "holder": holder, "kind": kind, "reasons": list(reasons), "detail": detail,
        "status": status, "verified": False, "channel": channel, "target": target, "reason": reason,
        "created_at": now, "lock_seen_at_create": seen_ts, "dispatched_at": dispatched_at,
        "last_attempt_at": last_attempt_at, "next_retry_at": now if next_retry_at is None else next_retry_at,
        "attempts": attempts, "max_attempts": MAX_WAKE_ATTEMPTS,
        "waiter_state": waiter_state, "waiter_pid": waiter_pid,
    }


def format_pending_wake(pending, now=None):
    """One-line summary of an unverified/undelivered pending integrator wake for Hopper and tick."""
    who = pending.get("holder") or "integrator"
    detail = pending.get("detail") or ", ".join(pending.get("reasons") or ())
    reason = pending.get("reason") or pending.get("status") or "unverified"
    attempts = int(pending.get("attempts") or 0)
    max_attempts = int(pending.get("max_attempts") or MAX_WAKE_ATTEMPTS)
    if attempts >= max_attempts:
        retry_note = f"retries exhausted {attempts}/{max_attempts}; awaiting acknowledgement or resolution"
    elif pending.get("next_retry_at"):
        retry_note = f"attempt {attempts}/{max_attempts}, next retry {hhmm(pending['next_retry_at'])}"
    else:
        retry_note = f"attempt {attempts}/{max_attempts}"
    return f"pending wake for {who}: {detail} — {reason} ({retry_note})"


def wake_open_integrator(root, live, detail, now, out=print, typer=None, codex_queuer=None,
                         reasons=None, kind="paused", urgent=False, pid_alive=None, proc_info=None, record=None):
    """Route a wake to the ACTUAL integrator (P97, H613) without ever sending a holder's alert to a different session.
    Distinguishes attempted dispatch from acknowledgement, tracks a pending wake with bounded retries, and supports
    exact Terminal delivery plus `codex queue --thread <id> --resume` for Codex conversations. -> True iff dispatched."""
    import integrator
    quiet = _settings()["integrator"]["integrator_quiet_minutes"]
    quiet_secs = quiet * 60
    held = integrator.read(integrator.lock_path(root)) or {}
    holder = held.get("holder") or ""
    holder_agent = held.get("holder_agent")
    seen_ts = integrator.seen_timestamp(held) if holder else None
    waiter = hopper_waiter_status(root, now=now, pid_alive=pid_alive, proc_info=proc_info)
    sess = held.get("session") if isinstance(held.get("session"), dict) else {}
    codex_tid = sess.get("session_id") if holder_agent == "codex" else None

    with _seen_lock(root):
        rec = _read_json_file(hopper_seen_path(root))
        existing = rec.get("pending")
        if isinstance(existing, dict):
            res = _pending_resolution(existing, held)
            if res is not None:
                res_kind, _ = res
                if res_kind == "acknowledged" and existing.get("holder"):
                    acked = set(rec.get("woke", {}).get(existing["holder"], [])) | set(existing.get("reasons") or [])
                    rec.setdefault("woke", {})[existing["holder"]] = sorted(acked)
                    out(f"{hhmm(now)} wake acknowledged by {existing['holder']}")
                    _record_wake(record, f"wake acknowledged by {existing['holder']}")
                rec.pop("pending", None)
                existing = None
                _write_json_file(hopper_seen_path(root), rec)

        reason_list = sorted(set(reasons)) if reasons is not None else [detail]
        acked = set(rec.get("woke", {}).get(holder, [])) if holder else set()
        if kind == "paused" or urgent:
            if reasons is not None and not reason_list:
                return False
            if holder and not (set(reason_list) - acked):
                return False

        if isinstance(existing, dict) and existing.get("holder") == holder and existing.get("kind") == kind:
            prev_reasons = set(existing.get("reasons") or [])
            new_items = (set(reason_list) - prev_reasons) - acked
            gained_channel = bool(existing.get("status") == "undeliverable" and codex_tid and codex_tid != existing.get("target"))
            if new_items or gained_channel:
                existing["reasons"] = reason_list
                existing["detail"] = detail
                existing["attempts"] = 0
                existing["next_retry_at"] = now
                existing["max_attempts"] = MAX_WAKE_ATTEMPTS
                existing["lock_seen_at_create"] = seen_ts
            else:
                if existing.get("attempts", 0) >= existing.get("max_attempts", MAX_WAKE_ATTEMPTS):
                    return False
                if now < (existing.get("next_retry_at") or 0):
                    return False
            pending = existing
        elif isinstance(existing, dict) and existing.get("holder") == holder and not urgent and existing.get("kind") != "paused":
            # Keep an active urgent wake (stale / launch_timeout / quota_relaunch_failed) visible until handled.
            return False
        else:
            if not urgent and holder and integrator.recent_age(now, seen_ts, quiet) is not None:
                return False
            if not urgent and not holder and integrator.recent_age(now, _woke_at(root), quiet) is not None:
                return False
            pending = _make_pending(holder, kind, reason_list, detail, now, seen_ts, waiter["state"], waiter.get("pid"))

    if holder:
        line = (f"[hopper] {detail}. Integrator {holder}: run python3 tools/INTEGRATOR_TICK.py --as {shlex.quote(holder)}, "
                f"handle the queue, then run python3 02_Habits/WHEN_YOU_START_THE_HOPPER_WAIT_FOR_IT.py in the background.")
    else:
        line = (f"[hopper] Work has paused: {detail}. If you hold the integrator lock: review, answer and merge, then run "
                f"python3 02_Habits/WHEN_YOU_START_THE_HOPPER_WAIT_FOR_IT.py in the background. If you don't, ignore this.")
    line = " ".join(line.split()).replace("\\", "/").replace('"', "'")

    targets, skipped = _match_holder_terminals(held, live, pid_alive=pid_alive, proc_info=proc_info)
    dispatched = False
    status, channel, target, reason = "undeliverable", "none", "", ""

    if targets:
        typed_names = []
        for t in targets:
            ok = typer(t, line) if typer else type_into_terminal(t["tty"], line)
            if ok:
                typed_names.append(t["name"])
        if typed_names:
            dispatched = True
            status, channel = "dispatched", "terminal"
            target = ", ".join(typed_names)
            reason = f"typed into {target}, awaiting acknowledgement"
        else:
            status, channel = "failed", "terminal"
            target = ", ".join(t["name"] for t in targets)
            reason = f"terminal typing failed for {target}"
    elif holder and holder_agent == "codex" and codex_tid:
        channel, target = "codex_queue", codex_tid
        res = (codex_queuer or _queue_codex_thread)(codex_tid, line)
        if isinstance(res, tuple):
            q_status, q_msg = res
        else:
            q_status, q_msg = ("dispatched" if res else "failed"), ("queued" if res else "codex queue returned False")
        if q_status == "dispatched":
            dispatched = True
            status = "dispatched"
            reason = f"queued via codex queue --resume for {codex_tid}, awaiting acknowledgement"
        elif q_status == "queued_unresumed":
            status = "queued_unresumed"
            reason = q_msg
        else:
            status = "failed"
            reason = q_msg
    else:
        if holder and holder_agent == "codex":
            base = f"codex holder {holder} has no recorded conversation id (shared daemon pid cannot identify a conversation)"
        elif holder and holder_agent == "gemini":
            base = f"no supported direct wake channel for gemini holder {holder}"
        elif holder:
            base = f"no matching terminal for holder {holder}"
        else:
            base = "no open integrator terminal with a tty"
        if skipped:
            base += f"; skipped unrelated windows: {', '.join(skipped)}"
        reason = base

    if waiter["state"] == "dead":
        reason += f"; waiter pid {waiter['pid']} died"

    was = pending.get("status")
    with _seen_lock(root):
        rec = _read_json_file(hopper_seen_path(root))
        pending["attempts"] = int(pending.get("attempts") or 0) + 1
        pending["last_attempt_at"] = now
        pending["next_retry_at"] = now + quiet_secs
        pending["status"] = status
        pending["channel"] = channel
        pending["target"] = target
        pending["reason"] = reason
        pending["verified"] = False
        pending["waiter_state"] = waiter["state"]
        pending["waiter_pid"] = waiter.get("pid")
        if dispatched:
            pending["dispatched_at"] = now
        rec["pending"] = pending
        _write_json_file(hopper_seen_path(root), rec)
    if pending["attempts"] == 1 or status != was or pending["attempts"] >= pending.get("max_attempts", MAX_WAKE_ATTEMPTS):
        _record_wake(record, f"wake {status} to {holder or target or 'nobody'} via {channel} "
                             f"(attempt {pending['attempts']}/{pending.get('max_attempts', MAX_WAKE_ATTEMPTS)}): "
                             f"{detail[:100]}")
    if dispatched:
        with open(hopper_woke_path(root), "w", encoding="utf-8") as f:
            f.write(str(now))
        out(f"{hhmm(now)} wake dispatched to {holder or target} via {channel} "
            f"(unverified, attempt {pending['attempts']}/{pending['max_attempts']}): {detail}")
    else:
        out(f"{hhmm(now)} {format_pending_wake(pending, now=now)}")
    return dispatched


def watcher_told_path(cwd=None):
    return os.path.join(common_dir(cwd), "napkin-watcher-told.json")


def tell_watcher_question(root, key, j, now, out=print, typer=None, finder=None):
    """Type a worker's question for William into the hopper watcher's window, once per question (William, 2026-12-07:
    his questions go straight to somewhere he can answer). -> True if typed. No live watcher: False, tried next poll."""
    told_file = watcher_told_path(root)
    try:
        with open(told_file, encoding="utf-8") as f:
            told = json.load(f)
    except (OSError, ValueError):
        told = []
    mark = f"{key[1]}@{key[2]}"
    if mark in told:
        return False
    w = live_watcher(root, finder=finder)
    tty = ((w or {}).get("window") or {}).get("tty")
    if not tty:
        return False
    jid = key[1]
    line = (f"[hopper] Question for William from {jid} ({j.get('agent', '')}): {j.get('question', '')} -- Show it to "
            f"William word for word now (with any file it names). When he answers, run: python3 "
            f"tools/ANSWER_A_WORKERS_QUESTION.py {jid} '<his words>' --from william")
    line = " ".join(line.split()).replace("\\", "/").replace('"', "'")
    ok = typer(tty, line) if typer else type_into_terminal(tty, line)
    if ok:
        told = (told + [mark])[-50:]
        with open(told_file, "w", encoding="utf-8") as f:
            json.dump(told, f)
        out(f"{hhmm(now)} {jid}'s question for William sent to the hopper watcher {w['session']}")
    return ok


HOLDER_ACTIVE_MIN = 30


def _active_lock_holder(root, now):
    """The integrator lock's holder if it was active in the last HOLDER_ACTIVE_MIN minutes, else None."""
    try:
        import integrator
        held = integrator.read(integrator.lock_path(root))
        seen = datetime.datetime.strptime(held["seen"], "%Y-%m-%d %H:%M:%S").timestamp()
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return held.get("holder") if now - seen < HOLDER_ACTIVE_MIN * 60 else None


def _integrator_pause_wait(root, launched, now, finder=None, detail="", out=print, typer=None,
                           codex_queuer=None, reasons=None, kind="paused", urgent=False,
                           pid_alive=None, proc_info=None, record=None):
    """Why the hopper isn't launching an integrator, or None when it can (P74, P97, H613):
    respects active lock quiet period, wakes the actual holder (never a different session), surfaces pending wakes
    when delivery cannot be verified, and preserves one integrator."""
    import integrator
    quiet = _settings()["integrator"]["integrator_quiet_minutes"]
    held = integrator.read(integrator.lock_path(root)) or {}
    holder = held.get("holder") or ""
    holder_agent = held.get("holder_agent")
    seen_ts = integrator.seen_timestamp(held) if holder else None
    if holder and not urgent and integrator.recent_age(now, seen_ts, quiet) is not None:
        return f"integrator {holder} active on the lock in the last {quiet} min; not launching another"
    live = (finder or live_integrators)()
    if holder or live:
        woke = wake_open_integrator(root, live, detail, now, out=out, typer=typer, codex_queuer=codex_queuer,
                                    reasons=reasons, kind=kind, urgent=urgent, pid_alive=pid_alive, proc_info=proc_info,
                                    record=record)
    else:
        woke = False
    pending = pending_integrator_wake(root, now=now)
    if woke:
        who = holder or ", ".join(i["name"] for i in live)
        return f"wake dispatched to {who} (unverified); not launching another"
    active_holder = _active_lock_holder(root, now)
    if active_holder:
        extra = f"; {format_pending_wake(pending, now=now)}" if pending else ""
        return f"integrator {active_holder} active on the lock in the last {HOLDER_ACTIVE_MIN} min{extra}; not launching another"
    if live:
        names = ", ".join(i["name"] for i in live)
        extra = f"; {format_pending_wake(pending, now=now)}" if pending else ""
        return f"integrator open ({names}){extra}; not launching another"
    if holder:
        agent_pid = (held.get("agent") or {}).get("pid") if isinstance(held.get("agent"), dict) else None
        holder_alive = bool(agent_pid and (pid_alive or _pid_alive)(agent_pid))
        if holder_agent in ("codex", "gemini") or holder_alive:
            extra = f": {format_pending_wake(pending, now=now)}" if pending else ""
            return f"integrator lock held by {holder}{extra}; not launching another"
        if kind == "paused" and reasons is not None:
            rec = _read_json_file(hopper_seen_path(root))
            if not (set(reasons) - set(rec.get("woke", {}).get(holder, []))):
                return f"integrator {holder} already acknowledged this pause; not launching another"
        if pending:
            return f"{format_pending_wake(pending, now=now)}; not launching another"
    at = launched.get("at")
    if at and now - at < 300:
        return f"integrator launched {int((now - at) // 60)} min ago"
    return None


def _pid_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def _running_pid(path):
    try:
        pid = int(open(path, encoding="utf-8").read().strip())
    except (OSError, ValueError):
        return None
    if pid != os.getpid() and _pid_alive(pid):
        return pid
    return None


def _claim_pid(path):
    existing = _running_pid(path)
    if existing is not None:
        return existing
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"{os.getpid()}\n")
    return None


def _release_pid(path):
    try:
        if int(open(path, encoding="utf-8").read().strip()) == os.getpid():
            os.unlink(path)
    except (OSError, ValueError):
        pass


def _running_hopper_pid(cwd):
    return _running_pid(hopper_pid_path(cwd))


def _claim_hopper_pid(cwd):
    return _claim_pid(hopper_pid_path(cwd))


def _release_hopper_pid(cwd):
    _release_pid(hopper_pid_path(cwd))


# Quota routing (P78, William, 2026-11-28): the floors, Gemini's freshness and the routes are in
# tools/hopper_settings.toml (read each poll; tools/hopper_settings.py checks it and supplies the defaults).
def _settings():
    import hopper_settings       # here, not at the top: job.py also runs alone in the tests' small fixture repos
    return hopper_settings.load()


def _quota_left(agent, now, resets=None):
    """{bucket: fraction left} for one agent: tools/quota.py, the one reader (H348)."""
    import quota
    return quota.quota_left(agent, now, resets)


def quota_low(now=None):
    """{agent: True} for each agent at or under its 5-hour or weekly quota floor (hopper_settings.toml)."""
    now = now or time.time()
    return {a: any(_at_or_under(v, _floor(a, k)) for k, v in _quota_left(a, now).items()) for a in AGENTS}


def _at_or_under(left, floor):
    """At or under a quota floor. Readings are whole percents taken from 1, so 3% left arrives as
    0.030000000000000027: compare in whole hundredths, or a reading equal to the floor counts as above it
    (2026-12-18: H618 went to Codex at 3% weekly with a 3% floor)."""
    return round(left * 100, 6) <= round(floor * 100, 6)


def _floor(agent, bucket):
    """The floor for one of _quota_left's buckets: "<agent>-5h", else the weekly one."""
    return _settings()["quota_floor_5h" if bucket.endswith("-5h") else "quota_floor_weekly"][agent]


def _agent_quota_line(agent, now, low=None):
    """Format one agent's 5-hour and weekly quota left and floor verdict (P83, P84)."""
    low = quota_low(now) if low is None else low
    resets = {}
    left = _quota_left(agent, now, resets)
    parts = []
    for label, buckets in (("5-hour", (f"{agent}-5h",)), ("weekly", (f"{agent}-weekly", f"{agent}-7d"))):
        key = next((b for b in buckets if b in left), None)
        if key is None:
            parts.append(f"{label} unknown")
            continue
        when = ""
        if key in resets:
            at = datetime.datetime.fromtimestamp(resets[key])
            today = at.date() == datetime.datetime.fromtimestamp(now).date()
            when = f" (resets {at:%H:%M})" if today else f" (resets {at:%a %d %b %H:%M})"
        parts.append(f"{label} {left[key]:.0%} left{when}")
    floors = f"floors: 5-hour {_floor(agent, f'{agent}-5h'):.0%}, weekly {_floor(agent, f'{agent}-weekly'):.0%}"
    verdict = f"NO new jobs (at or under a floor; {floors})" if low[agent] else f"gets new jobs ({floors})"
    return f"{agent.capitalize()}: {', '.join(parts)}; {verdict}"


def quota(out=print, now=None):
    """One line per agent: its 5-hour and weekly quota left, when each resets, and whether the hopper gives it jobs."""
    now = now or time.time()
    low = quota_low(now)
    for agent in AGENTS:
        out(_agent_quota_line(agent, now, low=low))
    return 0


def _override_wait_reason(root, st, j, jobs, order, claims, pace, owner, now=None):
    """Why an overridden job isn't takeable yet, or None if it's next to launch (P84)."""
    t = time.time() if now is None else now
    resolved = resolve_dependencies(jobs, st)
    rj = next((x for x in resolved if x["id"] == j["id"]), j)
    if rj["kind"] == "queued":
        return f"queued after {rj['waits']}" if rj.get("waits") else "queued"
    if pace_limit(pace):
        pacing = _pacing_jobs(st, root=root, now=t)
        due_held = [k for k, _ in _due_quota_waits(root, st, t, order=order)]
        if len(pacing) + len(due_held) >= pace_limit(pace):
            parts = []
            if pacing:
                parts.append(f"{', '.join(pacing)} active")
            if due_held:
                parts.append(f"{', '.join(due_held)} waiting to resume")
            return f"pace is {pace} ({'; '.join(parts)})"
    picked, why = takeable(root, st, owner, jobs, order, claims, pace=pace, now=t)
    if picked and picked["id"] == j["id"]:
        return None
    own_why = [w for w in (why or []) if w.startswith(f"{j['id']}:")]
    if own_why:
        return own_why[0].split(": ", 1)[1]
    if picked:
        return f"behind {picked['id']} in Order"
    return "waiting"


def send_job(cwd, jid, target, session, cancel=False, out=print, now=None, finder=None, start_now=False):
    """Record or cancel a one-launch agent[:model] override for a job, past routes, For: and quota floor (P84);
    start_now also launches it at the hopper's next poll beside the running work, past the pace (P88)."""
    now = now or time.time()
    root = main_root(cwd)
    if not _authorized_controller(root, session, "send a job", out=out, finder=finder):
        return 1
    jid = (jid or "").upper()
    if cancel:
        with locked(state_path(root)) as st:
            ov = st.get("overrides", {}).pop(jid, None)
        if ov is None:
            out(f"no override pending for {jid}")
        else:
            was = ov["agent"] + (f":{ov['model']}" if ov.get("model") else "")
            out(f"cancelled override for {jid} (was {was})")
        return 0
    agent, _, model = (target or "").partition(":")
    agent = agent.lower()
    model = model.strip() or None
    if agent not in AGENTS:
        out(f"refused: unknown agent {agent!r} (use {', '.join(AGENTS)})")
        return 1
    jobs, order = main_view(root)
    pace, _ = main_pace(root)
    claims = branch_claims(root)
    j = next((x for x in jobs if x["id"] == jid), None)
    if j is None:
        out(f"refused: {jid} is not an open or queued job")
        return 1
    if j["kind"] not in ("ready", "queued"):
        out(f"refused: {jid} is {j['kind']}, not open or queued")
        return 1
    with locked(state_path(root)) as st:
        s = st["jobs"].get(jid, {})
        if s.get("state") in ACTIVE or s.get("state") == "merged":
            out(f"refused: {jid} is already {s['state']}")
            return 1
        if jid in st.get("launched", {}):
            out(f"refused: {jid} is already launched ({st['launched'][jid].get('agent')})")
            return 1
        ov = {"agent": agent}
        if model is not None:
            ov["model"] = model
        if start_now:
            ov["now"] = True
        st.setdefault("overrides", {})[jid] = ov
        owner = j.get("brand") or agent
        if start_now:
            wait_reason = start_now_check(root, st, jid, owner, jobs, order, claims)[1]
        else:
            wait_reason = _override_wait_reason(root, st, j, jobs, order, claims, pace, owner, now=now)
    eff_model = model or _settings()["models"][agent]
    out(f"override set: {jid} -> {agent}:{eff_model}" + ("" if model else " (from settings)"))
    out(_agent_quota_line(agent, now))
    if wait_reason:
        out(f"{jid} waits: {wait_reason}")
    elif start_now:
        out(f"{jid} launches at the hopper's next poll (within {WATCH_POLL} s), beside any running job"
            if _running_hopper_pid(root) is not None else f"no hopper is running: {jid} launches when one starts")
    return 0


def start_now_check(root, st, jid, agent, jobs, order, claims=None):
    """(job, None) when a job sent out now (P88) can start beside the running work, else (None, why). The
    one-at-a-time pace doesn't hold it back; its waits must be merged and its Touches clear of every active job."""
    active = {k for k, s in st["jobs"].items() if s.get("state") in ACTIVE}
    pool = [x for x in resolve_dependencies(jobs, st) if x["id"] == jid or x["id"] in active]
    picked, why = takeable(root, st, agent, pool, order, claims, pace="all at once")
    if picked and picked["id"] == jid:
        return picked, None
    own = [w.split(": ", 1)[1] for w in why or [] if w.startswith(f"{jid}:")]
    if own:
        return None, own[0]
    j = next((x for x in pool if x["id"] == jid), None)
    if j and j["kind"] == "queued":
        return None, f"queued after {j['waits']}" if j.get("waits") else "queued"
    if picked:
        return None, f"{picked['id']}, returned to {agent}, resumes first"
    return None, "waiting"


def _sent_now(root, st, jobs, order, claims):
    """(job, agent, model) for the first job sent out now (P88) that can start, or None."""
    for jid, ov in sorted(st.get("overrides", {}).items()):
        if not ov.get("now") or jid in st.get("launched", {}):
            continue
        j = next((x for x in jobs if x["id"] == jid), None)
        if j is None:
            continue
        owner = j.get("brand") or ov["agent"]
        picked, _ = start_now_check(root, st, jid, owner, jobs, order, claims)
        if picked:
            return picked, ov["agent"], ov.get("model")
    return None


_GEOM_RE = re.compile(
    r"(inference|plane_fit|fillet|push|loft|profiles|rotate|mirror|hole|move_tool|chamfer|arc|curve)",
    re.I,
)
_UNDO_DOC_RE = re.compile(r"(document\.gd|history|replay|session\.py|undo)", re.I)


def _is_app_code(path):
    """Whether path is production app code under worker/, viewport/, or tools/ (same rule as H542/H549)."""
    name = os.path.basename(path)
    if name.startswith("test_"):
        return False
    if path.startswith("worker/") and path.endswith(".py"):
        return not (path.startswith("worker/scenario/") or path.startswith("worker/tests/"))
    if path.startswith("viewport/") and path.endswith(".gd"):
        return not path.startswith("viewport/tests/")
    if path.startswith("tools/") and path.endswith(".py"):
        return True
    return False


def touches_score(touches):
    """(score, app_code_count) from Touches paths using H542's 0-5 rubric (T364, P109)."""
    paths = touches.keys() if isinstance(touches, dict) else touches
    code_files = [p for p in paths if _is_app_code(p)]
    n_code = len(code_files)
    parts = {p.split("/", 1)[0] for p in code_files if p.startswith(("worker/", "viewport/", "tools/"))}
    score = 0
    if n_code >= 4:
        score += 2
    elif n_code >= 2:
        score += 1
    if len(parts) >= 2:
        score += 1
    if any(p.startswith("worker/") or _UNDO_DOC_RE.search(p) for p in code_files):
        score += 1
    if any(_GEOM_RE.search(p) for p in code_files):
        score += 1
    return score, n_code


def route_size(job):
    """Bug work is large. Otherwise use the Touches score, or For: without app code."""
    if job.get("bug_route"):
        return "large"
    score, n_code = touches_score(job.get("touches") or ())
    if n_code == 0:
        return job["for"]
    if score <= 1:
        return "small"
    if score <= 3:
        return "medium"
    return "large"


def _job_routes(job, settings):
    """P111: a bug or investigation gets its own models even for a one-file change."""
    if job.get("bug_route"):
        return settings["routes"]["bug"]
    return settings["routes"].get(route_size(job), [])


def _pick_route(job, low, rng=None):
    """(agent, model, routed) the hopper launches for a job given {agent: low}, or None when all are low."""
    s = _settings()
    rr = s.get("random_routing") or {}
    share = rr.get("share", 0.0)
    pool = rr.get("pool") or ()
    if not job.get("bug_route") and not job.get("brand") and share > 0 and pool:
        eligible = [(a, m) for a, m in pool if not low.get(a)]
        if eligible and (rng or random).random() < share:
            agent, model = (rng or random).choice(eligible)
            return agent, model, "random"
    route = _job_routes(job, s)
    if job.get("brand"):
        route = [(a, m) for a, m in route if a == job["brand"]]
        if not route and not job.get("bug_route"):
            route = [(job["brand"], None)]
    for agent, model in route:
        if not low.get(agent):
            return agent, model, "rule"
    return None


def route_for(job, low, rng=None):
    """(agent, model) the hopper launches for a job given {agent: low}, or None when all are low (P89, P109). A job
    bound to a brand (P95) takes only that brand's entries in its route, or the brand at its default model."""
    picked = _pick_route(job, low, rng=rng)
    return (picked[0], picked[1]) if picked else None


def may_take(job, agent):
    """Whether an agent may take a job unlaunched (P95, P109): its brand when it has one, else any agent its route
    names."""
    if job.get("brand"):
        return job["brand"] == agent
    return any(a == agent for a, _ in _job_routes(job, _settings()))


def _next_hopper_candidate(root, st, jobs, order, claims, pace, low=None, rng=None, now=None):
    """(job, agent, model, routed): a returned job first, resumed by its own agent (H196); else the first entry in
    Order that is takeable, launched for whoever _pick_route picks. (None, None, None, None) when nothing can launch.
    One job per agent at a time (William, 2026-12-04: so each job's share of that agent's budget can be measured):
    an agent with a job in progress, waiting, or launched and not yet taken is passed over as if at its floor."""
    busy = {s.get("agent") for s in st["jobs"].values() if s.get("state") in ("in progress", "waiting")}
    busy |= {info.get("agent") for info in st.get("launched", {}).values()}
    low = dict(low or {}, **{a: True for a in busy if a})
    for j in ordered(jobs, order):
        s = st["jobs"].get(j["id"], {})
        if s.get("state") == "returned" and s.get("agent") not in busy:
            picked, _ = takeable(root, st, s.get("agent"), jobs, order, claims, pace=pace, now=now)
            if picked and picked["id"] == j["id"]:
                if picked.get("bug_route") and not s.get("resume_cmd"):
                    route = _pick_route(dict(picked, brand=s["agent"]), low)
                    if route is None:
                        continue
                    return picked, *route
                return picked, s.get("agent"), None, s.get("routed", "rule")
    for j in ordered(jobs, order):
        if st["jobs"].get(j["id"], {}).get("state") == "returned":
            continue
        ov = st.get("overrides", {}).get(j["id"])
        rec = _bakeoff().building(st, j["id"])
        if rec:
            ov = _bakeoff().override_for(_bakeoff().assignment(rec))
        if ov:
            agent, model, routed = ov["agent"], ov.get("model"), "rule"
            if ov.get("bakeoff") and low.get(agent):     # H483: a contender at its quota floor waits; it isn't swapped
                continue
        else:
            route = _pick_route(j, low, rng=rng)
            if route is None:
                continue
            agent, model, routed = route
        owner = agent if rec else j.get("brand") or agent
        picked, _ = takeable(root, st, owner, jobs, order, claims, pace=pace,
                               allow={j["id"]} if rec or routed == "random" else None, now=now)
        if picked and picked["id"] == j["id"]:
            return picked, agent, model, routed
    return None, None, None, None


def paused_line(done_ids, waiting_jobs):
    """Format the all-work-paused wake line (P74, H197)."""
    parts = []
    if done_ids:
        parts.append("review " + ", ".join(sorted(done_ids)))
    if waiting_jobs:
        qs = [f"{jid} ({'integrator' if j.get('question_kind') == 'scope' else 'William'}) {j.get('question', '')}"
              for jid, j in sorted(waiting_jobs)]
        parts.append("questions: " + "; ".join(qs))
    return "paused: " + "; ".join(parts)


def _abandon_launch_window(st, jid, info):
    """Queue a never-claimed launch window for closure and detach it from any job record (H596)."""
    win = info.get("window")
    if not isinstance(win, dict):
        return False
    abandoned = st.setdefault("abandoned_windows", [])
    key = _window_key(win)
    if not any(isinstance(w, dict) and _window_key(w) == key for w in abandoned):
        abandoned.append(dict(win, job=jid, agent=info.get("agent")))
    j = st.get("jobs", {}).get(jid)
    if j and j.get("state") not in TAKEN and all(key) and isinstance(j.get("windows"), list):
        j["windows"] = [w for w in j["windows"] if not (isinstance(w, dict) and _window_key(w) == key)]
    return True


def hopper_wake_conditions(root, st, jobs, order, now, claims=None, pace="all at once", procs=None, mutate=False):
    """Active hopper wake conditions as {seen_key: detail} (H196, H197), shared by hopper_step and hopper_wait."""
    conds = {}
    claims = branch_claims(root) if claims is None else claims
    if mutate:
        end_archived_takes(st, jobs, now)
    for k, j in st["jobs"].items():
        if j.get("state") in WORKING:
            act = refresh(root, j, now, (procs or {}).get(k))
            qw = quota_waiting(j, act, now)
            if j["state"] == "in progress" and stale(j, act, now) and not qw:
                conds[("stale", k, act)] = (
                    f"stale: {k} ({j.get('agent')}) no beat since {hhmm(act)}: check {j.get('branch')} in {j.get('worktree')}{running_note(j, (procs or {}).get(k))}"
                )
            elif qw:
                alert = _quota_relaunch_alert(k, j, qw)
                if alert:
                    conds[("quota_relaunch_failed", k, qw.get("failures", 0))] = alert
    launched = st.get("launched", {})
    for jid, info in list(launched.items()):
        if st["jobs"].get(jid, {}).get("state") in TAKEN:
            if mutate:
                launched.pop(jid, None)
        elif now - info.get("at", 0) >= LAUNCH_TIMEOUT:
            if mutate:
                launched.pop(jid, None)
                # the worker never took its job (out of quota, stuck at a prompt): its window is closed with the
                # merged ones', not left open (William, 2026-12-04: twelve idle Codex windows one night)
                _abandon_launch_window(st, jid, info)
            mins = int((now - info.get("at", 0)) // 60)
            conds[("launch_timeout", jid, info.get("at"))] = (
                f"launch timeout: {jid} ({info.get('agent')}) hasn't taken its job in {mins} min"
            )
    for k, j in st["jobs"].items():     # William's question goes to the hopper watcher at once (William, 2026-12-07);
        if j.get("state") == "waiting" and j.get("question_kind") != "scope":   # the integrator's wait for the batch
            conds[("question", k, j.get("since"))] = f"question: {k} asks William: {j.get('question', '')}"
    running = _pacing_jobs(st, root=root, now=now, procs=procs)     # waiting and quota-paused jobs don't occupy a slot
    pending = list(_pending_launches(st, now=now))
    due_resumes = _due_quota_waits(root, st, now, order=order, procs=procs)
    if not running and not pending and not due_resumes:
        picked, _, _, _ = _next_hopper_candidate(root, st, jobs, order, claims, pace, low=quota_low(now), now=now)
        if picked is None:
            done_ids = [jid for jid, s in st["jobs"].items() if s.get("state") == "done"]
            done_ids += [jid for jid, rec in st.get("bakeoffs", {}).items() if rec.get("phase") == "review"]
            waiting_jobs = [(jid, s) for jid, s in st["jobs"].items() if s.get("state") == "waiting"]
            if done_ids or waiting_jobs:
                key = ("paused", tuple(sorted(done_ids)), tuple(sorted((k, s.get("since")) for k, s in waiting_jobs)))
                conds[key] = paused_line(done_ids, waiting_jobs)
    return conds


def _tty_cpu(tty):
    """The CPU times of every process on a Terminal tty, as one string (changes whenever the agent works)."""
    r = subprocess.run(["ps", "-t", str(tty).replace("/dev/", ""), "-o", "time="], capture_output=True, text=True)
    return " ".join(r.stdout.split())


def relaunch_idle(st, now, out=print, cpu_fn=None):
    """H321: a launched worker that hasn't taken its job and whose process has used no CPU for IDLE_LAUNCH seconds is
    idle (a resumed Claude session sat waiting four times on H306). Say so by name, close its window with the
    abandoned ones and drop the launch, so the next poll launches it fresh (with the return notes if it was returned).
    Returns the job ids dropped."""
    cpu_fn = cpu_fn or _tty_cpu
    dropped = []
    for jid, info in list(st.get("launched", {}).items()):
        win = info.get("window")
        if st["jobs"].get(jid, {}).get("state") in TAKEN or not isinstance(win, dict) or not win.get("tty"):
            continue
        fp = cpu_fn(win["tty"])
        pulse = info.get("pulse")
        if not pulse or pulse.get("fp") != fp:
            info["pulse"] = {"fp": fp, "at": now}
        elif fp and now - pulse["at"] >= IDLE_LAUNCH:
            out(f"{hhmm(now)} idle: {jid} ({info.get('agent')}) hasn't taken its job and its session has been "
                f"quiet for {int((now - pulse['at']) // 60)} min: launching it fresh")
            _abandon_launch_window(st, jid, info)
            st["launched"].pop(jid, None)
            dropped.append(jid)
    return dropped


def hopper_step(root, now=None, dry_run=False, launcher=None, out=print, seen=None, procs=None,
                launch_integrator=False, integrator_launcher=None, resume_launcher=None, window_closer=None,
                idle_cpu_fn=None, quota_launcher=None, finder=None, typer=None, codex_queuer=None,
                pid_alive=None, proc_info=None):
    """One poll of the hopper (H185, H197, H207). Returns (action, exit_code, detail, seen_key):
    action is 'exit', 'launched', 'dry', or 'wait'."""
    now = now or time.time()
    custom_launcher = launcher is not None
    launcher = launcher or _default_launch
    if not dry_run:
        with locked(state_path(root)) as _st:
            expire_hand_launches(_st, now)
            _sync_quota_waits_locked(root, _st, now, out=out, procs=procs)     # H532/H603: confirm/clear holds first
        _close_merged_windows(root, now=now, out=out, closer=window_closer)
        report_work_decisions(root, now, out)
        mark_digested_feedback(root, out=out)
        queue_feedback_digest(root, now=now, out=out)
        try:
            _bakeoff().sweep(root, now=now, out=out)     # H483: a scored bake-off's other branch goes after a week
        except Exception:
            pass
    jobs, order = main_view(root)
    pace, _ = main_pace(root)
    claims = branch_claims(root)
    launch_target = None
    quota_resume_target = None
    int_launch = None
    exit_result = None
    abandoned_now = False
    with state_read(state_path(root), readonly=dry_run) as st:
        before_abandoned = len(st.get("abandoned_windows") or [])
        if not dry_run:
            relaunch_idle(st, now, out=out, cpu_fn=idle_cpu_fn)
        conds = hopper_wake_conditions(root, st, jobs, order, now, claims=claims, pace=pace,
                                       procs=procs, mutate=not dry_run)
        if not dry_run:
            abandoned_now = len(st.get("abandoned_windows") or []) > before_abandoned
        is_paused = any(k[0] == "paused" for k in conds)
        if not is_paused and not dry_run:
            st.pop("integrator_launched", None)
        note_wake = lambda text: event(st, "wake", "", text, now)     # H615: the history keeps wakes
        if launch_integrator and not dry_run:
            reconcile_integrator_wake(root, conds, now, out=out, record=note_wake)
        # One pending wake covers all urgent jobs. Separate sends would reset
        # each other's retry budget on every poll.
        urgent_reasons = _active_reasons_from_conds(conds).get("urgent")
        for key, detail in conds.items():
            new_condition = seen is None or key not in seen
            if key[0] == "question" and not dry_run:
                tell_watcher_question(root, key, st["jobs"].get(key[1], {}), now, out=out)
            if key[0] == "paused":
                rec_now = _read_json_file(hopper_seen_path(root))
                p_reasons = pause_reasons(key, rec_now.get("holds", {}))
                if not p_reasons:
                    continue
                if dry_run and new_condition:
                    out(detail)
                    return "dry", 0, None, None
                if launch_integrator and not dry_run:
                    waiter = hopper_waiter_status(root, now=now, pid_alive=pid_alive, proc_info=proc_info)
                    if waiter["state"] != "running":
                        # Recheck even after reporting this pause so pending wakes retry and dead waiters escalate.
                        reason = _integrator_pause_wait(
                            root, st.get("integrator_launched", {}), now, finder=finder, detail=detail, out=out,
                            typer=typer, codex_queuer=codex_queuer, reasons=p_reasons, kind="paused", urgent=False,
                            pid_alive=pid_alive, proc_info=proc_info, record=note_wake,
                        )
                        if reason is None:
                            int_session = _integrator_session_name(root)
                            st["integrator_launched"] = {"session": int_session, "at": now}
                            int_launch = (int_session, detail, key)
                            break
                        detail = f"{detail}; {reason}"
            elif key[0] in ("stale", "launch_timeout", "quota_relaunch_failed"):
                if urgent_reasons and launch_integrator and not dry_run:
                    waiter = hopper_waiter_status(root, now=now, pid_alive=pid_alive, proc_info=proc_info)
                    if waiter["state"] != "running":
                        live = (finder or live_integrators)()
                        wake_open_integrator(
                            root, live, "; ".join(v for k, v in conds.items() if k[0] not in ("question", "paused")),
                            now, out=out, typer=typer, codex_queuer=codex_queuer,
                            reasons=urgent_reasons, kind="urgent", urgent=True,
                            pid_alive=pid_alive, proc_info=proc_info, record=note_wake,
                        )
                    urgent_reasons = None
            if new_condition:
                exit_result = ("exit", 0, detail, key)
                break
        if exit_result is None and int_launch is None:
            sent = _sent_now(root, st, jobs, order, claims)      # P88: sent out now, past the pace
            if sent is not None:
                picked, target_agent, model = sent
                if dry_run:
                    out(f"would launch {picked['id']} now ({target_agent}{' ' + model if model else ''}: {picked['item']})")
                    return "dry", 0, None, None
                st.setdefault("launched", {})[picked["id"]] = dict({"at": now, "agent": target_agent, "now": True, "routed": "rule"},
                                                                   **({"model": model} if model else {}))
                st.get("overrides", {}).pop(picked["id"], None)
                launch_target = (picked, target_agent, None, model, "rule")
        if exit_result is None and int_launch is None and launch_target is None:
            # H603: prefer eligible quota-held work ahead of fresh work, bounded by pace and pending launches.
            due = _due_quota_waits(root, st, now, order=order, procs=procs)
            if due:
                if _hopper_free_slots(root, st, pace, now=now, procs=procs) > 0:
                    resume_jid, resume_snap = due[0]
                    if dry_run:
                        out(f"would resume {resume_jid} ({resume_snap.get('agent')}: quota back)")
                        return "dry", 0, None, None
                    quota_resume_target = (resume_jid, resume_snap)
                else:
                    if dry_run:
                        pacing = _pacing_jobs(st, root=root, now=now, procs=procs)
                        pending = list(_pending_launches(st, now=now).items())
                        why = f"{', '.join(pacing)} active" if pacing else f"{pending[0][0]} launched, awaiting take"
                        out(f"waiting: {why}")
                        return "dry", 0, None, None
                    exit_result = ("wait", None, None, None)
        if exit_result is None and int_launch is None and launch_target is None and quota_resume_target is None:
            pacing = _pacing_jobs(st, root=root, now=now, procs=procs)
            pending = list(_pending_launches(st, now=now).items())
            # Launches go one at a time (a pending launch must be taken first, so two never pick the same job);
            # under "two at a time" a second starts beside one in progress (William, 2026-12-04).
            if pending or len(pacing) >= (pace_limit(pace) or 1):
                if dry_run:
                    why = f"{', '.join(pacing)} active" if pacing else f"{pending[0][0]} launched, awaiting take"
                    out(f"waiting: {why}")
                    return "dry", 0, None, None
                exit_result = ("wait", None, None, None)
            else:
                picked, target_agent, model, routed = _next_hopper_candidate(root, st, jobs, order, claims, pace,
                                                                             low=quota_low(now), now=now)
                if picked is not None:
                    if picked["id"] in st.get("launched", {}):
                        exit_result = ("wait", None, None, None)
                    else:
                        prev = st["jobs"].get(picked["id"], {})
                        prev_resume = dict(prev) if prev.get("state") == "returned" and prev.get("resume_cmd") else None
                        if dry_run:
                            how = (f"resume {prev_resume['resume_cmd']}" if prev_resume
                                   else target_agent + (f" {model}" if model else "") + (" (random)" if routed == "random" else ""))
                            out(f"would launch {picked['id']} ({how}: {picked['item']})")
                            return "dry", 0, None, None
                        st.setdefault("launched", {})[picked["id"]] = dict({"at": now, "agent": target_agent, "routed": routed},
                                                                           **({"model": model} if model else {}))
                        st.get("overrides", {}).pop(picked["id"], None)
                        launch_target = (picked, target_agent, prev_resume, model, routed)
                if exit_result is None and launch_target is None:
                    if dry_run:
                        out("nothing Ready and nothing in progress")
                        return "dry", 0, None, None
                    exit_result = ("wait", None, None, None)
    if abandoned_now and not dry_run:
        _close_merged_windows(root, now=now, out=out, closer=window_closer)
    if exit_result is not None:
        return exit_result
    if int_launch is not None:
        int_session, detail, key = int_launch
        rc = (integrator_launcher(int_session, detail) if integrator_launcher
              else _default_launch_integrator(int_session, detail))
        if rc != 0:
            with locked(state_path(root)) as st:
                st.pop("integrator_launched", None)
            return "exit", 1, "launch failed for integrator", None
        out(f"{hhmm(now)} launched integrator ({int_session})")
        sys.stdout.flush()
        return "exit", 0, detail, key
    if quota_resume_target is not None:
        resume_jid, resume_snap = quota_resume_target
        q_launcher = quota_launcher
        if q_launcher is None:
            if resume_launcher is not None:
                def q_launcher(agent, jid, resume_cmd, _notes, branch, worktree, space=None, full=True):
                    return resume_launcher(agent, jid, {**resume_snap, "resume_cmd": resume_cmd})
            elif custom_launcher:
                def q_launcher(agent, jid, resume_cmd, _notes, branch, worktree, space=None, full=True):
                    return launcher(agent)
        outcome = _resume_one_quota_wait(
            root, resume_jid, now, pace=pace, out=out, procs=procs,
            launcher=q_launcher, closer=window_closer,
        )
        if outcome == "resumed":
            sys.stdout.flush()
            return "launched", None, resume_jid, None
        return "wait", None, None, None
    picked, target_agent, prev_resume, model, routed = launch_target
    if prev_resume is not None:
        if resume_launcher is not None:
            res = resume_launcher(target_agent, picked["id"], prev_resume)
        elif not custom_launcher:
            res = _default_resume_launch(target_agent, picked["id"], prev_resume)
        else:
            res = launcher(target_agent)
    else:
        res = launcher(target_agent) if model is None else launcher(target_agent, model)
    rc, win_info = res if isinstance(res, tuple) else (res, None)
    if rc != 0:
        with locked(state_path(root)) as st:
            st.get("launched", {}).pop(picked["id"], None)
        return "exit", 1, f"launch failed for {picked['id']} ({target_agent})", None
    if win_info or prev_resume is not None:
        with locked(state_path(root)) as st:
            if win_info and picked["id"] in st.get("launched", {}):
                st["launched"][picked["id"]]["window"] = win_info
            j = st["jobs"].get(picked["id"])
            if j is not None and prev_resume is not None and j.get("state") == "returned":
                if win_info:
                    j.setdefault("windows", []).append(win_info)
                # The resumed session already owns the job and never runs `take`: left "returned", the launch
                # timeout closed its window mid-work and resumed it again (H361, 2026-12-07). The stale check
                # watches it from here, as for any job in progress.
                j["state"] = "in progress"
                j["beat"] = now
                if win_info:
                    j["session"] = win_info.get("name", j.get("session"))
    verb = "resumed" if prev_resume is not None else "launched"
    out(f"{hhmm(now)} {verb} {target_agent}{' ' + model if model else ''}{' (random)' if routed == 'random' else ''} for {picked['id']} ({picked['item']})")
    sys.stdout.flush()
    return "launched", None, picked["id"], None


CAFFEINATE = ["caffeinate", "-i"]    # keeps the Mac from idle-sleeping while the hopper has work (William, 2026-11-28)


def hopper_has_work(root, now=None):
    """True while anything is left for a worker or the integrator: a job in progress, waiting, done (not yet merged)
    or returned, a launch pending, or a job the hopper could launch."""
    now = now or time.time()
    jobs, order = main_view(root)
    pace, _ = main_pace(root)
    with state_read(state_path(root), readonly=True) as st:
        if any(j.get("state") in ("in progress", "waiting", "done", "returned") for j in st["jobs"].values()):
            return True
        if st.get("launched"):
            return True
        picked, _, _, _ = _next_hopper_candidate(root, st, jobs, order, branch_claims(root), pace, low=quota_low(now), now=now)
        return picked is not None


class KeepAwake:
    """One `caffeinate` for the hopper: started with it, stopped when no work is left anywhere and started again
    when work comes back. `-w <hopper pid>` ends it if the hopper dies without its finally."""

    def __init__(self, out=print, command=None, popen=subprocess.Popen):
        self.out, self.popen, self.proc = out, popen, None
        self.command = list(CAFFEINATE if command is None else command)

    def running(self):
        return self.proc is not None and self.proc.poll() is None

    def start(self, now=None):
        if self.running() or not self.command or not shutil.which(self.command[0]):
            return
        cmd = self.command + (["-w", str(os.getpid())] if self.command[0] == "caffeinate" else [])
        try:
            self.proc = self.popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as e:
            self.out(f"{hhmm(now or time.time())} couldn't keep the Mac awake ({e})")
            return
        self.out(f"{hhmm(now or time.time())} keeping the Mac awake ({' '.join(self.command)}, pid {self.proc.pid})")

    def stop(self, now=None, why="no work left anywhere"):
        if not self.running():
            self.proc = None
            return
        self.proc.terminate()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        self.proc = None
        self.out(f"{hhmm(now or time.time())} let the Mac sleep: {why}")

    def follow(self, has_work, now=None):
        if has_work:
            self.start(now)
        else:
            self.stop(now)


def hopper(cwd, dry_run=False, launcher=None, out=print, now=None, sleep=time.sleep, poll=None,
           forever=False, window=False, integrator_launcher=None, watcher_launcher=None):
    """Run the hopper (H185, H196, H197): launch one worker at a time, wake or start the integrator when all work pauses.
    A --forever hopper first makes sure a hopper watcher is running (P110)."""
    if watcher_launcher is None and launcher is None:       # a caller faking the workers gets no real watcher window
        watcher_launcher = _default_launch_watcher
    root = main_root(cwd)
    if window:
        import launch
        if not dry_run:
            existing = _running_hopper_pid(root)
            if existing is not None:
                out(f"hopper already running (pid {existing})")
                return 1
        cmd = f"cd {shlex.quote(root)} && python3 tools/RUN_THE_HOPPER.py --forever"
        if dry_run:
            return launch.open_terminal(cmd, dry_run=True, out=out)
        close_old_hopper_window(root, out=out)
        rc, win = launch.open_terminal_window(cmd, out=out)
        if rc != 0:
            return rc
        if win and "id" in win:
            with open(hopper_window_path(root), "w", encoding="utf-8") as f:
                json.dump({k: win[k] for k in ("id", "tty") if k in win}, f)
        if not dry_run:
            out("opened hopper in a new Terminal window (python3 tools/RUN_THE_HOPPER.py --forever)")
        return 0
    poll = WATCH_POLL if poll is None else poll
    if dry_run:
        hopper_step(root, now=now, dry_run=True, launcher=launcher, out=out)
        return 0
    if forever:
        existing = _claim_hopper_pid(root)
        if existing is not None:
            out(f"hopper already running (pid {existing})")
            return 1
    awake = None
    try:
        # Ignore stale events that were already active before this run started (like watch --next).
        seen = set()
        t0 = now or time.time()
        with state_read(state_path(root), readonly=True) as st:
            for k, j in st["jobs"].items():
                if j.get("state") == "in progress":
                    act = refresh(root, j, t0)
                    if stale(j, act, t0) and not quota_waiting(j, act, t0):
                        seen.add(("stale", k, act))
        import hopper_picture
        tty_draw = (forever and out is print and sys.stdout.isatty()
                    and os.environ.get("TERM") != "dumb")
        workshop = None
        if tty_draw:
            import hopper_workshop
            workshop = hopper_workshop.WorkshopDisplay(sleep=sleep)
        log_lines = []
        last_pic = None

        def emit(line):
            log_lines.append(line)
            del log_lines[:-6]
            if not tty_draw:
                out(line)

        if forever:
            with locked(state_path(root)) as st:
                st.pop("hopper_stopped", None)       # it's running again
            if watcher_launcher is not None:
                ensure_watcher(root, watcher_launcher, out=emit, now=now)
            awake = KeepAwake(out=emit)
            awake.start()
        code_seen = _hopper_code_fingerprint(root) if forever else None
        code_changed = None

        while True:
            t = now or time.time()
            step_out = emit if forever else out
            if forever:
                # Its own code changed on main (a merge, a fix): start again on the new code, once the files have
                # stayed put for a poll and import cleanly (William, 2026-12-04: nobody has to remember a restart).
                fp = _hopper_code_fingerprint(root)
                if fp == code_seen:
                    code_changed = None
                elif fp != code_changed:
                    code_changed = fp                       # changed this poll: look again next poll
                elif _hopper_code_ready(root):
                    out(f"{hhmm(t)} the hopper's code changed on main: restarting on it")
                    sys.stdout.flush()
                    if awake is not None:
                        awake.stop(why="the hopper restarts on new code")
                        awake = None
                    _release_hopper_pid(root)
                    os.execv(sys.executable, [sys.executable, os.path.join(root, "tools", "RUN_THE_HOPPER.py"),
                                              "--forever"])
            stopped = _stop_requested(root) if forever else None
            if stopped:
                out(f"{hhmm(t)} hopper stopped by {stopped} (STOP_THE_HOPPER.py); running workers carry on")
                sys.stdout.flush()
                return 0
            action, code, detail, key = hopper_step(root, now=t, dry_run=False, launcher=launcher, out=step_out,
                                                    seen=seen, launch_integrator=forever,
                                                    integrator_launcher=integrator_launcher)
            if action == "exit":
                step_out(f"{hhmm(t)} {detail}")
                sys.stdout.flush()
                if not forever:
                    return code
                if key is not None:
                    seen.add(key)
            else:
                if key is not None:
                    seen.add(key)
                if forever and action == "launched":
                    seen = {k for k in seen if k[0] != "paused"}
            if awake is not None:
                awake.follow(hopper_has_work(root, now=t), now=t)
            if tty_draw:
                try:
                    # Render from a single snapshot while waiting for the next dispatch poll.
                    workshop.draw_for(hopper_workshop.load_snapshot(root), poll, now=t, logs=log_lines)
                except Exception as exc:
                    emit(f"{hhmm(t)} workshop draw error ({type(exc).__name__}: {exc}); falling back to plain picture")
                    pic = hopper_picture.render_root(root, now=t)
                    if pic != last_pic or action in ("launched", "exit"):
                        sys.stdout.write("\033[H\033[J")
                        sys.stdout.flush()
                        out(pic)
                        for line in log_lines:
                            out(line)
                        sys.stdout.flush()
                        last_pic = pic
                    sleep(poll)
            else:
                if forever:
                    pic = hopper_picture.render_root(root, now=t)
                    if pic != last_pic:
                        out(pic)
                        sys.stdout.flush()
                        last_pic = pic
                sleep(poll)
    finally:
        if awake is not None:
            awake.stop(why="the hopper stopped")
        if forever:
            _release_hopper_pid(root)


def _hopper_code_fingerprint(root):
    """Size and time of each tools/*.py file in main's checkout: what a running hopper has loaded, or may import."""
    folder = os.path.join(root, "tools")
    out = {}
    for name in sorted(os.listdir(folder)):
        if name.endswith(".py"):
            try:
                st = os.stat(os.path.join(folder, name))
                out[name] = (st.st_size, st.st_mtime_ns)
            except OSError:
                pass
    return out


def _hopper_code_ready(root):
    """Not mid-merge, and the new code imports: a half-written or broken file keeps the old hopper running."""
    if git(root, "rev-parse", "-q", "--verify", "MERGE_HEAD").returncode == 0:
        return False
    r = subprocess.run([sys.executable, "-c", "import job, launch, hopper_picture, hopper_workshop, hopper_settings"],
                       cwd=os.path.join(root, "tools"), capture_output=True, timeout=60)
    return r.returncode == 0


def _wait_holder(root):
    import integrator
    return (integrator.read(integrator.lock_path(root)) or {}).get("holder") or ""


def hopper_wait(cwd, out=print, now=None, sleep=time.sleep, poll=None, clock=None, pid_alive=None, proc_info=None):
    """Wait for the first new hopper wake condition without launching anything (H196, H197, H613).
    One-shot by design (exits 0 on the first new condition so background-command clients wake). Tracks waiter
    liveness/signals to detect dead waiters, and records an unverified pending wake until acknowledged."""
    root = main_root(cwd)
    poll = WATCH_POLL if poll is None else poll
    wait_pid = hopper_wait_pid_path(root)
    get_now = clock if clock is not None else (lambda: now if now is not None else time.time())
    t0 = get_now()
    my_pid = os.getpid()
    holder0 = _wait_holder(root)
    prior = hopper_waiter_status(root, now=t0, pid_alive=pid_alive, proc_info=proc_info)
    if prior["state"] == "dead":
        out(f"previous hopper-wait (pid {prior['pid']}) died unexpectedly; replacing it")
    with _seen_lock(root):
        rec = _read_json_file(hopper_seen_path(root))
        prev_pending = rec.get("pending")
        if (isinstance(prev_pending, dict) and prev_pending.get("channel") == "hopper_wait"
                and holder0 and prev_pending.get("holder") == holder0
                and (prev_pending.get("dispatched_at") or 0) < t0):
            # Re-arming hopper-wait after a prior hopper-wait wake acknowledges those reasons (H463).
            if prev_pending.get("reasons"):
                acked = set(rec.get("woke", {}).get(holder0, [])) | set(prev_pending["reasons"])
                rec.setdefault("woke", {})[holder0] = sorted(acked)
            rec.pop("pending", None)
        my_started, _, _ = (proc_info or _pid_info)(my_pid)
        rec["waiter"] = {"pid": my_pid, "holder": holder0, "started_at": t0, "started": my_started, "state": "running"}
        _write_json_file(hopper_seen_path(root), rec)
    with open(wait_pid, "w", encoding="utf-8") as f:
        f.write(f"{my_pid}\n")

    exited_cleanly = False
    old_handlers = {}
    in_main_thread = threading.current_thread() is threading.main_thread()

    def _on_signal(signum, _frame):
        # Let finally record the exit after unwinding any held flock.
        raise SystemExit(128 + signum)

    if in_main_thread:
        for sig in (signal.SIGTERM, signal.SIGHUP):
            try:
                old_handlers[sig] = signal.getsignal(sig)
                signal.signal(sig, _on_signal)
            except (OSError, ValueError):
                pass
    try:
        jobs, order = main_view(root)
        pace, _ = main_pace(root)
        claims = branch_claims(root)
        with state_read(state_path(root), readonly=True) as st:
            init = hopper_wake_conditions(root, st, jobs, order, t0, claims=claims, pace=pace, mutate=False)
        seen = {k for k in init if k[0] != "paused"}
        rec = _read_json_file(hopper_seen_path(root))
        holds = rec.get("holds", {})
        ignoring = []
        for k in init:      # H463: say once what it won't wake for
            if k[0] == "paused":
                ignoring += [f"{jid} held ({holds[jid]})" for jid in k[1] if jid in holds]
                last = set(rec.get("woke", {}).get(_wait_holder(root), []))
                ignoring += sorted(pause_reasons(k, holds) & last)
        if ignoring:
            out(f"ignoring as already seen: {'; '.join(ignoring)}")
        while True:
            if _wait_holder(root) != holder0 or _read_pid_file(wait_pid) != my_pid:
                return 0  # a successor owns the next wake
            t = get_now()
            jobs, order = main_view(root)
            pace, _ = main_pace(root)
            claims = branch_claims(root)
            with state_read(state_path(root), readonly=True) as st:
                conds = hopper_wake_conditions(root, st, jobs, order, t, claims=claims, pace=pace, mutate=False)
            for key, detail in conds.items():
                if key not in seen and key[0] != "question":     # William's questions go to the watcher
                    import integrator
                    held = integrator.read(integrator.lock_path(root)) or {}
                    holder = held.get("holder") or ""
                    seen_ts = integrator.seen_timestamp(held) if holder else None
                    quiet_secs = _settings()["integrator"]["integrator_quiet_minutes"] * 60
                    with _seen_lock(root):
                        rec = _read_json_file(hopper_seen_path(root))
                        if key[0] == "paused":
                            reasons = pause_reasons(key, rec.get("holds", {}))
                            if not reasons - set(rec.get("woke", {}).get(holder, [])):
                                continue        # nothing new since the last acknowledged wake (H463)
                            reason_list = sorted(reasons)
                        else:
                            reason_list = sorted(_active_reasons_from_conds(conds)["urgent"])
                        # Record unverified dispatch (not acknowledgement) and do NOT forge lock activity (H613).
                        rec["pending"] = _make_pending(
                            holder, "paused" if key[0] == "paused" else "urgent", reason_list, detail, t, seen_ts, "exited", my_pid,
                            status="dispatched", channel="hopper_wait", target=holder,
                            reason=f"one-shot hopper-wait exited at {hhmm(t)}, awaiting acknowledgement",
                            dispatched_at=t, last_attempt_at=t, next_retry_at=t + quiet_secs, attempts=1,
                        )
                        rec["waiter"] = {"pid": my_pid, "holder": holder, "started_at": t0, "started": my_started,
                                         "state": "exited", "exited_at": t,
                                         "reason": f"one-shot waiter exited after {key[0]} wake"}
                        _write_json_file(hopper_seen_path(root), rec)
                    if key[0] == "paused":
                        with open(hopper_woke_path(root), "w", encoding="utf-8") as f:
                            f.write(f"{t}\n")
                    exited_cleanly = True
                    out(f"{hhmm(t)} {detail}")
                    sys.stdout.flush()
                    return 0
            seen = set(conds)
            sleep(poll)
    finally:
        for sig, prev in old_handlers.items():
            try:
                signal.signal(sig, prev)
            except (OSError, ValueError):
                pass
        if not exited_cleanly:
            try:
                with _seen_lock(root):
                    r = _read_json_file(hopper_seen_path(root))
                    w = r.get("waiter") if isinstance(r.get("waiter"), dict) else {}
                    if w.get("pid") == my_pid and w.get("state") == "running":
                        w["state"] = "dead"
                        w["reason"] = f"waiter pid {my_pid} exited unexpectedly"
                        r["waiter"] = w
                        _write_json_file(hopper_seen_path(root), r)
            except OSError:
                pass
        _release_pid(wait_pid)


def _cmd_guard_checkout(cwd, argv, opt):
    return 0 if guard_checkout(cwd) else 1


def _cmd_take(cwd, argv, opt):
    if len(argv) > 1 and DEP_ID.fullmatch(argv[1].upper()):     # H460: take <id> --as <integrator session>
        if not opt("--as"):
            print("usage: job.py take <id> --as <integrator session>")
            return 2
        return 0 if take_by_hand(cwd, argv[1], opt("--as")) else 1
    agent = (opt("--as") or default_agent() or "").lower()
    if agent not in AGENTS:
        print("say who you are: job.py take --as claude|codex|gemini")
        return 2
    session = opt("--session") or default_session(agent)
    if "--wait" in argv:
        return 0 if take_wait(cwd, agent, session) else 1
    return 0 if take(cwd, agent, session) else 1


def _cmd_hold(cwd, argv, opt):
    session = opt("--as")
    if len(argv) < 2 or not DEP_ID.fullmatch(argv[1].upper()) or not session:
        print('usage: job.py hold <id> "<why>" --as <session> | job.py hold <id> --release --as <session>')
        return 2
    release = "--release" in argv
    why = None if release else (argv[2] if len(argv) > 2 and not argv[2].startswith("--") else "")
    if not release and not why:
        print('say why: job.py hold <id> "<why>" --as <session>')
        return 2
    return 0 if hold_job(cwd, argv[1].upper(), why, session) else 1


def _cmd_run(cwd, argv, opt):
    # Only options before the separator belong to the watchdog.
    if "--" in argv:
        split = argv.index("--")
        args, cmd = argv[1:split], argv[split + 1:]
        limit = HUNG_AFTER if not args else 0
        if len(args) == 2 and args[0] == "--limit":
            try:
                limit = int(args[1])
            except ValueError:
                pass
        if cmd and limit > 0:
            return run(cwd, cmd, limit, out=lambda line: print(line, flush=True))
    print("usage: job.py run [--limit S] -- <command ...> (S must be positive whole seconds)")
    return 2


def _cmd_record_test(cwd, argv, opt):
    clean_opt = opt("--clean")
    clean_val = None if clean_opt is None else (clean_opt == "1")
    record_test(cwd, ok="--fail" not in argv, jid=opt("--job"), commit=opt("--commit"),
                clean=clean_val, scope=opt("--scope"))
    return 0


def _cmd_wait(cwd, argv, opt):
    args = argv[1:]
    if args[:1] == ["--withdraw"]:
        if len(args) not in (1, 3) or (len(args) == 3 and args[1] != "--job"):
            print("usage: job.py wait --withdraw [--job <id>]")
            return 2
        return 0 if withdraw(cwd, args[2] if len(args) == 3 else None) else 1
    scope = args[:1] == ["--scope"]
    if scope:
        args = args[1:]
    if len(args) != 1 and not (len(args) == 3 and args[1] == "--job"):
        print('usage: job.py wait [--scope] "<question>"  |  job.py wait --withdraw')
        return 2
    return 0 if wait(cwd, args[0], args[2] if len(args) == 3 else None, scope=scope) else 1


def _worker_tty(root, info, ps_text=None, window_tty_fn=None):
    """The Terminal tty of a job's agent: its recorded window if that window still has that tty, else the tty of a
    process whose command names the job's worktree or session. -> tty or None."""
    import launch
    window_tty_fn = window_tty_fn or launch.window_tty
    for w in reversed(info.get("windows") or []):
        if isinstance(w, dict) and w.get("tty") and window_tty_fn(w.get("id")) == w["tty"]:
            return w["tty"]
    if ps_text is None:
        ps_text = subprocess.run(["ps", "-axww", "-o", "pid=,tty=,command="], capture_output=True, text=True).stdout
    keys = [k for k in (info.get("worktree"), info.get("session")) if k]
    for line in ps_text.splitlines():
        parts = line.split(None, 2)
        if len(parts) == 3 and parts[1] not in ("?", "??") and any(k in parts[2] for k in keys) \
                and os.path.basename(parts[2].split()[0]) in ("claude", "codex", "agy", "gemini", "node"):
            return "/dev/" + parts[1]
    return None


def _append_message(info, text, who, now):
    """Write the message into the job's brief in its worktree, as a Messages line before Kind: -> path or None."""
    path = os.path.join(info.get("worktree") or "", "docs", "handoff", (info.get("handoff") or "") + "")
    if not info.get("handoff") or not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        brief = f.read()
    line = f"Messages: {hhmm(now)} {who}: {' '.join(text.split())}\n"
    m = re.search(r"^Messages: .*\n", brief, re.M)
    if m:                                  # keep them together, in order
        last = list(re.finditer(r"^Messages: .*\n", brief, re.M))[-1]
        brief = brief[:last.end()] + line + brief[last.end():]
    elif re.search(r"^Kind: ", brief, re.M):
        brief = re.sub(r"^(Kind: )", lambda k: line + "\n" + k.group(1), brief, count=1, flags=re.M)
    else:
        brief = brief.rstrip("\n") + "\n\n" + line
    with open(path, "w", encoding="utf-8") as f:
        f.write(brief)
    return path


def tell_worker(cwd, jid, text, session, now=None, out=print, typer=None, finder=None, tty_fn=None):
    """Tell a running worker something (H333): type `text` into its Terminal tab as a new turn, and record it in the
    queue (event, job's `messages`) and in the job's brief so it survives a failed typing. Integrator (lock holder) only."""
    now = time.time() if now is None else now
    root = main_root(cwd)
    if not _authorized_controller(root, session, "tell a running worker", out=out, finder=finder):
        return False
    jid = jid.upper()
    with locked(state_path(root)) as st:
        info = st["jobs"].get(jid)
        if info is None or info.get("state") not in WORKING:
            out(f"refused: {jid} isn't running ({(info or {}).get('state', 'not in the queue')})")
            return False
        info = dict(info)
    who = f"integrator {session}"
    msg = f"[from {who}] {' '.join(text.split())}"
    brief = _append_message(info, text, session, now)
    with locked(state_path(root)) as st:
        j = st["jobs"][jid]
        j.setdefault("messages", []).append({"at": now, "from": session, "text": text})
        event(st, "told", jid, text, now)
    tty = (tty_fn or _worker_tty)(root, info)
    typed = bool(tty) and (typer or type_into_terminal)(tty, msg)
    out(f"{jid} ({info.get('agent')}): " + (f"typed into {tty}" if typed else
        "NOT typed (no Terminal tab found" + (" / typing failed" if tty else "") + ")")
        + "; " + (f"added to its brief ({os.path.relpath(brief, info['worktree'])}, uncommitted in its worktree)"
                  if brief else "no brief file found to add it to") + "; recorded in the queue")
    return typed


def _cmd_tell(cwd, argv, opt):
    if len(argv) < 3 or not opt("--as"):
        print('usage: job.py tell <id> "<message>" --as <integrator session>')
        return 2
    return 0 if tell_worker(cwd, argv[1], argv[2], opt("--as")) else 1


def _cmd_answer(cwd, argv, opt):
    source = argv[4] if len(argv) == 5 and argv[3] == "--from" else "integrator" if len(argv) == 3 else None
    if source not in ("integrator", "william"):
        print('usage: job.py answer <id> "<text>" [--from integrator|william]')
        return 2
    return 0 if answer(cwd, argv[1].upper(), argv[2], source) else 1


def _cmd_send(cwd, argv, opt):
    start_now = "--now" in argv
    argv = [a for a in argv if a != "--now"]
    if len(argv) == 4 and argv[2] == "--cancel" and not start_now:
        return send_job(cwd, argv[1], None, argv[3], cancel=True)
    if len(argv) == 4:
        return send_job(cwd, argv[1], argv[2], argv[3], start_now=start_now)
    print("usage: job.py send <id> <agent>[:<model>] <session> [--now] | <id> --cancel <session>")
    return 2


def save_settings(cwd, session, words, out=print, finder=None):
    """Commit William's edit to tools/hopper_settings.toml on main (P88): lock holder or live watcher only; the file
    must read without a problem; nothing else is committed, and nothing while a merge is in progress."""
    import hopper_settings
    import tunables
    root = main_root(cwd)
    if not _authorized_controller(root, session, "save the hopper settings", out=out, finder=finder):
        return 1
    words = " ".join((words or "").split())
    if not words:
        out('refused: say what William asked for: save-settings <session> "<his words>"')
        return 2
    if git(root, "branch", "--show-current").stdout.strip() != "main":
        out("refused: the main checkout isn't on main")
        return 1
    if git(root, "rev-parse", "-q", "--verify", "MERGE_HEAD").returncode == 0:
        out("refused: the integrator is in the middle of a merge: try again in a few minutes (your edit stays)")
        return 1
    rel = "tools/hopper_settings.toml"
    if not git(root, "status", "--porcelain", "--", rel).stdout.strip():
        out(f"nothing to save: {rel} is unchanged")
        return 0
    _, problems = hopper_settings.read(os.path.join(root, rel))
    if problems:
        for p in problems:
            out("problem: " + p)
        out(f"refused: fix the edit (or put it back with git checkout -- {rel}) and save again")
        return 1
    previous_head = git(root, "rev-parse", "HEAD").stdout.strip()
    r = git(root, "-c", "core.hooksPath=.githooks", "commit", "-q", "-m", f"Hopper settings: {words}", "-m",
            f"Saved by {session} on William's word (P88).",
            "--", rel)
    if r.returncode:
        out("refused: the commit failed: " + (r.stderr or r.stdout).strip()[-300:])
        return 1
    sha = git(root, "rev-parse", "--short", "HEAD").stdout.strip()
    try:
        tunables.sync_saved_settings(root, previous_head)
    except subprocess.CalledProcessError as error:
        out(f"saved {sha}, but could not update the generated Tunables section in the index: {error}")
        return 1
    out(f"saved {sha}: the hopper uses it at its next poll; the integrator pushes it with the next merge")
    return 0


def _cmd_bakeoff(cwd, argv, opt):
    args = [a for a in argv[1:] if not a.startswith("--")]
    if "--cancel" in argv and len(args) == 1:
        return 0 if _bakeoff().cancel(cwd, args[0]) else 1
    if len(args) not in (2, 3):
        print("usage: job.py bakeoff <id> <coder[+challenger]> [opponent] | bakeoff <id> --cancel")
        return 2
    return 0 if _bakeoff().start(cwd, args[0], args[1:]) else 1


def _cmd_bakeoff_review(cwd, argv, opt):
    args = [a for a in argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        print("usage: job.py bakeoff-review <id> [--no-gate]")
        return 2
    return 0 if _bakeoff().review(cwd, args[0], run_gate="--no-gate" not in argv) else 1


def _cmd_bakeoff_score(cwd, argv, opt):
    scores, pos, i = {}, [], 1
    while i < len(argv):
        a = argv[i]
        if a == "--pick":
            i += 2
        elif re.match(r"^[AB]=", a):
            scores[a[0]] = a[2:]
            i += 1
        else:
            pos.append(a)
            i += 1
    if len(pos) != 2 or not opt("--pick"):
        print('usage: job.py bakeoff-score <id> A=<n,n,n,n,n> B=<n,n,n,n,n> --pick A|B "<why>"')
        return 2
    return 0 if _bakeoff().score(cwd, pos[0], scores, (opt("--pick") or "").upper(), pos[1]) else 1


def _cmd_relaunch(cwd, argv, opt):
    if len(argv) < 3:
        print("usage: job.py relaunch <id> <session>")
        return 2
    return relaunch_full(cwd, argv[1].upper(), argv[2])


def _cmd_digest(cwd, argv, opt):
    path = digest_path(cwd)
    if len(argv) >= 3 and argv[1] == "add":
        add_to_digest(main_root(cwd), argv[2])
        return 0
    text = open(path, encoding="utf-8").read() if os.path.isfile(path) else ""
    print(text.rstrip() or "the digest is empty")
    if "--clear" in argv and text:
        os.remove(path)
    return 0


def _cmd_return(cwd, argv, opt):
    if len(argv) < 3:
        print('usage: job.py return <id> "<notes>"')
        return 2
    return 0 if return_job(cwd, argv[1].upper(), argv[2]) else 1


def _cmd_merged(cwd, argv, opt):
    if len(argv) < 2:
        print("usage: job.py merged <id>")
        return 2
    return 0 if merged_job(cwd, argv[1].upper()) else 1


def _cmd_reassign(cwd, argv, opt):
    to = (opt("--to") or "").lower()
    pos, i = [], 1
    while i < len(argv):
        if argv[i] == "--to":
            i += 2
        else:
            pos.append(argv[i])
            i += 1
    if to not in AGENTS or not (1 <= len(pos) <= 2):
        print('usage: job.py reassign <id> --to claude|codex|gemini ["<notes>"]')
        return 2
    return 0 if reassign_job(cwd, pos[0].upper(), to, pos[1] if len(pos) > 1 else None) else 1


HELP_INTRO = "The job queue (P24): a worker takes a job and says done; a dead man's switch flags one gone quiet."
HELP_OUTRO = (
    "tools/integrate.py marks a merged job merged and deletes its worktree and branch.\n\n"
    "The live state (claims, beats, done) is a JSON file beside the integrator lock in git's common folder\n"
    "(napkin-jobs.json): shared by every worktree, never committed. Closed attempts go in the append-only\n"
    "napkin-job-attempts.jsonl beside it. The jobs themselves are docs/handoff/ entries:\n"
    'Status "open" is Ready, "queued (after ...)" Queued, "answered" awaiting review; "For" says whose.'
)
WORKER_GROUP = "Worker (run in your job's worktree unless it says otherwise):"
INTEGRATOR_GROUP = "Integrator:"

# Single source of truth for CLI dispatch and `-h` help (H222):
#   cmd -> (group, usage, help_lines, handler)
COMMANDS = {
    "take": (WORKER_GROUP, "take [--as claude|codex|gemini] [--session <name>] [--wait]",
             ["the first Ready job for you (in the board's order) whose files don't overlap a job in progress:",
              "makes ../.worktrees/<checkout>/<id> (P63) and <agent>/<id>-<slug> from main, marks it in progress",
              "and prints the handoff. --wait: poll every WATCH_POLL until a job is taken (exit 0) or WORKER_WAIT passes (exit 1)."],
             _cmd_take),
    "take <id>": (INTEGRATOR_GROUP, "take <id> --as <integrator session>",
                  ["take a job to do by hand (lock holder only, H460): the hopper never launches it, the board shows it as",
                   "the integrator's and its Touches are held; refused, naming who, if a coder has it or was launched for",
                   "it. job.py merged <id> or archiving its brief ends it"],
                  _cmd_take),
    "guard-checkout": (WORKER_GROUP, "guard-checkout",
                       ["refuse tests in the main checkout when this session holds a job elsewhere (NAPKIN_ANY_CHECKOUT=1 overrides)"],
                       _cmd_guard_checkout),
    "beat": (WORKER_GROUP, "beat [--job <id>]",
             ['"still working": pushes the deadline back (commits, quick tests and job.py commands beat too)'],
             lambda cwd, argv, opt: 0 if beat(cwd, opt("--job")) else 1),
    "run": (WORKER_GROUP, "run [--limit S] -- <command ...>",
            [f"stop the command and its children after {HUNG_AFTER} s (exit 124), even under load",
             "for longer jobs set --limit S before -- (positive whole seconds)"],
            _cmd_run),
    "check": (WORKER_GROUP, "check [--job <id>]",
              ["list processes started from your worktree with their age, flag any that look hung, and beat"],
              lambda cwd, argv, opt: (check(cwd, opt("--job")), 0)[1]),
    "test": (WORKER_GROUP, "test [--job <id>]",
             ["run tools/quicktest.sh and record the result for the latest commit"],
             lambda cwd, argv, opt: 0 if test(cwd, opt("--job")) else 1),
    "record-test": (WORKER_GROUP, "record-test [--fail] [--job <id>] [--commit <sha>] [--clean 0|1] [--scope tools|full]",
                    ["record a quick-test result for the given commit in the queue state"],
                    _cmd_record_test),
    "wait": (WORKER_GROUP, 'wait [--scope] "<question>" | wait --withdraw',
             ["ask William, or --scope for the integrator about work outside Touches (run in background; pauses deadline);",
              "--withdraw takes back your own open question (its wait ends; the queue says it was withdrawn)"],
             _cmd_wait),
    "done": (WORKER_GROUP, 'done [--job <id>] [--feedback "<text>"] [--improvements "<text>"]',
             ["verify response, Status answered, clean tree and quick test, then mark the job done and tell the integrator"],
             lambda cwd, argv, opt: 0 if done(cwd, opt("--job"), feedback=opt("--feedback"), improvements=opt("--improvements")) else 1),
    "status": (INTEGRATOR_GROUP, "status [--all]",
               ["the queue as text: jobs in progress, waiting, done, returned; what's Ready; --all adds the pending overrides"],
               lambda cwd, argv, opt: (status(cwd, show_all="--all" in argv), 0)[1]),
    "tick": (INTEGRATOR_GROUP, "tick [--as <session>]",
             ["the integrator's heartbeat on one screen: what needs you (with the command), quota, hopper and hopper-wait"],
             lambda cwd, argv, opt: (tick(cwd, session=opt("--as") or "<your session>"), 0)[1]),
    "board": (INTEGRATOR_GROUP, "board",
              ["rewrite BOARD.md's job table from docs/handoff/ and the live state (also updates 05_Jobs/<name>.md, P57)"],
              lambda cwd, argv, opt: (board(cwd), 0)[1]),
    "watch": (INTEGRATOR_GROUP, "watch [--once | --next]",
              ["one line per queue event and keep running; --next stays quiet on current state and stops after one new event:",
               "a job done, a job stale (deadline passed: check its branch and worktree), a worker waiting on William, or the",
               "queue empty while a worker waits on take --wait. Flushes stdout on every event; works read-only if .git/ is",
               "sandboxed; self-triggered returned events show only with --once. The integrator's usual waiter is",
               "02_Habits/WHEN_YOU_START_THE_HOPPER_WAIT_FOR_IT.py"],
              lambda cwd, argv, opt: (watch(cwd, once="--once" in argv, until_new="--next" in argv), 0)[1]),
    "answer": (INTEGRATOR_GROUP, 'answer <id> "<text>" [--from integrator|william]',
               ["deliver an answer through the queue and resume the worker's deadline; the worker's background wait prints it,",
                "and answers sent before it reads them arrive together, in recorded order (P47)"],
               _cmd_answer),
    "tell": (INTEGRATOR_GROUP, 'tell <id> "<message>" --as <session>',
             ["type a message into a running worker's Terminal tab as a new turn (found by the job's recorded window, else a",
              "process naming its worktree), add a Messages: line to the brief in its worktree (uncommitted), record it in the",
              "queue, and say which of those worked; Claude queues typed input while busy and takes it with its next tool",
              "result (lock holder only, H333)"],
             _cmd_tell),
    "return": (INTEGRATOR_GROUP, 'return <id> "<notes>"',
               ["put a reviewed job back on the queue with review notes; the next worker continues its branch"],
               _cmd_return),
    "reassign": (INTEGRATOR_GROUP, 'reassign <id> --to claude|codex|gemini ["<notes>"]',
                 ["hand a returned, in-progress or waiting job to another agent, moving its worktree into",
                  "../.worktrees/<checkout>/ if needed (P63)"],
                 _cmd_reassign),
    "review": (INTEGRATOR_GROUP, "review <id> [<id> ...] | review --done",
               ["everything to read before a merge, one job after another: branch and commits ahead of main, the",
                "diffstat, the brief's whole Response, then each Changed from the brief / Behaviour choices / Follow-up /",
                "For the integrator line and any files outside Touches on its own line; --done: every job waiting for",
                "review. A merged job's branch shows what it brought (H461)"],
               _cmd_review),
    "merged": (INTEGRATOR_GROUP, "merged <id>",
               ["mark a job merged in the queue (for any merge finished outside integrate.py)"],
               _cmd_merged),
    "relaunch": (INTEGRATOR_GROUP, "relaunch <id> <session>",
                 ["relaunch a stalled job's session with full permissions, outside the sandbox (lock holder only, P79); the",
                  "resumed session is sent its first message (the prompt goes before --add-dir, which would swallow it as a",
                  "folder, H332), and a digest line is added"],
                 _cmd_relaunch),
    "hold": (INTEGRATOR_GROUP, 'hold <id> "<why>" --as <integrator session> | hold <id> --release --as <session>',
             ["a done job the integrator is holding (waiting on William) stops waking the hopper waiter until released",
              "(lock holder or live watcher only, H463)"],
             _cmd_hold),
    "digest": (INTEGRATOR_GROUP, 'digest [add "<line>" | --clear]',
               ["show (or append to / clear) what the integrator did on William's standing permissions (P79, P80)"],
               _cmd_digest),
    "mismatches": (INTEGRATOR_GROUP, "mismatches [--raw]",
                   ["print unread viewport prediction mismatches, one line each (--raw: the JSON lines)"],
                   lambda cwd, argv, opt: mismatches(cwd, raw="--raw" in argv)),
    "feedback-read": (INTEGRATOR_GROUP, "feedback-read",
                      ["mark all current docs/worker-feedback.md entries read"],
                      lambda cwd, argv, opt: 0 if feedback_read(cwd) else 1),
    "hopper": (INTEGRATOR_GROUP, "hopper [--forever | --window | --dry-run]",
               ["launch workers in the board's order, one at a time; --window opens a Terminal running --forever (closing the",
                "previous hopper's idle window). Draws the animated workshop in a Terminal (plain picture when redirected). A",
                "pid file in .git/ refuses a second hopper; the window survives a context clear. --forever also:",
                "- launches a hopper watcher unless one runs (a small Codex session that shows you the hopper and stops or",
                "  starts it on your word, P110);",
                "- keeps the Mac awake with caffeinate -i while any work is left (a job in progress, waiting, done or",
                "  returned, a launch pending or one to launch);",
                "- relaunches a launched worker that hasn't taken its job once its Terminal session has used no CPU for 5",
                "  minutes (idle: H0NN), before the 10-minute launch timeout;",
                "- when all work pauses, wakes a running hopper-wait; with none, types a wake line into an open",
                "  integrator's tab (the lock holder's window when it can tell, once per integrator_quiet_minutes, not",
                "  while the holder was active within them), and starts a new integrator (launch.py integrator, P74)",
                "  only when none is open (a claude run with --remote-control integrator-..., or a Terminal window",
                "  whose Claude title names an integrator);",
                "- when unread worker feedback and prediction mismatches (Godot user data Napkin/mismatches.jsonl) total",
                "  10, queues a feedback-digest job and commits it on main (P93)"],
               lambda cwd, argv, opt: hopper(cwd, dry_run="--dry-run" in argv, forever="--forever" in argv, window="--window" in argv)),
    "hopper-wait": (INTEGRATOR_GROUP, "hopper-wait",
                    ["wait for the next hopper wake condition without launching"],
                    lambda cwd, argv, opt: hopper_wait(cwd)),
    "start-integrator": (INTEGRATOR_GROUP, 'start-integrator <session> [--anyway] ["<reason>"]',
                         ["open a new integrator window on William's word, which takes the lock with --william (lock holder or",
                          "live watcher);",
                          "refused while one is open unless --anyway"],
                         lambda cwd, argv, opt: start_integrator(cwd, argv[1] if len(argv) > 1 else "", argv[2:])),
    "hopper-stop": (INTEGRATOR_GROUP, 'hopper-stop <session> ["<reason>"]',
                    ["stop the running hopper at its next poll (lock holder or live watcher only; outside the sandbox); running",
                     "workers carry on; the reason shows on the board until a hopper starts again"],
                    lambda cwd, argv, opt: hopper_stop(cwd, argv[1] if len(argv) > 1 else "", " ".join(argv[2:]))),
    "send": (INTEGRATOR_GROUP, "send <id> <agent>[:<model>] <session> [--now] | send <id> --cancel <session>",
             ["override the next hopper launch for one job past routes, For: and quota floor (P84);",
              "--now launches it at the next poll beside running work, past the pace (P88), still waiting for its",
              "queued-after jobs and for running jobs sharing its files; lock holder or live watcher only"],
             _cmd_send),
    "challenge": (WORKER_GROUP, 'challenge clean|fail|blocked "<evidence>"',
                  ["report a read-only paired review from the assigned worktree"],
                  lambda cwd, argv, opt: 0 if len(argv) == 3 and _bakeoff().challenge(cwd, argv[1], argv[2]) else 1),
    "bakeoff": (INTEGRATOR_GROUP, "bakeoff <id> <coder[+challenger]> [opponent] | bakeoff <id> --cancel",
                ["one pair or two blind contenders. Use agent:model[:thinking] for each participant. Run one",
                 "after the other, on bakeoff/<id>-A and -B (which is which stays hidden; a contender at its quota floor",
                 "waits). tools/bakeoff.py, docs/bakeoffs.md"],
                _cmd_bakeoff),
    "bakeoff-review": (INTEGRATOR_GROUP, "bakeoff-review <id> [--no-gate]",
                       ["both builds side by side with no model or agent named: merge gate, diffstat, files outside",
                        "Touches, response, and a scoring sheet (1-5 each). Score before the reveal"],
                       _cmd_bakeoff_review),
    "bakeoff-score": (INTEGRATOR_GROUP, 'bakeoff-score <id> A=<n,n,n,n,n> B=<n,n,n,n,n> --pick A|B "<why>"',
                      ["record the scores, reveal who was who with each side's cost, add a row to docs/bakeoffs.md and",
                       "leave the picked branch ready for MERGE_JOB.py (the other is kept a week, then deleted)"],
                      _cmd_bakeoff_score),
    "save-settings": (INTEGRATOR_GROUP, 'save-settings <session> "<William\'s words>"',
                      ["commit an edit to tools/hopper_settings.toml on main after checking it reads cleanly (nothing else is",
                       "committed, and not during a merge); the integrator pushes it with the next merge (lock holder or live",
                       "watcher, P88)"],
                      lambda cwd, argv, opt: save_settings(cwd, argv[1] if len(argv) > 1 else "",
                                                           " ".join(argv[2:]))),
    "quota": (INTEGRATOR_GROUP, "quota",
              ["each agent's 5-hour and weekly quota left, and whether the hopper gives it jobs (P83)"],
              lambda cwd, argv, opt: quota()),
}


def help_text():
    """Build -h help from COMMANDS so every dispatched command has usage and help text (H222)."""
    lines = [HELP_INTRO, ""]
    for group in (WORKER_GROUP, INTEGRATOR_GROUP):
        lines.append(group)
        for cmd, (cmd_group, usage, help_lines, _handler) in COMMANDS.items():
            if cmd_group != group:
                continue
            prefix = f"  python3 tools/job.py {usage}"
            if len(prefix) <= 30 and len(help_lines) == 1:
                lines.append(f"{prefix:<32}{help_lines[0]}")
            else:
                lines.append(prefix)
                for h in help_lines:
                    lines.append(f"{'':32}{h}")
    lines.append(HELP_OUTRO)
    return "\n".join(lines)


def main(argv):
    cwd = os.getcwd()
    if "-h" in argv or "--help" in argv:                 # help only: never take, finish or return a job by accident
        print(help_text())
        return 0
    cmd = argv[0] if argv else "status"
    entry = COMMANDS.get(cmd)
    if entry is None:
        print(help_text())
        return 2
    opt = lambda name: argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else None
    return entry[3](cwd, argv, opt)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

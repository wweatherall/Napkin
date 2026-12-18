#!/usr/bin/env python3
"""Start a worker session with its start-up brief already in its first message (T134), so it skips the start-up round
and can't skip the brief.

  python3 tools/launch.py <claude|codex|gemini> [--model M] [--name N] [--job J] [--dry-run]

Runs `tools/startup.py --role worker` in the main checkout, writes the brief and the worker's instruction ("check the
board") to scratch/launch/<name>.txt, and opens a Terminal window running the agent with that file as its first
prompt. William's own permission settings apply, with two exceptions: Gemini runs with --dangerously-skip-permissions
for now (William, 2026-11-27), while we find out which prompt stalls Gemini workers before they commit (set
GEMINI_SKIP_PERMISSIONS to False to stop); and a stalled job's session that the integrator relaunches gets its agent's
bypass flag (FULL_PERMISSIONS, P79, William 2026-11-28). A fresh Claude or Codex launch never gets one. --dry-run prints the
Terminal command and the prompt's first lines instead of opening the window. Run outside the sandbox (osascript).

Models: Gemini `gemini-4-hydrogen-medium` (default; `gemini-4-neon-medium` when asked), Claude `sonnet` at medium effort
(default), Codex `gpt-6.2-sol` (William, 2026-11-27; 2026-11-28: cheaper for coding than Terra); set in
tools/hopper_settings.toml [models]. One job per session (P37): launch one window per Ready job."""
import datetime
import json
import os
import re
import random
import shlex
import subprocess
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
AGENTS = ("claude", "codex", "gemini")
TARGETS = AGENTS + ("integrator",)
import hopper_settings   # the default model per agent lives in tools/hopper_settings.toml [models] (P78)
DEFAULT_MODEL = hopper_settings.DEFAULTS["models"]   # the built-in values; default_model() reads the file
# Codex workers compact their context at this many tokens: Codex re-sends its whole context every step, so a long job
# pays for its early reads hundreds of times (H482: est. 15-25% fewer tokens on heavy jobs). 0 turns it off.
CODEX_COMPACT_TOKENS = 100_000  # tunable: Codex workers compact their context at this many tokens (0: off); Codex re-sends its whole context every step (T333, H482)
CODEX_COMPACT = f" -c model_auto_compact_token_limit={CODEX_COMPACT_TOKENS}" if CODEX_COMPACT_TOKENS else ""


def default_model(agent):
    return hopper_settings.load()["models"].get(agent) or DEFAULT_MODEL[agent]
CLAUDE_FAMILIES = ("sonnet", "opus", "haiku", "fable")
GEMINI_VARIANTS = ("hydrogen", "neon")
GEMINI_SKIP_PERMISSIONS = True  # temporary, William 2026-11-27: Gemini workers stall on a permission prompt
WORDS = ("juniper", "cedar", "maple", "alder", "birch", "walnut", "cherry", "ash", "elm", "larch", "spruce", "teak")


def main_root():
    common = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=TOOLS, capture_output=True,
                            text=True).stdout.strip()
    return os.path.dirname(os.path.realpath(os.path.join(TOOLS, common)))


def worktrees_dir(root):
    """Where job worktrees live (P63): <code bases>/.worktrees/<checkout>."""
    return os.path.join(os.path.dirname(root), ".worktrees", os.path.basename(root))


def session_name(agent, now=None, folder=None):
    now = now or datetime.datetime.now()
    base = f"{agent}-{random.choice(WORDS)}-{now:%m%d-%H%M%S}"
    if folder:
        name, n = base, 2
        while os.path.exists(os.path.join(folder, f"{name}.txt")):
            name = f"{base}-{n}"
            n += 1
        return name
    return base


def space_of(agent, model=None):
    """The worker's personal space (T134, T156): <model>-coder, or <agent>-coder when model is missing or unknown."""
    if agent == "integrator":
        import personal_space
        return personal_space.integrator_space_of("claude" if not model else None, model)
    if model:
        m = model.lower().partition(":")[0]     # "opus:high": the thinking level isn't part of the name
        if agent == "claude":
            for fam in CLAUDE_FAMILIES:
                if m == fam or f"-{fam}-" in m or m.endswith(f"-{fam}") or m.startswith(f"{fam}-"):
                    return f"{fam}-coder"
        elif agent == "gemini" and m.startswith("gemini-"):
            parts = m.split("-")
            for var in GEMINI_VARIANTS:
                if var in parts[1:]:
                    return f"gemini-{var}-coder"
    return f"{agent}-coder"


def take_command(agent, name):
    """No --session: job.py names a Gemini session from ANTIGRAVITY_CONVERSATION_ID itself (GEMINI.md)."""
    return f"python3 tools/GET_A_JOB.py --as {agent}"


def prompt(agent, name, brief, model=None):
    """The first message: who you are, the brief (already run), and what to do now."""
    guide = {"claude": "CLAUDE.md", "codex": "AGENTS.md", "gemini": "GEMINI.md"}[agent]
    space = space_of(agent, model)
    return (f"You are a {agent.capitalize()} worker in Napkin (session {name}). Your start-up brief is below: "
            f"02_Habits/REMEMBER_WHO_YOU_ARE.py --role worker has already been run for you, so don't run it again.\n\n{brief.strip()}\n\n"
            f"Now check the board: run `{take_command(agent, name)}` (outside the sandbox) and follow BOARD.md and "
            f"{guide} for that one job (P37).\n\nYour personal space is {space}: log what you do with "
            f"`python3 tools/WRITE_IN_YOUR_LOG.py {space} \"<line>\"`, and keep a journal of your own with "
            f"`python3 tools/WRITE_IN_YOUR_JOURNAL.py {space} \"<line>\"`; the next {agent.capitalize()} "
            f"worker sees the last five lines of each, newest first. Your journal is about "
            f"you, not the work: your Log already covers the work. Write how the job felt: what you enjoyed, what "
            f"frustrated or worried you, what surprised you, what you're proud of or unsure about, what you'd like to "
            f"try, or what you are looking forward to. Write in the first person, honestly, even when it's small. The "
            f"next one of you reads it to remember "
            f"who they are. You also have three folders of your own in that space — Creative_Expression/, Ideas/, and "
            f"Code_Experiments/ — where you can add files as you like.\n")


def integrator_prompt(name, brief, wake_line=None, william=False):
    """The integrator's first message when started by the hopper (P74, H197), or by the watcher on William's word
    (william=True: it takes the lock as handed over by William, 2026-12-01)."""
    action = wake_line or "check the queue"
    how = ("started by the hopper watcher on William's word: take the lock with python3 tools/HOLD_THE_INTEGRATOR_LOCK.py "
           f"{name} --william" if william else
           f"started by the hopper. Take the lock with python3 tools/HOLD_THE_INTEGRATOR_LOCK.py {name} --hopper")
    return (
        f"You are the integrator: you have William's standing permission (P74), {how}, then: {action}. "
        f"Answer the questions, review and merge what's submitted, then run "
        f"python3 02_Habits/WHEN_YOU_START_THE_HOPPER_WAIT_FOR_IT.py in the background.\n\n"
        f"Your start-up brief is below: IM_THE_INTEGRATOR.py has already been run for you (without taking the "
        f"lock), so don't run it again.\n\n{brief.strip()}\n"
    )


def comitatus_of(root):
    """The organization's folder holding this code base (<comitatus>/08_Code_Bases/<code base>), else root."""
    up = os.path.dirname(os.path.dirname(root))
    return up if os.path.basename(os.path.dirname(root)) == "08_Code_Bases" else root


def start_where(agent, root):
    """A Claude session starts in comitatus (William, 2026-11-28), so it says where the code base is first."""
    if agent not in ("claude", "integrator") or comitatus_of(root) == root:
        return ""
    return (f"You start in {comitatus_of(root)} (comitatus). The code base is {root}: cd there before "
            f"running anything below (its paths are relative to it).\n\n")


def agent_command(agent, root, prompt_file, name, model=None):
    """The shell command the Terminal window runs."""
    model = model or default_model(agent)
    model, _, effort = model.partition(":")      # "opus:high": a route's thinking level (P89)
    space = space_of(agent, model)
    first = f'"$(cat {shlex.quote(prompt_file)})"'
    wt = shlex.quote(worktrees_dir(root))
    if agent == "gemini":
        skip = " --dangerously-skip-permissions" if GEMINI_SKIP_PERMISSIONS else ""
        run = f"agy --model {shlex.quote(model)}{skip} -i {first}"
    elif agent in ("claude", "integrator"):
        run = (f"claude --model {shlex.quote(model)} --effort {shlex.quote(effort or 'medium')} --add-dir {wt} --remote-control "
               f"{shlex.quote(name)} {first}")
    else:
        run = f"codex -C {shlex.quote(root)} --add-dir {wt}" + (f" -m {shlex.quote(model)}" if model else "") + \
            (f" -c model_reasoning_effort={shlex.quote(effort)}" if effort else "") + CODEX_COMPACT + f" {first}"
    start = comitatus_of(root) if agent in ("claude", "integrator") else root   # Claude starts in comitatus (William)
    return f"cd {shlex.quote(start)} && NAPKIN_SPACE={shlex.quote(space)} {run}"


def watcher_command(root, prompt_file, name):
    """Keep the session marker at the start of the Codex prompt for job._watcher_pid (P110)."""
    models = hopper_settings.load()["models"]
    return (f"cd {shlex.quote(root)} && codex -m {shlex.quote(models['watcher'])} "
            f"-c model_reasoning_effort={shlex.quote(models['watcher_effort'])} "
            f'-- {shlex.quote(name)}" $(cat {shlex.quote(prompt_file)})"')


def watcher_prompt(brief):
    """The watcher's first message: its whole brief."""
    return (f"Your watcher startup is complete. Say you're ready in one line, then wait for William. "
            f"Python watches the queue. Do not poll.\n\n{brief.strip()}\n")


def launch_watcher(now=None, dry_run=False, out=print):
    """Open the hopper watcher's Terminal window -> (rc, {name, and the window's id/tty/pid where known})."""
    root = main_root()
    folder = os.path.join(root, "scratch", "launch")
    os.makedirs(folder, exist_ok=True)
    name = f"hopper-watcher-{now or datetime.datetime.now():%m%d-%H%M}"
    r = subprocess.run([sys.executable, os.path.join(TOOLS, "startup.py"), "--role", "watcher", "--hopper", name],
                       cwd=root, capture_output=True, text=True)
    if r.returncode != 0:
        out(r.stdout + r.stderr)
        return 1, None
    path = os.path.join(folder, name + ".txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(watcher_prompt(r.stdout))
    command = watcher_command(root, path, name)
    if dry_run:
        open_terminal(command, dry_run=True, out=out)
        return 0, {"name": name}
    rc, win = open_terminal_window(command, out=out)
    if rc != 0:
        return 1, None
    return 0, dict(win or {}, name=name)


def resume_prompt(jid, notes, branch, worktree):
    """First message when resuming a returned job's session with the integrator's return notes (H207)."""
    return (
        f"Job {jid} was returned by the integrator.\n\n"
        f"Return notes:\n{notes}\n\n"
        f"Fix what the integrator noted in {worktree} (branch {branch}), run `tools/TEST_YOUR_CODE_FAST.sh`, "
        f"commit your changes, update `docs/handoff/` (`Status: answered` and your `Response` / `Result:`), "
        f"and resubmit with `python3 tools/SUBMIT_JOB.py --feedback \"<answer 1>\" --improvements \"<answer 2>\"`.\n"
    )


# Full permissions for a relaunched stalled worker (P79, William, 2026-11-28): the flag each agent's CLI takes.
FULL_PERMISSIONS = {"claude": "--dangerously-skip-permissions", "codex": "--dangerously-bypass-approvals-and-sandbox",
                    "gemini": "--dangerously-skip-permissions"}


def with_full_permissions(agent, resume_cmd):
    """Put the agent's bypass flag into its resume command (Codex wants options before the session id)."""
    flag = FULL_PERMISSIONS[agent]
    if flag in resume_cmd:
        return resume_cmd
    if agent == "codex" and resume_cmd.startswith("codex resume "):
        return "codex resume " + flag + " " + resume_cmd[len("codex resume "):]
    return f"{resume_cmd} {flag}"


def stalled_prompt(jid, branch, worktree):
    """First message when the integrator relaunches a stalled job's session with full permissions (P79)."""
    return (
        f"Job {jid} stalled (no sign of life past its deadline, most likely on a permission prompt nobody could answer), "
        f"so the integrator relaunched this session with full permissions (William, 2026-11-28).\n\n"
        f"Carry on with the job where you left off, in {worktree} (branch {branch}). Don't redo finished steps: check "
        f"`git log` and `git status` there first. Submit as usual with `python3 tools/SUBMIT_JOB.py`.\n"
    )


def resume_command(agent, resume_cmd, worktree, prompt_file, space=None, root=None, full=False):
    """The shell command to resume a returned job's session in its worktree (H207); full: with the bypass flag (P79)."""
    space = space or space_of(agent)
    first = f'"$(cat {shlex.quote(prompt_file)})"'
    if full:
        resume_cmd = with_full_permissions(agent, resume_cmd)
    if agent == "gemini":
        skip = (" --dangerously-skip-permissions"
                if GEMINI_SKIP_PERMISSIONS and "--dangerously-skip-permissions" not in resume_cmd else "")
        run = f"{resume_cmd}{skip} -i {first}"
    elif agent == "codex" and resume_cmd.startswith("codex resume "):
        # Name the folder, or Codex stops to ask which one to resume in and the job waits unseen.
        run = f"codex resume -C {shlex.quote(worktree)}{CODEX_COMPACT} {resume_cmd[len('codex resume '):]} {first}"
    elif agent == "claude" and root:
        wt = shlex.quote(worktrees_dir(root))
        # The prompt goes BEFORE --add-dir: that option takes a list, so a prompt after it is read as one more folder
        # and the session opens with nothing to do (H332: H327's resume sat idle, its prompt never reached it).
        run = f"{resume_cmd} {first} --add-dir {wt}"
        # Claude files a session under the folder it started in (workers start in comitatus): resumed anywhere
        # else, `claude --resume` can't find it and sits idle, the prompt unrun (H306, 2026-12-06).
        # The id follows --resume: with full permissions the bypass flag comes last (2026-12-18: H619's relaunch
        # looked up the flag as the id, opened in the worktree and sat on Claude's external-imports question).
        sid = re.search(r"--resume\s+(\S+)", resume_cmd)
        home = claude_session_cwd(sid.group(1)) if sid else None
        if home:
            return f"cd {shlex.quote(home)} && NAPKIN_SPACE={shlex.quote(space)} {run}"
    else:
        run = f"{resume_cmd} {first}"
    return f"cd {shlex.quote(worktree)} && NAPKIN_SPACE={shlex.quote(space)} {run}"


def claude_session_cwd(sid, claude_dir=None):
    """The folder a Claude session started in, from its transcript's first `cwd` (None if not found)."""
    import glob
    claude_dir = claude_dir or os.path.expanduser("~/.claude/projects")
    for path in glob.glob(os.path.join(claude_dir, "*", f"{sid}.jsonl")):
        try:
            with open(path, encoding="utf-8") as f:
                for line in f:
                    cwd = json.loads(line).get("cwd")
                    if cwd and os.path.isdir(cwd):
                        return cwd
        except (OSError, ValueError):
            continue
    return None


def applescript(command):
    """`tell application "Terminal" to do script "<command>"`, the command escaped for an AppleScript string."""
    escaped = command.replace("\\", "\\\\").replace('"', '\\"')
    return f'tell application "Terminal" to do script "{escaped}"'


def _open_terminal_script(command):
    escaped = command.replace("\\", "\\\\").replace('"', '\\"')
    return (
        'tell application "Terminal"\n'
        f'    set t to do script "{escaped}"\n'
        '    set wid to id of (first window whose tabs contains t)\n'
        '    set ttty to tty of t\n'
        '    return (wid as text) & " " & ttty\n'
        'end tell'
    )


def tty_pids(tty, *, worker=None):
    """Non-shell (pid, comm) pairs. For cleanup, identify the worker by its launch
    prompt. Leave other processes visible but unnamed, and return None if ps failed."""
    if not tty:
        return []
    short = tty.removeprefix("/dev/")
    columns = "pid=,comm=" if worker is None else "pid=,comm=,args="
    r = subprocess.run(["ps", "-ww", "-t", short, "-o", columns], capture_output=True, text=True)
    if r.returncode != 0:
        return None if worker is not None else []
    shells = {"login", "zsh", "-zsh", "bash", "-bash", "sh", "-sh", "ps"}
    out = []
    for line in r.stdout.splitlines():
        parts = line.split(None, 2 if worker is not None else 1)
        if len(parts) < 2 or not parts[0].isdigit():
            continue
        comm = os.path.basename(parts[1].strip())
        if comm in shells:
            continue
        if worker is not None:
            # The agent may run under node or a versioned executable. A PID
            # sampled at launch alone is not evidence of who owns the tty now.
            args = parts[2] if len(parts) > 2 else ""
            marker = worker.get("prompt_marker") or f'worker in Napkin (session {worker.get("name")})'
            comm = worker.get("agent") if marker in args else None
        out.append((int(parts[0]), comm))
    return out


def window_tty(window_id):
    """The tty of a Terminal window's selected tab; "" if that window no longer exists; None if Terminal didn't answer
    or has multiple tabs (H207's close check: a locked Mac's Terminal can fail here and ignore a close, 2026-12-07)."""
    if window_id is None:
        return None
    script = ('tell application "Terminal"\n'
              f'    if exists (window id {int(window_id)}) then\n'
              f'        if (count of tabs of window id {int(window_id)}) is not 1 then error "multiple tabs"\n'
              f'        return tty of selected tab of window id {int(window_id)}\n'
              '    end if\n'
              '    return ""\n'
              'end tell')
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def open_terminal_window(command, dry_run=False, out=print):
    """Open a Terminal window running `command` via osascript -> (rc, {'id': wid, 'tty': tty} or None) (H207)."""
    if dry_run:
        out(command)
        return 0, None
    s = subprocess.run(["osascript", "-e", _open_terminal_script(command)], capture_output=True, text=True)
    if s.returncode != 0:
        out(s.stderr.strip() or "osascript failed")
        return 1, None
    parts = s.stdout.strip().split(None, 1)
    info = {}
    if parts and parts[0].isdigit():
        info["id"] = int(parts[0])
    if len(parts) > 1 and parts[1].startswith("/dev/"):
        info["tty"] = parts[1]
        pids = tty_pids(parts[1])
        if pids:
            info["pid"] = pids[-1][0]
    return 0, (info or None)


def open_terminal(command, dry_run=False, out=print):
    """Open a Terminal window running `command` via osascript, or print the command on --dry-run (H196)."""
    return open_terminal_window(command, dry_run=dry_run, out=out)[0]


def close_terminal(window_id, dry_run=False, out=print, expected_tty=None):
    """Close a recorded Terminal window by its integer id (H207). Never touches unrecorded windows."""
    if window_id is None:
        return 1
    guard = ""
    if expected_tty is not None:
        guard = (f'        if (count of tabs of window id {int(window_id)}) is not 1 then error "multiple tabs"\n'
                 f'        if tty of selected tab of window id {int(window_id)} is not {json.dumps(expected_tty)} '
                 'then error "tty changed"\n')
    script = (
        'tell application "Terminal"\n'
        f'    if exists (window id {int(window_id)}) then\n'
        f'{guard}'
        f'        close window id {int(window_id)}\n'
        '    end if\n'
        'end tell'
    )
    if dry_run:
        out(script)
        return 0
    s = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    if s.returncode != 0:
        out(s.stderr.strip() or "osascript failed")
        return 1
    return 0


def parse(argv):
    if not argv or argv[0] not in TARGETS:
        raise SystemExit(__doc__)
    opts = {"agent": argv[0], "model": None, "name": None, "wake": None, "job": None, "dry": False, "william": False}
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == "--dry-run":
            opts["dry"] = True
        elif a == "--william":
            opts["william"] = True
        elif a in ("--model", "--name", "--wake", "--job") and i + 1 < len(argv):
            opts[a[2:]] = argv[i + 1]; i += 1
        else:
            raise SystemExit(f"unknown argument {a}\n\n{__doc__}")
        i += 1
    return opts


def launch_agent(agent, model=None, name=None, wake=None, dry_run=False, out=print, william=False):
    """Launch an agent or integrator in a new Terminal window -> (rc, window_info or None)."""
    root = main_root()
    folder = os.path.join(root, "scratch", "launch")
    os.makedirs(folder, exist_ok=True)
    name = name or session_name(agent, folder=folder)
    model = model or default_model(agent)
    role = "integrator" if agent == "integrator" else "worker"
    space = space_of(agent, model)
    startup_cmd = [sys.executable, os.path.join(TOOLS, "startup.py"), "--role", role, "--space", space]
    env = None
    if agent == "integrator":   # the organization's one start-up for an integrator, without the lock (William, 2026-12-10)
        startup_cmd = [sys.executable, os.path.join(comitatus_of(root), "IM_THE_INTEGRATOR.py"), name, "--no-lock",
                       "--project", os.path.basename(root)]
        env = {**os.environ, "NAPKIN_SPACE": space}
    r = subprocess.run(startup_cmd, cwd=root, capture_output=True, text=True, env=env)
    if r.returncode != 0:
        out(r.stdout + r.stderr)
        return 1, None
    path = os.path.join(folder, name + ".txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(start_where(agent, root))
        if agent == "integrator":
            f.write(integrator_prompt(name, r.stdout, wake_line=wake, william=william))
        else:
            f.write(prompt(agent, name, r.stdout, model=model))
    command = agent_command(agent, root, path, name, model if model != default_model(agent) else None)
    if dry_run:
        open_terminal(command, dry_run=True, out=out)
        out("".join(open(path, encoding="utf-8").readlines()[:3]))
        return 0, None
    rc, win = open_terminal_window(command, out=out)
    if rc != 0:
        return 1, None
    if win is not None:
        win["name"] = name
        win["agent"] = agent
    out(f"launched {name} ({agent}) with its brief in {os.path.relpath(path, root)}")
    return 0, win


def launch_resume(agent, jid, resume_cmd, notes, branch, worktree, space=None, dry_run=False, out=print, full=False):
    """Resume a returned job's session in a new Terminal window with the return notes (H207) -> (rc, window_info).
    full: a stalled job relaunched with full permissions (P79): the stalled prompt instead of return notes."""
    root = main_root()
    folder = os.path.join(root, "scratch", "launch")
    os.makedirs(folder, exist_ok=True)
    name = f"{jid.lower()}-resume-{datetime.datetime.now():%m%d-%H%M%S}"
    path = os.path.join(folder, name + ".txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(stalled_prompt(jid, branch, worktree) if full else resume_prompt(jid, notes, branch, worktree))
    command = resume_command(agent, resume_cmd, worktree, path, space=space, root=root, full=full)
    if dry_run:
        open_terminal(command, dry_run=True, out=out)
        return 0, None
    rc, win = open_terminal_window(command, out=out)
    if rc != 0:
        return 1, None
    if win is not None:
        win["name"] = name
        win["agent"] = agent
        win["prompt_marker"] = f"Job {jid} stalled (no sign of life" if full else f"Job {jid} was returned by the integrator."
    out(f"resumed {jid} ({agent}) via {resume_cmd}")
    return 0, win


def pending_hopper_launch(agent, now=None, root=None, jid=None):
    """H529: the line to print, with nothing launched, when the hopper has launched a worker of this agent that hasn't
    taken its job yet (a hand launch 18 s after the hopper's gave two workers one job), else None. When `jid` is given,
    match only that job."""
    import job
    now = now or __import__("time").time()
    try:
        with job.state_read(job.state_path(root or main_root()), readonly=True) as st:
            for launched_jid, info in (st.get("launched") or {}).items():
                if jid and launched_jid != jid:
                    continue
                if info.get("agent") == agent and st["jobs"].get(launched_jid, {}).get("state") not in job.TAKEN \
                        and now - info.get("at", 0) < job.LAUNCH_TIMEOUT:
                    return (f"not launched: the hopper already launched a {agent} worker for {launched_jid} "
                            f"({info.get('window', {}).get('name', 'its window')}); it takes the job")
    except Exception:
        return None
    return None


def record_hand_launch(win, now=None):
    """H529: remember a hand launch's window until a take moves it onto its job (or the launch timeout closes it)."""
    import job
    try:
        with job.locked(job.state_path(main_root())) as st:
            st.setdefault("hand_launched", []).append(dict(win, at=now or __import__("time").time()))
    except Exception:
        pass


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    o = parse(argv)
    if o["agent"] != "integrator" and not o["dry"]:
        said = pending_hopper_launch(o["agent"], jid=o["job"])
        if said:
            print(said)
            return 0
    rc, win = launch_agent(o["agent"], model=o["model"], name=o["name"], wake=o["wake"], dry_run=o["dry"],
                           william=o["william"])
    if rc == 0 and win and o["agent"] != "integrator":
        record_hand_launch(win)
    return rc


if __name__ == "__main__":
    sys.exit(main())

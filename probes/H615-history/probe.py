#!/usr/bin/env python3
"""H615 probe: tools/HISTORY.py against throwaway histories (nothing real is read or written).

  python3 probes/H615-history/probe.py [--show]

Builds comitatus/08_Code_Bases/Napkin in a temp folder (a git repo with a bare origin), two integrator spaces, a
queue file and an old journal, then checks: empty, old, mixed and truncated records; ordering; a ten-job batch
(old per-job lines and the new one-line form); a failed gate, its rollback and the later successful merge; a missed
wake and its later acknowledgement; pushed versus unpushed merges; the job filter and limit; and that reading changes
no file. --show prints the before/after start-up excerpts. Prints PROBE: N passed, M failed.
"""
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "tools")
sys.path.insert(0, TOOLS)
import HISTORY  # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append(ok)
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f": {detail}"))


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def stamp(t):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(t))


def snapshot(top):
    out = {}
    for d, _, files in os.walk(top):
        for f in files:
            p = os.path.join(d, f)
            st = os.stat(p)
            out[p] = (st.st_mtime_ns, hashlib.sha1(open(p, "rb").read()).hexdigest())
    return out


def make_org(tmp):
    org = os.path.join(tmp, "comitatus")
    repo = os.path.join(org, "08_Code_Bases", "Napkin")
    os.makedirs(repo)
    for space in ("opus-integrator", "astra-integrator", "cedar-coder"):
        os.makedirs(os.path.join(org, "04_Personal_Space", space))
    bare = os.path.join(tmp, "origin.git")
    git(tmp, "init", "-q", "--bare", bare)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "-c", "user.email=p@x", "-c", "user.name=p", "commit", "-q", "--allow-empty", "-m", "start")
    git(repo, "remote", "add", "origin", bare)
    git(repo, "push", "-q", "origin", "main")
    pushed = git(repo, "rev-parse", "HEAD")
    git(repo, "-c", "user.email=p@x", "-c", "user.name=p", "commit", "-q", "--allow-empty", "-m", "local only")
    unpushed = git(repo, "rev-parse", "HEAD")
    git(repo, "fetch", "-q", "origin")
    return org, repo, pushed[:7], unpushed[:7]


def write_log(org, space, rows, name="Log.md"):
    with open(os.path.join(org, "04_Personal_Space", space, name), "w", encoding="utf-8") as f:
        f.write("# Log\n\n" + "".join(f"{stamp(t)} {text}\n" for t, text in rows))


def write_queue(repo, events, jobs=None, raw=None):
    path = os.path.join(repo, ".git", "napkin-jobs.json")
    with open(path, "w", encoding="utf-8") as f:
        f.write(raw if raw is not None else json.dumps({"jobs": jobs or {}, "events": events}))


def old_recent_activity(org, member):
    """comitatus/IM_THE_INTEGRATOR.py's recent_activity as it is today, loaded from the parent when present."""
    parent = os.environ.get("COMITATUS_IM", "/home/claude/comitatus/IM_THE_INTEGRATOR.py")
    if not os.path.isfile(parent):
        return None
    spec = importlib.util.spec_from_file_location("im_parent", parent)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.recent_activity(os.path.join(org, "04_Personal_Space"), member)


def main(show):
    tmp = tempfile.mkdtemp(prefix="h615-")
    org, repo, pushed, unpushed = make_org(tmp)
    now = time.time() - 3600

    # Empty: nothing recorded anywhere.
    lines = HISTORY.startup_lines(repo, "opus-integrator")
    check("empty records: start-up still prints its five-line frame", len(lines) == 3 and "no recorded" in lines[1],
          lines)
    check("empty records: the history command prints nothing", HISTORY.history_lines(repo) == [])

    # Truncated queue file and an undated Log line are skipped, not fatal.
    write_queue(repo, [], raw='{"jobs": {}, "events": [{"at": 1, "kind": "done"')
    write_log(org, "opus-integrator", [(now, "a note")])
    with open(os.path.join(org, "04_Personal_Space", "opus-integrator", "Log.md"), "a") as f:
        f.write("not a dated line\n2026-13-45 99:99 bad date\n")
    check("truncated queue file and bad Log lines are skipped",
          [l.split(" ", 4)[-1] for l in HISTORY.history_lines(repo, member="opus-integrator")] == ["a note"],
          HISTORY.history_lines(repo))

    # Old: only the journal file a checkout without personal spaces keeps.
    os.rename(os.path.join(org, "04_Personal_Space"), os.path.join(org, "_spaces"))
    with open(os.path.join(repo, ".git", "napkin-integrator-journal.log"), "w") as f:
        f.write(f"{stamp(now)} merged H100 (codex/h100)\n{stamp(now + 60)} returned H101 (codex): tests fail\n")
    lines = HISTORY.history_lines(repo)
    check("old journal only: both lines, newest first", len(lines) == 2 and "returned H101" in lines[0], lines)
    os.rename(os.path.join(org, "_spaces"), os.path.join(org, "04_Personal_Space"))
    os.remove(os.path.join(repo, ".git", "napkin-integrator-journal.log"))

    # Mixed: two integrators' Logs, the queue, a ten-job batch both ways, a failed gate and its fix, wakes.
    batch_old = [f"H2{i:02d}" for i in range(10)]
    batch_new = [f"H3{i:02d}" for i in range(10)]
    t = now
    opus = [(t, "picked up T380 for a brief")]
    opus += [(t + 60 + i, f"merged {jid} (codex/{jid.lower()})") for i, jid in enumerate(batch_old)]
    opus += [(t + 600, f"batch gate failed for H400, H401: reset main to {pushed} (nothing pushed)")]
    opus += [(t + 900, f"merged H400, H401 as a batch at {unpushed}")]
    opus += [(t + 960, f"merged H402 (gemini/h402) at {pushed}")]
    astra = [(t + 300, f"merged {', '.join(batch_new)} as a batch at {pushed}"),
             (t + 1200, "returned H403 (claude): the test it adds never runs"),
             (t + 1260, "merge of codex/h404 stopped: gate failed: test_integrate.py")]
    write_log(org, "opus-integrator", opus)
    write_log(org, "astra-integrator", astra)
    write_log(org, "astra-integrator", [(t + 1300, "a private thought")], name="Journal.md")
    write_log(org, "cedar-coder", [(t + 1310, "coder log stays out")])
    events = [{"at": t + 60 + i, "kind": "merged", "job": jid, "text": f"codex/{jid.lower()}"}
              for i, jid in enumerate(batch_old)]
    events += [{"at": t + 30 + i, "kind": "passed_over", "job": "H500", "text": "touches overlap"} for i in range(40)]
    events += [{"at": t + 1100, "kind": "waiting", "job": "H405", "text": "Which face should the dowel use? " * 5},
               {"at": t + 1150, "kind": "wake", "job": "", "text": "wake undeliverable to opus via none (attempt 1/3): H405 asks"},
               {"at": t + 1155, "kind": "wake", "job": "", "text": "wake undeliverable to opus via none (attempt 1/3): H405 asks"},
               {"at": t + 1500, "kind": "wake", "job": "", "text": "wake acknowledged by opus"},
               {"at": t + 1400, "kind": "window_close_failed", "job": "H402", "text": "window claude H402: no tab; will retry"},
               {"at": t + 1450, "kind": "relaunched", "job": "H406", "text": "relaunched H406 (codex) with full permissions"},
               {"at": t + 1460, "kind": "told", "job": "H406", "text": "token ghp_" + "a" * 36 + " please " * 20},
               {"at": "garbage", "kind": "done", "job": "H407"}, "not an event"]
    jobs = {j: {"state": "merged"} for j in batch_old + batch_new + ["H400", "H401", "H402"]}
    jobs.update({"H405": {"state": "waiting"}, "H406": {"state": "in progress"}, "H408": {"state": "done"}})
    write_queue(repo, events, jobs)

    before = snapshot(tmp)
    full = HISTORY.history_lines(repo, limit=100, member="opus-integrator")
    start = HISTORY.startup_lines(repo, "opus-integrator")
    cli = subprocess.run([sys.executable, os.path.join(TOOLS, "HISTORY.py"), "--limit", "5"], cwd=repo,
                         capture_output=True, text=True)
    filtered = HISTORY.history_lines(repo, job="H402", member="opus-integrator")
    after = snapshot(tmp)
    text = "\n".join(full)

    check("reading changes no file (mtimes and contents)", before == after,
          sorted(set(before.items()) ^ set(after.items()))[:3])
    stamps = [l.split()[0] + " " + l.split()[1] for l in full]
    check("newest first across sources", stamps == sorted(stamps, reverse=True), stamps)
    check("old per-job lines of a ten-job batch collapse to one line, without the queue's copies",
          sum("H20" in l for l in full) == 1 and "merged 10 jobs as a batch" in text, full)
    check("the new one-line batch shows once, with all ten jobs",
          sum("H30" in l for l in full) == 1 and all(j in text for j in batch_new), full)
    check("a merge whose commit origin/main holds says pushed", any("H402" in l and "(pushed)" in l for l in full),
          full)
    check("a merge origin/main lacks says not pushed, never pushed",
          any("H400, H401" in l and "(not pushed)" in l for l in full), full)
    check("a merge record without a commit claims nothing",
          all("pushed" not in l for l in full if "merged 10 jobs" in l), full)
    check("a failed gate stays visible, marked since merged once its jobs merged",
          any("batch gate failed" in l and "since merged" in l for l in full), full)
    check("a return and a stopped merge stay visible", "returned H403" in text and "codex/h404 stopped" in text,
          full)
    check("a question stays visible, cut to its gist", any("H405 asked" in l and len(l) < 110 for l in full), full)
    check("a missed wake and its later acknowledgement both show, repeats counted",
          "undeliverable" in text and "(x2)" in text and "acknowledged by opus" in text, full)
    check("failed window cleanup and a relaunch show", "window cleanup failed" in text and "relaunched H406" in text,
          full)
    check("failed window cleanup of a merged job isn't called since merged",
          not any("window cleanup failed" in l and "since merged" in l for l in full), full)
    check("the batch and the single merge after it stay two actions",
          any("H400, H401 as a batch" in l for l in full) and any(l.rstrip().endswith("(pushed)") and "H402" in l
                                                                  for l in full), full)
    check("heartbeat noise (passed over) stays out", "touches overlap" not in text, full)
    check("secrets are masked and prompts cut", "ghp_" not in text and not any(len(l) > 200 for l in full), full)
    check("Journals and coders' Logs stay out", "private thought" not in text and "coder log" not in text, full)
    check("other integrators are labelled, your own Log is not",
          any("[astra-integrator] returned H403" in l for l in full) and any("] " not in l and "H402" in l
                                                                             for l in full), full)
    check("start-up: five lines, live counts first, three actions, then how to see more",
          len(start) == 5 and start[0].startswith("  Hopper now: 1 working, 1 asking, 1 done")
          and "HISTORY.py" in start[-1], start)
    check("start-up skips routine lines (told, acknowledged wakes) for actions",
          not any("told" in l or "acknowledged" in l for l in start[1:4]) and "relaunched H406" in start[1], start)
    check("the command defaults to the newest, takes --limit", cli.returncode == 0
          and len(cli.stdout.strip().splitlines()) == 6, cli.stdout + cli.stderr)
    check("--job filter keeps only that job's actions",
          filtered and all("H402" in l for l in filtered) and len(filtered) == 2, filtered)

    if show:
        old = old_recent_activity(org, "opus-integrator")
        print("\nBefore (IM_THE_INTEGRATOR.py recent_activity, five lines):")
        print("\n".join(old) if old is not None else "  (parent script not found)")
        print(f"  [{len(old) if old else 0} lines]")
        print("\nAfter (HISTORY.startup_lines):")
        print("\n".join(start))
        print(f"  [{len(start)} lines]")
        print("\npython3 tools/HISTORY.py --limit 5:")
        print(cli.stdout.rstrip())
        print("\nfiltered --job H402:")
        print("\n".join(filtered))
    print(f"PROBE: {sum(RESULTS)} passed, {len(RESULTS) - sum(RESULTS)} failed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main("--show" in sys.argv))

#!/usr/bin/env python3
"""Blind bake-offs (H483): one new job built twice from the same main commit, by two contenders, one after the other;
judged without knowing which is which. job.py runs these (the commands are listed in `job.py --help`).

  job.py bakeoff <id> <agent:model[:thinking]> <agent:model[:thinking]> | bakeoff <id> --cancel
  job.py bakeoff-review <id> [--no-gate]
  job.py bakeoff-score <id> A=<n,n,n,n,n> B=<n,n,n,n,n> --pick A|B "<why>"

The record lives in napkin-jobs.json (git's common folder, never committed) under "bakeoffs": the base commit, the
contenders with their random labels, and each finished build. A finished build's branch is renamed bakeoff/<id>-A or
-B, its queue entry removed (the job is Ready again for the next contender) and the next contender's one-launch
override set; a contender at its quota floor waits (job.py's candidate pick skips an override whose agent is low).
After both builds the job waits in phase "review". Scoring puts the picked build back in the queue as an ordinary
done job (MERGE_JOB.py takes it from there), reveals who was who, adds a row to docs/bakeoffs.md, and keeps the
other branch for KEEP_DAYS days (`sweep` deletes it)."""
import datetime
import json
import os
import random
import re
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

CRITERIA = ("correctness and tests", "planted faults caught", "scope", "clarity of the response", "rework needed")
KEEP_DAYS = 7
DOC = "docs/bakeoffs.md"
DOC_HEADER = (
    "# Blind bake-offs\n\n"
    "One new job built by two contenders from the same main commit, judged blind (H483, `job.py bakeoff`). Scores are\n"
    f"1-5 for: {', '.join(CRITERIA)}. Cost is tokens in/out, quota used (5-hour/7-day) and minutes.\n\n"
    "| Date | Job | Size | Contenders | Scores | Pick | Cost A | Cost B |\n|---|---|---|---|---|---|---|---|\n")
LABELS = ("A", "B")
# Words that would name a model or an agent; the review's output is scrubbed of these (and of every name the record
# itself holds: contender specs, sessions) as a last step.
KNOWN_NAMES = ("claude", "codex", "gemini", "anthropic", "openai", "google", "sonnet", "opus", "haiku", "fable",
               "gpt", "astra", "terra", "sol", "hydrogen", "neon", "antigravity", "agy")


def _job():
    import job
    return job


def parse_spec(spec):
    """("claude", "opus:high" | None) from "claude:opus:high"; ValueError for anything else (as the routes parse it)."""
    import hopper_settings
    agent, _, model = (spec or "").strip().partition(":")
    agent = agent.lower()
    if agent not in _job().AGENTS:
        raise ValueError(f"{spec!r}: {agent!r} isn't an agent (use {', '.join(_job().AGENTS)})")
    effort = model.partition(":")[2]
    if effort and effort not in hopper_settings.EFFORTS:
        raise ValueError(f"{spec!r}: {effort!r} isn't a thinking level (use {', '.join(hopper_settings.EFFORTS)})")
    return agent, (model or None)


def contender(spec):
    parts = spec.split("+")
    if len(parts) > 2:
        raise ValueError("use coder+challenger")
    a, m = parse_spec(parts[0])
    c = {"agent": a, "model": m, "spec": a + (f":{m}" if m else "")}
    if len(parts) == 2:
        b, n = parse_spec(parts[1])
        if b == a or not m or not n:
            raise ValueError("a pair needs explicit models from different providers")
        c["challenger"] = {"agent": b, "model": n}
        c["spec"] += f"+{b}:{n}"
    return c


def current(rec):
    return rec["contenders"][len(rec["built"])]


def assignment(rec):
    c = current(rec)
    return c["challenger"] if rec.get("role") == "challenge" else c


def instructions(rec, out):
    role = rec.get("role")
    if role == "challenge":
        out(f"CHALLENGER. Read the original brief first. Inspect the diff from {rec['base']}. "
            "Try to disprove correctness with a focused executable check in scratch/. "
            "Leave all tracked files and HEAD unchanged. Do not submit the job or edit its response. "
            "Finish with python3 tools/job.py challenge clean|fail|blocked \"case, command, expected and actual result\". "
            "Use fail only for a reproducible defect. Use blocked when unable to verify.")
    elif role == "repair":
        out("CODER. Check this counterexample, correct the defect and update your existing response. "
            "Keep a focused regression where appropriate. Submit normally. Evidence: " + rec["reports"][-1]["evidence"])


def hand_over(st, rec, jid, coder, role):
    rec.update(role=role, coder=coder)
    st["jobs"].pop(jid)
    st.setdefault("overrides", {})[jid] = override_for(assignment(rec))


def challenge(cwd, verdict, evidence, out=print):
    """The challenger submits observations only. Reuse the coder's tested commit."""
    job = _job()
    if verdict not in ("clean", "fail", "blocked") or not evidence.strip():
        out('usage: job.py challenge clean|fail|blocked "reproduction and observed result"')
        return False
    root = job.main_root(cwd)
    path = job.state_path(root)
    with job.locked(path) as st:
        jid = job.find_job(st, cwd)
        rec = building(st, jid)
        j = st["jobs"].get(jid, {})
        if not rec or rec.get("role") != "challenge" or j.get("state") != "in progress":
            out("refused: no active challenge here")
            return False
        coder = rec["coder"]
        if (job.git(cwd, "rev-parse", "HEAD").stdout.strip() != coder["commit"]
                or job.git(cwd, "branch", "--show-current").stdout.strip() != coder["branch"]
                or job.git(cwd, "status", "--porcelain").stdout.strip()):
            out("refused: challenge must leave the original branch, commit and working tree unchanged")
            return False
        now = time.time()
        job.record_usage(root, "done", jid, agent=j["agent"], session=j["session"], quiet=True)
        j["done"] = now
        rec["attempts"].append(j)
        rec.setdefault("reports", []).append({"verdict": verdict, "evidence": evidence.strip()})
        job.event(st, "challenge", jid, verdict, now)
        if verdict == "fail" and len(rec["reports"]) < 2:
            hand_over(st, rec, jid, coder, "repair")
            out(f"{jid}: counterexample sent back to the coder")
            return True
        rec["role"] = "finished"
        st["jobs"][jid] = coder
    return after_done(root, jid, now=now, out=out)


def combined_usage(root, build):
    attempts = build.get("attempts")
    if not attempts:
        return usage_for(root, build)
    costs = [usage_for(root, dict(a, jid=build["jid"])) for a in attempts]
    totals = {}
    for k in ("tokens_in", "tokens_out"):
        totals[k] = sum(u[k] for u in costs) if all(u[k] is not None for u in costs) else None
    times = [a["done"] - a["taken"] for a in attempts if a.get("taken") and a.get("done")]
    totals["minutes"] = round(sum(times) / 60) if len(times) == len(attempts) else None
    quota = {}
    for u in costs:
        for key, val in (u["quota"] or {}).items():
            quota[key] = quota.get(key, 0) + val
    totals["quota"] = quota if all(u["quota"] for u in costs) else None
    return totals


def spec_text(c):
    return c["spec"]


def override_for(c):
    ov = {"agent": c["agent"], "bakeoff": True}
    if c.get("model"):
        ov["model"] = c["model"]
    return ov


def building(st, jid):
    """The record of job jid's bake-off while its builds are under way, else None."""
    rec = (st.get("bakeoffs") or {}).get(jid)
    return rec if rec and rec.get("phase") == "building" else None


def holds_job(st, jid):
    """True while a bake-off keeps the job off the hopper: both builds done, not yet scored."""
    rec = (st.get("bakeoffs") or {}).get(jid)
    return bool(rec) and rec.get("phase") == "review"


def board_label(st, jid):
    """What the board's Status column says for a job in a bake-off: no agent or model (blind), or None."""
    rec = (st.get("bakeoffs") or {}).get(jid)
    if not rec or rec.get("phase") in ("scored", "complete"):
        return None
    if len(rec["contenders"]) == 1:
        return "Paired job in progress"
    n = len(rec["built"])
    if rec["phase"] == "review":
        return f"Bake-off: both built, for blind review (job.py bakeoff-review {jid})"
    return f"Bake-off: build {n + 1} of {len(rec['contenders'])}"


# ---- starting one ----

def start(cwd, jid, specs, now=None, out=print, rng=None):
    job = _job()
    now = now or time.time()
    root = job.main_root(cwd)
    if job.toplevel(cwd) != root:
        out("refused: run bakeoff in the main checkout, not a job worktree")
        return False
    jid = (jid or "").upper()
    try:
        parsed = [contender(s) for s in specs]
    except ValueError as e:
        out(f"refused: {e}")
        return False
    standalone = len(parsed) == 1 and "challenger" in parsed[0]
    if not standalone and (len(parsed) != 2 or parsed[0] == parsed[1]):
        out("refused: name two different contenders, each agent[:model[:thinking]]")
        return False
    jobs, _ = job.main_view(root)
    j = next((x for x in jobs if x["id"] == jid), None)
    if j is None or j["kind"] != "ready":
        out(f"refused: {jid} isn't an open (Ready) job on main")
        return False
    base = job.git(root, "rev-parse", "main").stdout.strip()
    with job.locked(job.state_path(root)) as st:
        s = st["jobs"].get(jid, {})
        if s.get("state") in job.ACTIVE or s.get("state") in ("merged", "returned"):
            out(f"refused: {jid} is already {s['state']}")
            return False
        if jid in st.get("launched", {}):
            out(f"refused: {jid} is already launched ({st['launched'][jid].get('agent')})")
            return False
        if jid in (st.get("bakeoffs") or {}) and st["bakeoffs"][jid].get("phase") != "scored":
            out(f"refused: {jid} is already a bake-off (bakeoff {jid} --cancel to undo one that hasn't built yet)")
            return False
        labels = list(LABELS)
        (rng or random.SystemRandom()).shuffle(labels)
        contenders = [dict(c, label=lab) for c, lab in zip(parsed, labels)]
        st.setdefault("bakeoffs", {})[jid] = {"base": base, "contenders": contenders, "built": [], "phase": "building",
                                              "started": now, "gates": {}}
        st.setdefault("overrides", {})[jid] = override_for(contenders[0])
        job.event(st, "bakeoff", jid, f"{jid} bake-off started from {base[:8]}", now)
    if len(contenders) == 1:
        out(f"{jid}: paired job registered, with one repair and recheck if needed")
        return True
    out(f"{jid} is a bake-off, from main {base[:8]}: built by {spec_text(contenders[0])}, then by "
        f"{spec_text(contenders[1])}, one after the other (the hopper launches each; a contender at its quota floor waits).")
    out(f"Which branch is A and which is B stays hidden until `job.py bakeoff-score {jid} ...`.")
    return True


def cancel(cwd, jid, out=print):
    job = _job()
    root = job.main_root(cwd)
    jid = (jid or "").upper()
    with job.locked(job.state_path(root)) as st:
        rec = building(st, jid)
        if not rec or rec["built"] or rec.get("role") or st["jobs"].get(jid, {}).get("state") in job.ACTIVE or jid in st.get("launched", {}):
            out(f"refused: {jid} isn't a bake-off that hasn't started building")
            return False
        st["bakeoffs"].pop(jid)
        st.get("overrides", {}).pop(jid, None)
    out(f"{jid} is an ordinary job again")
    return True


# ---- a build finishes ----

def after_done(cwd, jid, now=None, out=print):
    """job.py done calls this once a job is marked done. For a bake-off build: the branch becomes bakeoff/<id>-<label>,
    the queue entry goes (so the job is Ready for the next contender) and the next override is set; after the last
    build the job waits for review. Not a bake-off: nothing."""
    job = _job()
    now = now or time.time()
    root = job.main_root(cwd)
    with job.locked(job.state_path(root)) as st:
        rec = building(st, jid)
        j = st["jobs"].get(jid)
        if not rec or not j or j.get("state") != "done":
            return False
        c = current(rec)
        if "challenger" in c and rec.get("role") != "finished":
            if rec.get("role") == "challenge":
                return False
            rec.setdefault("attempts", []).append(j)
            hand_over(st, rec, jid, j, "challenge")
            out(f"{jid}: queued independent challenge")
            return True
        reports = rec.get("reports", [])
        attempts = rec.get("attempts", [])
        if attempts:
            j["windows"] = [w for a in attempts for w in a.get("windows", [])]
        if len(rec["contenders"]) == 1:
            j["challenge_reports"] = reports
            rec["phase"] = "complete"
            st.get("overrides", {}).pop(jid, None)
            out(f"{jid}: ready for integrator review")
            return True
        old = j["branch"]
        new = f"bakeoff/{jid.lower()}-{c['label']}"
        r = job.git(root, "branch", "-m", old, new)
        if r.returncode:
            out(f"bake-off: couldn't rename {old} to {new}: {r.stderr.strip()}")
            return False
        build = {"label": c["label"], "spec": c["spec"], "agent": j.get("agent"), "session": j.get("session"),
                 "taken": j.get("taken"), "done": j.get("done") or now, "branch": new, "worktree": j.get("worktree"),
                 "head": j.get("commit"), "test": j.get("test"), "handoff": j.get("handoff"), "space": j.get("space"),
                 "windows": list(j.get("windows") or [])}   # H529: the hopper closes them as a submitted job's
        if attempts:
            build.update(attempts=attempts, reports=reports)
        for field in ("coder", "attempts", "reports", "role"):
            rec.pop(field, None)
        rec["built"].append(build)
        st["jobs"].pop(jid)
        if len(rec["built"]) < len(rec["contenders"]):
            nxt = rec["contenders"][len(rec["built"])]
            st.setdefault("overrides", {})[jid] = override_for(nxt)
            job.event(st, "bakeoff", jid, f"{jid} build {len(rec['built'])} done; next contender set", now)
            out(f"{jid} bake-off: build {len(rec['built'])} of {len(rec['contenders'])} is in; the next contender "
                f"launches at the hopper's next poll (a contender at its quota floor waits).")
        else:
            rec["phase"] = "review"
            job.event(st, "bakeoff", jid, f"{jid} bake-off built twice: ready for blind review", now)
            out(f"{jid} bake-off: both builds are in: the integrator runs `job.py bakeoff-review {jid}`.")
    return True


# ---- the blind review ----

def names_to_hide(rec, extra=()):
    """Every word the review must not print: model and agent names, plus this bake-off's own specs, sessions and
    personal-space names."""
    words = set(KNOWN_NAMES) | set(extra)
    for c in rec["contenders"]:
        words |= {w for w in re.split(r"[+:\s]+", c["spec"]) if w}
    for b in rec["built"] + [a for build in rec["built"] for a in build.get("attempts", [])]:
        for k in ("agent", "session", "space"):
            if b.get(k):
                words.add(str(b[k]))
        for w in re.split(r"[-_\s]+", str(b.get("session") or "")):
            if len(w) >= 3 and not w.isdigit():
                words.add(w)
        sp = str(b.get("space") or "")
        if sp:
            words.add(sp.rsplit("-coder", 1)[0])
    try:
        import hopper_settings
        s = hopper_settings.load()
        words |= {m for m in s["models"].values() if isinstance(m, str)}
        for route in s["routes"].values():
            for a, m in route:
                words |= {a} | ({p for p in re.split(r":", m) if p} if m else set())
    except Exception:
        pass
    return {w for w in words if w and len(w) >= 2}


def scrub(text, words):
    """text with every hidden word (case-insensitive, whole words, so gpt-6.3-astra loses both names) replaced by [hidden]."""
    pieces = sorted(words, key=len, reverse=True)
    if not pieces:
        return text
    pat = re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(re.escape(w) for w in pieces) + r")(?![A-Za-z0-9])", re.I)
    return pat.sub("[hidden]", text)


TRAILER = re.compile(r"(?mi)^\s*(co-authored-by|claude-session|generated with|signed-off-by)\b.*$")


def _gate_text(root, branch, base, runner=None):
    """The merge gate's last line for the branch, run in a throwaway worktree of it (tools/gate.sh, scoped to the
    branch's changes since base)."""
    job = _job()
    wt = tempfile.mkdtemp(prefix="napkin-bakeoff-gate-")
    try:
        if job.git(root, "worktree", "add", "--detach", wt, branch).returncode:
            return "gate not run: couldn't make a worktree"
        gate = os.path.join(wt, "tools", "gate.sh")
        if not os.path.isfile(gate):
            return "gate not run: no tools/gate.sh on the branch"
        env_base = os.environ.get("GATE_BASE")
        os.environ["GATE_BASE"] = base
        try:
            rc, output = (runner or job.stream_command)([gate], wt)
        finally:
            if env_base is None:
                os.environ.pop("GATE_BASE", None)
            else:
                os.environ["GATE_BASE"] = env_base
        last = (output.strip().split("\n") or [""])[-1]
        return f"{'PASS' if rc == 0 else 'FAIL'}: {last}"
    finally:
        job.git(root, "worktree", "remove", "--force", wt)
        shutil.rmtree(wt, ignore_errors=True)


def side_sheet(root, rec, build, gate_runner=None, run_gate=True):
    """The lines for one side of the review, before scrubbing."""
    import integrate
    job = _job()
    branch, base = build["branch"], rec["base"]
    lines = []
    if run_gate:
        if build["label"] not in rec["gates"]:
            rec["gates"][build["label"]] = _gate_text(root, branch, base, gate_runner)
        lines.append(f"merge gate: {rec['gates'][build['label']]}")
    else:
        lines.append("merge gate: not run (--no-gate)")
    commits = job.git(root, "log", "--format=%h %s", f"{base}..{branch}").stdout.splitlines()
    paired = any("challenger" in c for c in rec["contenders"])
    if not paired:
        lines.append(f"commits: {len(commits)}")
        lines += [f"  {TRAILER.sub('', c).rstrip()}" for c in commits]
    elif build.get("reports") and build["reports"][-1]["verdict"] != "clean":
        label = "Unresolved counterexample" if build["reports"][-1]["verdict"] == "fail" else "Verification blocked"
        lines.append(label + ": " + build["reports"][-1]["evidence"])
    stat = job.git(root, "diff", "--stat=100", base, branch, "--", ".", ":(exclude)04_Personal_Space").stdout.rstrip()
    lines.append("diffstat (personal-space logs left out):")
    lines.append(stat or "(no files)")
    extra = integrate.outside_touches(root, branch, base)
    lines.append("files outside Touches: " + (", ".join(e for e in extra if not e.startswith("04_Personal_Space"))
                                              if extra else "none"))
    rel, text = integrate.review_brief(root, branch, base, build.get("handoff"))
    if not rel:
        lines.append("response: none found on the branch")
    else:
        m = integrate.RESPONSE_HEADING.search(text)
        if not m:
            m = ([None] + list(re.finditer(r"(?m)^Response:", text)))[-1]
        body = text[m.start():].rstrip() if m else "(no Response section)"
        lines.append("-- response --")
        lines.append(TRAILER.sub("", body))
        lines.append("-- end of response --")
    return lines


def review(cwd, jid, out=print, run_gate=True, gate_runner=None):
    """Print both builds side by side (A then B), scrubbed of every name, and the scoring sheet."""
    job = _job()
    root = job.main_root(cwd)
    jid = (jid or "").upper()
    with job.state_read(job.state_path(root), readonly=True) as st:      # not held while the gates run (minutes)
        rec = (st.get("bakeoffs") or {}).get(jid)
        rec = json.loads(json.dumps(rec)) if rec else None
    if not rec or rec["phase"] not in ("review", "scored") or len(rec["built"]) < 2:
        out(f"refused: {jid} isn't a bake-off with both builds in")
        return False
    words = names_to_hide(rec)
    text = [f"== {jid} blind review: two builds from main {rec['base'][:8]}; nothing below says who built which"]
    for build in sorted(rec["built"], key=lambda b: b["label"]):
        text.append("")
        text.append(f"==== Build {build['label']} ====")
        text += side_sheet(root, rec, build, gate_runner, run_gate)
    text += ["", "==== Scoring sheet (1-5 each; score both BEFORE the reveal) ===="]
    for n, c in enumerate(CRITERIA, 1):
        text.append(f"  {n}. {c}:  A=_  B=_")
    text += ["  note: <what you saw>",
             f"then: python3 tools/job.py bakeoff-score {jid} A=<n,n,n,n,n> B=<n,n,n,n,n> --pick A|B \"<why>\"",
             "(the five numbers go in the order above)"]
    if rec["gates"]:                                   # keep each gate once run: the next review reuses it
        with job.locked(job.state_path(root)) as st:
            st["bakeoffs"][jid]["gates"].update(rec["gates"])
    out(scrub("\n".join(text), words))
    return True


# ---- scoring and the reveal ----

def parse_scores(arg):
    """[1..5] x 5 from "4,5,3,4,2"; ValueError otherwise."""
    nums = [p.strip() for p in (arg or "").split(",")]
    if len(nums) != len(CRITERIA) or not all(n.isdigit() and 1 <= int(n) <= 5 for n in nums):
        raise ValueError(f"need {len(CRITERIA)} scores of 1-5, in order: {', '.join(CRITERIA)}")
    return [int(n) for n in nums]


def usage_for(root, build):
    """Cost of one build from the usage ledger: (tokens in, out, quota deltas, minutes); '?' where it has no record."""
    job = _job()
    ledger = os.path.join(job.common_dir(root), "napkin-usage.jsonl")
    best = None
    try:
        for line in open(ledger, encoding="utf-8"):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("session") == build.get("session") and r.get("job") == build.get("jid") and r.get("event") == "done":
                best = r
    except OSError:
        pass
    sm = (best or {}).get("session_metrics") or {}
    quota = (best or {}).get("quota_deltas") or {}
    mins = None
    if build.get("taken") and build.get("done"):
        mins = round((build["done"] - build["taken"]) / 60)
    return {"tokens_in": sm.get("input_tokens"), "tokens_out": sm.get("output_tokens"),
            "quota": quota or None, "minutes": mins}


def cost_text(u):
    q = ", ".join(f"{k} {v:.0%}" for k, v in sorted((u.get("quota") or {}).items())) if u.get("quota") else "quota ?"
    t = (f"{u['tokens_in']:,} in / {u['tokens_out']:,} out" if u.get("tokens_in") is not None and u.get("tokens_out") is not None else "tokens ?")
    return f"{t}; {q}; {u['minutes'] if u.get('minutes') is not None else '?'} min"


def score(cwd, jid, scores, pick, why, now=None, out=print):
    job = _job()
    now = now or time.time()
    root = job.main_root(cwd)
    jid = (jid or "").upper()
    why = " ".join((why or "").split())
    if pick not in LABELS or not why:
        out('usage: job.py bakeoff-score <id> A=<n,n,n,n,n> B=<n,n,n,n,n> --pick A|B "<why>"')
        return False
    try:
        sc = {lab: parse_scores(scores.get(lab)) for lab in LABELS}
    except ValueError as e:
        out(f"refused: {e}")
        return False
    jobs, _ = job.main_view(root)
    item = next((x for x in jobs if x["id"] == jid), {})
    with job.locked(job.state_path(root)) as st:
        rec = (st.get("bakeoffs") or {}).get(jid)
        if not rec or rec["phase"] != "review":
            out(f"refused: {jid} isn't a bake-off waiting to be scored")
            return False
        by = {b["label"]: b for b in rec["built"]}
        picked, other = by[pick], by[next(l for l in LABELS if l != pick)]
        for b in rec["built"]:
            b["jid"] = jid
        costs = {lab: combined_usage(root, by[lab]) for lab in LABELS}
        rec.update(phase="scored", scores=sc, pick=pick, why=why, scored=now,
                   delete_after=now + KEEP_DAYS * 86400, loser=other["label"])
        st["jobs"][jid] = {"state": "done", "agent": picked["agent"], "session": picked["session"],
                           "branch": picked["branch"], "worktree": picked["worktree"], "handoff": picked["handoff"],
                           "taken": picked["taken"], "done": picked["done"], "commit": picked["head"],
                           "beat": now, "attempt": 1, "return_count": 0, "question_count": 0,
                           "space": picked.get("space"), **({"test": picked["test"]} if picked.get("test") else {})}
        st.get("overrides", {}).pop(jid, None)
        job.event(st, "bakeoff", jid, f"{jid} bake-off scored: picked {pick}", now)
        contenders = {c["label"]: c for c in rec["contenders"]}
    totals = {lab: sum(sc[lab]) for lab in LABELS}
    out(f"== {jid} reveal (scores: A {totals['A']}, B {totals['B']}; you picked {pick}: {why})")
    for lab in LABELS:
        for report in by[lab].get("reports", []):
            out(f"  {lab} challenge {report['verdict']}: {report['evidence']}")
        out(f"  {lab}: {contenders[lab]['spec']}   {cost_text(costs[lab])}" + ("   <- picked" if lab == pick else ""))
    row = (f"| {datetime.date.fromtimestamp(now).isoformat()} | {jid} | {item.get('for', '?')} | "
           f"A={contenders['A']['spec']}, B={contenders['B']['spec']} | "
           f"A {'/'.join(map(str, sc['A']))} (={totals['A']}), B {'/'.join(map(str, sc['B']))} (={totals['B']}) | "
           f"{pick}: {why.replace('|', '/')} | {cost_text(costs['A'])} | {cost_text(costs['B'])} |")
    doc = os.path.join(root, DOC)
    os.makedirs(os.path.dirname(doc), exist_ok=True)
    text = open(doc, encoding="utf-8").read() if os.path.isfile(doc) else DOC_HEADER
    with open(doc, "w", encoding="utf-8") as f:
        f.write(text.rstrip("\n") + "\n" + row + "\n")
    out(f"added a row to {DOC} (commit it with your next integrator commit)")
    out(f"{jid}: {picked['branch']} is the picked branch: python3 tools/MERGE_JOB.py {picked['branch']} --as <session>. "
        f"{other['branch']} is kept {KEEP_DAYS} days, then deleted.")
    return True


# ---- the other branch goes after a week ----

def sweep(root, now=None, out=print):
    """Delete the unpicked branch (and its worktree) of every scored bake-off whose week is up."""
    job = _job()
    now = now or time.time()
    gone = []
    with job.locked(job.state_path(root)) as st:
        for jid, rec in (st.get("bakeoffs") or {}).items():
            if rec.get("phase") != "scored" or not rec.get("delete_after") or rec["delete_after"] > now:
                continue
            loser = next((b for b in rec["built"] if b["label"] == rec.get("loser")), None)
            if not loser or rec.get("loser_deleted"):
                continue
            wt = loser.get("worktree")
            if wt and os.path.isdir(wt):
                job.git(root, "worktree", "remove", "--force", wt)
            r = job.git(root, "branch", "-D", loser["branch"])
            rec["loser_deleted"] = now
            gone.append(f"{jid}: deleted {loser['branch']}" if r.returncode == 0
                        else f"{jid}: {loser['branch']} was already gone")
    for g in gone:
        out(g)
    return gone


def main(argv):
    print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

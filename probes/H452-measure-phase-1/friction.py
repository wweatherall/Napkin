"""H452: recount H263's job-friction measures, then (up to H263) and now (H264 on), and since Phase 1 merged.
Run from a Napkin checkout: python3 probes/H452-measure-phase-1/friction.py [usage ledger path]
Sources: docs/metrics/jobs.jsonl (changed files, Touches misses), the git history of docs/handoff/ for
'Status: queued (after ...)' lines (as H263's wait.py), docs/handoff-archive.md + docs/handoff/ for Touches,
and the usage ledger (.git/napkin-usage.jsonl of the main checkout) for take times."""
import collections, glob, json, os, re, statistics, subprocess, sys

HOT = ["viewport/main.gd", "viewport/history.gd", "viewport/presenter.gd", "viewport/document.gd"]
PHASE1_DONE = "H437"   # first job taken after H435 and H436 (Phase 1) merged
def num(j): return int(j[1:])
def git(*a): return subprocess.run(["git", *a], capture_output=True, text=True).stdout
def period(j):
    n = num(j)
    return "then" if n <= 263 else ("after1" if n >= num(PHASE1_DONE) else "now")
LABEL = {"then": "H001-H263 (H263's span)", "now": "H264-H436 (Phase 0 to Phase 1)", "after1": "H437 on (after Phase 1)"}
ORDER = ["then", "now", "after1"]

# 1. Touches misses and hot files, from job metrics
J = [json.loads(l) for l in open("docs/metrics/jobs.jsonl")]
book = re.compile(r"(03_Past_Decisions/|docs/decision-|docs/handoff|docs/agent-handoff|BOARD|worker-feedback|follow-ups|"
                  r"dependency-map|^ARCHITECTURE|docs/protocol|docs/metrics|_map\.|coverage)")
print("## Touches misses (jobs with a predicted Touches list)")
print("| span | jobs | any miss | % | miss beyond records/maps | % | median recall |")
for p in ORDER:
    have = [j for j in J if j.get("touches_predicted") and period(j["job"]) == p]
    if not have: print(f"| {LABEL[p]} | 0 | | | | | |"); continue
    anym = [j for j in have if j.get("touches_missed")]
    real = [j for j in have if any(not book.search(f) for f in (j.get("touches_missed") or {}))]
    rec = [j["touches_recall"] for j in have if j.get("touches_recall") is not None]
    print(f"| {LABEL[p]} | {len(have)} | {len(anym)} | {100*len(anym)//len(have)} | {len(real)} | {100*len(real)//len(have)} | {statistics.median(rec):.2f} |")
for p in ORDER:
    c = collections.Counter(f for j in J if period(j["job"]) == p for f in (j.get("touches_missed") or {}))
    print(p, "most missed:", c.most_common(6))

print("\n## Jobs that changed the hot files (all merged jobs in the metrics)")
print("| span | jobs | app jobs (viewport/ or worker/) | " + " | ".join(os.path.basename(f) for f in HOT) + " |")
for p in ORDER:
    js = [j for j in J if period(j["job"]) == p and j.get("changed_files") is not None]
    app = [j for j in js if any(f.startswith(("viewport/", "worker/")) for f in j["changed_files"])]
    cells = []
    for f in HOT:
        hit = [j["job"] for j in js if f in j["changed_files"]]
        cells.append(f"{len(hit)}")
    print(f"| {LABEL[p]} | {len(js)} | {len(app)} | " + " | ".join(cells) + " |")
for p in ORDER[1:]:
    for f in HOT:
        print(p, f, [j["job"] for j in J if period(j["job"]) == p and f in (j.get("changed_files") or [])])

# 2. Queued behind main.gd: 'Status: queued (after ...)' as first written in docs/handoff/<job>.md
E = collections.defaultdict(str)
for e in re.split(r"(?m)^(?=### H\d{3})", open("docs/handoff-archive.md").read()):
    m = re.match(r"### (H\d{3})", e)
    if m: E[m.group(1)] += e
for path in glob.glob("docs/handoff/H*.md"):
    E[os.path.basename(path)[:4]] += open(path).read()
def touches(j):
    m = re.search(r"(?ms)^Touches:(.*?)(?=^\s*$|^[A-Z][a-z ]+:)", E.get(j, ""))
    s = set(re.findall(r"[\w./-]+\.(?:py|gd|sh|md|json|toml|tscn|gdshader)", m.group(1))) if m else set()
    # older briefs name main.gd bare
    return {("viewport/" + f if f in ("main.gd", "history.gd", "presenter.gd", "document.gd") else f) for f in s}
log = git("log", "--all", "--reverse", "-p", "--format=@@@%at", "-G", r"queued \(after", "--", "docs/handoff")
q = {}; t = 0; cur = ""
for l in log.split("\n"):
    if l.startswith("@@@"): t = int(l[3:])
    elif l.startswith("+++ "): cur = l[4:]
    elif l.startswith("+") and "docs/handoff/H" in cur:
        m = re.search(r"Status: queued \(after ([^)]*)\)", l); n = re.search(r"docs/handoff/(H\d{3})", cur)
        if m and n: q.setdefault(n.group(1), (t, re.findall(r"H\d{3}", m.group(1))))
ledger = sys.argv[1] if len(sys.argv) > 1 else os.path.join(git("rev-parse", "--git-common-dir").strip(), "napkin-usage.jsonl")
taken = {}
for l in open(ledger):
    x = json.loads(l)
    if x.get("taken"): taken[x["job"]] = min(taken.get(x["job"], 9e18), x["taken"])
print("\n## Queued after another job (first 'queued (after ...)' status written)")
print("| span | queued | with Touches known | sharing a file | behind main.gd | median wait behind main.gd (h) | other shared files (top) |")
for p in ORDER:
    rows = [(j, v) for j, v in q.items() if period(j) == p]
    known = [(j, v) for j, v in rows if touches(j) and v[1]]
    shared = {}; mg = []
    for j, (t0, aft) in known:
        sh = set()
        for a in aft: sh |= touches(j) & touches(a)
        if sh: shared[j] = sh
        if "viewport/main.gd" in sh:
            mg.append((taken[j] - t0) / 3600 if j in taken and taken[j] > t0 else None)
    c = collections.Counter(f for s in shared.values() for f in s)
    ws = [w for w in mg if w is not None]
    print(f"| {LABEL[p]} | {len(rows)} | {len(known)} | {len(shared)} | {len(mg)} | {round(statistics.median(ws),1) if ws else '-'} | {', '.join(f'{os.path.basename(f)} {n}' for f, n in c.most_common(5))} |")
    if p != "then":
        print("   ", p, "behind main.gd:", sorted(j for j in shared if "viewport/main.gd" in shared[j]))

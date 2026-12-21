#!/usr/bin/env python3
"""H759: which merged jobs changed both viewport/ and worker/, and what they cost. Run from a Napkin checkout:
    python3 probes/H759-crossing-jobs/crossing.py            # the tables in README.md
    python3 probes/H759-crossing-jobs/crossing.py --list 60  # one line per job, the last 60
"""
import json, re, subprocess, sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import mean, median
import os

RECORDS = Path(os.environ.get("COMITATUS", Path.home() / "Sites/comitatus")) / "05_Jobs/Napkin"


def git(*args, check=True):
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    if check and result.returncode:
        raise RuntimeError(result.stderr)
    return result


def is_test(path):
    name = path.rsplit("/", 1)[-1]
    return (path.startswith(("worker/scenario/", "viewport/tests/", "tests/")) or name.startswith("test_")
            or name == "tests.gd" or "test" in name.split(".")[0].split("_"))


def is_product(path):
    return path.endswith((".py", ".gd", ".gdshader", ".tscn")) and not is_test(path)


def squash_commits():
    """{job: commit} for the job's own commit on main's first parent (newest wins)."""
    found = {}
    for line in git("log", "main", "--first-parent", "--reverse", "--format=%H|%s").stdout.splitlines():
        sha, subject = line.split("|", 1)
        match = re.match(r"(H\d+):", subject)
        if match:
            found[match[1]] = sha
    return found


def changed(row, squashed, mainline):
    """The job's own diff as {path: lines}, and where it came from."""
    merge = row["merge"]
    if merge in mainline:                              # a real merge commit on main: ^1..^2 is the job
        spec = f"{merge}^1...{merge}^2" if git("rev-parse", "-q", "--verify", merge + "^2", check=False).returncode == 0 else None
    else:
        spec = None
    if spec is None:
        commit = squashed.get(row["job"])
        if commit is None:
            return None, "none"
        spec = f"{commit}^1..{commit}"
    paths = {}
    for line in git("diff", "--numstat", "--no-renames", spec).stdout.splitlines():
        added, deleted, path = line.split("\t", 2)
        if path.endswith(".uid"):
            continue
        paths[path] = (int(added) if added.isdigit() else 0) + (int(deleted) if deleted.isdigit() else 0)
    return paths, "git"


def conflicts(row, mainline):
    """The files that conflicted when main was merged into the job's branch (records and code alike)."""
    tip = row["merge"]
    base = "main"
    if tip in mainline:
        base, tip = tip + "^1", tip + "^2"
    out = git("log", "--merges", "--first-parent", "--format=%P", f"{base}..{tip}", check=False)
    files = set()
    for parents in (line.split() for line in out.stdout.splitlines()):
        if len(parents) != 2:
            continue
        result = git("merge-tree", "--write-tree", "--name-only", "--no-messages", *parents, check=False)
        if result.returncode == 1:
            files.update(filter(None, result.stdout.split("\n")[1:]))
    return files


def load():
    rows = [json.loads(line) for line in (RECORDS / "metrics/jobs.jsonl").read_text().splitlines()]
    rows.sort(key=lambda r: datetime.fromisoformat(r["merged"]))
    squashed = squash_commits()
    mainline = set(git("rev-list", "main", "--first-parent").stdout.split())
    out = []
    for row in rows:
        if not re.fullmatch(r"H\d+", row["job"]):
            continue
        paths, source = changed(row, squashed, mainline)
        if paths is None:
            paths = dict.fromkeys(row.get("changed_files") or [], 0)
        code = {p: n for p, n in paths.items() if p.startswith(("viewport/", "worker/"))}
        sides = {p.split("/")[0] for p in code}
        product = {p.split("/")[0] for p in code if is_product(p)}
        if product == {"viewport", "worker"}:
            kind = "both"
        elif len(product) == 1 and len(sides) == 2:
            kind = "test-only cross"
        elif len(product) == 1:
            kind = product.pop() + " only"
        else:
            kind = "no product code"
        row.update(real=paths, cls=kind, recorded_cross={"viewport", "worker"} <= set(row.get("parts") or []),
                   true_cross=len(sides) == 2, size=sum(n for p, n in code.items() if is_product(p)),
                   wrong=row.get("parts") is not None and set(code) != {p for p in row.get("changed_files") or []
                                                                   if p.startswith(("viewport/", "worker/"))} - {
                   p for p in row.get("changed_files") or [] if p.endswith(".uid")})
        out.append(row)
    return out, mainline


def fmt(values, op):
    values = [v for v in values if v is not None]
    return f"{op(values):.2f}" if values else "-"


def table(title, groups, mainline):
    print(f"\n{title}\n{'group':24} {'n':>4} {'lines':>6} {'returns':>8} {'% ret':>6} {'min med':>8} {'depart':>7} {'conflict%':>9} {'in code%':>8} {'recall':>6}")
    for name, rows in groups:
        if not rows:
            continue
        found = [conflicts(r, mainline) for r in rows]
        hit = [bool(f) for f in found]
        code = [any(p.startswith(("viewport/", "worker/")) and is_product(p) for p in f) for f in found]
        print(f"{name:24} {len(rows):4} {median(r['size'] for r in rows):6.0f} {fmt([r.get('returns') for r in rows], mean):>8}"
              f" {fmt([100 * (r['returns'] > 0) for r in rows if r.get('returns') is not None], mean):>6}"
              f" {fmt([r.get('minutes_to_merge') for r in rows], median):>8} {fmt([r.get('departures') for r in rows], mean):>7}"
              f" {100 * mean(hit):9.0f} {100 * mean(code):8.0f} {fmt([r.get('touches_recall') for r in rows], mean):>6}")


def extras(rows):
    """Token crossings, door work, and the files crossing jobs' briefs miss most."""
    product = [r for r in rows if r["cls"] != "no product code"]
    blocks = {}
    for block in re.split(r"(?m)^(?=### H\d+ )", (RECORDS / "handoff-archive.md").read_text()):
        if match := re.match(r"### (H\d+) ", block):
            blocks[match[1]] = block.split("Request", 1)[0]
    for label, pool in (("all", product), ("last 150", product[-150:])):
        both = [r for r in pool if r["cls"] == "both"]
        token = sum(min(sum(n for p, n in r["real"].items() if p.startswith(side) and is_product(p))
                        for side in ("viewport/", "worker/")) <= 10 for r in both)
        print(f"\n{label}: {token} of {len(both)} crossing jobs changed 10 lines or fewer on one side")
    for n in (40, 100):
        for name, group in (("crossing", True), ("one side", False)):
            g = [r for r in product[-n:] if (r["cls"] == "both") == group]
            door = sum(bool(re.search(r"(?i)\bdoor\b|tenon", blocks.get(r["job"], ""))) for r in g)
            print(f"last {n} product jobs, {name}: {door} of {len(g)} name the door or a tenon in their origin")
    missed = Counter(p for r in [r for r in product[-150:] if r["cls"] == "both"] for p in r.get("touches_missed") or {})
    print("files missed by crossing jobs' Touches, last 150 product jobs:", missed.most_common(12))


def main():
    rows, mainline = load()
    if "--list" in sys.argv:
        for r in rows[-int(sys.argv[sys.argv.index("--list") + 1]):]:
            print(r["job"], r["merged"][5:16], r["cls"], r["size"], r.get("returns"), r.get("score"),
                  r.get("recorded_cross"), r["true_cross"])
        return
    wrong = [r["job"] for r in rows if r["wrong"]]
    print(f"{len(rows)} job rows; {len(wrong)} record the wrong viewport/worker files, the last 15: {' '.join(wrong[-15:])}")
    product = [r for r in rows if r["cls"] != "no product code"]
    print("\nshare of jobs crossing, by window of merged jobs (newest last)")
    print("window              as recorded   true (any file)   product code both sides   of product jobs")
    edges = [(-n, -(n - 20) or None) for n in range(120, 0, -20)]
    for a, b in edges:
        w = rows[a:b]
        p = [r for r in w if r["cls"] != "no product code"]
        print(f"{w[0]['job']}-{w[-1]['job']:12} {sum(r['recorded_cross'] for r in w):8}/20 {sum(r['true_cross'] for r in w):12}/20"
              f" {sum(r['cls'] == 'both' for r in w):18}/20 {100 * sum(r['cls'] == 'both' for r in p) / len(p):20.0f}%")
    print("\nby merge week (product jobs): share with product code on both sides")
    weeks = {}
    for r in product:
        weeks.setdefault(datetime.fromisoformat(r["merged"]).strftime("%G-W%V"), []).append(r)
    for week, w in weeks.items():
        print(f"  {week}: {sum(r['cls'] == 'both' for r in w)}/{len(w)} = {100 * mean(r['cls'] == 'both' for r in w):.0f}%")
    names = ["viewport only", "worker only", "test-only cross", "both"]
    for label, pool in (("all product jobs", product), ("last 150 product jobs", product[-150:])):
        table(label, [(n, [r for r in pool if r["cls"] == n]) for n in names], mainline)
    pool = product[-300:]
    cuts = sorted(r["size"] for r in pool)
    lo, hi = cuts[len(cuts) // 3], cuts[2 * len(cuts) // 3]
    for label, test in ((f"small (< {lo} product lines)", lambda s: s < lo), (f"medium ({lo}-{hi - 1})", lambda s: lo <= s < hi),
                        (f"large (>= {hi})", lambda s: s >= hi)):
        table(f"last 300 product jobs, {label}", [(n, [r for r in pool if r["cls"] == n and test(r["size"])]) for n in names], mainline)
    extras(rows)


if __name__ == "__main__":
    main()

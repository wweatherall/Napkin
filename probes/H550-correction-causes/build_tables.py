#!/usr/bin/env python3
"""Join my readings (verdicts_*.tsv) to the pairs and H542's job table; write pairs.csv and results.md.
Run from anywhere:  python3 probes/H550-correction-causes/build_tables.py"""
import csv, glob, json, random, collections, pathlib
here = pathlib.Path(__file__).resolve().parent
h542 = here.parent / "H542-job-quality"
pairs = json.load(open(here / "pairs_selected.json"))
jobs = {j["job"]: j for j in json.load(open(h542 / "jobs_enriched.json"))}
allpairs = json.load(open(h542 / "classified_pairs.json"))
verd = {}
for f in sorted(here.glob("verdicts_*.tsv")):
    for line in open(f):
        i, cause, sev, ev = line.rstrip("\n").split("\t")
        verd[int(i)] = (cause, sev, ev)
assert set(verd) == {p["id"] for p in pairs}, "a pair has no reading"
COUNTED = ("coder", "brief", "william")
FAMILY = ("opus", "sonnet")
def model(j): return jobs.get(j, {}).get("model", "unknown")
def size(j): return jobs.get(j, {}).get("size", "unknown")
def added(j): return int(float(jobs.get(j, {}).get("app_lines_added") or 0))
rows = []
for p in pairs:
    c, s, e = verd[p["id"]]
    rows.append({"id": p["id"], "source_job": p["source_job"], "later_job": p["later_job"], "later_sha": p["later_sha"][:10],
        "days_later": p["days_later"], "lines_changed": p["lines_changed"], "h542_category": p["category"],
        "h542_evidence": p["evidence"][:160], "cause": c, "counted": c in COUNTED, "severity": s, "evidence": e,
        "source_model": model(p["source_job"]), "source_size": size(p["source_job"]),
        "same_family": model(p["source_job"]) in FAMILY, "sampled_from_d": p["category"] == "d"})
with open(here / "pairs.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

out = []
def P(s=""): out.append(s)
abc = [r for r in rows if r["h542_category"] != "d"]
dsm = [r for r in rows if r["h542_category"] == "d"]
cc = lambda rs: collections.Counter(r["cause"] for r in rs)
P("## Causes found"); P()
P("| H542 said | pairs read | coder | brief | william | inherited | nearby | feature | unclear |"); P("|---|---|---|---|---|---|---|---|---|")
for cat in "abc":
    rs = [r for r in abc if r["h542_category"] == cat]; k = cc(rs)
    P(f"| ({cat}) | {len(rs)} | " + " | ".join(str(k.get(x, 0)) for x in ("coder","brief","william","inherited","nearby","feature","unclear")) + " |")
k = cc(abc); P(f"| (a+b+c) | {len(abc)} | " + " | ".join(str(k.get(x, 0)) for x in ("coder","brief","william","inherited","nearby","feature","unclear")) + " |")
k = cc(dsm); P(f"| (d), random 40 | {len(dsm)} | " + " | ".join(str(k.get(x, 0)) for x in ("coder","brief","william","inherited","nearby","feature","unclear")) + " |")
P()
# per model / per size
def table(keyf, keys, title):
    P(f"### {title}"); P()
    P("| | code jobs | added lines | H542: jobs with a (a) | H542: (a) pairs / 1k L | H542: jobs with (b) | re-read: coder pairs | brief pairs | william pairs | jobs with a counted pair | counted pairs / job | counted pairs / 1k L | coder / 1k L |")
    P("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for key in keys:
        js = [j for j in jobs.values() if keyf(j["job"]) == key and added(j["job"]) > 0]
        if not js: continue
        n = len(js); L = sum(added(j["job"]) for j in js)
        ids = {j["job"] for j in js}
        ha = sum(1 for j in js if str(j["has_corr_a"]) == "True"); hb = sum(1 for j in js if str(j["has_corr_b"]) == "True")
        pa = sum(int(j["corr_a_count"]) for j in js)
        rs = [r for r in abc if r["source_job"] in ids]
        c = cc(rs)
        cnt = {j for r in rs if r["counted"] for j in [r["source_job"]]}
        npair = sum(1 for r in rs if r["counted"])
        P(f"| {key} | {n} | {L} | {ha} ({100*ha/n:.0f}%) | {1000*pa/L:.2f} | {hb} ({100*hb/n:.0f}%) | {c['coder']} | {c['brief']} | {c['william']} | {len(cnt)} ({100*len(cnt)/n:.0f}%) | {npair/n:.2f} | {1000*npair/L:.2f} | {1000*c['coder']/L:.2f} |")
    P()
table(lambda j: model(j), ["opus","sonnet","sol","astra","hydrogen","neon","codex-auto-review"], "Per model of the source job")
table(lambda j: size(j), ["small","medium","large","pre-P89"], "Per `For:` size of the source job")
# families
fam = [r for r in rows if r["same_family"]]
P("### Same family"); P()
P(f"{len(fam)} of the {len(rows)} pairs read have a source coded by Opus or Sonnet (same family as me); {sum(1 for r in fam if r['counted'])} of those are counted causes (coder, brief or william).")
P()
# samples
random.seed(550)
famc = [r for r in fam if r["counted"]]; famo = [r for r in fam if not r["counted"]]
oth = [r for r in rows if not r["same_family"]]
sa = sorted(random.sample(famc, min(10, len(famc))), key=lambda r: r["id"]) + sorted(random.sample(famo, min(5, len(famo))), key=lambda r: r["id"])
sb = sorted(random.sample(oth, 15), key=lambda r: r["id"])
def lst(rs):
    for r in rs:
        P(f"- pair {r['id']}: {r['source_job']} -> {r['later_job']} (`git show {r['later_sha']}`): I read **{r['cause']}**: {r['evidence']}")
P("### For William to spot-check"); P()
P("Same-family source (Opus or Sonnet coded), 10 counted and 5 not, chosen at random (seed 550):"); P(); lst(sa); P()
P("Other source models, 15 chosen at random:"); P(); lst(sb); P()
open(here / "results.md", "w").write("\n".join(out) + "\n")
print("\n".join(out))

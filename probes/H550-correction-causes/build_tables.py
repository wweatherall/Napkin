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

# H552: origin trace for every inherited/nearby pair:
# id -> (origin_job, origin_cause, fault_key, evidence)
# fault_key deduplicates shared faults (including with already-counted direct pairs).
ORIGINS = {
    1:   ("before H200", "coder",    "geo_arr3",         "H051/f0661615 Geo.arr3 rounded unit normals to 0.001"),
    21:  ("before H200", "coder",    "geo_arr3",         "same Geo.arr3 rounding (H051/f0661615)"),
    69:  ("before H200", "coder",    "geo_arr3",         "same Geo.arr3 rounding (H051/f0661615)"),
    72:  ("before H200", "coder",    "geo_arr3",         "same Geo.arr3 rounding (H051/f0661615)"),
    73:  ("before H200", "coder",    "geo_arr3",         "same Geo.arr3 rounding (H051/f0661615)"),
    8:   ("before H200", "coder",    "h055_ask_regex",   "H055 (2c91ed7f) waiting_handoffs ASK/ANSWERED regex matched false positives"),
    12:  ("external",    "external", "godot_backface",   "Godot trimesh intersect_ray with hit_back_faces=true returns far face"),
    13:  ("before H200", "william",  "fit_move_draft",   "T53/H015-H019 added fit without stretch draft; William requested I101 in H369"),
    25:  ("before H200", "coder",    "h199_default_paths","H199 (d5c17e84) DEFAULT_PATHS pointed at William's real model paths"),
    52:  ("before H200", "coder",    "h199_default_paths","same H199 DEFAULT_PATHS line"),
    26:  ("before H200", "brief",    "h173_floor_zero",  "H173 (e4efcc9e2) checked undo_floor > 0 before stage-3 adopted files (floor 0) existed"),
    27:  ("before H200", "coder",    "t42_export_line",  "T42 (d39a7f58) export checked isinstance(e.Curve, Part.Line), missing corner curves"),
    36:  ("H378",        "coder",    "h378_sel_changed", "H378 (4e4d846b) Group/Ungroup UI failed H383 test: update_level_paths omitted selection_changed"),
    48:  ("H317",        "coder",    "pair:53",          "H317 (68544ed9) LinearPattern Tip read gave whole row's volume (same fault as pair 53)"),
    51:  ("external",    "external", "godot_float32_arc","Godot Float32 Vector3 single-precision arc endpoints vs FreeCAD TOL"),
    55:  ("H317",        "coder",    "h317_rows_delete", "H317 (68544ed9) _remove_linear_row_slot miscomputed Extent Length and Spacings"),
    63:  ("H317",        "coder",    "h317_rows_delete", "same H317 _remove_linear_row_slot logic moved verbatim by H337"),
    62:  ("H371",        "brief",    "pair:70",          "H371 brief named only 5x and /5, omitting Delete/Make Unique (same fault as pair 70)"),
    65:  ("H371",        "brief",    "pair:70",          "same H371 polar-row Delete/Make Unique brief gap (same fault as pair 70)"),
    64:  ("H371",        "brief",    "h371_polar_station","H371 added PolarPattern rows without updating board_kinds.py pattern-station outside check"),
    71:  ("before H200", "coder",    "h085_plane_tol",   "H085 (5212f66d3) / line_tool used tight 0.001 mm plane check against Float32 hits"),
    89:  ("before H200", "brief",    "t8_switch_model",  "T8 (8999dabb) added switch_model before close-path save guarantees existed"),
    98:  ("before H200", "brief",    "t8_switch_model",  "same T8 switch_model leave-path gap"),
    97:  ("before H200", "coder",    "h173_stale_text",  "H173 (e4efcc9e2) moved journal inside .FCStd (A44) without updating H048's 'beside the file' text"),
    100: ("H430",        "coder",    "h430_hist_pic",    "H430 (fff3e27d) capture_history_confirmation returned early when _uncaptured_confirmations was empty"),
    104: ("H317",        "coder",    "h317_ortho_uniq",  "H317 (354b8337) ortho Make Unique called delete_draft_member(link, targets) instead of [t]"),
    106: ("H496",        "coder",    "h496_before_pat",  "H496 (871647752) push.py used ref.features.before_pattern (linear-only) instead of is_pattern_station"),
    108: ("H503",        "coder",    "h503_ortho_comp",  "H503 (b760b0ead) move.py added *targets to delete_draft_member on component Make Unique, breaking ortho"),
    114: ("external",    "external", "occt_bbox",        "OCCT untessellated BoundBox is loose on curved fillet faces (used since H063)"),
}

def origin_model(oj):
    if oj in ("", "before H200", "external"):
        return oj
    return model(oj)

rows = []
for p in pairs:
    c, s, e = verd[p["id"]]
    oj, oc, _, _ = ORIGINS.get(p["id"], ("", "", "", ""))
    rows.append({"id": p["id"], "source_job": p["source_job"], "later_job": p["later_job"], "later_sha": p["later_sha"][:10],
        "days_later": p["days_later"], "lines_changed": p["lines_changed"], "h542_category": p["category"],
        "h542_evidence": p["evidence"][:160], "cause": c, "counted": c in COUNTED, "severity": s, "evidence": e,
        "source_model": model(p["source_job"]), "source_size": size(p["source_job"]),
        "same_family": model(p["source_job"]) in FAMILY, "sampled_from_d": p["category"] == "d",
        "origin_job": oj, "origin_model": origin_model(oj), "origin_cause": oc})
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
# Build deduplicated origin-attributed faults from (a+b+c):
# - direct counted pairs (coder, brief, william) are attributed to source_job with key f"pair:{id}"
# - inherited/nearby pairs whose origin_job is a post-H200 job in `jobs` and origin_cause in COUNTED
#   are attributed to origin_job, deduplicated by fault_key (so shared faults count once).
origin_faults = []
seen_faults = set()
for r in abc:
    if r["counted"]:
        fk = f"pair:{r['id']}"
        if fk not in seen_faults:
            seen_faults.add(fk)
            origin_faults.append({"job": r["source_job"], "cause": r["cause"], "fault_key": fk})
for r in abc:
    if r["cause"] in ("inherited", "nearby"):
        oj, oc, fk, _ = ORIGINS[r["id"]]
        if oj in jobs and oc in COUNTED and fk not in seen_faults:
            seen_faults.add(fk)
            origin_faults.append({"job": oj, "cause": oc, "fault_key": fk})

# per model / per size (counting origins, deduplicated per fault)
def table(keyf, keys, title):
    P(f"### {title}"); P()
    P("| | code jobs | added lines | H542: jobs with a (a) | H542: (a) pairs / 1k L | H542: jobs with (b) | origins: coder | brief | william | jobs with a counted fault | counted / job | counted / 1k L | coder / 1k L |")
    P("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for key in keys:
        js = [j for j in jobs.values() if keyf(j["job"]) == key and added(j["job"]) > 0]
        if not js: continue
        n = len(js); L = sum(added(j["job"]) for j in js)
        ids = {j["job"] for j in js}
        ha = sum(1 for j in js if str(j["has_corr_a"]) == "True"); hb = sum(1 for j in js if str(j["has_corr_b"]) == "True")
        pa = sum(int(j["corr_a_count"]) for j in js)
        fs = [f for f in origin_faults if f["job"] in ids]
        c = collections.Counter(f["cause"] for f in fs)
        cnt = {f["job"] for f in fs}
        nfault = len(fs)
        P(f"| {key} | {n} | {L} | {ha} ({100*ha/n:.0f}%) | {1000*pa/L:.2f} | {hb} ({100*hb/n:.0f}%) | {c['coder']} | {c['brief']} | {c['william']} | {len(cnt)} ({100*len(cnt)/n:.0f}%) | {nfault/n:.2f} | {1000*nfault/L:.2f} | {1000*c['coder']/L:.2f} |")
    P()
table(lambda j: model(j), ["opus","sonnet","sol","astra","hydrogen","neon","codex-auto-review"], "Per model of the originating job")
table(lambda j: size(j), ["small","medium","large","pre-P89"], "Per `For:` size of the originating job")

P("### Pre-H200 and external origins (listed, not counted above)"); P()
P("| pairs | origin | origin_cause | fault |")
P("|---|---|---|---|")
by_fk = collections.OrderedDict()
for r in rows:
    if r["cause"] in ("inherited", "nearby"):
        oj, oc, fk, ev = ORIGINS[r["id"]]
        if oj not in jobs:
            by_fk.setdefault(fk, (oj, oc, ev, []))[3].append(str(r["id"]) + (" (d)" if r["sampled_from_d"] else ""))
for fk, (oj, oc, ev, pids) in by_fk.items():
    P(f"| {', '.join(pids)} | {oj} | {oc} | {ev} |")
P()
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

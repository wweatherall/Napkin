#!/usr/bin/env python3
"""H901: Analyze suite, scenario-model, and window-section timings, mutation catches, unique kills,
real bugs (put_back.py), and unmutated-file coverage to pick the 25% / >=80% merge sets.

Usage:
  python3 probes/H901-merge-test-set/analyze.py [--json out.json]
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
COMITATUS = Path(os.environ.get("COMITATUS") or ROOT.parents[2])
sys.path.insert(0, str(ROOT / "tools"))
import test_inventory  # noqa: E402
import test_scope  # noqa: E402

WORKER_MUT_PATH = COMITATUS / "05_Jobs" / "Napkin" / "metrics" / "H901-mutations-to-2026-12-27.jsonl.gz"
VP_MUT_PATH = ROOT.parents[1] / "Napkin" / "scratch" / "mutation" / "viewport" / "results.jsonl"
if not VP_MUT_PATH.exists():
    VP_MUT_PATH = COMITATUS / "08_Code_Bases" / "Napkin" / "scratch" / "mutation" / "viewport" / "results.jsonl"
KM_VP_PATH = ROOT / "tests" / "kill_matrix_viewport.json"
SCENARIO_LOG = ROOT / "scratch" / "h901" / "scenario_level1.log"


def load_scenario_check_map(all_models: list[str]) -> tuple[dict[str, set[str]], dict[str, set[str]], dict[str, str]]:
    check_to_models: dict[str, set[str]] = defaultdict(set)
    if SCENARIO_LOG.exists():
        buf: list[str] = []
        for raw in SCENARIO_LOG.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.search(r"((?:PASS|FAIL) .+)$", raw)
            if not m:
                continue
            line = m.group(1)
            inv = re.match(r"PASS invariants: (\d\d_[^:]+\.py): ", line)
            if inv:
                mname = inv.group(1)
                for prev in buf:
                    if prev.startswith("PASS "):
                        chk = prev[5:].split("  ", 1)[0].strip()
                        if not chk.startswith(("fixture:", "invariants: an unnamed", "invariants: planted")):
                            check_to_models[chk].add(mname)
                buf = []
            else:
                buf.append(line)
    prefix_to_models: dict[str, set[str]] = defaultdict(set)
    for chk, ms in check_to_models.items():
        if ":" in chk:
            prefix_to_models[chk.split(":", 1)[0].strip()] |= ms
    model_texts = {m: (ROOT / "worker" / "scenario" / m).read_text(errors="replace") for m in all_models}
    return check_to_models, prefix_to_models, model_texts


def resolve_scenario_check(
    chk: str,
    check_to_models: dict[str, set[str]],
    prefix_to_models: dict[str, set[str]],
    model_texts: dict[str, str],
) -> set[str]:
    if chk.startswith(("fixture:", "scenario runner:", "scenario discovery/setup:", "invariants: an unnamed", "invariants: planted")):
        return {"<fixture>"}
    m = re.match(r"invariants: (\d\d_[^:]+\.py):", chk)
    if m:
        return {m.group(1)}
    base = chk.split("  ", 1)[0].strip()
    if base in check_to_models:
        return check_to_models[base]
    if ":" in base:
        pref = base.split(":", 1)[0].strip()
        if pref in prefix_to_models:
            return prefix_to_models[pref]
    found = {mn for mn, txt in model_texts.items() if base in txt}
    if found:
        return found
    if ":" in base:
        pref = base.split(":", 1)[0].strip()
        if len(pref) >= 6:
            found = {mn for mn, txt in model_texts.items() if pref in txt}
            if found:
                return found
    return set()


def parse_put_back_bugs() -> tuple[list[str], list[str]]:
    pb = (ROOT / "probes" / "H854-bugs-back" / "put_back.py").read_text(encoding="utf-8")
    bug_keys = re.findall(r'^    "([^"]+)":', pb, re.M)
    w_bugs_src = (ROOT / "worker" / "test_bugs_we_met.py").read_text(encoding="utf-8")
    worker_bugs = [k for k in bug_keys if f"def {k}(" in w_bugs_src]
    vp_bugs = [k for k in bug_keys if k not in worker_bugs]
    return worker_bugs, vp_bugs


def load_quick_section_timings(inventory: dict) -> dict[str, float]:
    """Map each viewport/tests/quick/<section>.gd stem to its measured seconds from test_inventory.json."""
    # Map every _fresh("name") and _q_lap("name") in viewport/tests/quick/*.gd back to its section file stem.
    lap_to_section: dict[str, str] = {}
    qdir = ROOT / "viewport" / "tests" / "quick"
    all_sections = sorted(p.stem for p in qdir.glob("*.gd"))
    for stem in all_sections:
        lap_to_section[stem] = stem
        txt = (qdir / f"{stem}.gd").read_text(errors="replace")
        for m in re.finditer(r'(?:_fresh|_q_lap)\s*\(\s*"([^"]+)"', txt):
            lap_to_section.setdefault(m.group(1), stem)

    totals: dict[str, float] = defaultdict(float)
    unmapped: list[tuple[str, float]] = []
    for entry in inventory.get("files", []):
        if entry.get("suite") != "quick":
            continue
        for step in entry.get("steps", []):
            raw_name = str(step["name"]).split("#", 1)[0]
            sec = lap_to_section.get(raw_name)
            if sec is None:
                # Try prefix match on section stem
                for cand in sorted(all_sections, key=len, reverse=True):
                    if raw_name.startswith(cand + "_") or raw_name.startswith(cand + ":"):
                        sec = cand
                        break
            if sec:
                totals[sec] += float(step["seconds"])
            else:
                unmapped.append((raw_name, float(step["seconds"])))
    if unmapped:
        print(f"Note: unmapped quick timing laps: {unmapped}", file=sys.stderr)
    return {s: round(totals.get(s, 0.0), 3) for s in all_sections}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", help="Write full structured analysis JSON here")
    args = parser.parse_args()

    inv = json.loads((ROOT / "tests" / "test_inventory.json").read_text(encoding="utf-8"))
    inv_by_file = {e["file"]: e for e in inv["files"]}
    cov = json.loads((ROOT / "tests" / "test_coverage.json").read_text(encoding="utf-8"))
    cov_by_file = {e["file"]: e for e in cov["files"]}
    sc_cost = json.loads((ROOT / "tests" / "scenario_cost.json").read_text(encoding="utf-8"))["models"]

    tests_meta, _ = test_inventory.discover_feature_tests(ROOT)
    current_suites = sorted(t["file"] for t in tests_meta)
    non_scen_suites = [s for s in current_suites if s != "worker/test_scenario.py"]
    all_models = sorted(p.name for p in (ROOT / "worker" / "scenario").glob("[0-9][0-9]_*.py"))

    # Requires graph for scenario models
    requires: dict[str, tuple[str, ...]] = {}
    for m in all_models:
        txt = (ROOT / "worker" / "scenario" / m).read_text(errors="replace")
        mm = re.search(r"^requires *= *\(([^)]*)\)", txt, re.M)
        requires[m] = tuple(re.findall(r"[\w.]+", mm[1])) if mm else ()

    check_to_models, prefix_to_models, model_texts = load_scenario_check_map(all_models)
    worker_bugs, vp_bugs = parse_put_back_bugs()

    # Worker mutations (existing files only)
    w_rows = [json.loads(l) for l in gzip.open(WORKER_MUT_PATH, "rt", encoding="utf-8") if l.strip()]
    w_latest = {r["id"]: r for r in w_rows if (ROOT / r["id"].split(":")[0]).exists()}
    deleted_w_muts = len({r["id"] for r in w_rows if not (ROOT / r["id"].split(":")[0]).exists()})

    # Viewport headless mutations (existing files only)
    vp_latest: dict[str, dict] = {}
    if VP_MUT_PATH.exists():
        for l in VP_MUT_PATH.read_text(encoding="utf-8").splitlines():
            if not l.strip():
                continue
            r = json.loads(l)
            if (ROOT / r["id"].split(":")[0]).exists():
                vp_latest[r["id"]] = r

    # Build kill sets at unit level: non-scenario suites + individual scenario models
    non_scen_set = set(non_scen_suites)
    unit_kills: dict[str, set[tuple[str, str]]] = defaultdict(set)
    mut_units: dict[tuple[str, str], set[str]] = defaultdict(set)
    all_windowless_killed: set[tuple[str, str]] = set()
    fixture_only_killed: set[tuple[str, str]] = set()
    unattributed_scen_killed: set[tuple[str, str]] = set()

    for mid, r in w_latest.items():
        if r["status"] != "killed":
            continue
        key = ("w", mid)
        killers = set()
        scen_hit = False
        scen_models_hit = set()
        scen_fixture = False
        for t in r.get("tests", []):
            if t.get("outcome") not in ("killed", "timeout"):
                continue
            tf = t["file"]
            if tf in non_scen_set:
                killers.add(tf)
            elif tf == "worker/test_scenario.py":
                scen_hit = True
                for c in t.get("checks", []):
                    ms = resolve_scenario_check(c, check_to_models, prefix_to_models, model_texts)
                    if "<fixture>" in ms:
                        scen_fixture = True
                    scen_models_hit |= (ms - {"<fixture>"})
        if not killers and not scen_hit:
            continue
        all_windowless_killed.add(key)
        for k in killers:
            unit_kills[k].add(key)
            mut_units[key].add(k)
        if scen_models_hit:
            for mn in scen_models_hit:
                u = f"worker/scenario/{mn}"
                unit_kills[u].add(key)
                mut_units[key].add(u)
        elif scen_fixture:
            fixture_only_killed.add(key)
            mut_units[key].add("<any_scenario_model>")
        elif scen_hit:
            unattributed_scen_killed.add(key)
            mut_units[key].add("<unattributed_scenario>")

    for mid, r in vp_latest.items():
        if r["status"] != "killed":
            continue
        key = ("vp", mid)
        killers = {t["file"] for t in r.get("tests", []) if t.get("outcome") in ("killed", "timeout") and t["file"] in non_scen_set}
        if not killers:
            continue
        all_windowless_killed.add(key)
        for k in killers:
            unit_kills[k].add(key)
            mut_units[key].add(k)

    # Compute total non-scenario suite time + scenario time
    suite_times = {s: float(inv_by_file[s]["seconds"]) if s in inv_by_file else 0.0 for s in current_suites}
    model_times = {m: float(sc_cost[m]["seconds"]) for m in all_models}
    non_scen_total = sum(suite_times[s] for s in non_scen_suites)
    scen_total = sum(model_times.values())
    windowless_sum_total = non_scen_total + scen_total

    print(f"=== WINDOWLESS SUMMARY ===")
    print(f"Non-scenario suites ({len(non_scen_suites)}): {non_scen_total:.1f} s summed")
    print(f"Scenario models ({len(all_models)}): {scen_total:.1f} s summed")
    print(f"Total windowless summed time: {windowless_sum_total:.1f} s (25% target = {0.25 * windowless_sum_total:.1f} s)")
    print(f"Total killed mutants (worker + headless vp): {len(all_windowless_killed)} (80% target = {int(0.8 * len(all_windowless_killed))})")
    print(f"  worker killed: {sum(1 for k in all_windowless_killed if k[0]=='w')} (deleted file excluded: {deleted_w_muts})")
    print(f"  headless vp killed: {sum(1 for k in all_windowless_killed if k[0]=='vp')}")
    print(f"  fixture-only scenario kills (any scenario model kills): {len(fixture_only_killed)}")
    print(f"  unattributed scenario kills (empty/old checks): {len(unattributed_scen_killed)}")
    print(f"Real bugs in put_back.py: {len(worker_bugs)} FreeCAD (worker/test_bugs_we_met.py), {len(vp_bugs)} window (bugs_we_met.gd)")

    print(f"\n=== ALL NON-SCENARIO SUITES ({len(non_scen_suites)}) ===")
    print(f"{'Suite':44s} {'Sec':>6s} {'Kills':>6s} {'Uniq':>5s} {'K/s':>7s} {'Bugs':>4s}")
    for s in sorted(non_scen_suites, key=lambda x: (-suite_times[x], x)):
        ks = unit_kills[s]
        uniq = sum(1 for m in ks if mut_units[m] == {s})
        sec = suite_times[s]
        bugs = len(worker_bugs) if s == "worker/test_bugs_we_met.py" else 0
        print(f"{s:44s} {sec:6.1f} {len(ks):6d} {uniq:5d} {len(ks)/max(sec,0.1):7.1f} {bugs:4d}")

    # Quick sections summary
    q_times = load_quick_section_timings(inv)
    q_total = sum(q_times.values())
    lane_times = [float(e["seconds"]) for e in inv["files"] if e.get("suite") == "quick"]
    print(f"\n=== WINDOWS QUICK SECTIONS ({len(q_times)}) ===")
    print(f"Summed section time: {q_total:.1f} s; lane times: {[round(t,1) for t in lane_times]} (max={max(lane_times) if lane_times else 0:.1f} s)")
    for s, t in sorted(q_times.items(), key=lambda kv: (-kv[1], kv[0]))[:30]:
        print(f"  {t:6.1f} s  {s}")

    if args.json:
        out_data = {
            "windowless_total_s": round(windowless_sum_total, 2),
            "non_scen_total_s": round(non_scen_total, 2),
            "scen_total_s": round(scen_total, 2),
            "total_killed": len(all_windowless_killed),
            "worker_bugs": len(worker_bugs),
            "vp_bugs": len(vp_bugs),
            "suites": {
                s: {
                    "seconds": round(suite_times[s], 3),
                    "kills": len(unit_kills[s]),
                    "unique_kills": sum(1 for m in unit_kills[s] if mut_units[m] == {s}),
                }
                for s in non_scen_suites
            },
            "models": {
                m: {
                    "seconds": round(model_times[m], 3),
                    "kills": len(unit_kills[f"worker/scenario/{m}"]),
                    "unique_kills": sum(1 for mut in unit_kills[f"worker/scenario/{m}"] if mut_units[mut] == {f"worker/scenario/{m}"}),
                    "requires": list(requires[m]),
                }
                for m in all_models
            },
            "quick_sections": q_times,
            "quick_lanes_s": lane_times,
        }
        Path(args.json).write_text(json.dumps(out_data, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Analyze job quality, test complexity predictors, test Opus-vs-Codex at matched complexity,
and export probes/H542-job-quality/per_job_quality.csv and analysis_summary.json.
"""

from __future__ import annotations

import csv
import json
import math
import pathlib
from collections import Counter, defaultdict

PROBE_DIR = pathlib.Path(__file__).resolve().parent


def rank_array(xs: list[float]) -> list[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg_r = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg_r
        i = j + 1
    return ranks


def pearson(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    if n < 5:
        return None
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if dx == 0 or dy == 0:
        return None
    return num / (dx * dy)


def spearman(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 5:
        return None
    return pearson(rank_array(xs), rank_array(ys))


def roc_auc(scores: list[float], labels: list[int]) -> float | None:
    pos = [s for s, y in zip(scores, labels) if y == 1]
    neg = [s for s, y in zip(scores, labels) if y == 0]
    if not pos or not neg:
        return None
    wins = 0.0
    for p in pos:
        for n in neg:
            if p > n:
                wins += 1.0
            elif p == n:
                wins += 0.5
    return wins / (len(pos) * len(neg))


def pre_job_rubric(j: dict, raw_metrics: dict[str, dict]) -> tuple[int, str, int]:
    """Strictly pre-job 0-5 complexity rubric rateable from Touches: in <30 seconds:
      +1 if Touches: names 2-3 app-code files; +2 if >= 4 app-code files
      +1 if Touches: crosses >= 2 code parts (worker / viewport / tools)
      +1 if Touches: enters worker/ (FreeCAD) or undo/document/history/replay
      +1 if Touches: enters 3D geometry/tools (inference, plane_fit, fillet, push, loft, profiles, rotate, mirror, hole, move_tool)
    Tier: low (0-1), medium (2-3), high (4-5).
    """
    rm = raw_metrics.get(j["job"], {})
    tp = rm.get("touches_predicted")
    if tp is None:
        # Fallback to changed_files for pre-T186 backfilled rows where touches_predicted wasn't recorded
        tp = j.get("changed_files") or []
    code_tp = [
        f for f in tp
        if (f.startswith("worker/") and not f.startswith("worker/scenario") and "test_" not in f)
        or (f.startswith("viewport/") and not f.startswith("viewport/tests") and "test_" not in f)
        or (f.startswith("tools/") and "test_" not in f)
    ]
    parts_tp = {f.split("/")[0] for f in code_tp}
    s = 0
    if len(code_tp) >= 4:
        s += 2
    elif len(code_tp) >= 2:
        s += 1
    if len(parts_tp) >= 2:
        s += 1
    if any(f.startswith("worker/") or any(k in f for k in ("document.gd", "history", "replay")) for f in code_tp):
        s += 1
    if any(any(k in f for k in ("inference", "plane_fit", "fillet", "push", "loft", "profiles", "rotate", "mirror", "hole", "move_tool")) for f in code_tp):
        s += 1
    tier = "low" if s <= 1 else ("medium" if s <= 3 else "high")
    return s, tier, len(code_tp)


def median(vals: list[float]) -> float | None:
    if not vals:
        return None
    s = sorted(vals)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def mean(vals: list[float]) -> float | None:
    return sum(vals) / len(vals) if vals else None


def summarize_group(rows: list[dict]) -> dict:
    n = len(rows)
    if n == 0:
        return {"n": 0}
    code_rows = [r for r in rows if r["app_lines_added"] > 0]
    nc = len(code_rows)
    crude_n = sum(1 for r in rows if r["crude_bug_mentions"])
    a_n = sum(1 for r in rows if r["has_corr_a"])
    b_n = sum(1 for r in rows if r["has_corr_b"])
    c_n = sum(1 for r in rows if r["has_corr_c"])
    abc_n = sum(1 for r in rows if r["has_corr_abc"])
    d_only_n = sum(1 for r in rows if r["corr_d_count"] > 0 and not r["has_corr_abc"])
    ref_n = sum(1 for r in rows if r["future_refactors_count"] > 0)
    ret_n = sum(1 for r in rows if r["returns"] > 0)
    reg_n = sum(1 for r in rows if r["regates"] > 0)
    part_n = sum(1 for r in rows if r["partial_work"])
    lm_vals = [r["landmine_total"] for r in code_rows]
    surv_vals = [r["app_survival_14d"] for r in code_rows if r["app_survival_14d"] is not None]
    q5_vals = [r["quota_5h"] for r in rows if r["quota_5h"] is not None]
    qw_vals = [r["quota_weekly"] for r in rows if r["quota_weekly"] is not None]
    # Useful lines = app_lines_added - corr_abc_lines (floored at 0)
    useful_lines = sum(max(0, r["app_lines_added"] - r["corr_abc_lines"]) for r in code_rows)
    total_q5_code = sum(r["quota_5h"] for r in code_rows if r["quota_5h"] is not None)
    total_qw_code = sum(r["quota_weekly"] for r in code_rows if r["quota_weekly"] is not None)
    useful_with_q5 = sum(max(0, r["app_lines_added"] - r["corr_abc_lines"]) for r in code_rows if r["quota_5h"] is not None)
    useful_with_qw = sum(max(0, r["app_lines_added"] - r["corr_abc_lines"]) for r in code_rows if r["quota_weekly"] is not None)

    return {
        "n": n,
        "n_code": nc,
        "crude_bug_rate": round(crude_n / n, 4),
        "corr_a_rate": round(a_n / n, 4),
        "corr_b_rate": round(b_n / n, 4),
        "corr_c_rate": round(c_n / n, 4),
        "corr_abc_rate": round(abc_n / n, 4),
        "corr_d_only_rate": round(d_only_n / n, 4),
        "corr_a_rate_code": round(a_n / nc, 4) if nc else None,
        "corr_abc_rate_code": round(abc_n / nc, 4) if nc else None,
        "future_refactor_rate": round(ref_n / n, 4),
        "return_rate": round(ret_n / n, 4),
        "regate_rate": round(reg_n / n, 4),
        "partial_work_rate": round(part_n / n, 4),
        "mean_complexity": round(mean([r["complexity_score"] for r in rows]) or 0, 2),
        "median_lines": median([r["lines_changed"] for r in rows]),
        "median_app_added": median([r["app_lines_added"] for r in code_rows]),
        "mean_survival_14d": round(mean(surv_vals), 4) if surv_vals else None,
        "mean_landmines_per_code_job": round(mean(lm_vals), 2) if lm_vals else None,
        "median_q5": round(median(q5_vals), 4) if q5_vals else None,
        "median_qw": round(median(qw_vals), 4) if qw_vals else None,
        "q5_per_100_useful_lines": round(100.0 * total_q5_code / useful_with_q5, 4) if useful_with_q5 > 0 else None,
        "qw_per_100_useful_lines": round(100.0 * total_qw_code / useful_with_qw, 4) if useful_with_qw > 0 else None,
        "median_review_s": median([r["review_s"] for r in rows if r["review_s"] is not None]),
    }


def main() -> None:
    jobs = json.loads((PROBE_DIR / "jobs_enriched.json").read_text())
    raw_metrics = {
        json.loads(l)["job"]: json.loads(l)
        for l in (PROBE_DIR.parent.parent / "docs" / "metrics" / "jobs.jsonl").read_text().splitlines()
        if l.strip()
    }
    max_ts = max((j["merge_ts"] for j in jobs if j.get("merge_ts")), default=0)

    # Attach strictly pre-job complexity score, exposure_days, and tokens_per_line
    for j in jobs:
        sc, tier, tp_code = pre_job_rubric(j, raw_metrics)
        j["complexity_score"] = sc
        j["complexity_tier"] = tier
        j["touches_predicted_code_files"] = tp_code
        j["exposure_days"] = round((max_ts - j["merge_ts"]) / 86400.0, 2) if j.get("merge_ts") else 0.0
        tin = j.get("tokens_in") or 0
        tout = j.get("tokens_out") or 0
        lines = max(j.get("lines_changed") or 0, 1)
        j["tokens_per_line"] = round((tin + tout) / lines, 1) if (tin or tout) else None
        jn = j["job_num"]
        j["era"] = "E1_preP89(H200-H291)" if jn <= 291 else ("E2_mid(H292-H420)" if jn <= 420 else "E3_late(H421-H540)")

    # 1. Model comparison
    models_order = ["opus", "sonnet", "sol", "astra", "hydrogen", "neon"]
    by_model = {}
    for m in models_order:
        by_model[m] = summarize_group([j for j in jobs if j["model"] == m])
    by_model["all"] = summarize_group(jobs)

    # 2. Model x Size
    by_model_size = {}
    for m in models_order:
        for sz in ("large", "medium", "small", "pre-P89"):
            sub = [j for j in jobs if j["model"] == m and j["size"] == sz]
            if sub:
                by_model_size[f"{m}:{sz}"] = summarize_group(sub)

    # 3. Model x Complexity tier
    by_model_tier = {}
    for m in models_order:
        for t in ("low", "medium", "high"):
            sub = [j for j in jobs if j["model"] == m and j["complexity_tier"] == t]
            if sub:
                by_model_tier[f"{m}:{t}"] = summarize_group(sub)

    # 4. William's hunch: Opus-coded vs Codex-coded (Sol + Astra) under Opus integrator, at matched complexity
    opus_int_jobs = [j for j in jobs if j["merge_integrator"] == "opus"]
    hunch = {}
    for label, pred in [
        ("opus_coded_all", lambda j: j["model"] == "opus"),
        ("codex_coded_all", lambda j: j["model"] in ("sol", "astra")),
        ("gemini_neon_all", lambda j: j["model"] == "neon"),
        ("gemini_hydrogen_all", lambda j: j["model"] == "hydrogen"),
        ("sonnet_coded_all", lambda j: j["model"] == "sonnet"),
    ]:
        hunch[label] = summarize_group([j for j in opus_int_jobs if pred(j)])

    # Matched complexity tiers (medium: 2-3, high: 4-6) and exact score matching (score >= 3)
    hunch_matched = {}
    for tier in ("low", "medium", "high"):
        for fam, fn in [("opus", lambda j: j["model"] == "opus"), ("codex", lambda j: j["model"] in ("sol", "astra")), ("neon", lambda j: j["model"] == "neon"), ("hydrogen", lambda j: j["model"] == "hydrogen"), ("sonnet", lambda j: j["model"] == "sonnet")]:
            sub = [j for j in opus_int_jobs if fn(j) and j["complexity_tier"] == tier]
            if sub:
                hunch_matched[f"{tier}:{fam}"] = summarize_group(sub)

    # Matched on high complexity (score >= 3) and code-changing jobs only
    hunch_high3_code = {}
    for fam, fn in [("opus", lambda j: j["model"] == "opus"), ("codex", lambda j: j["model"] in ("sol", "astra")), ("neon", lambda j: j["model"] == "neon"), ("hydrogen", lambda j: j["model"] == "hydrogen"), ("sonnet", lambda j: j["model"] == "sonnet")]:
        sub = [j for j in opus_int_jobs if fn(j) and j["complexity_score"] >= 3 and j["app_lines_added"] > 0]
        if sub:
            hunch_high3_code[fam] = summarize_group(sub)

    # Era-controlled Opus vs Codex (post-P89 only, E2 + E3, and also E1)
    hunch_by_era = {}
    for era in ("E1_preP89(H200-H291)", "E2_mid(H292-H420)", "E3_late(H421-H540)"):
        for fam, fn in [("opus", lambda j: j["model"] == "opus"), ("codex", lambda j: j["model"] in ("sol", "astra")), ("neon", lambda j: j["model"] == "neon")]:
            sub = [j for j in opus_int_jobs if fn(j) and j["era"] == era]
            if sub:
                hunch_by_era[f"{era}:{fam}"] = summarize_group(sub)

    # 5. Complexity candidate predictors
    size_map = {"small": 1.0, "medium": 2.0, "large": 3.0}
    candidates = [
        ("size_for (post-P89)", lambda j: size_map.get(j["size"])),
        ("pre_job_rubric (0-5, leak-free)", lambda j: float(j["complexity_score"])),
        ("touches_predicted_code_files", lambda j: float(j["touches_predicted_code_files"])),
        ("lines_changed", lambda j: float(j["lines_changed"])),
        ("app_lines_added", lambda j: float(j["app_lines_added"])),
        ("files_changed", lambda j: float(j["files_changed"])),
        ("code_files_changed", lambda j: float(j["code_files_changed"])),
        ("parts_crossed", lambda j: float(j["parts_crossed"])),
        ("touches_freecad", lambda j: 1.0 if j["touches_freecad"] else 0.0),
        ("touches_geometry", lambda j: 1.0 if j["touches_geometry"] else 0.0),
        ("touches_undo_doc", lambda j: 1.0 if j["touches_undo_doc"] else 0.0),
        ("brief_words", lambda j: float(j["brief_words"])),
        ("brief_q_marks", lambda j: float(j["brief_q_marks"])),
        ("tokens_per_line", lambda j: j["tokens_per_line"]),
    ]

    predictor_scores = []
    for name, fn in candidates:
        sub = [(fn(j), j) for j in jobs if fn(j) is not None]
        xs = [x for x, _ in sub]
        y_abc = [1 if j["has_corr_abc"] else 0 for _, j in sub]
        y_a = [1 if j["has_corr_a"] else 0 for _, j in sub]
        # Quota correlation (within non-concurrent or all with quota_5h)
        sub_q = [(x, j["quota_5h"]) for x, j in sub if j["quota_5h"] is not None]
        # Also within-provider standardized quota_5h (z-score or rank per agent)
        q_by_agent: dict[str, list[float]] = defaultdict(list)
        for j in jobs:
            if j["quota_5h"] is not None:
                q_by_agent[j["agent"]].append(j["quota_5h"])
        med_q = {a: median(vs) or 1.0 for a, vs in q_by_agent.items()}
        sub_qn = [(x, j["quota_5h"] / med_q[j["agent"]]) for x, j in sub if j["quota_5h"] is not None and med_q.get(j["agent"], 0) > 0]

        predictor_scores.append({
            "predictor": name,
            "n": len(sub),
            "auc_corr_abc": round(roc_auc(xs, y_abc), 4) if roc_auc(xs, y_abc) is not None else None,
            "auc_corr_a": round(roc_auc(xs, y_a), 4) if roc_auc(xs, y_a) is not None else None,
            "rho_corr_abc": round(spearman(xs, [float(y) for y in y_abc]), 4) if spearman(xs, [float(y) for y in y_abc]) is not None else None,
            "rho_quota_5h_raw": round(spearman([x for x, _ in sub_q], [q for _, q in sub_q]), 4) if len(sub_q) >= 5 else None,
            "rho_quota_5h_norm": round(spearman([x for x, _ in sub_qn], [q for _, q in sub_qn]), 4) if len(sub_qn) >= 5 else None,
        })

    # Also check by complexity_score bucket (0..6)
    by_cscore = {}
    for s in range(7):
        sub = [j for j in jobs if j["complexity_score"] == s]
        if sub:
            by_cscore[str(s)] = summarize_group(sub)

    # Export CSV table (one row per merged job since H200)
    csv_cols = [
        "job", "merged", "exposure_days", "era", "title", "kind",
        "agent", "model", "model_raw", "thinking", "brief_integrator", "merge_integrator", "merge_integrator_raw",
        "size", "for_raw", "brand_pinned", "complexity_score", "complexity_tier", "touches_predicted_code_files",
        "quota_5h", "quota_weekly", "concurrency", "concurrent", "overlaps_count",
        "tokens_in", "tokens_out", "cache_read_tokens", "tokens_per_line", "wall_time_s",
        "lines_changed", "app_lines_added", "app_lines_deleted", "test_lines_added",
        "files_changed", "code_files_changed", "parts_crossed", "code_parts",
        "touches_freecad", "freecad_signals", "touches_geometry", "touches_undo_doc",
        "attempts", "returns", "regates", "failed_gates", "review_s", "minutes_to_merge", "questions_asked",
        "app_lines_changed_14d", "app_survival_14d",
        "crude_bug_mentions", "corr_a_count", "corr_b_count", "corr_c_count", "corr_d_count",
        "corr_a_jobs", "corr_b_jobs", "corr_c_jobs", "corr_d_jobs",
        "corr_a_lines", "corr_b_lines", "corr_c_lines", "corr_d_lines", "corr_evidence",
        "landmine_total", "landmine_worst",
        "future_refactors_count", "future_refactors",
        "partial_work", "followup_needed", "followup_jobs",
    ]
    csv_path = PROBE_DIR / "per_job_quality.csv"
    with csv_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=csv_cols)
        w.writeheader()
        for j in jobs:
            row = {}
            for c in csv_cols:
                v = j.get(c)
                if isinstance(v, list):
                    v = "; ".join(str(x) for x in v)
                row[c] = v
            w.writerow(row)

    summary = {
        "by_model": by_model,
        "by_model_size": by_model_size,
        "by_model_tier": by_model_tier,
        "hunch_overall_opus_int": hunch,
        "hunch_matched_tier": hunch_matched,
        "hunch_high3_code": hunch_high3_code,
        "hunch_by_era": hunch_by_era,
        "predictor_scores": predictor_scores,
        "by_complexity_score": by_cscore,
    }
    (PROBE_DIR / "analysis_summary.json").write_text(json.dumps(summary, indent=2))

    # Pretty-print key tables to stdout
    print("=== MODEL COMPARISON (all merged H200-H540) ===")
    print(f"{'Model':10s} {'N':>4s} {'Ncd':>4s} {'Crude':>6s} {'(a)Err':>7s} {'(b)Brf':>7s} {'(c)Wil':>7s} {'a+b+c':>7s} {'Refac':>6s} {'Surv':>6s} {'LM/cd':>6s} {'Cplx':>5s} {'q5/100L':>8s}")
    for m in models_order + ["all"]:
        d = by_model[m]
        if d["n"] == 0:
            continue
        surv = f"{d['mean_survival_14d']*100:.1f}%" if d["mean_survival_14d"] is not None else "-"
        lm = f"{d['mean_landmines_per_code_job']:.2f}" if d["mean_landmines_per_code_job"] is not None else "-"
        q100 = f"{d['q5_per_100_useful_lines']:.3f}" if d["q5_per_100_useful_lines"] is not None else "-"
        print(f"{m:10s} {d['n']:4d} {d['n_code']:4d} {d['crude_bug_rate']*100:5.1f}% {d['corr_a_rate']*100:6.1f}% {d['corr_b_rate']*100:6.1f}% {d['corr_c_rate']*100:6.1f}% {d['corr_abc_rate']*100:6.1f}% {d['future_refactor_rate']*100:5.1f}% {surv:>6s} {lm:>6s} {d['mean_complexity']:5.2f} {q100:>8s}")

    print("\n=== COMPLEXITY PREDICTORS ===")
    print(f"{'Predictor':32s} {'N':>4s} {'AUC(abc)':>9s} {'AUC(a)':>8s} {'rho(abc)':>9s} {'rho(q5n)':>9s}")
    for p in predictor_scores:
        print(f"{p['predictor']:32s} {p['n']:4d} {str(p['auc_corr_abc']):>9s} {str(p['auc_corr_a']):>8s} {str(p['rho_corr_abc']):>9s} {str(p['rho_quota_5h_norm']):>9s}")

    print("\n=== OPUS vs CODEX vs NEON UNDER OPUS INTEGRATOR (MATCHED COMPLEXITY >= 3, CODE JOBS) ===")
    for fam, d in hunch_high3_code.items():
        print(f"  {fam:10s} n={d['n']:2d} cplx={d['mean_complexity']:.2f} crude={d['crude_bug_rate']*100:.1f}% (a)={d['corr_a_rate']*100:.1f}% (b)={d['corr_b_rate']*100:.1f}% (c)={d['corr_c_rate']*100:.1f}% abc={d['corr_abc_rate']*100:.1f}% surv={d['mean_survival_14d']*100:.1f}% lm={d['mean_landmines_per_code_job']:.2f}")


if __name__ == "__main__":
    main()

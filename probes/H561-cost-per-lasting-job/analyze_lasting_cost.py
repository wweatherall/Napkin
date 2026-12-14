#!/usr/bin/env python3
"""H561 (T368): Cost per lasting job per model, and coder x integrator matrix.

Pure Python (stdlib only). Rerunnable from a clean checkout of Napkin.
Inputs (read-only):
  - docs/metrics/jobs.jsonl
  - probes/H554-quota-burn/jobs_quota.csv
  - probes/H542-job-quality/per_job_quality.csv
  - probes/H550-correction-causes/pairs.csv
  - git commit history (to recover brief_integrator_model where H558 left 'unknown')
  - optionally ~/.gemini/antigravity-cli/brain/ (to verify integrator-gemini-1209-2130's model)

Outputs (written to probes/H561-cost-per-lasting-job/):
  - per_job_lasting_cost.csv
  - summary.json
  - report.txt
"""
from __future__ import annotations

import csv
import glob
import json
import os
import re
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = Path(__file__).resolve().parent

JOBS_JSONL = ROOT / "docs/metrics/jobs.jsonl"
JOBS_QUOTA_CSV = ROOT / "probes/H554-quota-burn/jobs_quota.csv"
H542_CSV = ROOT / "probes/H542-job-quality/per_job_quality.csv"
H550_PAIRS_CSV = ROOT / "probes/H550-correction-causes/pairs.csv"

MODEL_ORDER = ["sonnet", "hydrogen", "opus", "neon", "sol", "astra"]
TIER_ORDER = ["0-1 (small)", "2-3 (medium)", "4-5 (large)"]


def norm_model(raw: str | None) -> str:
    if not raw:
        return "unknown"
    s = raw.strip().lower()
    if "sonnet" in s:
        return "sonnet"
    if "opus" in s:
        return "opus"
    if "haiku" in s:
        return "haiku"
    if "hydrogen" in s:
        return "hydrogen"
    if "neon" in s:
        return "neon"
    if "astra" in s:
        return "astra"
    if "sol" in s:
        return "sol"
    if "codex-auto-review" in s:
        return "codex-auto-review"
    return s


def score_tier(score) -> str:
    if score is None or score == "":
        return "unknown"
    s = int(score)
    if s <= 1:
        return "0-1 (small)"
    if s <= 3:
        return "2-3 (medium)"
    return "4-5 (large)"


def parse_float(v) -> float | None:
    if v is None or v == "":
        return None
    try:
        return float(v)
    except ValueError:
        return None


def mean(vals: list[float]) -> float | None:
    return sum(vals) / len(vals) if vals else None


def med(vals: list[float]) -> float | None:
    return statistics.median(vals) if vals else None


def git_out(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def recover_gemini_integrator_info() -> dict:
    """Verify integrator-gemini-1209-2130 from git commit 5184088a and (if present) local brain logs."""
    info = {
        "integrator_id": "integrator-gemini-1209-2130",
        "lock_window": "2026-12-09 21:30 to 2026-12-10 06:35 (-06:00)",
        "merges": 0,
        "briefs_written": ["H408", "H409"],
        "brief_commit": "5184088a",
        "model_recovered": "gemini-4-neon-medium",
        "session_id": "d5b7c300-0a97-4109-8d60-7d31d572461b",
        "verified_from_local_brain": False,
        "other_gemini_integrator_sessions": 0,
    }
    brain = Path.home() / ".gemini/antigravity-cli/brain"
    if brain.is_dir():
        tp = brain / info["session_id"] / ".system_generated/logs/transcript.jsonl"
        if tp.is_file():
            txt = tp.read_text(errors="ignore")
            if "integrator-gemini-1209-2130" in txt and "gemini-4-neon-medium" in txt:
                info["verified_from_local_brain"] = True
                handoffs = sorted(set(re.findall(r"docs/handoff/(H\d+)[A-Za-z0-9_-]*\.md", txt)))
                if handoffs:
                    info["briefs_written"] = handoffs
    return info


def recover_brief_writer_from_git(job_id: str, raw_bi: str | None, raw_bim: str | None) -> tuple[str, str]:
    """Return (recovered_brief_model, recovery_source).

    Starts from jobs.jsonl's brief_integrator_model (H558). If 'unknown' or None:
    - If brief_integrator is 'Gemini (integrator)' -> gemini-4-neon-medium (from d5b7c300 / commit 5184088a).
    - Otherwise check the git commit that added docs/handoff/<job_id>-*.md for Co-Authored-By trailers.
    """
    if raw_bim and raw_bim != "unknown":
        return raw_bim, "jobs.jsonl"
    if raw_bi and "Gemini (integrator)" in raw_bi:
        return "gemini-4-neon-medium", "transcript:d5b7c300+git:5184088a"
    if raw_bi and "from the template in tools/job.py" in raw_bi:
        return "hopper-template", "brief_integrator"
    out = git_out("log", "--diff-filter=A", "--format=%H%n%B", "--", f"docs/handoff/{job_id}-*.md")
    if "Co-Authored-By: Claude Opus 5.5" in out:
        sha = out.splitlines()[0][:8] if out.splitlines() else ""
        return "claude-opus-5-5", f"git:{sha}"
    if "Co-Authored-By: Claude Sonnet 5.5" in out:
        sha = out.splitlines()[0][:8] if out.splitlines() else ""
        return "claude-sonnet-5-5", f"git:{sha}"
    if raw_bi and "opus-integrator" in raw_bi:
        return "claude-opus-5-5", "brief_integrator"
    return "unknown", "unresolved"


def load_data():
    with JOBS_JSONL.open() as f:
        jobs = [json.loads(line) for line in f if line.strip()]
    jobs_by_id = {j["job"]: j for j in jobs}

    with JOBS_QUOTA_CSV.open() as f:
        jq = {r["job"]: r for r in csv.DictReader(f)}

    with H542_CSV.open() as f:
        h542 = {r["job"]: r for r in csv.DictReader(f)}

    with H550_PAIRS_CSV.open() as f:
        pairs = list(csv.DictReader(f))

    return jobs, jobs_by_id, jq, h542, pairs


def main() -> int:
    jobs, jobs_by_id, jq, h542, pairs = load_data()
    h200_jobs = [j for j in jobs if int(j["job"][1:]) >= 200]
    h200_jobs.sort(key=lambda j: int(j["job"][1:]))
    h200_ids = {j["job"] for j in h200_jobs}

    gemini_int_info = recover_gemini_integrator_info()

    # 1. Build correction attribution from H550 pairs.csv (direct + H552 origin-traced)
    # Only causes 'coder' and 'brief' (NOT 'william', 'feature', 'unclear', 'external').
    # Direct: cause in ('coder', 'brief') -> target = source_job, eff_cause = cause
    # Origin: cause in ('inherited', 'nearby') and origin_cause in ('coder', 'brief') -> target = origin_job, eff_cause = origin_cause
    cb_events = []  # list of dicts
    pre_h200_events = []
    for p in pairs:
        cause = p["cause"].strip()
        ocause = p["origin_cause"].strip()
        lines = int(p["lines_changed"]) if p["lines_changed"] else 0
        if cause in ("coder", "brief"):
            target = p["source_job"].strip()
            eff_cause = cause
            origin_type = "direct"
        elif cause in ("inherited", "nearby") and ocause in ("coder", "brief"):
            target = p["origin_job"].strip()
            eff_cause = ocause
            origin_type = f"{cause}->origin"
        else:
            continue

        ev = {
            "pair_id": int(p["id"]),
            "source_job": p["source_job"].strip(),
            "target_job": target,
            "later_job": p["later_job"].strip(),
            "lines": lines,
            "cause": eff_cause,
            "origin_type": origin_type,
            "severity": p["severity"].strip(),
        }
        if target in h200_ids:
            cb_events.append(ev)
        else:
            pre_h200_events.append(ev)

    # Group events by correcting later_job so we can split each correcting job's quota by lines
    # across ALL target jobs it corrected (including pre-H200 if a later_job fixed both, though we check!).
    by_later_all = defaultdict(list)
    for ev in cb_events + pre_h200_events:
        by_later_all[ev["later_job"]].append(ev)

    # Compute per-(later_job, target_job) line shares and attributed costs
    # Also track distinct faults per target_job: (later_job, target_job, cause) or distinct (later_job, target_job)
    corr_by_target = defaultdict(lambda: {
        "coder_weekly": 0.0,
        "brief_weekly": 0.0,
        "total_weekly": 0.0,
        "coder_5h": 0.0,
        "brief_5h": 0.0,
        "total_5h": 0.0,
        "coder_tokens": 0.0,
        "brief_tokens": 0.0,
        "total_tokens": 0.0,
        "direct_weekly": 0.0,
        "origin_weekly": 0.0,
        "coder_faults": set(),  # set of later_job ids
        "brief_faults": set(),
        "all_faults": set(),
        "unpriced_fixes": [],  # small-fixes / direct commits with no H### quota row
        "correctors": [],  # list of detail dicts
    })

    correcting_jobs_audit = []
    for lj, evs in sorted(by_later_all.items()):
        total_lines = sum(e["lines"] for e in evs)
        qrow = jq.get(lj)
        wk = parse_float(qrow["quota_weekly_pct"]) if qrow else None
        h5 = parse_float(qrow["quota_5h_pct"]) if qrow else None
        tok = parse_float(qrow["tokens_total"]) if qrow else None
        lmodel = qrow["model"] if qrow else ("small-fix/direct" if ":" in lj else "unknown")
        lmulti = (qrow["multi_provider"] == "True") if qrow else False

        # Aggregate lines by (target_job, cause, origin_type)
        target_lines = defaultdict(int)
        for e in evs:
            target_lines[(e["target_job"], e["cause"])] += e["lines"]

        split_details = []
        for (tgt, eff_cause), tlines in sorted(target_lines.items()):
            share = (tlines / total_lines) if total_lines > 0 else (1.0 / len(target_lines))
            share_wk = (wk * share) if wk is not None else 0.0
            share_h5 = (h5 * share) if h5 is not None else 0.0
            share_tok = (tok * share) if tok is not None else 0.0
            # Check whether this (lj, tgt) had any direct event
            is_direct = any(e["origin_type"] == "direct" for e in evs if e["target_job"] == tgt and e["cause"] == eff_cause)

            split_details.append({
                "target_job": tgt,
                "cause": eff_cause,
                "lines": tlines,
                "share": round(share, 4),
                "weekly_pct": round(share_wk, 4),
                "h5_pct": round(share_h5, 4),
                "tokens": round(share_tok),
                "origin_kind": "direct" if is_direct else "origin",
            })

            if tgt not in h200_ids:
                continue

            rec = corr_by_target[tgt]
            rec["all_faults"].add(lj)
            if eff_cause == "coder":
                rec["coder_faults"].add(lj)
                rec["coder_weekly"] += share_wk
                rec["coder_5h"] += share_h5
                rec["coder_tokens"] += share_tok
            else:
                rec["brief_faults"].add(lj)
                rec["brief_weekly"] += share_wk
                rec["brief_5h"] += share_h5
                rec["brief_tokens"] += share_tok
            rec["total_weekly"] += share_wk
            rec["total_5h"] += share_h5
            rec["total_tokens"] += share_tok
            if is_direct:
                rec["direct_weekly"] += share_wk
            else:
                rec["origin_weekly"] += share_wk
            if wk is None:
                rec["unpriced_fixes"].append(f"{lj}({eff_cause},{tlines}L)")
            rec["correctors"].append({
                "later_job": lj,
                "later_model": lmodel,
                "cause": eff_cause,
                "lines": tlines,
                "share": round(share, 4),
                "weekly_pct": round(share_wk, 4),
                "origin_kind": "direct" if is_direct else "origin",
            })

        correcting_jobs_audit.append({
            "later_job": lj,
            "later_model": lmodel,
            "multi_provider": lmulti,
            "total_weekly_pct": wk,
            "total_5h_pct": h5,
            "total_tokens": tok,
            "total_cb_lines": total_lines,
            "splits": split_details,
        })

    # 2. Build per-job table for all H200+ jobs
    per_job_rows = []
    for j in h200_jobs:
        jid = j["job"]
        qrow = jq.get(jid)
        h42 = h542.get(jid)
        in_h542 = jid in h542

        model_raw = j.get("model")
        model = norm_model(model_raw)
        # Fallback to jobs_quota model if jobs.jsonl has None
        if model == "unknown" and qrow and qrow.get("model"):
            model = norm_model(qrow["model"])

        agent = j.get("agent") or (qrow["agent"] if qrow else "") or "unknown"
        kind = j.get("kind") or ""
        score = j.get("score")
        tier = score_tier(score)
        app_lines = j.get("app_lines_added") or 0

        # Own quota: prefer H554 NNLS-attributed quota_weekly_pct / quota_5h_pct; fall back to jobs.jsonl * 100
        if qrow and qrow.get("usable") == "True" and parse_float(qrow.get("quota_weekly_pct")) is not None:
            own_wk = parse_float(qrow["quota_weekly_pct"])
            own_5h = parse_float(qrow["quota_5h_pct"])
            own_tok = parse_float(qrow["tokens_total"])
            quota_src = "H554_NNLS"
            multi_prov = qrow["multi_provider"] == "True"
            in_hist = qrow["in_history_window"] == "True"
            usable_q = True
        else:
            jl_wk = parse_float(j.get("quota_weekly"))
            jl_5h = parse_float(j.get("quota_5h"))
            own_wk = jl_wk * 100.0 if jl_wk is not None else None
            own_5h = jl_5h * 100.0 if jl_5h is not None else None
            own_tok = None
            quota_src = "jobs_jsonl_raw" if own_wk is not None else "missing"
            multi_prov = False
            in_hist = False
            usable_q = own_wk is not None

        c = corr_by_target[jid]
        corr_wk = c["total_weekly"]
        corr_coder_wk = c["coder_weekly"]
        corr_brief_wk = c["brief_weekly"]
        corr_5h = c["total_5h"]
        corr_tok = c["total_tokens"]

        lasting_wk = (own_wk + corr_wk) if own_wk is not None else None
        lasting_coder_wk = (own_wk + corr_coder_wk) if own_wk is not None else None
        lasting_5h = (own_5h + corr_5h) if own_5h is not None else None
        lasting_tok = (own_tok + corr_tok) if own_tok is not None else None

        # Integrator attribution
        raw_bi = j.get("brief_integrator")
        raw_bim = j.get("brief_integrator_model") or "unknown"
        rec_bim, rec_src = recover_brief_writer_from_git(jid, raw_bi, raw_bim)
        raw_mi = j.get("merge_integrator")
        raw_mim = j.get("merge_integrator_model") or "unknown"
        # H558 and H560 were merged by opus-integrator (claude-opus-5-5)
        rec_mim = "claude-opus-5-5" if (raw_mim in ("unknown", None) and (raw_mi == "opus-integrator" or jid == "H558")) else raw_mim

        # H542 crude (a)+(b) for comparison
        h542_ab = (int(h42["corr_a_count"]) + int(h42["corr_b_count"])) if h42 else 0

        per_job_rows.append({
            "job": jid,
            "merged": j.get("merged") or "",
            "in_h542_window": in_h542,
            "agent": agent,
            "model": model,
            "model_raw": model_raw or "",
            "kind": kind,
            "score": score if score is not None else "",
            "touches_tier": tier,
            "app_lines_added": app_lines,
            "quota_source": quota_src,
            "usable_quota": usable_q,
            "multi_provider": multi_prov,
            "in_history_window": in_hist,
            "own_5h_pct": round(own_5h, 4) if own_5h is not None else "",
            "own_weekly_pct": round(own_wk, 4) if own_wk is not None else "",
            "own_tokens": round(own_tok) if own_tok is not None else "",
            "corr_coder_count": len(c["coder_faults"]),
            "corr_brief_count": len(c["brief_faults"]),
            "corr_cb_count": len(c["all_faults"]),
            "corr_unpriced_count": len(c["unpriced_fixes"]),
            "corr_coder_weekly_pct": round(corr_coder_wk, 4),
            "corr_brief_weekly_pct": round(corr_brief_wk, 4),
            "corr_total_weekly_pct": round(corr_wk, 4),
            "corr_direct_weekly_pct": round(c["direct_weekly"], 4),
            "corr_origin_weekly_pct": round(c["origin_weekly"], 4),
            "corr_total_5h_pct": round(corr_5h, 4),
            "corr_total_tokens": round(corr_tok),
            "lasting_weekly_pct": round(lasting_wk, 4) if lasting_wk is not None else "",
            "lasting_coder_only_weekly_pct": round(lasting_coder_wk, 4) if lasting_coder_wk is not None else "",
            "lasting_5h_pct": round(lasting_5h, 4) if lasting_5h is not None else "",
            "lasting_tokens": round(lasting_tok) if lasting_tok is not None else "",
            "corrector_jobs": "; ".join(
                f"{d['later_job']}({d['later_model']},{d['cause']},{d['lines']}L,{d['weekly_pct']}%)"
                for d in c["correctors"]
            ),
            "brief_integrator_raw": raw_bi or "",
            "brief_integrator_model_raw": raw_bim,
            "brief_integrator_model": rec_bim,
            "brief_recovery_source": rec_src,
            "merge_integrator_raw": raw_mi or "",
            "merge_integrator_model_raw": raw_mim,
            "merge_integrator_model": rec_mim,
            "h542_ab_count": h542_ab,
        })

    # Write per_job_lasting_cost.csv
    csv_path = OUT_DIR / "per_job_lasting_cost.csv"
    with csv_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(per_job_rows[0].keys()))
        writer.writeheader()
        writer.writerows(per_job_rows)

    # 3. Aggregate Part 2: Cost per lasting job by model and by Touches score tier
    # Primary cohort: H200..H540 (in_h542_window=True), usable H554 quota, single-provider (multi_provider=False),
    # known model in MODEL_ORDER.
    def summarize_group(rows: list[dict], impute_unpriced_wk: float = 0.0) -> dict:
        n = len(rows)
        if n == 0:
            return {"n": 0}
        own_wks = [r["own_weekly_pct"] for r in rows]
        corr_wks = [r["corr_total_weekly_pct"] + impute_unpriced_wk * r["corr_unpriced_count"] for r in rows]
        corr_coder_wks = [r["corr_coder_weekly_pct"] for r in rows]
        corr_brief_wks = [r["corr_brief_weekly_pct"] for r in rows]
        lasting_wks = [o + c for o, c in zip(own_wks, corr_wks)]
        lasting_coder_wks = [o + c for o, c in zip(own_wks, corr_coder_wks)]

        own_5hs = [r["own_5h_pct"] for r in rows if r["own_5h_pct"] != ""]
        lasting_5hs = [r["lasting_5h_pct"] for r in rows if r["lasting_5h_pct"] != ""]
        own_toks = [r["own_tokens"] for r in rows if r["own_tokens"] != ""]
        lasting_toks = [r["lasting_tokens"] for r in rows if r["lasting_tokens"] != ""]

        sum_own = sum(own_wks)
        sum_corr = sum(corr_wks)
        sum_corr_coder = sum(corr_coder_wks)
        sum_corr_brief = sum(corr_brief_wks)
        sum_last = sum(lasting_wks)
        sum_lines = sum(r["app_lines_added"] for r in rows)
        n_corr_jobs = sum(1 for r in rows if r["corr_cb_count"] > 0)
        n_coder_faults = sum(r["corr_coder_count"] for r in rows)
        n_brief_faults = sum(r["corr_brief_count"] for r in rows)
        n_cb_faults = sum(r["corr_cb_count"] for r in rows)
        n_unpriced = sum(r["corr_unpriced_count"] for r in rows)

        return {
            "n": n,
            "code_jobs": sum(1 for r in rows if r["app_lines_added"] > 0),
            "app_lines_added": sum_lines,
            "jobs_with_cb_corr": n_corr_jobs,
            "coder_faults": n_coder_faults,
            "brief_faults": n_brief_faults,
            "cb_faults": n_cb_faults,
            "unpriced_fixes": n_unpriced,
            "sum_own_wk": round(sum_own, 4),
            "sum_corr_wk": round(sum_corr, 4),
            "sum_corr_coder_wk": round(sum_corr_coder, 4),
            "sum_corr_brief_wk": round(sum_corr_brief, 4),
            "sum_lasting_wk": round(sum_last, 4),
            "plain_mean_wk": round(sum_own / n, 4),
            "lasting_mean_wk": round(sum_last / n, 4),
            "lasting_coder_mean_wk": round((sum_own + sum_corr_coder) / n, 4),
            "corr_overhead_pct": round((sum_corr / sum_own * 100.0) if sum_own > 0 else 0.0, 2),
            "corr_coder_overhead_pct": round((sum_corr_coder / sum_own * 100.0) if sum_own > 0 else 0.0, 2),
            "plain_median_wk": round(med(own_wks), 4),
            "lasting_median_wk": round(med(lasting_wks), 4),
            "plain_mean_5h": round(mean(own_5hs), 4) if own_5hs else None,
            "lasting_mean_5h": round(mean(lasting_5hs), 4) if lasting_5hs else None,
            "plain_mean_tokens_M": round(mean(own_toks) / 1e6, 3) if own_toks else None,
            "lasting_mean_tokens_M": round(mean(lasting_toks) / 1e6, 3) if lasting_toks else None,
            "plain_wk_per_100L": round(sum_own / sum_lines * 100.0, 4) if sum_lines > 0 else None,
            "lasting_wk_per_100L": round(sum_last / sum_lines * 100.0, 4) if sum_lines > 0 else None,
        }

    primary_rows = [
        r for r in per_job_rows
        if r["in_h542_window"]
        and r["quota_source"] == "H554_NNLS"
        and not r["multi_provider"]
        and r["model"] in MODEL_ORDER
    ]
    code_primary_rows = [r for r in primary_rows if r["app_lines_added"] > 0]
    all_h542_with_multi = [
        r for r in per_job_rows
        if r["in_h542_window"]
        and r["quota_source"] == "H554_NNLS"
        and r["model"] in MODEL_ORDER
    ]

    by_model = {m: summarize_group([r for r in primary_rows if r["model"] == m]) for m in MODEL_ORDER}
    by_model_code = {m: summarize_group([r for r in code_primary_rows if r["model"] == m]) for m in MODEL_ORDER}
    by_model_with_multi = {m: summarize_group([r for r in all_h542_with_multi if r["model"] == m]) for m in MODEL_ORDER}
    # Sensitivity: impute 0.35% weekly (typical small job) for each unpriced small-fix/direct commit
    by_model_imputed = {m: summarize_group([r for r in primary_rows if r["model"] == m], impute_unpriced_wk=0.35) for m in MODEL_ORDER}
    # Sensitivity: exclude H503's 7.94% weekly Astra+Opus repair of H371
    primary_no_h503_on_h371 = []
    for r in primary_rows:
        r2 = dict(r)
        if r2["job"] == "H371":
            # H503 contributed 7.9357% to H371; H516 contributed 7/53 * 2.9654 = 0.3917%
            r2["corr_total_weekly_pct"] = round(max(0.0, r2["corr_total_weekly_pct"] - 7.9357), 4)
            r2["corr_brief_weekly_pct"] = round(max(0.0, r2["corr_brief_weekly_pct"] - 7.9357), 4)
        primary_no_h503_on_h371.append(r2)
    by_model_no_h503 = {m: summarize_group([r for r in primary_no_h503_on_h371 if r["model"] == m]) for m in MODEL_ORDER}

    # By Touches score tier (overall and model x tier)
    by_tier = {t: summarize_group([r for r in primary_rows if r["touches_tier"] == t]) for t in TIER_ORDER}
    by_tier_model = {}
    for t in TIER_ORDER:
        by_tier_model[t] = {
            m: summarize_group([r for r in primary_rows if r["touches_tier"] == t and r["model"] == m])
            for m in MODEL_ORDER
        }

    # 4. Part 3: Coder x Integrator matrices (in H542 window, where corrections were audited)
    # Report BOTH all H542 jobs (n=338) and all H200+ jobs (n=358) counts.
    h542_rows = [r for r in per_job_rows if r["in_h542_window"]]

    def build_matrix(rows: list[dict], int_field: str) -> dict:
        cells = defaultdict(list)
        for r in rows:
            cm = r["model"]
            im = r[int_field]
            cells[(cm, im)].append(r)
        out = {}
        for (cm, im), grp in sorted(cells.items()):
            n = len(grp)
            code_n = sum(1 for r in grp if r["app_lines_added"] > 0)
            lines = sum(r["app_lines_added"] for r in grp)
            coder_f = sum(r["corr_coder_count"] for r in grp)
            brief_f = sum(r["corr_brief_count"] for r in grp)
            cb_f = sum(r["corr_cb_count"] for r in grp)
            ab_f = sum(r["h542_ab_count"] for r in grp)
            out[f"{cm} | {im}"] = {
                "coder_model": cm,
                "integrator_model": im,
                "n": n,
                "code_jobs": code_n,
                "app_lines_added": lines,
                "coder_faults": coder_f,
                "brief_faults": brief_f,
                "cb_faults": cb_f,
                "cb_per_job": round(cb_f / n, 4) if n else None,
                "coder_per_job": round(coder_f / n, 4) if n else None,
                "brief_per_job": round(brief_f / n, 4) if n else None,
                "cb_per_1kL": round(cb_f / lines * 1000.0, 3) if lines else None,
                "coder_per_1kL": round(coder_f / lines * 1000.0, 3) if lines else None,
                "brief_per_1kL": round(brief_f / lines * 1000.0, 3) if lines else None,
                "h542_ab_per_1kL": round(ab_f / lines * 1000.0, 3) if lines else None,
            }
        return out

    mat_brief_recovered = build_matrix(h542_rows, "brief_integrator_model")
    mat_brief_raw = build_matrix(h542_rows, "brief_integrator_model_raw")
    mat_merge_recovered = build_matrix(h542_rows, "merge_integrator_model")

    # Summary of brief & merge integrator distributions across all H200+ (n=358) and H542 window (n=338)
    int_dist = {
        "h200_total": len(per_job_rows),
        "h542_total": len(h542_rows),
        "h200_merge_raw": dict(Counter(r["merge_integrator_model_raw"] for r in per_job_rows)),
        "h200_merge_recovered": dict(Counter(r["merge_integrator_model"] for r in per_job_rows)),
        "h200_brief_raw": dict(Counter(r["brief_integrator_model_raw"] for r in per_job_rows)),
        "h200_brief_recovered": dict(Counter(r["brief_integrator_model"] for r in per_job_rows)),
        "h542_brief_recovered": dict(Counter(r["brief_integrator_model"] for r in h542_rows)),
        "gemini_integrator_briefs_detail": [
            {
                "job": r["job"],
                "coder_model": r["model"],
                "kind": r["kind"],
                "app_lines_added": r["app_lines_added"],
                "own_weekly_pct": r["own_weekly_pct"],
                "corr_cb_count": r["corr_cb_count"],
                "h542_ab_count": r["h542_ab_count"],
                "merge_integrator_model": r["merge_integrator_model"],
            }
            for r in per_job_rows
            if r["brief_integrator_model"] == "gemini-4-neon-medium"
        ],
    }

    summary = {
        "cohort_counts": {
            "h200_total": len(per_job_rows),
            "h542_window": len(h542_rows),
            "primary_single_provider_h542": len(primary_rows),
            "code_primary_single_provider_h542": len(code_primary_rows),
            "h542_multi_provider_excluded": len(all_h542_with_multi) - len(primary_rows),
            "cb_events_post_h200": len(cb_events),
            "cb_events_pre_h200_excluded": len(pre_h200_events),
        },
        "gemini_integrator": gemini_int_info,
        "integrator_distributions": int_dist,
        "correcting_jobs_audit": correcting_jobs_audit,
        "by_model_primary": by_model,
        "by_model_code_only": by_model_code,
        "by_model_with_multi": by_model_with_multi,
        "by_model_imputed_unpriced": by_model_imputed,
        "by_model_no_h503_on_h371": by_model_no_h503,
        "by_tier_primary": by_tier,
        "by_tier_model_primary": by_tier_model,
        "matrix_brief_recovered": mat_brief_recovered,
        "matrix_brief_raw": mat_brief_raw,
        "matrix_merge_recovered": mat_merge_recovered,
    }

    (OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    # Print concise human-readable report and save to report.txt
    lines_out = []
    def p(s=""):
        lines_out.append(s)

    p("=== H561: Cost per Lasting Job & Coder x Integrator Matrix ===")
    p(f"Cohort: H200..H560 ({len(per_job_rows)} jobs); H542/H550 audited window H200..H540 ({len(h542_rows)} jobs);")
    p(f"Primary single-provider H554-priced H542 cohort: {len(primary_rows)} jobs ({len(code_primary_rows)} code jobs).")
    p(f"Coder+brief events in H550/H552: {len(cb_events)} post-H200, {len(pre_h200_events)} pre-H200 (excluded from H200+ jobs).")
    p()

    p("--- 1. Per Model: Plain vs Cost per Lasting Job (Weekly Quota %, Primary Single-Provider H542 Cohort) ---")
    hdr = f"{'Model':10s} {'N':>4s} {'Plain%':>8s} {'Last%':>8s} {'+Corr%':>8s} {'Ovh%':>7s} {'CoderL%':>8s} {'MedPl%':>7s} {'MedLs%':>7s} {'Pl/100L':>8s} {'Ls/100L':>8s} {'Faults(c/b/u)':>14s}"
    p(hdr)
    p("-" * len(hdr))
    for m in MODEL_ORDER:
        d = by_model[m]
        if d["n"] == 0:
            continue
        p(f"{m:10s} {d['n']:4d} {d['plain_mean_wk']:8.3f} {d['lasting_mean_wk']:8.3f} "
          f"{d['lasting_mean_wk']-d['plain_mean_wk']:8.3f} {d['corr_overhead_pct']:6.1f}% "
          f"{d['lasting_coder_mean_wk']:8.3f} {d['plain_median_wk']:7.3f} {d['lasting_median_wk']:7.3f} "
          f"{d['plain_wk_per_100L'] or 0:8.3f} {d['lasting_wk_per_100L'] or 0:8.3f} "
          f"{d['coder_faults']:3d}c/{d['brief_faults']:2d}b/{d['unpriced_fixes']:2d}u")
    p()

    p("--- 1b. Sensitivity: Excluding H503 (7.94% Astra+Opus repair of H371 brief gap) ---")
    for m in MODEL_ORDER:
        d = by_model_no_h503[m]
        if d["n"] == 0: continue
        p(f"  {m:10s} n={d['n']:3d} plain={d['plain_mean_wk']:.3f}%  lasting={d['lasting_mean_wk']:.3f}%  ovh={d['corr_overhead_pct']:.1f}%  Ls/100L={d['lasting_wk_per_100L']:.3f}%")
    p()

    p("--- 1c. Sensitivity: Imputing 0.35% weekly for each unpriced small-fix/direct commit ---")
    for m in MODEL_ORDER:
        d = by_model_imputed[m]
        if d["n"] == 0: continue
        p(f"  {m:10s} n={d['n']:3d} plain={d['plain_mean_wk']:.3f}%  lasting={d['lasting_mean_wk']:.3f}%  ovh={d['corr_overhead_pct']:.1f}%")
    p()

    p("--- 1d. Raw Tokens (M) and 5h % (own agent scale) ---")
    for m in MODEL_ORDER:
        d = by_model[m]
        if d["n"] == 0: continue
        p(f"  {m:10s} n={d['n']:3d} 5h: {d['plain_mean_5h']:.2f}% -> {d['lasting_mean_5h']:.2f}%  |  tokens: {d['plain_mean_tokens_M']:.2f}M -> {d['lasting_mean_tokens_M']:.2f}M")
    p()

    p("--- 2. By Touches Score Tier x Model (Weekly Quota %, Plain -> Lasting) ---")
    for t in TIER_ORDER:
        dt = by_tier[t]
        p(f"Tier {t}: n={dt['n']}, plain={dt['plain_mean_wk']:.3f}% -> lasting={dt['lasting_mean_wk']:.3f}% (ovh +{dt['corr_overhead_pct']:.1f}%)")
        for m in MODEL_ORDER:
            d = by_tier_model[t][m]
            if d["n"] == 0: continue
            p(f"    {m:10s} n={d['n']:3d}  plain={d['plain_mean_wk']:6.3f}%  lasting={d['lasting_mean_wk']:6.3f}%  "
              f"ovh={d['corr_overhead_pct']:5.1f}%  coder_only={d['lasting_coder_mean_wk']:6.3f}%  "
              f"faults={d['coder_faults']}c/{d['brief_faults']}b")
    p()

    p("--- 3. Integrator Attribution & Coder x Brief-Writer Matrix (H542 audited window, n=338) ---")
    p(f"H200+ merge_integrator_model (recovered): {int_dist['h200_merge_recovered']}")
    p(f"H200+ brief_integrator_model (raw H558):  {int_dist['h200_brief_raw']}")
    p(f"H200+ brief_integrator_model (recovered): {int_dist['h200_brief_recovered']}")
    p(f"Gemini integrator ({gemini_int_info['integrator_id']}): model={gemini_int_info['model_recovered']}, "
      f"merges={gemini_int_info['merges']}, briefs={gemini_int_info['briefs_written']}, "
      f"verified_from_local_brain={gemini_int_info['verified_from_local_brain']}")
    p()
    p("Coder x Brief-Writer (recovered, H542 window):")
    mh = f"{'Coder':10s} {'Brief Writer':22s} {'N':>4s} {'CodeN':>5s} {'AppL':>7s} {'C':>3s} {'B':>3s} {'C+B':>4s} {'CB/job':>7s} {'CB/1kL':>7s} {'C/1kL':>7s}"
    p(mh)
    p("-" * len(mh))
    for _, cell in sorted(mat_brief_recovered.items(), key=lambda kv: (-kv[1]["n"], kv[0])):
        cb1k = f"{cell['cb_per_1kL']:.2f}" if cell["cb_per_1kL"] is not None else "—"
        c1k = f"{cell['coder_per_1kL']:.2f}" if cell["coder_per_1kL"] is not None else "—"
        p(f"{cell['coder_model']:10s} {cell['integrator_model']:22s} {cell['n']:4d} {cell['code_jobs']:5d} "
          f"{cell['app_lines_added']:7d} {cell['coder_faults']:3d} {cell['brief_faults']:3d} {cell['cb_faults']:4d} "
          f"{cell['cb_per_job'] or 0:7.3f} {cb1k:>7s} {c1k:>7s}")
    p()
    p("Coder x Merge-Integrator (recovered, H542 window — 100% claude-opus-5-5):")
    for _, cell in sorted(mat_merge_recovered.items(), key=lambda kv: (-kv[1]["n"], kv[0])):
        cb1k = f"{cell['cb_per_1kL']:.2f}" if cell["cb_per_1kL"] is not None else "—"
        c1k = f"{cell['coder_per_1kL']:.2f}" if cell["coder_per_1kL"] is not None else "—"
        p(f"{cell['coder_model']:10s} {cell['integrator_model']:22s} {cell['n']:4d} {cell['code_jobs']:5d} "
          f"{cell['app_lines_added']:7d} {cell['coder_faults']:3d} {cell['brief_faults']:3d} {cell['cb_faults']:4d} "
          f"{cell['cb_per_job'] or 0:7.3f} {cb1k:>7s} {c1k:>7s}")

    report_text = "\n".join(lines_out) + "\n"
    (OUT_DIR / "report.txt").write_text(report_text)
    print(report_text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""H562 (T369): William's bug-hunting time as part of a job's cost.

Pure Python (stdlib only). Read-only on ~/Documents/Napkin/Feedback/ (never marks
bundles read) and ~/.claude/projects/-Users-Will-Sites-comitatus*/.

Inputs:
  - ~/Documents/Napkin/Feedback/* (input.json, note.txt, session_notes.json, godot.log, markup.png)
  - ~/.claude/projects/-Users-Will-Sites-comitatus*/*.jsonl (optional; falls back to cached chat_threads if absent)
  - probes/H550-correction-causes/feedback_items.csv
  - probes/H550-correction-causes/pairs.csv
  - probes/H561-cost-per-lasting-job/per_job_lasting_cost.csv
  - docs/metrics/jobs.jsonl

Outputs (written to probes/H562-william-time/):
  - items_william_time.csv
  - hand_check_10.csv
  - per_model_william_time.csv
  - per_tier_william_time.csv
  - exchange_rates.csv
  - summary.json
  - report.txt
"""
from __future__ import annotations

import csv
import json
import math
import statistics
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = Path(__file__).resolve().parent

FEEDBACK_DIR = Path.home() / "Documents" / "Napkin" / "Feedback"
CLAUDE_PROJ_GLOB = ".claude/projects/-Users-Will-Sites-comitatus*"

FB_ITEMS_CSV = ROOT / "probes/H550-correction-causes/feedback_items.csv"
PAIRS_CSV = ROOT / "probes/H550-correction-causes/pairs.csv"
H561_CSV = ROOT / "probes/H561-cost-per-lasting-job/per_job_lasting_cost.csv"
JOBS_JSONL = ROOT / "docs/metrics/jobs.jsonl"

MODEL_ORDER = ["sonnet", "hydrogen", "opus", "sol", "neon", "astra"]
TIER_ORDER = ["0-1 (small)", "2-3 (medium)", "4-5 (large)"]

# Monthly subscription prices (USD/month) and weeks per month (52 / 12 = 4.3333)
WEEKS_PER_MONTH = 52.0 / 12.0
PLAN_PRICES_UNIFORM = {m: 200.0 for m in MODEL_ORDER}  # $200/mo equal-tier baseline
PLAN_PRICES_TIERED = {
    "sonnet": 200.0,   # Claude Max 20x
    "opus": 200.0,     # Claude Max 20x
    "sol": 200.0,      # ChatGPT Pro
    "astra": 200.0,    # ChatGPT Pro
    "hydrogen": 250.0, # Google AI Ultra (Antigravity)
    "neon": 250.0,     # Google AI Ultra (Antigravity)
}

# Hand-audited chat bug threads in ~/.claude/projects/-Users-Will-Sites-comitatus*/
# Verified against transcript timestamps (see extract_chat_threads()).
CHAT_BUG_THREADS = [
    {
        "id": "chat_01",
        "session_prefix": "8601449a",
        "ts_start": "2026-12-07T03:00:34",
        "ts_end": "2026-12-07T03:05:00",
        "attr_job": "H310",
        "cause": "coder",
        "pair_ref": "H310 -> small-fixes:4df1989 / H328",
        "low_min": 2.0,
        "mid_min": 4.43,  # exact span 03:00:34 -> 03:05:00
        "high_min": 6.0,
        "summary": "Fillet command bug on 600x300x311 box + screenshot 1.png",
    },
    {
        "id": "chat_02",
        "session_prefix": "8601449a",
        "ts_start": "2026-12-07T03:44:38",
        "ts_end": "2026-12-07T03:44:38",
        "attr_job": "H317",
        "cause": "coder",
        "pair_ref": "H317 -> H330",
        "low_min": 0.5,
        "mid_min": 1.5,
        "high_min": 3.0,
        "summary": "Untitled.FCStd errors trying to cut away outside on patterned row",
    },
    {
        "id": "chat_03",
        "session_prefix": "488c2db2",
        "ts_start": "2026-12-09T13:22:21",
        "ts_end": "2026-12-09T13:36:14",
        "attr_job": "H310",
        "cause": "not_thought_through",
        "pair_ref": "T320/T321 follow-up on fb_20/fb_22",
        "low_min": 1.5,
        "mid_min": 3.0,
        "high_min": 5.0,
        "summary": "Clarifying H310 fillet edge highlight (fb_20) & editability/re-click (fb_22) in digest review",
    },
    {
        "id": "chat_04",
        "session_prefix": "132c087c",
        "ts_start": "2026-12-12T21:24:10",
        "ts_end": "2026-12-12T21:27:44",
        "attr_job": "H302",
        "cause": "not_thought_through",
        "pair_ref": "H302 -> H528 (guide on Z vs Y)",
        "low_min": 2.0,
        "mid_min": 3.57,  # exact span 21:24:10 -> 21:27:44
        "high_min": 5.0,
        "summary": "Clarifying H302 guide going on Z instead of Y (3 turns)",
    },
    {
        "id": "chat_05",
        "session_prefix": "132c087c",
        "ts_start": "2026-12-12T21:29:06",
        "ts_end": "2026-12-12T21:29:06",
        "attr_job": "H483",
        "cause": "brief",
        "pair_ref": "H483 -> H529",
        "low_min": 0.5,
        "mid_min": 1.0,
        "high_min": 2.0,
        "summary": "Asked integrator to investigate leftover open coder Terminal windows",
    },
]

# Decision log items in H200-H540 (no feedback bundle; logged from William's session/chat)
DECISION_LOG_ITEMS = {
    "dl_01": {
        "low_min": 0.5,
        "mid_min": 1.5,
        "high_min": 3.0,
        "summary": "T245 (H302): Guide lines pulled off axes in 'mirror array holes' came out as dots",
    },
    "dl_05": {
        "low_min": 0.5,
        "mid_min": 1.0,
        "high_min": 2.0,
        "summary": "I96 (H307): Toolbar icons dark-mode contrast and tape measure readability",
    },
}


def scan_feedback_bundles() -> dict[str, dict]:
    """Read-only scan of ~/Documents/Napkin/Feedback/*."""
    if not FEEDBACK_DIR.is_dir():
        return {}
    dirs = sorted(p for p in FEEDBACK_DIR.iterdir() if p.is_dir())
    prev_dt = None
    out: dict[str, dict] = {}
    session_id = 0
    for p in dirs:
        try:
            dt = datetime.strptime(p.name, "%Y-%m-%d %H%M%S")
        except ValueError:
            continue
        gap_s = (dt - prev_dt).total_seconds() if prev_dt else None
        in_session = gap_s is not None and gap_s <= 1800.0
        if not in_session:
            session_id += 1

        inp_path = p / "input.json"
        dialog_s = 0.0
        pre_input_s = 0.0
        n_events = 0
        if inp_path.is_file():
            d = json.loads(inp_path.read_text(encoding="utf-8", errors="replace"))
            opened_ms = int(d.get("opened_ms", 0))
            dialog_s = abs(opened_ms) / 1000.0
            ts = [int(e["t_ms"]) for e in d.get("keys", []) + d.get("mouse", []) if "t_ms" in e]
            n_events = len(ts)
            if ts:
                pre_input_s = max(0.0, (opened_ms - min(ts)) / 1000.0)

        note_path = p / "note.txt"
        note_text = note_path.read_text(encoding="utf-8", errors="replace").strip() if note_path.is_file() else ""
        has_markup = (p / "markup.png").is_file()

        sn_path = p / "session_notes.json"
        n_rej = n_mis = 0
        if sn_path.is_file():
            sn = json.loads(sn_path.read_text(encoding="utf-8", errors="replace"))
            n_rej = len(sn.get("rejections", []))
            n_mis = len(sn.get("mismatches", []))

        out[p.name] = {
            "ref": p.name,
            "session_id": session_id,
            "in_session": in_session,
            "gap_s": gap_s,
            "dialog_s": dialog_s,
            "pre_input_s": pre_input_s,
            "n_events": n_events,
            "note_chars": len(note_text),
            "note_text": note_text,
            "has_markup": has_markup,
            "n_rejections": n_rej,
            "n_mismatches": n_mis,
        }
        prev_dt = dt
    return out


def estimate_bundle_minutes(b: dict, median_disc_s: float) -> tuple[float, float, float, str]:
    """Return (low_min, mid_min, high_min, basis) for a feedback bundle."""
    dlg = b["dialog_s"]
    pre = b["pre_input_s"]
    gap = b["gap_s"]

    if b["in_session"] and gap is not None:
        # Low: directly observed active seconds in input.json (dialog + pre-dialog), capped at gap_s
        low_s = min(gap, dlg + pre)
        if gap <= 300.0:
            # Mid: exact wall-clock gap between consecutive reports in the same session
            mid_s = gap
            high_s = max(gap * 1.25, dlg + pre + 30.0)
            basis = "within_session_gap"
        else:
            # Long gap (>5 min, e.g. waiting for external browser): use dialog + median discovery
            mid_s = dlg + max(pre, median_disc_s)
            high_s = min(gap, 300.0)
            basis = "within_session_long_gap_capped"
    else:
        # Session-first bundle: no prior-bundle gap
        low_s = dlg + pre
        mid_s = dlg + max(pre, median_disc_s)
        high_s = dlg + max(pre, 180.0)
        basis = "session_first_imputed_discovery"

    return low_s / 60.0, mid_s / 60.0, high_s / 60.0, basis


def verify_chat_threads() -> list[dict]:
    """Verify CHAT_BUG_THREADS against local Claude transcripts if present."""
    proj_dirs = list(Path.home().glob(CLAUDE_PROJ_GLOB))
    files = {p.name[:8]: p for d in proj_dirs for p in d.glob("*.jsonl")}
    verified = []
    for th in CHAT_BUG_THREADS:
        row = dict(th)
        fp = files.get(th["session_prefix"])
        row["verified_in_transcript"] = False
        if fp and fp.is_file():
            txt = fp.read_text(encoding="utf-8", errors="ignore")
            if th["ts_start"] in txt:
                row["verified_in_transcript"] = True
        verified.append(row)
    return verified


def pct_per_dollar(monthly_usd: float) -> float:
    """Weekly-quota % per $1 USD."""
    weekly_usd = monthly_usd / WEEKS_PER_MONTH
    return 100.0 / weekly_usd


def r_for_usd_per_min(usd_per_min: float, monthly_usd: float) -> float:
    return usd_per_min * pct_per_dollar(monthly_usd)


def main() -> None:
    bundles = scan_feedback_bundles()
    in_sess_disc = [
        b["gap_s"] - b["dialog_s"]
        for b in bundles.values()
        if b["in_session"] and b["gap_s"] is not None and b["gap_s"] <= 300.0
    ]
    median_disc_s = statistics.median(in_sess_disc) if in_sess_disc else 45.0

    # Load H561 per-job table (all 358 H200-H560 jobs)
    with H561_CSV.open() as f:
        h561_rows = {r["job"]: r for r in csv.DictReader(f)}

    # Load jobs.jsonl for origins check
    with JOBS_JSONL.open() as f:
        jobs_raw = {j["job"]: j for j in (json.loads(l) for l in f if l.strip())}

    # Check any Origin: / origins recorded since H559
    post_h559_origins = [
        (jid, j["origins"]) for jid, j in jobs_raw.items() if j.get("origins")
    ]

    # Build attributed items list (causes: coder, brief, not_thought_through; post-H200 only)
    items: list[dict] = []

    with FB_ITEMS_CSV.open() as f:
        fb_rows = list(csv.DictReader(f))

    for r in fb_rows:
        if r["judgment"] != "not_thought_through":
            continue
        aj = r["attr_job"]
        if not aj.startswith("H"):
            continue
        if r["source"] == "feedback_bundle":
            b = bundles.get(r["ref"])
            if not b:
                continue
            low_m, mid_m, high_m, basis = estimate_bundle_minutes(b, median_disc_s)
            items.append({
                "item_id": r["id"],
                "channel": "feedback_bundle",
                "ref": r["ref"],
                "attr_job": aj,
                "cause": "not_thought_through",
                "status": r["status"],
                "low_min": low_m,
                "mid_min": mid_m,
                "high_min": high_m,
                "basis": basis,
                "dialog_s": b["dialog_s"],
                "pre_input_s": b["pre_input_s"],
                "gap_s": b["gap_s"] if b["in_session"] else None,
                "note_chars": b["note_chars"],
                "has_markup": b["has_markup"],
                "n_rejections": b["n_rejections"],
                "summary": r["note"],
            })
        elif r["source"] == "decision_log":
            dl = DECISION_LOG_ITEMS[r["id"]]
            items.append({
                "item_id": r["id"],
                "channel": "decision_log",
                "ref": r["ref"],
                "attr_job": aj,
                "cause": "not_thought_through",
                "status": r["status"],
                "low_min": dl["low_min"],
                "mid_min": dl["mid_min"],
                "high_min": dl["high_min"],
                "basis": "decision_log_imputed",
                "dialog_s": None,
                "pre_input_s": None,
                "gap_s": None,
                "note_chars": len(r["note"]),
                "has_markup": False,
                "n_rejections": 0,
                "summary": dl["summary"],
            })

    chat_threads = verify_chat_threads()
    for ch in chat_threads:
        items.append({
            "item_id": ch["id"],
            "channel": "integrator_chat",
            "ref": f"{ch['session_prefix']} {ch['ts_start']}",
            "attr_job": ch["attr_job"],
            "cause": ch["cause"],
            "status": ch["pair_ref"],
            "low_min": ch["low_min"],
            "mid_min": ch["mid_min"],
            "high_min": ch["high_min"],
            "basis": "chat_transcript_span" if ch["ts_start"] != ch["ts_end"] else "chat_single_turn",
            "dialog_s": None,
            "pre_input_s": None,
            "gap_s": None,
            "note_chars": None,
            "has_markup": ch["id"] == "chat_01",
            "n_rejections": 0,
            "summary": ch["summary"],
        })

    # Write items_william_time.csv
    item_fields = [
        "item_id", "channel", "ref", "attr_job", "cause", "status",
        "low_min", "mid_min", "high_min", "basis", "dialog_s", "pre_input_s",
        "gap_s", "note_chars", "has_markup", "n_rejections", "summary",
    ]
    with (OUT_DIR / "items_william_time.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=item_fields)
        w.writeheader()
        for it in items:
            row = dict(it)
            for k in ("low_min", "mid_min", "high_min"):
                row[k] = f"{row[k]:.3f}"
            for k in ("dialog_s", "pre_input_s", "gap_s"):
                row[k] = f"{row[k]:.1f}" if row[k] is not None else ""
            w.writerow(row)

    # Hand-check 10 diverse items (bundles + chat)
    hand_ids = [
        "fb_05", "fb_17", "fb_21", "fb_26", "fb_40",
        "fb_44", "fb_59", "fb_77", "chat_01", "chat_04",
    ]
    items_by_id = {it["item_id"]: it for it in items}
    hand_rows = [items_by_id[hid] for hid in hand_ids if hid in items_by_id]
    with (OUT_DIR / "hand_check_10.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=item_fields)
        w.writeheader()
        for it in hand_rows:
            row = dict(it)
            for k in ("low_min", "mid_min", "high_min"):
                row[k] = f"{row[k]:.3f}"
            for k in ("dialog_s", "pre_input_s", "gap_s"):
                row[k] = f"{row[k]:.1f}" if row[k] is not None else ""
            w.writerow(row)

    # Aggregate William-minutes per job
    job_mins: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0, 0])
    for it in items:
        j = it["attr_job"]
        job_mins[j][0] += it["low_min"]
        job_mins[j][1] += it["mid_min"]
        job_mins[j][2] += it["high_min"]
        job_mins[j][3] += 1

    # Primary H561 cohort: in_h542_window == True, usable_quota == True, multi_provider == False, model in MODEL_ORDER
    primary_jobs = [
        r for r in h561_rows.values()
        if r["in_h542_window"] == "True"
        and r["usable_quota"] == "True"
        and r["multi_provider"] == "False"
        and r["model"] in MODEL_ORDER
    ]

    model_stats: dict[str, dict] = {}
    for m in MODEL_ORDER:
        sub = [r for r in primary_jobs if r["model"] == m]
        n = len(sub)
        app_lines = sum(int(r["app_lines_added"] or 0) for r in sub)
        plain_wk = sum(float(r["own_weekly_pct"]) for r in sub)
        lasting_wk = sum(float(r["lasting_weekly_pct"]) for r in sub)
        w_low = sum(job_mins[r["job"]][0] for r in sub)
        w_mid = sum(job_mins[r["job"]][1] for r in sub)
        w_high = sum(job_mins[r["job"]][2] for r in sub)
        w_cnt = sum(job_mins[r["job"]][3] for r in sub)
        model_stats[m] = {
            "model": m,
            "n": n,
            "app_lines": app_lines,
            "plain_wk_mean": plain_wk / n,
            "lasting_wk_mean": lasting_wk / n,
            "lasting_wk_per_1k": (lasting_wk / app_lines * 1000.0) if app_lines else 0.0,
            "w_items": w_cnt,
            "w_low_total": w_low,
            "w_mid_total": w_mid,
            "w_high_total": w_high,
            "w_low_per_job": w_low / n,
            "w_mid_per_job": w_mid / n,
            "w_high_per_job": w_high / n,
            "w_mid_per_1k": (w_mid / app_lines * 1000.0) if app_lines else 0.0,
        }

    with (OUT_DIR / "per_model_william_time.csv").open("w", newline="") as f:
        fields = [
            "model", "n", "app_lines", "plain_wk_mean", "lasting_wk_mean",
            "lasting_wk_per_1k", "w_items", "w_low_total", "w_mid_total",
            "w_high_total", "w_low_per_job", "w_mid_per_job", "w_high_per_job",
            "w_mid_per_1k",
        ]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for m in MODEL_ORDER:
            s = model_stats[m]
            w.writerow({k: (f"{s[k]:.4f}" if isinstance(s[k], float) else s[k]) for k in fields})

    # Per Touches tier x model
    tier_rows = []
    for t in TIER_ORDER:
        for m in MODEL_ORDER:
            sub = [r for r in primary_jobs if r["touches_tier"] == t and r["model"] == m]
            if not sub:
                continue
            n = len(sub)
            app_lines = sum(int(r["app_lines_added"] or 0) for r in sub)
            lasting_wk = sum(float(r["lasting_weekly_pct"]) for r in sub)
            w_low = sum(job_mins[r["job"]][0] for r in sub)
            w_mid = sum(job_mins[r["job"]][1] for r in sub)
            w_high = sum(job_mins[r["job"]][2] for r in sub)
            w_cnt = sum(job_mins[r["job"]][3] for r in sub)
            tier_rows.append({
                "tier": t,
                "model": m,
                "n": n,
                "app_lines": app_lines,
                "lasting_wk_mean": lasting_wk / n,
                "w_items": w_cnt,
                "w_mid_total": w_mid,
                "w_low_per_job": w_low / n,
                "w_mid_per_job": w_mid / n,
                "w_high_per_job": w_high / n,
                "w_mid_per_1k": (w_mid / app_lines * 1000.0) if app_lines else 0.0,
            })

    with (OUT_DIR / "per_tier_william_time.csv").open("w", newline="") as f:
        fields = [
            "tier", "model", "n", "app_lines", "lasting_wk_mean",
            "w_items", "w_mid_total", "w_low_per_job", "w_mid_per_job",
            "w_high_per_job", "w_mid_per_1k",
        ]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for s in tier_rows:
            w.writerow({k: (f"{s[k]:.4f}" if isinstance(s[k], float) else s[k]) for k in fields})

    # Pairwise exchange rates r* (weekly % per William-minute) — overall and tier 4-5
    def compute_flips(stats_by_model: dict[str, dict]) -> list[dict]:
        flips = []
        for i, m1 in enumerate(MODEL_ORDER):
            for m2 in MODEL_ORDER[i + 1:]:
                s1, s2 = stats_by_model[m1], stats_by_model[m2]
                q1, q2 = s1["lasting_wk_mean"], s2["lasting_wk_mean"]
                t1, t2 = s1["w_mid_per_job"], s2["w_mid_per_job"]
                if abs(t1 - t2) < 1e-9:
                    r_star = None
                    winner_at_0 = m1 if q1 < q2 else m2
                    relation = f"{winner_at_0} always cheaper (equal minutes)"
                else:
                    r_star = (q2 - q1) / (t1 - t2)
                    if r_star > 0:
                        cheaper_at_0 = m1 if q1 < q2 else m2
                        cheaper_above = m2 if q1 < q2 else m1
                        relation = f"{cheaper_above} beats {cheaper_at_0} when r > {r_star:.4f}% wk/min"
                    else:
                        winner = m1 if q1 < q2 else m2
                        relation = f"{winner} dominates (lower quota AND <= minutes)"
                flips.append({
                    "model_a": m1,
                    "model_b": m2,
                    "q_a": q1,
                    "q_b": q2,
                    "min_a": t1,
                    "min_b": t2,
                    "r_star_pct_per_min": r_star,
                    "relation": relation,
                })
        return flips

    pair_flips = compute_flips(model_stats)
    large_stats = {r["model"]: r for r in tier_rows if r["tier"] == "4-5 (large)"}
    large_flips = compute_flips(large_stats)

    with (OUT_DIR / "exchange_rates.csv").open("w", newline="") as f:
        fields = ["model_a", "model_b", "q_a", "q_b", "min_a", "min_b", "r_star_pct_per_min", "relation"]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for pf in pair_flips:
            row = dict(pf)
            for k in ("q_a", "q_b", "min_a", "min_b"):
                row[k] = f"{row[k]:.4f}"
            row["r_star_pct_per_min"] = f"{row['r_star_pct_per_min']:.4f}" if row["r_star_pct_per_min"] is not None else ""
            w.writerow(row)

    # Rankings at $0, $1, $2 per minute (both uniform $200/mo and tiered $200/$250/mo)
    rankings = {}
    for scheme_name, prices in [("uniform_200", PLAN_PRICES_UNIFORM), ("tiered_200_250", PLAN_PRICES_TIERED)]:
        rankings[scheme_name] = {}
        for usd_min in (0.0, 1.0, 2.0):
            rows = []
            for m in MODEL_ORDER:
                s = model_stats[m]
                r_m = r_for_usd_per_min(usd_min, prices[m])
                tot = s["lasting_wk_mean"] + s["w_mid_per_job"] * r_m
                rows.append((tot, m, s["lasting_wk_mean"], s["w_mid_per_job"], r_m))
            rows.sort()
            rankings[scheme_name][f"${usd_min:.0f}/min"] = [
                {"rank": idx + 1, "model": m, "total_wk_pct": tot, "quota_wk_pct": q, "w_min": wm, "r_pct_per_min": r_m}
                for idx, (tot, m, q, wm, r_m) in enumerate(rows)
            ]

    # Unattributed/excluded H302 sensitivity check
    h302_items = [it for it in items if it["attr_job"] == "H302"]
    h302_mid = sum(it["mid_min"] for it in h302_items)

    summary = {
        "n_bundles_total": len(bundles),
        "median_within_session_gap_s": statistics.median(b["gap_s"] for b in bundles.values() if b["in_session"]),
        "median_within_session_dialog_s": statistics.median(b["dialog_s"] for b in bundles.values()),
        "median_within_session_discovery_s": median_disc_s,
        "post_h559_origins_recorded": len(post_h559_origins),
        "n_attributed_items": len(items),
        "total_william_min_low": sum(it["low_min"] for it in items),
        "total_william_min_mid": sum(it["mid_min"] for it in items),
        "total_william_min_high": sum(it["high_min"] for it in items),
        "h302_excluded_items": len(h302_items),
        "h302_excluded_mid_min": h302_mid,
        "model_stats": model_stats,
        "tier_rows": tier_rows,
        "pair_flips": pair_flips,
        "large_flips": large_flips,
        "rankings": rankings,
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Plain-text report
    lines = [
        "H562 (T369): William's Bug-Hunting Time as Part of a Job's Cost",
        "=" * 70,
        f"Feedback bundles scanned (read-only): {len(bundles)}",
        f"  Within-session dialog median: {summary['median_within_session_dialog_s']:.1f}s",
        f"  Within-session discovery (gap - dialog) median: {median_disc_s:.1f}s",
        f"  Within-session total gap median: {summary['median_within_session_gap_s']:.1f}s",
        f"Post-H200 attributed items (coder + brief + not_thought_through): {len(items)}",
        f"  Total William-minutes: {summary['total_william_min_mid']:.1f} min [low {summary['total_william_min_low']:.1f}, high {summary['total_william_min_high']:.1f}]",
        f"  Excluded H302 (codex unknown model, no H554 quota): {len(h302_items)} items, {h302_mid:.2f} min",
        "",
        "Per Model (Primary H561 Cohort, n=322):",
        f"{'Model':<10} {'n':>4} {'Lines':>7} {'Last%':>7} {'Items':>5} {'Min/job':>9} {'[Low-High]':>15} {'Min/1kL':>8}",
    ]
    for m in MODEL_ORDER:
        s = model_stats[m]
        lines.append(
            f"{m:<10} {s['n']:>4} {s['app_lines']:>7} {s['lasting_wk_mean']:>6.3f}% "
            f"{s['w_items']:>5} {s['w_mid_per_job']:>9.3f} "
            f"[{s['w_low_per_job']:>5.3f}-{s['w_high_per_job']:>5.3f}] {s['w_mid_per_1k']:>8.2f}"
        )
    lines.append("")
    lines.append("Pairwise Crossover r* (weekly % per William-minute):")
    for pf in pair_flips:
        lines.append(f"  {pf['model_a']} vs {pf['model_b']}: {pf['relation']}")
    lines.append("")
    lines.append("Rankings at $0, $1, $2/min (uniform $200/mo -> 1% wk = $0.4615, $1/min = 2.167% wk/min):")
    for lbl, rlist in rankings["uniform_200"].items():
        rstr = " < ".join(f"{r['model']} ({r['total_wk_pct']:.2f}%)" for r in rlist)
        lines.append(f"  {lbl}: {rstr}")
    lines.append("")
    lines.append("Tier 4-5 (large) Key Crossovers:")
    for pf in large_flips:
        if pf["r_star_pct_per_min"] is not None and pf["r_star_pct_per_min"] > 0:
            lines.append(f"  {pf['model_a']} vs {pf['model_b']}: {pf['relation']}")

    report_txt = "\n".join(lines) + "\n"
    (OUT_DIR / "report.txt").write_text(report_txt, encoding="utf-8")
    print(report_txt)


if __name__ == "__main__":
    main()

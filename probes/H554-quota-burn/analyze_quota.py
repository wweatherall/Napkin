#!/usr/bin/env python3
"""Apply fitted quota exchange rates to every job, check against raw monitor deltas
on solo (and same-provider-solo) jobs, redo H549's per-model multipliers and
pre-job proxy search in weekly-quota percent, and emit jobs_quota.csv + quota_summary.json.

Reads (read-only):
  - docs/metrics/jobs.jsonl
  - .git/napkin-usage.jsonl
  - .git/napkin-job-attempts.jsonl
  - tests/reading_cost.json
  - probes/H542-job-quality/per_job_quality.csv
  - probes/H549-token-burn-proxy/job_dataset.csv
  - probes/H549-token-burn-proxy/extract_tokens.py (imported)
  - probes/H549-token-burn-proxy/analyze.py (imported)
  - probes/H554-quota-burn/exchange_rates.json
  - probes/H554-quota-burn/turns_all_sessions.json

Writes:
  - probes/H554-quota-burn/jobs_quota.csv
  - probes/H554-quota-burn/quota_summary.json
"""

from __future__ import annotations

import bisect
import csv
import datetime as dt
import importlib.util
import itertools
import json
import math
import pathlib
import re
import statistics
import subprocess
import sys
from collections import Counter, defaultdict

PROBE_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = PROBE_DIR.parent.parent


def _load_mod(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


h549_tok = _load_mod("h549_extract_tokens", REPO_ROOT / "probes/H549-token-burn-proxy/extract_tokens.py")
h549_ana = _load_mod("h549_analyze", REPO_ROOT / "probes/H549-token-burn-proxy/analyze.py")
fit_rates = _load_mod("h554_fit_rates", PROBE_DIR / "fit_rates.py")


def common_git_dir() -> pathlib.Path:
    out = subprocess.check_output(
        ["git", "rev-parse", "--git-common-dir"], cwd=REPO_ROOT, text=True
    ).strip()
    p = pathlib.Path(out)
    return p if p.is_absolute() else (REPO_ROOT / p).resolve()


def score_tokens(model: str, uncached_in: int, cache_read: int, out_tok: int, rec_rates: dict) -> tuple[float | None, float | None]:
    r = rec_rates.get(model)
    if not r:
        return None, None
    u = uncached_in / 1e6
    c = cache_read / 1e6
    o = out_tok / 1e6
    q5 = u * r["5h"]["uncached_in"] + c * r["5h"]["cache_read"] + o * r["5h"]["out"]
    qw = u * r["weekly"]["uncached_in"] + c * r["weekly"]["cache_read"] + o * r["weekly"]["out"]
    return q5, qw


def raw_monitor_delta(epochs: list[list[tuple[float, float]]], t0: float, t1: float) -> float | None:
    """Return raw quota drop (%) from clean monitor epochs over [t0, t1], or None if
    [t0, t1] crosses a reset, hits 0% saturation, or falls outside epochs."""
    for ep in epochs:
        if ep[0][0] <= t0 + 300 and ep[-1][0] >= t1 - 300:
            # Find closest reading at/before t0 (within 5 min) and at/after t1 (within 5 min)
            ts_list = [p[0] for p in ep]
            i0 = bisect.bisect_right(ts_list, t0) - 1
            if i0 < 0:
                i0 = 0
            i1 = bisect.bisect_left(ts_list, t1)
            if i1 >= len(ep):
                i1 = len(ep) - 1
            if abs(ep[i0][0] - t0) > 600 or abs(ep[i1][0] - t1) > 600:
                return None
            v0, v1 = ep[i0][1], ep[i1][1]
            if v1 <= 0.5:
                return None  # saturated
            return max(0.0, v0 - v1)
    return None


def main() -> None:
    git_common = common_git_dir()
    rates_data = json.loads((PROBE_DIR / "exchange_rates.json").read_text(encoding="utf-8"))
    rec_rates = rates_data["recommended_rates"]
    hist_bounds = rates_data["history_bounds"]

    turns_data = json.loads((PROBE_DIR / "turns_all_sessions.json").read_text(encoding="utf-8"))
    turns_by_prov = turns_data["turns"]
    turn_ts_by_prov = {p: [t["ts"] for t in ts_list] for p, ts_list in turns_by_prov.items()}

    # Load clean monitor epochs for solo delta checks
    epochs_map = {}
    for prov, (b5, bw) in fit_rates.BUCKETS.items():
        epochs_map[(prov, "5h")] = fit_rates.load_clean_epochs(prov, b5)
        epochs_map[(prov, "weekly")] = fit_rates.load_clean_epochs(prov, bw)

    jobs_rows = [
        json.loads(l)
        for l in (REPO_ROOT / "docs/metrics/jobs.jsonl").read_text(encoding="utf-8").splitlines()
        if l.strip()
    ]
    rc_data = json.loads((REPO_ROOT / "tests/reading_cost.json").read_text(encoding="utf-8"))
    rc_by_job = {j["job"]: j for j in rc_data.get("jobs", [])}

    h542_by_job = {}
    with (REPO_ROOT / "probes/H542-job-quality/per_job_quality.csv").open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            h542_by_job[row["job"]] = row

    h549_by_job = {}
    with (REPO_ROOT / "probes/H549-token-burn-proxy/job_dataset.csv").open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            h549_by_job[row["job"]] = row

    usage_rows = [
        json.loads(l)
        for l in (git_common / "napkin-usage.jsonl").read_text(encoding="utf-8", errors="replace").splitlines()
        if l.strip()
    ]
    attempt_rows = [
        json.loads(l)
        for l in (git_common / "napkin-job-attempts.jsonl").read_text(encoding="utf-8", errors="replace").splitlines()
        if l.strip()
    ]

    # Index usage and attempts by job
    usage_by_job = defaultdict(list)
    session_to_jobs = defaultdict(set)
    usage_sm_by_sess = {}
    usage_model_by_sess = {}
    sm_prio = {}
    event_priority = {"take": 0, "return": 1, "done": 2, "merge": 3, "backfill": 2}

    for r in usage_rows:
        jid, ag, sid = r.get("job"), r.get("agent"), r.get("session")
        if jid:
            usage_by_job[jid].append(r)
        if ag and sid:
            if jid:
                session_to_jobs[(ag, sid)].add(jid)
            if r.get("model"):
                usage_model_by_sess[(ag, sid)] = r["model"]
            sm = r.get("session_metrics")
            if isinstance(sm, dict) and sm:
                prio = (event_priority.get(r.get("event", ""), 0), float(r.get("ts") or 0))
                if prio >= sm_prio.get((ag, sid), (-1, -1.0)):
                    sm_prio[(ag, sid)] = prio
                    usage_sm_by_sess[(ag, sid)] = sm

    attempts_by_job = defaultdict(list)
    for r in attempt_rows:
        jid = r.get("job")
        if jid:
            attempts_by_job[jid].append(r)
            if r.get("agent") and r.get("session"):
                session_to_jobs[(r["agent"], r["session"])].add(jid)

    for jid, rc in rc_by_job.items():
        for s in rc.get("sessions", []):
            if s.get("agent") and s.get("session"):
                session_to_jobs[(s["agent"], s["session"])].add(jid)

    claude_idx, codex_idx, gemini_root = h549_tok.index_transcripts()
    # Also index Codex archived_sessions
    arch_codex = pathlib.Path.home() / ".codex" / "archived_sessions"
    if arch_codex.exists():
        for p in arch_codex.rglob("rollout-*.jsonl"):
            parts = p.stem.split("-")
            if len(parts) >= 5:
                codex_idx.setdefault("-".join(parts[-5:]), p)

    UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)

    def is_real_sid(ag: str, sid: str) -> bool:
        return bool(UUID_RE.match(sid)) or (ag, sid) in usage_sm_by_sess

    job_records = []
    solo_checks = []

    for j in jobs_rows:
        jid = j["job"]
        sess_windows: dict[tuple[str, str], tuple[float | None, float | None]] = {}
        agents_with_rc_uuid = set()
        rc = rc_by_job.get(jid)
        if rc:
            for s in rc.get("sessions", []):
                ag, sid = s.get("agent"), s.get("session")
                if ag and sid:
                    sess_windows[(ag, sid)] = (s.get("started"), s.get("ended"))
                    if UUID_RE.match(sid):
                        agents_with_rc_uuid.add(ag)
        for r in usage_by_job.get(jid, []):
            ag, sid = r.get("agent"), r.get("session")
            if not ag or not sid or (ag, sid) in sess_windows:
                continue
            if not is_real_sid(ag, sid) and ag in agents_with_rc_uuid:
                continue
            sess_windows[(ag, sid)] = (r.get("taken"), r.get("done") or r.get("merged"))
        for r in attempts_by_job.get(jid, []):
            ag, sid = r.get("agent"), r.get("session")
            if not ag or not sid or (ag, sid) in sess_windows:
                continue
            if not is_real_sid(ag, sid) and ag in agents_with_rc_uuid:
                continue
            sess_windows[(ag, sid)] = (r.get("started"), r.get("ended"))

        agent = j.get("agent") or (rc.get("agent") if rc else None)
        if not agent and sess_windows:
            agent = Counter(ag for ag, _ in sess_windows).most_common(1)[0][0]
        if not agent:
            agent = "unknown"

        # Parse each session and score quota per session
        sess_metrics = []
        missing_sessions = 0
        models_seen = []
        q5_sum = 0.0
        qw_sum = 0.0
        q5_by_prov: dict[str, float] = defaultdict(float)
        qw_by_prov: dict[str, float] = defaultdict(float)
        q_ok = True
        starts, ends = [], []

        for (sag, sid), (st, en) in sorted(sess_windows.items()):
            if st:
                starts.append(float(st))
            if en:
                ends.append(float(en))
            shared = len(session_to_jobs.get((sag, sid), set())) > 1
            win_start, win_end = (st, en) if shared else (None, None)

            m = None
            if sag == "claude":
                p = claude_idx.get(sid)
                if not p:
                    sm = usage_sm_by_sess.get((sag, sid)) or {}
                    tp = sm.get("transcript_path")
                    if tp and pathlib.Path(tp).exists():
                        p = pathlib.Path(tp)
                if p:
                    m = h549_tok.parse_claude_transcript(p, win_start, win_end)
            elif sag == "gemini":
                p = gemini_root / sid / ".system_generated" / "logs" / "transcript.jsonl"
                if not p.exists():
                    sm = usage_sm_by_sess.get((sag, sid)) or {}
                    tp = sm.get("transcript_path")
                    if tp and pathlib.Path(tp).exists():
                        p = pathlib.Path(tp)
                if p.exists():
                    m = h549_tok.parse_gemini_transcript(p, win_start, win_end)
                if m is None and not shared:
                    sm = usage_sm_by_sess.get((sag, sid))
                    if sm and (sm.get("input_tokens") or sm.get("cache_read_tokens")):
                        raw_in = int(sm.get("input_tokens") or 0)
                        cache_r = int(sm.get("cache_read_tokens") or 0)
                        out_t = int(sm.get("output_tokens") or 0)
                        m = {
                            "tokens_in": raw_in + cache_r,
                            "tokens_in_uncached": raw_in,
                            "cached_read_tokens": cache_r,
                            "cache_creation_tokens": 0,
                            "tokens_out": out_t,
                            "tokens_total": raw_in + cache_r + out_t,
                            "turns": int(sm.get("turns") or 0),
                            "model_raw": sm.get("model") or usage_model_by_sess.get((sag, sid)),
                        }
            elif sag == "codex":
                p = codex_idx.get(sid)
                if p:
                    m = h549_tok.parse_codex_transcript(p, win_start, win_end)
                if m is None and not shared:
                    sm = usage_sm_by_sess.get((sag, sid))
                    if sm and sm.get("total_tokens"):
                        tin = int(sm.get("input_tokens") or 0)
                        c_in = int(sm.get("cached_input_tokens") or 0)
                        tout = int(sm.get("output_tokens") or 0)
                        m = {
                            "tokens_in": tin,
                            "tokens_in_uncached": max(0, tin - c_in),
                            "cached_read_tokens": c_in,
                            "cache_creation_tokens": 0,
                            "tokens_out": tout,
                            "tokens_total": int(sm.get("total_tokens") or (tin + tout)),
                            "turns": None,
                            "model_raw": sm.get("model") or usage_model_by_sess.get((sag, sid)),
                        }

            if m is not None:
                sess_metrics.append((sag, sid, m))
                mr = m.get("model_raw") or usage_model_by_sess.get((sag, sid))
                if mr:
                    models_seen.append(mr)
                mnorm = h549_tok.normalize_model(mr, sag)
                q5, qw = score_tokens(
                    mnorm,
                    m["tokens_in_uncached"],
                    m["cached_read_tokens"],
                    m["tokens_out"],
                    rec_rates,
                )
                if q5 is None or qw is None:
                    q_ok = False
                else:
                    q5_sum += q5
                    qw_sum += qw
                    q5_by_prov[sag] += q5
                    qw_by_prov[sag] += qw
            else:
                missing_sessions += 1

        if not models_seen:
            for r in reversed(usage_by_job.get(jid, [])):
                if r.get("model"):
                    models_seen.append(r["model"])
                    break
        if not models_seen and rc and rc.get("model"):
            models_seen.append(rc["model"])

        model_raw = models_seen[-1] if models_seen else None
        model_norm = h549_tok.normalize_model(model_raw, agent)
        usable = len(sess_metrics) > 0 and missing_sessions == 0 and q_ok

        # Determine timestamps and whether job falls inside its provider's quota history dates
        t_start = min(starts) if starts else None
        t_end = max(ends) if ends else None
        if t_end is None and j.get("merged"):
            try:
                t_end = dt.datetime.fromisoformat(j["merged"] + "T12:00:00+00:00").timestamp()
            except ValueError:
                pass
        if t_start is None:
            t_start = t_end

        in_history = False
        if agent in hist_bounds and t_start is not None and t_end is not None:
            lo, hi = hist_bounds[agent]["start_ts"], hist_bounds[agent]["end_ts"]
            if t_start >= lo and t_end <= hi + 300:
                in_history = True

        # Check concurrency & true same-provider solo status (for jobs inside history)
        h542 = h542_by_job.get(jid, {})
        h549 = h549_by_job.get(jid, {})
        usage_concs = [r.get("concurrency") for r in usage_by_job.get(jid, []) if r.get("concurrency")]
        concurrency = usage_concs[-1] if usage_concs else (h542.get("concurrency") or "unknown")

        same_prov_solo = False
        other_prov_share = None
        raw_5h = None
        raw_wk = None
        if in_history and usable and agent in turns_by_prov and len(sess_metrics) == 1 and t_start and t_end and t_end > t_start:
            # Check what fraction of this provider's turns during [t_start, t_end] belong to this job's session
            job_sids = {sid for _, sid, _ in sess_metrics}
            ts_arr = turn_ts_by_prov[agent]
            lo_i = bisect.bisect_left(ts_arr, t_start - 10)
            hi_i = bisect.bisect_right(ts_arr, t_end + 10)
            win_t = turns_by_prov[agent][lo_i:hi_i]
            tot_w = sum(t["fresh_in"] + t["cache_write"] + t["cache_read"] + t["out"] for t in win_t)
            own_w = sum(
                t["fresh_in"] + t["cache_write"] + t["cache_read"] + t["out"]
                for t in win_t
                if t["session"] in job_sids
            )
            if tot_w > 0:
                other_prov_share = round(1.0 - own_w / tot_w, 4)
                if other_prov_share <= 0.01:
                    same_prov_solo = True
                    raw_5h = raw_monitor_delta(epochs_map[(agent, "5h")], t_start, t_end)
                    raw_wk = raw_monitor_delta(epochs_map[(agent, "weekly")], t_start, t_end)

        uncached_in = sum(m["tokens_in_uncached"] for _, _, m in sess_metrics) if sess_metrics else None
        cache_read = sum(m["cached_read_tokens"] for _, _, m in sess_metrics) if sess_metrics else None
        cache_create = sum(m["cache_creation_tokens"] for _, _, m in sess_metrics) if sess_metrics else None
        tokens_out = sum(m["tokens_out"] for _, _, m in sess_metrics) if sess_metrics else None
        tokens_total = sum(m["tokens_total"] for _, _, m in sess_metrics) if sess_metrics else None

        app_added = int(h542["app_lines_added"]) if h542.get("app_lines_added") else None
        app_surv = float(h542["app_survival_14d"]) if h542.get("app_survival_14d") else None
        useful_lines = round(app_added * app_surv, 1) if (app_added and app_surv is not None) else app_added

        provs_used = sorted({sag for sag, _, _ in sess_metrics})
        multi_prov = len(provs_used) > 1
        rec = {
            "job": jid,
            "job_num": int(jid[1:]) if jid.startswith("H") and jid[1:].isdigit() else 0,
            "merged": j.get("merged") or "",
            "agent": agent,
            "model": model_norm,
            "providers_used": "+".join(provs_used) if provs_used else agent,
            "multi_provider": multi_prov,
            "in_history_window": in_history,
            "usable": usable,
            "size_for": h549.get("size_for") or j.get("size") or "",
            "kind_norm": h549.get("kind_norm") or j.get("kind") or "",
            "concurrency": concurrency,
            "same_prov_solo": same_prov_solo,
            "tokens_uncached_in": uncached_in,
            "tokens_cache_write": cache_create,
            "tokens_cache_read": cache_read,
            "tokens_out": tokens_out,
            "tokens_total": tokens_total,
            "quota_5h_pct": round(q5_sum, 4) if usable else None,
            "quota_weekly_pct": round(qw_sum, 4) if usable else None,
            "claude_weekly_pct": round(qw_by_prov["claude"], 4) if usable and qw_by_prov["claude"] > 0 else 0.0,
            "codex_weekly_pct": round(qw_by_prov["codex"], 4) if usable and qw_by_prov["codex"] > 0 else 0.0,
            "gemini_weekly_pct": round(qw_by_prov["gemini"], 4) if usable and qw_by_prov["gemini"] > 0 else 0.0,
            "h542_raw_5h_pct": round(float(h542["quota_5h"]) * 100.0, 3) if h542.get("quota_5h") else None,
            "h542_raw_weekly_pct": round(float(h542["quota_weekly"]) * 100.0, 3) if h542.get("quota_weekly") else None,
            "monitor_solo_5h_pct": round(raw_5h, 3) if raw_5h is not None else None,
            "monitor_solo_weekly_pct": round(raw_wk, 3) if raw_wk is not None else None,
            "app_lines_added": app_added,
            "useful_app_lines": useful_lines,
        }
        job_records.append(rec)

        if same_prov_solo and (raw_5h is not None or raw_wk is not None or rec["h542_raw_5h_pct"] is not None):
            solo_checks.append(rec)

    # Write jobs_quota.csv
    csv_path = PROBE_DIR / "jobs_quota.csv"
    fieldnames = list(job_records[0].keys())
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(job_records)

    in_hist = [r for r in job_records if r["in_history_window"]]
    in_hist_usable = [r for r in in_hist if r["usable"]]
    out_hist = [r for r in job_records if not r["in_history_window"]]
    out_hist_usable = [r for r in out_hist if r["usable"]]
    all_usable = [r for r in job_records if r["usable"]]

    print(f"Wrote {len(job_records)} jobs to {csv_path.relative_to(REPO_ROOT)}")
    print(f"  In-history window : {len(in_hist)} jobs ({len(in_hist_usable)} usable)")
    print(f"  Out-of-history    : {len(out_hist)} jobs ({len(out_hist_usable)} usable)")

    # --- 2. Solo check ---
    print(f"\n=== Solo Check (true same-provider solo jobs inside history: n={len(solo_checks)}) ===")
    solo_summary = {}
    for prov in ("claude", "codex", "gemini"):
        ps = [r for r in solo_checks if r["agent"] == prov]
        p5 = [(r["quota_5h_pct"], r["monitor_solo_5h_pct"]) for r in ps if r["monitor_solo_5h_pct"] is not None]
        pw = [(r["quota_weekly_pct"], r["monitor_solo_weekly_pct"]) for r in ps if r["monitor_solo_weekly_pct"] is not None]
        ph5 = [(r["quota_5h_pct"], r["h542_raw_5h_pct"]) for r in ps if r["h542_raw_5h_pct"] is not None]
        phw = [(r["quota_weekly_pct"], r["h542_raw_weekly_pct"]) for r in ps if r["h542_raw_weekly_pct"] is not None]
        def stats_pair(pairs):
            if not pairs:
                return None
            preds = [a for a, _ in pairs]
            acts = [b for _, b in pairs]
            mae_v = sum(abs(a - b) for a, b in pairs) / len(pairs)
            rho = fit_rates.spearman(preds, acts) if len(pairs) >= 3 else None
            r2 = fit_rates.r2_score(acts, preds) if len(pairs) >= 3 else None
            return {
                "n": len(pairs),
                "sum_pred": round(sum(preds), 2),
                "sum_act": round(sum(acts), 2),
                "ratio": round(sum(preds) / sum(acts), 3) if sum(acts) > 0 else None,
                "mae_pct": round(mae_v, 3),
                "r2": round(r2, 4) if r2 is not None else None,
                "rho": round(rho, 4) if rho is not None else None,
            }
        solo_summary[prov] = {
            "n_solo": len(ps),
            "vs_monitor_5h": stats_pair(p5),
            "vs_monitor_weekly": stats_pair(pw),
            "vs_h542_raw_5h": stats_pair(ph5),
            "vs_h542_raw_weekly": stats_pair(phw),
            "examples": [
                {
                    "job": r["job"],
                    "model": r["model"],
                    "pred_5h": r["quota_5h_pct"],
                    "mon_5h": r["monitor_solo_5h_pct"],
                    "h542_5h": r["h542_raw_5h_pct"],
                    "pred_wk": r["quota_weekly_pct"],
                    "mon_wk": r["monitor_solo_weekly_pct"],
                    "h542_wk": r["h542_raw_weekly_pct"],
                }
                for r in ps[:8]
            ],
        }
        print(f"  {prov:8s}: n={len(ps):2d} | mon_5h={solo_summary[prov]['vs_monitor_5h']} | mon_wk={solo_summary[prov]['vs_monitor_weekly']}")
        if ph5:
            print(f"            h542_5h={solo_summary[prov]['vs_h542_raw_5h']} | h542_wk={solo_summary[prov]['vs_h542_raw_weekly']}")

    # --- 3. Per-model multipliers on same brief (weekly quota % vs raw tokens, and % per 100 useful app lines) ---
    # Join with H549 features; exclude multi-provider jobs from single-model attribution so e.g. Astra+Hydrogen isn't billed to Hydrogen
    single_prov_usable = [r for r in all_usable if not r["multi_provider"]]
    joined = []
    for r in single_prov_usable:
        f = h549_by_job.get(r["job"])
        if not f:
            continue
        # Merge numeric H549 features onto r
        jr = dict(r)
        for k in (
            "touches_total_files", "touches_code_files", "touches_test_files",
            "touches_lines", "touches_code_lines", "touches_functions",
            "callers_of_touched_funcs", "touches_file_dependents",
            "folder_guides_lines", "brief_words", "reading_path_words",
            "reading_path_items", "tests_covering_touches", "parts_crossed",
            "h542_rubric", "names_reproducer",
        ):
            jr[k] = float(f[k]) if f.get(k) not in (None, "") else 0.0
        jr["size_for_num"] = float(f["size_for_num"]) if f.get("size_for_num") not in (None, "") else None
        jr["size_for"] = f.get("size_for") or jr["size_for"]
        jr["kind_norm"] = f.get("kind_norm") or jr["kind_norm"]
        joined.append(jr)

    def fit_model_multipliers(rows: list[dict], target_col: str, ref_model: str = "hydrogen") -> dict:
        counts = Counter(r["model"] for r in rows)
        models = [ref_model] + [m for m, c in counts.most_common() if m != ref_model and c >= 3]
        sub = [r for r in rows if r["model"] in models and r[target_col] and r[target_col] > 0]
        X, y = [], []
        for r in sub:
            row_x = [1.0, math.log1p(r["touches_total_files"]), float(r["h542_rubric"])]
            for m in models[1:]:
                row_x.append(1.0 if r["model"] == m else 0.0)
            X.append(row_x)
            y.append(math.log10(r[target_col]))
        beta = h549_ana.fit_ols(X, y)
        out = {}
        for i, m in enumerate(models):
            off = 0.0 if i == 0 else beta[2 + i]
            m_rows = [r[target_col] for r in sub if r["model"] == m]
            out[m] = {
                "n": len(m_rows),
                "median": round(statistics.median(m_rows), 4),
                "mult_vs_hydrogen": round(10.0 ** off, 3),
                "log10_offset": round(off, 4),
            }
        return {"intercept": round(beta[0], 4), "b_log1p_files": round(beta[1], 4), "b_rubric": round(beta[2], 4), "models": out}

    mult_all_tok = fit_model_multipliers(joined, "tokens_total")
    mult_all_wk = fit_model_multipliers(joined, "quota_weekly_pct")
    mult_inhist_wk = fit_model_multipliers([r for r in joined if r["in_history_window"]], "quota_weekly_pct")

    # Per 100 useful app lines (H542 code jobs with useful_app_lines >= 10)
    per_100l = {}
    for cohort_name, subset in [("all_usable_h542", joined), ("in_history_h542", [r for r in joined if r["in_history_window"]])]:
        by_m = defaultdict(list)
        for r in subset:
            if r["useful_app_lines"] and r["useful_app_lines"] >= 10 and r["quota_weekly_pct"]:
                by_m[r["model"]].append(r)
        res_m = {}
        for m, mrows in sorted(by_m.items()):
            tot_wk = sum(r["quota_weekly_pct"] for r in mrows)
            tot_ul = sum(r["useful_app_lines"] for r in mrows)
            tot_al = sum(r["app_lines_added"] for r in mrows)
            ratios = [r["quota_weekly_pct"] / (r["useful_app_lines"] / 100.0) for r in mrows]
            res_m[m] = {
                "n_code_jobs": len(mrows),
                "total_useful_lines": round(tot_ul, 1),
                "total_app_lines_added": int(tot_al),
                "total_weekly_pct": round(tot_wk, 2),
                "pooled_wk_pct_per_100_useful_lines": round(tot_wk / (tot_ul / 100.0), 4),
                "pooled_wk_pct_per_100_added_lines": round(tot_wk / (tot_al / 100.0), 4),
                "median_job_wk_pct_per_100_useful_lines": round(statistics.median(ratios), 4),
            }
        per_100l[cohort_name] = res_m

    print("\n=== Per-Model Multipliers (same brief: log1p(files) + rubric) ===")
    print(f"  {'Model':10s} | {'N':3s} | {'Raw tok mult':>12s} | {'Wk% mult (all)':>14s} | {'Wk% mult (hist)':>15s} | {'Wk%/100 useful L':>16s}")
    for m in sorted(mult_all_wk["models"], key=lambda k: mult_all_wk["models"][k]["mult_vs_hydrogen"]):
        rt = mult_all_tok["models"].get(m, {}).get("mult_vs_hydrogen")
        wa = mult_all_wk["models"][m]["mult_vs_hydrogen"]
        wh = mult_inhist_wk["models"].get(m, {}).get("mult_vs_hydrogen")
        p100 = per_100l["all_usable_h542"].get(m, {}).get("pooled_wk_pct_per_100_useful_lines")
        n_m = mult_all_wk["models"][m]["n"]
        print(f"  {m:10s} | {n_m:3d} | {str(rt)+'x':>12s} | {str(wa)+'x':>14s} | {str(wh)+'x':>15s} | {str(p100)+'%':>16s}")

    # --- 4. Rerun H549's proxy search with target = log10(quota_weekly_pct) ---
    # Temporarily swap tokens_total -> quota_weekly_pct on a copy so we reuse H549's exact evaluator!
    def run_proxy_search(rows: list[dict], label: str) -> dict:
        wrapped = []
        for r in rows:
            if not r["quota_weekly_pct"] or r["quota_weekly_pct"] <= 0:
                continue
            w = dict(r)
            w["tokens_total"] = r["quota_weekly_pct"]  # H549's evaluate_stratum uses log10(r["tokens_total"])
            wrapped.append(w)

        res = {
            "label": label,
            "n_total": len(wrapped),
            "pooled_with_model": h549_ana.evaluate_stratum("pooled_with_model", wrapped, include_model=True, include_size_for=False),
            "pooled_no_model": h549_ana.evaluate_stratum("pooled_no_model", wrapped, include_model=False, include_size_for=False),
            "by_size": {},
            "by_provider": {},
        }
        # Clean 2-feature check: log1p_touches_total_files + h542_rubric
        tr, te = h549_ana.chrono_split(wrapped, 0.2)
        counts = Counter(r["model"] for r in tr)
        m_levels = [m for m, c in counts.most_common() if c >= 3]
        res["clean2_with_model"] = h549_ana.eval_feature_set(tr, te, ["log1p_touches_total_files", "h542_rubric"], m_levels)
        res["clean2_no_model"] = h549_ana.eval_feature_set(tr, te, ["log1p_touches_total_files", "h542_rubric"], None)
        res["clean2_model_levels"] = m_levels

        # Also fit on full dataset for final usable formula coefficients
        res["clean2_full_with_model"] = h549_ana.eval_feature_set(wrapped, wrapped, ["log1p_touches_total_files", "h542_rubric"], m_levels)

        for sz in ("small", "medium", "large"):
            sub = [r for r in wrapped if r["size_for"] == sz]
            if len(sub) >= 15:
                res["by_size"][sz] = h549_ana.evaluate_stratum(f"size_{sz}", sub, include_model=True, include_size_for=False)
                tr_s, te_s = h549_ana.chrono_split(sub, 0.2)
                m_s = [m for m, c in Counter(r["model"] for r in tr_s).most_common() if c >= 3]
                res["by_size"][sz]["clean2_with_model"] = h549_ana.eval_feature_set(tr_s, te_s, ["log1p_touches_total_files", "h542_rubric"], m_s)
                res["by_size"][sz]["train_median_pct"] = round(statistics.median(r["quota_weekly_pct"] for r in tr_s), 3)
                res["by_size"][sz]["test_median_pct"] = round(statistics.median(r["quota_weekly_pct"] for r in te_s), 3)

        for prov in ("claude", "codex", "gemini"):
            sub = [r for r in wrapped if r["agent"] == prov]
            if len(sub) >= 15:
                res["by_provider"][prov] = h549_ana.evaluate_stratum(f"prov_{prov}", sub, include_model=True, include_size_for=False)
                tr_p, te_p = h549_ana.chrono_split(sub, 0.2)
                m_p = [m for m, c in Counter(r["model"] for r in tr_p).most_common() if c >= 3]
                res["by_provider"][prov]["clean2_with_model"] = h549_ana.eval_feature_set(tr_p, te_p, ["log1p_touches_total_files", "h542_rubric"], m_p)
                res["by_provider"][prov]["clean2_no_model"] = h549_ana.eval_feature_set(tr_p, te_p, ["log1p_touches_total_files", "h542_rubric"], None)
        return res

    proxy_all = run_proxy_search(joined, "all_usable_442")
    proxy_hist = run_proxy_search([r for r in joined if r["in_history_window"]], "in_history_usable")

    print("\n=== Proxy Search on log10(quota_weekly_pct) [All Usable, 80/20 Chrono Holdout] ===")
    pm = proxy_all["pooled_with_model"]
    print(f"  Model-only baseline: tr_R2={pm['baseline_model_only']['train_r2']:.3f} te_R2={pm['baseline_model_only']['test_r2']:.3f} te_rho={pm['baseline_model_only']['test_rho']:.3f} med_err={pm['baseline_model_only']['test_med_factor']:.2f}x")
    print("  Top 6 singles (+model):")
    for s in pm["singles"][:6]:
        print(f"    {s['features'][0]:28s}: tr_R2={s['train_r2']:+.3f} te_R2={s['test_r2']:+.3f} te_rho={s['test_rho']:+.3f} med_err={s['test_med_factor']:.2f}x")
    c2m = proxy_all["clean2_with_model"]
    b2m = pm["best2"]
    print(f"  Clean 2 (files+rubric +model): tr_R2={c2m['train_r2']:+.3f} te_R2={c2m['test_r2']:+.3f} te_rho={c2m['test_rho']:+.3f} med_err={c2m['test_med_factor']:.2f}x")
    print(f"  Train-best 2 ({'+'.join(b2m['features'])}): tr_R2={b2m['train_r2']:+.3f} te_R2={b2m['test_r2']:+.3f} te_rho={b2m['test_rho']:+.3f} med_err={b2m['test_med_factor']:.2f}x")

    print("\n=== Per-Provider Typical Job Cost (% of Provider's Weekly Quota) by For: Size (single-provider jobs) ===")
    provider_lines = {}
    for prov in ("claude", "codex", "gemini"):
        provider_lines[prov] = {}
        parts = []
        for sz in ("small", "medium", "large"):
            sub_all = [r["quota_weekly_pct"] for r in single_prov_usable if r["agent"] == prov and r["size_for"] == sz]
            sub_hist = [r["quota_weekly_pct"] for r in single_prov_usable if r["in_history_window"] and r["agent"] == prov and r["size_for"] == sz]
            provider_lines[prov][sz] = {
                "n_all": len(sub_all),
                "med_all": round(statistics.median(sub_all), 2) if sub_all else None,
                "p25_all": round(sorted(sub_all)[len(sub_all)//4], 2) if len(sub_all) >= 4 else None,
                "p75_all": round(sorted(sub_all)[(3*len(sub_all))//4], 2) if len(sub_all) >= 4 else None,
                "mean_all": round(sum(sub_all)/len(sub_all), 2) if sub_all else None,
                "n_hist": len(sub_hist),
                "med_hist": round(statistics.median(sub_hist), 2) if sub_hist else None,
            }
            if sub_all:
                parts.append(f"{sz}={statistics.median(sub_all):.2f}% (n={len(sub_all)}; hist={statistics.median(sub_hist):.2f}% n={len(sub_hist)})" if sub_hist else f"{sz}={statistics.median(sub_all):.2f}% (n={len(sub_all)})")
        print(f"  {prov:8s}: " + " | ".join(parts))

    # Also per-model by For: size!
    model_by_size = {}
    print("\n=== Per-Model Median Weekly Quota % by For: Size (single-provider usable) ===")
    for m in ("hydrogen", "neon", "sonnet", "opus", "sol", "astra"):
        model_by_size[m] = {}
        parts = []
        for sz in ("small", "medium", "large"):
            sub = [r["quota_weekly_pct"] for r in single_prov_usable if r["model"] == m and r["size_for"] == sz]
            if sub:
                model_by_size[m][sz] = {"n": len(sub), "median": round(statistics.median(sub), 2), "mean": round(sum(sub)/len(sub), 2)}
                parts.append(f"{sz}={statistics.median(sub):.2f}% (n={len(sub)})")
        print(f"  {m:10s}: " + " | ".join(parts))

    # Save summary JSON (strip huge beta lists if needed, keep clean)
    summary = {
        "counts": {
            "total_jobs": len(job_records),
            "in_history_total": len(in_hist),
            "in_history_usable": len(in_hist_usable),
            "out_history_total": len(out_hist),
            "out_history_usable": len(out_hist_usable),
            "all_usable": len(all_usable),
            "joined_with_h549": len(joined),
        },
        "solo_checks": solo_summary,
        "model_multipliers": {
            "all_usable_raw_tokens": mult_all_tok,
            "all_usable_weekly_pct": mult_all_wk,
            "in_history_weekly_pct": mult_inhist_wk,
        },
        "per_100_useful_app_lines": per_100l,
        "proxy_all_usable": proxy_all,
        "proxy_in_history": proxy_hist,
        "provider_by_size": provider_lines,
        "model_by_size": model_by_size,
    }
    out_json = PROBE_DIR / "quota_summary.json"
    out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nWrote {out_json.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()

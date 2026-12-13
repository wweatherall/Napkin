#!/usr/bin/env python3
"""Fit per-provider (and per-model) quota exchange rates (% of 5h and weekly quota per 1M tokens)
using Non-Negative Least Squares (Lawson-Hanson NNLS) over clean non-overlapping time windows,
with block-bootstrap uncertainty and held-back-day validation.

Reads (read-only):
  - /Users/Will/Sites/claude-usage/history.jsonl
  - /Users/Will/Sites/codex-usage/history.jsonl
  - /Users/Will/Sites/agy-usage-monitor/history.jsonl
  - probes/H554-quota-burn/turns_all_sessions.json

Writes:
  - probes/H554-quota-burn/exchange_rates.json
"""

from __future__ import annotations

import bisect
import datetime as dt
import json
import math
import pathlib
import random
import statistics
from collections import defaultdict

PROBE_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = PROBE_DIR.parent.parent

HISTORY_PATHS = {
    "claude": pathlib.Path("/Users/Will/Sites/claude-usage/history.jsonl"),
    "codex": pathlib.Path("/Users/Will/Sites/codex-usage/history.jsonl"),
    "gemini": pathlib.Path("/Users/Will/Sites/agy-usage-monitor/history.jsonl"),
}

BUCKETS = {
    "claude": ("claude-5h", "claude-7d"),
    "codex": ("codex-5h", "codex-weekly"),
    "gemini": ("gemini-5h", "gemini-weekly"),
}


# --- Pure-Python linear algebra & Lawson-Hanson NNLS ---

def solve_linear(A: list[list[float]], b: list[float], ridge: float = 1e-10) -> list[float]:
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for i in range(n):
        M[i][i] += ridge
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        if abs(M[piv][col]) < 1e-14:
            continue
        M[col], M[piv] = M[piv], M[col]
        div = M[col][col]
        for j in range(col, n + 1):
            M[col][j] /= div
        for r in range(n):
            if r != col and M[r][col] != 0.0:
                fac = M[r][col]
                for j in range(col, n + 1):
                    M[r][j] -= fac * M[col][j]
    return [M[i][n] for i in range(n)]


def nnls(X: list[list[float]], y: list[float], max_iter: int = 500) -> list[float]:
    """Exact Lawson-Hanson Non-Negative Least Squares: min_{w >= 0} ||Xw - y||_2^2."""
    m = len(X)
    if m == 0:
        return []
    p = len(X[0])
    XtX = [[0.0] * p for _ in range(p)]
    Xty = [0.0] * p
    for row, yi in zip(X, y):
        for i in range(p):
            ri = row[i]
            if ri == 0.0:
                continue
            Xty[i] += ri * yi
            for j in range(i, p):
                XtX[i][j] += ri * row[j]
    for i in range(p):
        for j in range(i):
            XtX[i][j] = XtX[j][i]

    w = [0.0] * p
    passive: set[int] = set()
    tol = 1e-10

    for _ in range(max_iter):
        grad_neg = [
            Xty[i] - sum(XtX[i][j] * w[j] for j in range(p)) for i in range(p)
        ]
        best_j = -1
        best_val = tol
        for j in range(p):
            if j not in passive and grad_neg[j] > best_val:
                best_val = grad_neg[j]
                best_j = j
        if best_j == -1:
            break
        passive.add(best_j)

        for _inner in range(max_iter):
            idx = sorted(passive)
            A_sub = [[XtX[i][j] for j in idx] for i in idx]
            b_sub = [Xty[i] for i in idx]
            s_sub = solve_linear(A_sub, b_sub)
            s = [0.0] * p
            for k, j in enumerate(idx):
                s[j] = s_sub[k]

            if all(s[j] > 0.0 for j in idx):
                w = s
                break

            alpha = float("inf")
            for j in idx:
                if s[j] <= 0.0:
                    denom = w[j] - s[j]
                    if denom > 1e-15:
                        step = w[j] / denom
                        if step < alpha:
                            alpha = step
            if not math.isfinite(alpha):
                alpha = 0.0
            for j in idx:
                w[j] = w[j] + alpha * (s[j] - w[j])
                if w[j] <= 1e-12:
                    w[j] = 0.0
                    passive.discard(j)

    return [max(0.0, v) for v in w]


def r2_score(y_true: list[float], y_pred: list[float]) -> float | None:
    if len(y_true) < 2:
        return None
    my = sum(y_true) / len(y_true)
    ss_tot = sum((a - my) ** 2 for a in y_true)
    if ss_tot <= 1e-12:
        return None
    ss_res = sum((a - b) ** 2 for a, b in zip(y_true, y_pred))
    return 1.0 - ss_res / ss_tot


def mae(y_true: list[float], y_pred: list[float]) -> float | None:
    if not y_true:
        return None
    return sum(abs(a - b) for a, b in zip(y_true, y_pred)) / len(y_true)


def pearson(x: list[float], y: list[float]) -> float | None:
    n = len(x)
    if n < 3:
        return None
    mx, my = sum(x) / n, sum(y) / n
    dx = [a - mx for a in x]
    dy = [b - my for b in y]
    vx = sum(a * a for a in dx)
    vy = sum(b * b for b in dy)
    if vx <= 0 or vy <= 0:
        return None
    return sum(a * b for a, b in zip(dx, dy)) / math.sqrt(vx * vy)


def spearman(x: list[float], y: list[float]) -> float | None:
    if len(x) < 3:
        return None
    def ranks(vals):
        order = sorted(range(len(vals)), key=lambda i: vals[i])
        r = [0.0] * len(vals)
        i = 0
        while i < len(vals):
            j = i
            while j + 1 < len(vals) and vals[order[j + 1]] == vals[order[i]]:
                j += 1
            avg = 0.5 * (i + j) + 1.0
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r
    return pearson(ranks(x), ranks(y))


# --- Clean quota history epochs ---

def load_clean_epochs(provider: str, bucket: str) -> list[list[tuple[float, float]]]:
    """Load quota history for (provider, bucket), split at real resets, and apply
    running-minimum envelope within each epoch to remove stale-cache echoes.
    Returns list of epochs, each a list of (ts_sec, remaining_pct_0_to_100).
    """
    path = HISTORY_PATHS[provider]
    raw = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            b = row.get("buckets") or {}
            if bucket not in b:
                continue
            ts = row["ts"] / 1000.0
            val = float(b[bucket]) * 100.0
            res = (row.get("resets") or {}).get(bucket)
            raw.append((ts, val, res))
    raw.sort(key=lambda t: t[0])

    epochs: list[list[tuple[float, float]]] = []
    cur: list[tuple[float, float]] = []
    cur_res = None
    cur_min = None

    for ts, val, res in raw:
        is_reset = False
        if cur:
            prev_ts = cur[-1][0]
            if res is not None and cur_res is not None:
                if res - cur_res > 600_000:
                    is_reset = True
            else:
                if val - cur_min > 3.0:
                    is_reset = True
                elif val >= 99.9 and cur_min < 99.5:
                    is_reset = True
                elif (ts - prev_ts) > 4 * 3600 and val > cur_min + 0.5:
                    is_reset = True

        if is_reset:
            if len(cur) >= 2:
                epochs.append(cur)
            cur = [(ts, val)]
            cur_res = res
            cur_min = val
        else:
            if cur_min is None:
                cur_min = val
                cur_res = res
            else:
                cur_min = min(cur_min, val)
                if res is not None:
                    cur_res = res
            cur.append((ts, cur_min))

    if len(cur) >= 2:
        epochs.append(cur)
    return epochs


def history_bounds(provider: str) -> tuple[float, float]:
    """Return (min_ts_sec, max_ts_sec) of a provider's history.jsonl."""
    path = HISTORY_PATHS[provider]
    lo = float("inf")
    hi = float("-inf")
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            ts = json.loads(line)["ts"] / 1000.0
            if ts < lo:
                lo = ts
            if ts > hi:
                hi = ts
    return lo, hi


def build_windows(
    provider: str,
    bucket: str,
    turns: list[dict],
    window_sec: int = 1800,
) -> tuple[list[dict], dict]:
    epochs = load_clean_epochs(provider, bucket)
    turn_ts = [t["ts"] for t in turns]

    windows = []
    idle_drop_sum = 0.0
    active_drop_sum = 0.0
    saturated_skipped = 0

    for ep_idx, ep in enumerate(epochs):
        i = 0
        n = len(ep)
        while i < n - 1:
            t0, v0 = ep[i]
            j = i + 1
            while j < n - 1 and (ep[j][0] - t0) < window_sec:
                j += 1
            t1, v1 = ep[j]
            if j == i + 1 and (t1 - t0) > max(3 * window_sec, 7200):
                i = j
                continue
            if v1 <= 0.5 and v0 <= 0.5:
                saturated_skipped += 1
                i = j
                continue
            if v1 <= 0.05:
                saturated_skipped += 1
                i = j
                continue

            drop = max(0.0, v0 - v1)
            lo = bisect.bisect_left(turn_ts, t0)
            hi = bisect.bisect_left(turn_ts, t1)
            win_turns = turns[lo:hi]

            by_model: dict[str, dict[str, float]] = defaultdict(
                lambda: {"fresh_in": 0.0, "cache_write": 0.0, "cache_read": 0.0, "out": 0.0, "turns": 0}
            )
            tot_tok = 0
            for t in win_turns:
                m = t["model"]
                d = by_model[m]
                d["fresh_in"] += t["fresh_in"] / 1e6
                d["cache_write"] += t["cache_write"] / 1e6
                d["cache_read"] += t["cache_read"] / 1e6
                d["out"] += t["out"] / 1e6
                d["turns"] += 1
                tot_tok += t["fresh_in"] + t["cache_write"] + t["cache_read"] + t["out"]

            if tot_tok == 0:
                idle_drop_sum += drop
            else:
                active_drop_sum += drop
                day = dt.datetime.fromtimestamp(t0, dt.timezone.utc).strftime("%Y-%m-%d")
                windows.append(
                    {
                        "epoch": ep_idx,
                        "t0": t0,
                        "t1": t1,
                        "dt_s": t1 - t0,
                        "day": day,
                        "v0": v0,
                        "v1": v1,
                        "drop": drop,
                        "by_model": {m: dict(v) for m, v in by_model.items()},
                        "n_turns": len(win_turns),
                    }
                )
            i = j

    diag = {
        "window_sec": window_sec,
        "n_epochs": len(epochs),
        "n_active_windows": len(windows),
        "active_drop_sum_pct": round(active_drop_sum, 3),
        "idle_drop_sum_pct": round(idle_drop_sum, 3),
        "idle_drop_share": round(idle_drop_sum / max(1e-9, active_drop_sum + idle_drop_sum), 4),
        "saturated_skipped": saturated_skipped,
    }
    return windows, diag


def build_feature_matrix(
    windows: list[dict],
    spec: list[tuple[str, list[str], list[str]]],
) -> tuple[list[list[float]], list[float], list[str]]:
    X, y = [], []
    names = [s[0] for s in spec]
    for w in windows:
        row = []
        for _, models, fields in spec:
            val = 0.0
            for m, d in w["by_model"].items():
                if not models or m in models:
                    for f in fields:
                        val += d.get(f, 0.0)
            row.append(val)
        X.append(row)
        y.append(w["drop"])
    return X, y, names


def fit_and_validate(
    windows: list[dict],
    spec: list[tuple[str, list[str], list[str]]],
    n_test_days: int = 2,
    n_boot: int = 500,
    seed: int = 42,
) -> dict:
    days = sorted({w["day"] for w in windows})
    nt = min(n_test_days, max(1, len(days) - 1))
    test_days = set(days[-nt:])
    train_w = [w for w in windows if w["day"] not in test_days]
    test_w = [w for w in windows if w["day"] in test_days]

    X_tr, y_tr, names = build_feature_matrix(train_w, spec)
    X_te, y_te, _ = build_feature_matrix(test_w, spec)
    X_all, y_all, _ = build_feature_matrix(windows, spec)

    w_tr = nnls(X_tr, y_tr)
    p_tr = [sum(a * b for a, b in zip(r, w_tr)) for r in X_tr]
    p_te = [sum(a * b for a, b in zip(r, w_tr)) for r in X_te]

    w_all = nnls(X_all, y_all)
    p_all = [sum(a * b for a, b in zip(r, w_all)) for r in X_all]

    # 6-hour block bootstrap for SE and 95% CI
    rng = random.Random(seed)
    blocks: dict[int, list[int]] = defaultdict(list)
    for idx, w in enumerate(windows):
        blk = int(w["t0"] // (6 * 3600))
        blocks[blk].append(idx)
    block_list = list(blocks.values())

    boot_ws = [[] for _ in names]
    for _ in range(n_boot):
        sample_idx = []
        for _b in range(len(block_list)):
            sample_idx.extend(rng.choice(block_list))
        Xb = [X_all[i] for i in sample_idx]
        yb = [y_all[i] for i in sample_idx]
        wb = nnls(Xb, yb)
        for k, val in enumerate(wb):
            boot_ws[k].append(val)

    weights = {}
    for k, name in enumerate(names):
        bs = sorted(boot_ws[k])
        lo = bs[int(0.025 * len(bs))]
        hi = bs[int(0.975 * len(bs))]
        se = statistics.stdev(bs) if len(bs) > 1 else 0.0
        weights[name] = {
            "rate_pct_per_1M": round(w_all[k], 5),
            "train_rate": round(w_tr[k], 5),
            "se": round(se, 5),
            "ci95_lo": round(lo, 5),
            "ci95_hi": round(hi, 5),
            "total_M_tokens": round(sum(r[k] for r in X_all), 3),
        }

    act_te_sum = sum(y_te)
    pred_te_sum = sum(p_te)

    return {
        "n_windows_all": len(windows),
        "n_windows_train": len(train_w),
        "n_windows_test": len(test_w),
        "train_days": [d for d in days if d not in test_days],
        "test_days": sorted(test_days),
        "weights": weights,
        "all_r2": round(r2_score(y_all, p_all), 4) if r2_score(y_all, p_all) is not None else None,
        "all_mae_pct": round(mae(y_all, p_all), 4) if mae(y_all, p_all) is not None else None,
        "train_r2": round(r2_score(y_tr, p_tr), 4) if r2_score(y_tr, p_tr) is not None else None,
        "test_r2": round(r2_score(y_te, p_te), 4) if r2_score(y_te, p_te) is not None else None,
        "test_mae_pct": round(mae(y_te, p_te), 4) if mae(y_te, p_te) is not None else None,
        "test_rho": round(spearman(p_te, y_te), 4) if spearman(p_te, y_te) is not None else None,
        "test_actual_sum_pct": round(act_te_sum, 3),
        "test_pred_sum_pct": round(pred_te_sum, 3),
        "test_ratio": round(pred_te_sum / act_te_sum, 3) if act_te_sum > 0 else None,
    }


def main() -> None:
    data = json.loads((PROBE_DIR / "turns_all_sessions.json").read_text(encoding="utf-8"))
    turns_by_prov = data["turns"]

    specs = {
        "claude": {
            "pooled": [
                ("uncached_in", [], ["fresh_in", "cache_write"]),
                ("cache_read", [], ["cache_read"]),
                ("out", [], ["out"]),
            ],
            "by_model": [
                ("opus_uncached_in", ["opus"], ["fresh_in", "cache_write"]),
                ("opus_cache_read", ["opus"], ["cache_read"]),
                ("opus_out", ["opus"], ["out"]),
                ("sonnet_uncached_in", ["sonnet"], ["fresh_in", "cache_write"]),
                ("sonnet_cache_read", ["sonnet"], ["cache_read"]),
                ("sonnet_out", ["sonnet"], ["out"]),
                ("haiku_all_in_out", ["haiku"], ["fresh_in", "cache_write", "out"]),
            ],
        },
        "codex": {
            "pooled": [
                ("fresh_in", [], ["fresh_in"]),
                ("cache_read", [], ["cache_read"]),
                ("out", [], ["out"]),
            ],
            "by_model": [
                ("sol_fresh_in", ["sol"], ["fresh_in"]),
                ("sol_cache_read", ["sol"], ["cache_read"]),
                ("sol_out", ["sol"], ["out"]),
                ("astra_fresh_in", ["astra"], ["fresh_in"]),
                ("astra_cache_read", ["astra"], ["cache_read"]),
                ("astra_out", ["astra"], ["out"]),
                ("review_fresh_in", ["codex-auto-review"], ["fresh_in"]),
                ("review_cache_read", ["codex-auto-review"], ["cache_read"]),
                ("review_out", ["codex-auto-review"], ["out"]),
            ],
        },
        "gemini": {
            "pooled": [
                ("fresh_in", [], ["fresh_in"]),
                ("cache_read", [], ["cache_read"]),
                ("out", [], ["out"]),
            ],
            "by_model": [
                ("hydrogen_fresh_in", ["hydrogen"], ["fresh_in"]),
                ("hydrogen_cache_read", ["hydrogen"], ["cache_read"]),
                ("hydrogen_out", ["hydrogen"], ["out"]),
                ("neon_fresh_in", ["neon"], ["fresh_in"]),
                ("neon_cache_read", ["neon"], ["cache_read"]),
                ("neon_out", ["neon"], ["out"]),
            ],
        },
    }

    # Optimal window sizes (4h for claude-7d to overcome 1% step quantization; 30m elsewhere)
    window_cfg = {
        ("claude", "claude-5h"): (1800, 2),
        ("claude", "claude-7d"): (4 * 3600, 2),
        ("codex", "codex-5h"): (1800, 1),      # Dec 13 holdout so Astra is in train
        ("codex", "codex-weekly"): (1800, 1),  # Dec 13 holdout so Astra is in train
        ("gemini", "gemini-5h"): (1800, 2),
        ("gemini", "gemini-weekly"): (1800, 2),
    }

    results = {"history_bounds": {}, "providers": {}, "scaling_checks": {}, "recommended_rates": {}}

    for prov in ("claude", "codex", "gemini"):
        lo, hi = history_bounds(prov)
        results["history_bounds"][prov] = {
            "start_ts": lo,
            "end_ts": hi,
            "start_utc": dt.datetime.fromtimestamp(lo, dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "end_utc": dt.datetime.fromtimestamp(hi, dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        }
        results["providers"][prov] = {}
        for bucket in BUCKETS[prov]:
            wsec, n_te_days = window_cfg[(prov, bucket)]
            windows, diag = build_windows(prov, bucket, turns_by_prov[prov], window_sec=wsec)
            b_res = {"diag": diag, "fits": {}}
            for fit_name, spec in specs[prov].items():
                res = fit_and_validate(windows, spec, n_test_days=n_te_days)
                b_res["fits"][fit_name] = res
            results["providers"][prov][bucket] = b_res

    # Check 5h -> weekly scaling for Claude (4h windows) and Gemini (2h windows)
    # Claude:
    w_c7, _ = build_windows("claude", "claude-7d", turns_by_prov["claude"], window_sec=4 * 3600)
    Xc, yc, c_names = build_feature_matrix(w_c7, specs["claude"]["by_model"])
    c5_w = results["providers"]["claude"]["claude-5h"]["fits"]["by_model"]["weights"]
    w5_c = [c5_w[n]["rate_pct_per_1M"] for n in c_names]
    p5_c = [sum(a * b for a, b in zip(r, w5_c)) for r in Xc]
    claude_ratio = sum(p5_c) / sum(yc)
    pc_7d = [v / claude_ratio for v in p5_c]
    results["scaling_checks"]["claude_5h_to_7d"] = {
        "ratio": round(claude_ratio, 4),
        "r2_on_4h_windows": round(r2_score(yc, pc_7d), 4),
        "mae_pct": round(mae(yc, pc_7d), 4),
    }

    # Gemini:
    w_gw2, _ = build_windows("gemini", "gemini-weekly", turns_by_prov["gemini"], window_sec=2 * 3600)
    Xg, yg, g_names = build_feature_matrix(w_gw2, specs["gemini"]["by_model"])
    g5_w = results["providers"]["gemini"]["gemini-5h"]["fits"]["by_model"]["weights"]
    w5_g = [g5_w[n]["rate_pct_per_1M"] for n in g_names]
    p5_g = [sum(a * b for a, b in zip(r, w5_g)) for r in Xg]
    gem_ratio_emp = sum(p5_g) / sum(yg)
    pg_w4 = [v / 4.0 for v in p5_g]
    results["scaling_checks"]["gemini_5h_to_weekly"] = {
        "exact_ratio": 4.0,
        "empirical_ratio": round(gem_ratio_emp, 4),
        "r2_on_2h_windows": round(r2_score(yg, pg_w4), 4),
        "mae_pct": round(mae(yg, pg_w4), 4),
    }

    # Build recommended per-model rate table (% quota per 1M tokens) for job-level attribution:
    # - Claude: 5h direct NNLS; 7d = 5h / claude_ratio (avoids 1% step noise on 7d out weights)
    # - Gemini: 5h direct NNLS; weekly = 5h / 4.0 (exact 4:1 bucket ratio, avoids Dec 10-12 saturation)
    # - Codex: 5h and weekly direct NNLS (separate saturation regimes)
    x5_w = results["providers"]["codex"]["codex-5h"]["fits"]["by_model"]["weights"]
    xw_w = results["providers"]["codex"]["codex-weekly"]["fits"]["by_model"]["weights"]

    rec = {
        "opus": {
            "provider": "claude",
            "5h": {
                "uncached_in": c5_w["opus_uncached_in"]["rate_pct_per_1M"],
                "cache_read": c5_w["opus_cache_read"]["rate_pct_per_1M"],
                "out": c5_w["opus_out"]["rate_pct_per_1M"],
            },
            "weekly": {
                "uncached_in": round(c5_w["opus_uncached_in"]["rate_pct_per_1M"] / claude_ratio, 5),
                "cache_read": round(c5_w["opus_cache_read"]["rate_pct_per_1M"] / claude_ratio, 5),
                "out": round(c5_w["opus_out"]["rate_pct_per_1M"] / claude_ratio, 5),
            },
        },
        "sonnet": {
            "provider": "claude",
            "5h": {
                "uncached_in": c5_w["sonnet_uncached_in"]["rate_pct_per_1M"],
                "cache_read": c5_w["sonnet_cache_read"]["rate_pct_per_1M"],
                "out": c5_w["sonnet_out"]["rate_pct_per_1M"],
            },
            "weekly": {
                "uncached_in": round(c5_w["sonnet_uncached_in"]["rate_pct_per_1M"] / claude_ratio, 5),
                "cache_read": round(c5_w["sonnet_cache_read"]["rate_pct_per_1M"] / claude_ratio, 5),
                "out": round(c5_w["sonnet_out"]["rate_pct_per_1M"] / claude_ratio, 5),
            },
        },
        "haiku": {
            "provider": "claude",
            "5h": {
                "uncached_in": c5_w["haiku_all_in_out"]["rate_pct_per_1M"],
                "cache_read": 0.0,
                "out": c5_w["haiku_all_in_out"]["rate_pct_per_1M"],
            },
            "weekly": {
                "uncached_in": round(c5_w["haiku_all_in_out"]["rate_pct_per_1M"] / claude_ratio, 5),
                "cache_read": 0.0,
                "out": round(c5_w["haiku_all_in_out"]["rate_pct_per_1M"] / claude_ratio, 5),
            },
        },
        "sol": {
            "provider": "codex",
            "5h": {
                "uncached_in": x5_w["sol_fresh_in"]["rate_pct_per_1M"],
                "cache_read": x5_w["sol_cache_read"]["rate_pct_per_1M"],
                "out": x5_w["sol_out"]["rate_pct_per_1M"],
            },
            "weekly": {
                "uncached_in": xw_w["sol_fresh_in"]["rate_pct_per_1M"],
                "cache_read": xw_w["sol_cache_read"]["rate_pct_per_1M"],
                "out": xw_w["sol_out"]["rate_pct_per_1M"],
            },
        },
        "astra": {
            "provider": "codex",
            "5h": {
                "uncached_in": x5_w["astra_fresh_in"]["rate_pct_per_1M"],
                "cache_read": x5_w["astra_cache_read"]["rate_pct_per_1M"],
                "out": x5_w["astra_out"]["rate_pct_per_1M"],
            },
            "weekly": {
                "uncached_in": xw_w["astra_fresh_in"]["rate_pct_per_1M"],
                "cache_read": xw_w["astra_cache_read"]["rate_pct_per_1M"],
                "out": xw_w["astra_out"]["rate_pct_per_1M"],
            },
        },
        "hydrogen": {
            "provider": "gemini",
            "5h": {
                "uncached_in": g5_w["hydrogen_fresh_in"]["rate_pct_per_1M"],
                "cache_read": g5_w["hydrogen_cache_read"]["rate_pct_per_1M"],
                "out": g5_w["hydrogen_out"]["rate_pct_per_1M"],
            },
            "weekly": {
                "uncached_in": round(g5_w["hydrogen_fresh_in"]["rate_pct_per_1M"] / 4.0, 5),
                "cache_read": round(g5_w["hydrogen_cache_read"]["rate_pct_per_1M"] / 4.0, 5),
                "out": round(g5_w["hydrogen_out"]["rate_pct_per_1M"] / 4.0, 5),
            },
        },
        "neon": {
            "provider": "gemini",
            "5h": {
                "uncached_in": g5_w["neon_fresh_in"]["rate_pct_per_1M"],
                "cache_read": g5_w["neon_cache_read"]["rate_pct_per_1M"],
                "out": g5_w["neon_out"]["rate_pct_per_1M"],
            },
            "weekly": {
                "uncached_in": round(g5_w["neon_fresh_in"]["rate_pct_per_1M"] / 4.0, 5),
                "cache_read": round(g5_w["neon_cache_read"]["rate_pct_per_1M"] / 4.0, 5),
                "out": round(g5_w["neon_out"]["rate_pct_per_1M"] / 4.0, 5),
            },
        },
    }
    results["recommended_rates"] = rec

    out_path = PROBE_DIR / "exchange_rates.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print("=== Recommended Per-Model Weekly & 5h Exchange Rates (% quota / 1M tokens) ===")
    for m, r in rec.items():
        w5, ww = r["5h"], r["weekly"]
        print(
            f"  {m:10s} ({r['provider']:6s}) | "
            f"5h: in={w5['uncached_in']:6.2f} cr={w5['cache_read']:6.3f} out={w5['out']:7.2f} | "
            f"wk: in={ww['uncached_in']:6.3f} cr={ww['cache_read']:6.4f} out={ww['out']:6.2f}"
        )
    print("\nScaling checks:", results["scaling_checks"])
    print(f"Wrote {out_path.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()

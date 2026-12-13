#!/usr/bin/env python3
"""Fit pre-job token-burn proxies (with newest-20% chronological holdout),
compare bug fixes vs features at matched Touches size (tokens + H550 corrections),
and emit the 15 worst proxy misses for hand-checking.

Writes:
  - probes/H549-token-burn-proxy/analysis_summary.json
  - probes/H549-token-burn-proxy/worst_15_dossier.txt
  - probes/H549-token-burn-proxy/results.md
"""

from __future__ import annotations

import csv
import importlib.util
import itertools
import json
import math
import pathlib
import statistics
import sys
from collections import Counter, defaultdict

PROBE_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = PROBE_DIR.parent.parent


def _load_module(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


h542_extract = _load_module("h542_extract", REPO_ROOT / "probes/H542-job-quality/extract_jobs.py")


# --- Pure-Python stats helpers ---

def _ranks(vals: list[float]) -> list[float]:
    n = len(vals)
    order = sorted(range(n), key=lambda i: vals[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg_rank = 0.5 * (i + j) + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg_rank
        i = j + 1
    return ranks


def pearson(x: list[float], y: list[float]) -> float | None:
    n = len(x)
    if n < 3:
        return None
    mx = sum(x) / n
    my = sum(y) / n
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
    return pearson(_ranks(x), _ranks(y))


def solve_linear_system(A: list[list[float]], b: list[float], ridge: float = 1e-8) -> list[float] | None:
    """Solve (A + ridge*I) x = b via Gaussian elimination with partial pivoting."""
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for i in range(n):
        M[i][i] += ridge
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(M[r][col]))
        if abs(M[pivot][col]) < 1e-12:
            return None
        M[col], M[pivot] = M[pivot], M[col]
        div = M[col][col]
        for j in range(col, n + 1):
            M[col][j] /= div
        for r in range(n):
            if r != col and M[r][col] != 0.0:
                factor = M[r][col]
                for j in range(col, n + 1):
                    M[r][j] -= factor * M[col][j]
    return [M[i][n] for i in range(n)]


def fit_ols(X: list[list[float]], y: list[float]) -> list[float] | None:
    """Fit OLS with intercept (caller includes 1.0 column in X)."""
    if not X or len(X) <= len(X[0]):
        return None
    p = len(X[0])
    XtX = [[0.0] * p for _ in range(p)]
    Xty = [0.0] * p
    for row, yi in zip(X, y):
        for i in range(p):
            ri = row[i]
            Xty[i] += ri * yi
            for j in range(i, p):
                XtX[i][j] += ri * row[j]
    for i in range(p):
        for j in range(i):
            XtX[i][j] = XtX[j][i]
    return solve_linear_system(XtX, Xty)


def predict_ols(X: list[list[float]], beta: list[float]) -> list[float]:
    return [sum(r[j] * beta[j] for j in range(len(beta))) for r in X]


def r2_score(y_true: list[float], y_pred: list[float]) -> float | None:
    if len(y_true) < 2:
        return None
    my = sum(y_true) / len(y_true)
    ss_tot = sum((yi - my) ** 2 for yi in y_true)
    if ss_tot <= 1e-12:
        return None
    ss_res = sum((yi - yp) ** 2 for yi, yp in zip(y_true, y_pred))
    return 1.0 - ss_res / ss_tot


def med_factor_err(y_true: list[float], y_pred: list[float]) -> float | None:
    if not y_true:
        return None
    errs = [abs(a - b) for a, b in zip(y_true, y_pred)]
    return 10.0 ** statistics.median(errs)


def chrono_split(rows: list[dict], holdout_frac: float = 0.2) -> tuple[list[dict], list[dict]]:
    ordered = sorted(rows, key=lambda r: (r.get("merged") or "", r.get("job_num") or 0))
    n_test = max(1, int(round(len(ordered) * holdout_frac)))
    n_train = len(ordered) - n_test
    return ordered[:n_train], ordered[n_train:]


# --- Feature definitions ---

CANDIDATE_PROXIES = [
    ("touches_code_files", lambda r: float(r["touches_code_files"])),
    ("log1p_touches_code_files", lambda r: math.log1p(r["touches_code_files"])),
    ("touches_total_files", lambda r: float(r["touches_total_files"])),
    ("log1p_touches_total_files", lambda r: math.log1p(r["touches_total_files"])),
    ("touches_lines", lambda r: float(r["touches_lines"])),
    ("log1p_touches_lines", lambda r: math.log1p(r["touches_lines"])),
    ("touches_code_lines", lambda r: float(r["touches_code_lines"])),
    ("log1p_touches_code_lines", lambda r: math.log1p(r["touches_code_lines"])),
    ("touches_functions", lambda r: float(r["touches_functions"])),
    ("log1p_touches_functions", lambda r: math.log1p(r["touches_functions"])),
    ("callers_of_touched_funcs", lambda r: float(r["callers_of_touched_funcs"])),
    ("log1p_callers_of_touched_funcs", lambda r: math.log1p(r["callers_of_touched_funcs"])),
    ("touches_file_dependents", lambda r: float(r["touches_file_dependents"])),
    ("log1p_touches_file_dependents", lambda r: math.log1p(r["touches_file_dependents"])),
    ("folder_guides_lines", lambda r: float(r["folder_guides_lines"])),
    ("brief_words", lambda r: float(r["brief_words"])),
    ("log1p_brief_words", lambda r: math.log1p(r["brief_words"])),
    ("reading_path_words", lambda r: float(r["reading_path_words"])),
    ("log1p_reading_path_words", lambda r: math.log1p(r["reading_path_words"])),
    ("reading_path_items", lambda r: float(r["reading_path_items"])),
    ("tests_covering_touches", lambda r: float(r["tests_covering_touches"])),
    ("log1p_tests_covering_touches", lambda r: math.log1p(r["tests_covering_touches"])),
    ("parts_crossed", lambda r: float(r["parts_crossed"])),
    ("h542_rubric", lambda r: float(r["h542_rubric"])),
    ("names_reproducer", lambda r: float(r["names_reproducer"])),
    ("is_bug", lambda r: 1.0 if r["kind_norm"] == "bug" else 0.0),
    ("is_feature", lambda r: 1.0 if r["kind_norm"] == "feature" else 0.0),
    ("is_investigation", lambda r: 1.0 if r["kind_norm"] == "investigation" else 0.0),
    ("is_tooling", lambda r: 1.0 if r["kind_norm"] == "tooling" else 0.0),
    ("size_for_num", lambda r: float(r["size_for_num"]) if r["size_for_num"] is not None else None),
]

PROXY_FN = dict(CANDIDATE_PROXIES)

# Distinct base features for multi-feature search (avoid picking both raw and log1p of same var)
MULTI_POOL = [
    "log1p_touches_code_files",
    "log1p_touches_total_files",
    "log1p_touches_lines",
    "log1p_touches_code_lines",
    "log1p_touches_functions",
    "log1p_callers_of_touched_funcs",
    "log1p_touches_file_dependents",
    "folder_guides_lines",
    "log1p_brief_words",
    "log1p_reading_path_words",
    "log1p_tests_covering_touches",
    "parts_crossed",
    "h542_rubric",
    "names_reproducer",
    "is_bug",
    "is_feature",
    "is_investigation",
    "is_tooling",
]


def build_design(
    rows: list[dict],
    feat_names: list[str],
    model_levels: list[str] | None = None,
) -> tuple[list[list[float]], list[float], list[dict]]:
    X, y, kept = [], [], []
    for r in rows:
        vals = [PROXY_FN[f](r) for f in feat_names]
        if any(v is None for v in vals):
            continue
        row_x = [1.0] + vals
        if model_levels is not None:
            for ml in model_levels[1:]:
                row_x.append(1.0 if r["model"] == ml else 0.0)
        X.append(row_x)
        y.append(math.log10(r["tokens_total"]))
        kept.append(r)
    return X, y, kept


def eval_feature_set(
    train_rows: list[dict],
    test_rows: list[dict],
    feat_names: list[str],
    model_levels: list[str] | None = None,
) -> dict | None:
    X_tr, y_tr, _ = build_design(train_rows, feat_names, model_levels)
    X_te, y_te, _ = build_design(test_rows, feat_names, model_levels)
    if len(X_tr) < len(X_tr[0]) + 3 or len(X_te) < 3:
        return None
    beta = fit_ols(X_tr, y_tr)
    if beta is None:
        return None
    p_tr = predict_ols(X_tr, beta)
    p_te = predict_ols(X_te, beta)
    return {
        "features": feat_names,
        "n_train": len(y_tr),
        "n_test": len(y_te),
        "train_r2": r2_score(y_tr, p_tr),
        "test_r2": r2_score(y_te, p_te),
        "train_rho": spearman(p_tr, y_tr),
        "test_rho": spearman(p_te, y_te),
        "test_med_factor": med_factor_err(y_te, p_te),
        "beta": beta,
    }


def evaluate_stratum(
    name: str,
    rows: list[dict],
    include_model: bool = False,
    include_size_for: bool = True,
) -> dict:
    train_rows, test_rows = chrono_split(rows, 0.2)
    model_levels = None
    if include_model:
        counts = Counter(r["model"] for r in train_rows)
        model_levels = [m for m, c in counts.most_common() if c >= 3]

    # Model-only baseline if pooled
    baseline = None
    if include_model:
        baseline = eval_feature_set(train_rows, test_rows, [], model_levels)

    singles = []
    for fname, fn in CANDIDATE_PROXIES:
        if fname == "size_for_num" and not include_size_for:
            continue
        res = eval_feature_set(train_rows, test_rows, [fname], model_levels)
        if res is None:
            continue
        # Also raw rank correlation of the proxy itself on train and test
        tr_vals = [(fn(r), r["tokens_total"]) for r in train_rows if fn(r) is not None]
        te_vals = [(fn(r), r["tokens_total"]) for r in test_rows if fn(r) is not None]
        res["raw_train_rho"] = spearman([a for a, _ in tr_vals], [b for _, b in tr_vals])
        res["raw_test_rho"] = spearman([a for a, _ in te_vals], [b for _, b in te_vals])
        singles.append(res)

    singles.sort(key=lambda d: (d["train_r2"] if d["train_r2"] is not None else -999), reverse=True)

    # Best 2 and best 3 selected strictly by TRAIN R^2 (no peeking at holdout!)
    pool = MULTI_POOL + (["size_for_num"] if include_size_for and all(r["size_for_num"] is not None for r in rows) else [])
    best2 = None
    for comb in itertools.combinations(pool, 2):
        # skip redundant pairs of touches_files or touches_lines
        if {"log1p_touches_code_files", "log1p_touches_total_files"}.issubset(comb):
            continue
        if {"log1p_touches_lines", "log1p_touches_code_lines"}.issubset(comb):
            continue
        res = eval_feature_set(train_rows, test_rows, list(comb), model_levels)
        if res and res["train_r2"] is not None:
            if best2 is None or res["train_r2"] > best2["train_r2"]:
                best2 = res

    best3 = None
    if len(train_rows) >= 25:
        # Take top 10 singles from pool for 3-feature search to stay fast & avoid overfitting
        ranked_pool = [s["features"][0] for s in singles if s["features"][0] in pool][:10]
        for comb in itertools.combinations(ranked_pool, 3):
            if {"log1p_touches_code_files", "log1p_touches_total_files"}.issubset(comb):
                continue
            if {"log1p_touches_lines", "log1p_touches_code_lines"}.issubset(comb):
                continue
            res = eval_feature_set(train_rows, test_rows, list(comb), model_levels)
            if res and res["train_r2"] is not None:
                if best3 is None or res["train_r2"] > best3["train_r2"]:
                    best3 = res

    return {
        "name": name,
        "n_total": len(rows),
        "n_train": len(train_rows),
        "n_test": len(test_rows),
        "model_levels": model_levels,
        "baseline_model_only": baseline,
        "singles": singles,
        "best2": best2,
        "best3": best3,
    }


def analyze_bug_vs_feature(dataset: list[dict]) -> dict:
    """Compare bug fixes vs features (and other kinds) at matched Touches size:
    both tokens and 14-day corrections (from H550 pairs.csv).
    """
    usable = [r for r in dataset if r["usable"]]

    # Load H542 per_job_quality.csv for the H200+ code-job denominator & app_lines_added
    h542_by_job = {}
    h542_csv = REPO_ROOT / "probes/H542-job-quality/per_job_quality.csv"
    if h542_csv.exists():
        with h542_csv.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                h542_by_job[row["job"]] = row

    # Load H550 pairs.csv
    pairs_by_source: dict[str, list[dict]] = defaultdict(list)
    pairs_csv = REPO_ROOT / "probes/H550-correction-causes/pairs.csv"
    with pairs_csv.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            pairs_by_source[row["source_job"]].append(row)

    def size_bucket(n_code: int) -> str:
        if n_code == 0:
            return "0_noncode"
        if n_code == 1:
            return "1_file"
        if n_code <= 3:
            return "2-3_files"
        return "4+_files"

    # 1) Token comparison by kind and Touches code-file bucket
    tok_by_kind = defaultdict(list)
    tok_by_kind_bucket = defaultdict(list)
    for r in usable:
        k = r["kind_norm"]
        b = size_bucket(r["touches_code_files"])
        tok_by_kind[k].append(r)
        tok_by_kind_bucket[(k, b)].append(r)

    kind_summary = {}
    for k, rows in sorted(tok_by_kind.items()):
        tot = [r["tokens_total"] for r in rows]
        out = [r["tokens_out"] for r in rows]
        turns = [r["turns"] for r in rows if r["turns"] is not None]
        kind_summary[k] = {
            "n": len(rows),
            "med_touches_code": statistics.median([r["touches_code_files"] for r in rows]),
            "med_touches_lines": statistics.median([r["touches_lines"] for r in rows]),
            "med_tokens_total": statistics.median(tot),
            "mean_tokens_total": sum(tot) / len(tot),
            "med_tokens_out": statistics.median(out),
            "med_turns": statistics.median(turns) if turns else None,
        }

    matched_tokens = {}
    for b in ("1_file", "2-3_files", "4+_files"):
        matched_tokens[b] = {}
        for k in ("bug", "feature", "refactor", "tooling", "investigation", "test_fix"):
            rows = tok_by_kind_bucket.get((k, b), [])
            if not rows:
                continue
            tot = [r["tokens_total"] for r in rows]
            turns = [r["turns"] for r in rows if r["turns"] is not None]
            matched_tokens[b][k] = {
                "n": len(rows),
                "med_tokens": statistics.median(tot),
                "mean_tokens": sum(tot) / len(tot),
                "med_turns": statistics.median(turns) if turns else None,
                "med_touches_lines": statistics.median([r["touches_lines"] for r in rows]),
            }

    # Regression-adjusted bug vs feature token ratio (controlling for model + log1p(touches_code_files) + log1p(touches_lines))
    bf_rows = [r for r in usable if r["kind_norm"] in ("bug", "feature") and r["touches_code_files"] >= 1]
    model_counts = Counter(r["model"] for r in bf_rows)
    m_levels = [m for m, c in model_counts.most_common() if c >= 3]
    bf_rows = [r for r in bf_rows if r["model"] in m_levels]
    X_bf, y_bf = [], []
    for r in bf_rows:
        row_x = [
            1.0,
            1.0 if r["kind_norm"] == "bug" else 0.0,
            math.log1p(r["touches_code_files"]),
            math.log1p(r["touches_lines"]),
        ]
        for ml in m_levels[1:]:
            row_x.append(1.0 if r["model"] == ml else 0.0)
        X_bf.append(row_x)
        y_bf.append(math.log10(r["tokens_total"]))
    beta_bf = fit_ols(X_bf, y_bf)
    bug_vs_feat_mult = 10.0 ** beta_bf[1] if beta_bf else None

    # 2) 14-day corrections (H550 re-read causes) by kind and matched Touches size
    # Denominator: jobs in H542's blame-measured code cohort (app_lines_added > 0)
    ds_by_job = {r["job"]: r for r in dataset}
    corr_rows = []
    for jid, hrow in h542_by_job.items():
        app_added = int(hrow.get("app_lines_added") or 0)
        if app_added <= 0:
            continue
        r = ds_by_job.get(jid)
        if not r:
            continue
        pairs = pairs_by_source.get(jid, [])
        n_coder = sum(1 for p in pairs if p["cause"] == "coder")
        n_brief = sum(1 for p in pairs if p["cause"] == "brief")
        n_william = sum(1 for p in pairs if p["cause"] == "william")
        n_counted = n_coder + n_brief + n_william
        n_inherited_nearby = sum(1 for p in pairs if p["cause"] in ("inherited", "nearby"))
        corr_rows.append({
            "job": jid,
            "kind_norm": r["kind_norm"],
            "bucket": size_bucket(r["touches_code_files"]),
            "touches_code_files": r["touches_code_files"],
            "app_lines_added": app_added,
            "coder": n_coder,
            "brief": n_brief,
            "william": n_william,
            "counted": n_counted,
            "inherited_nearby": n_inherited_nearby,
            "has_coder_brief": int(n_coder + n_brief > 0),
            "has_counted": int(n_counted > 0),
            "pairs": pairs,
        })

    def agg_corr(sub: list[dict]) -> dict:
        n = len(sub)
        lines = sum(x["app_lines_added"] for x in sub)
        coder = sum(x["coder"] for x in sub)
        brief = sum(x["brief"] for x in sub)
        william = sum(x["william"] for x in sub)
        counted = sum(x["counted"] for x in sub)
        jobs_cb = sum(x["has_coder_brief"] for x in sub)
        jobs_cnt = sum(x["has_counted"] for x in sub)
        return {
            "n_jobs": n,
            "app_lines_added": lines,
            "coder": coder,
            "brief": brief,
            "william": william,
            "counted": counted,
            "jobs_with_coder_brief": jobs_cb,
            "jobs_with_counted": jobs_cnt,
            "coder_brief_per_job": (coder + brief) / n if n else 0.0,
            "counted_per_job": counted / n if n else 0.0,
            "coder_brief_per_1kL": 1000.0 * (coder + brief) / lines if lines else 0.0,
            "counted_per_1kL": 1000.0 * counted / lines if lines else 0.0,
        }

    corr_by_kind = {}
    for k in sorted({x["kind_norm"] for x in corr_rows}):
        corr_by_kind[k] = agg_corr([x for x in corr_rows if x["kind_norm"] == k])

    corr_matched = {}
    for b in ("1_file", "2-3_files", "4+_files"):
        corr_matched[b] = {}
        for k in ("bug", "feature", "refactor", "tooling"):
            sub = [x for x in corr_rows if x["bucket"] == b and x["kind_norm"] == k]
            if sub:
                corr_matched[b][k] = agg_corr(sub)

    # List all bug-fix jobs that had a counted H550 correction (later fix to the fix's lines)
    bug_fix_corrections = [
        {
            "job": x["job"],
            "touches_code_files": x["touches_code_files"],
            "app_lines_added": x["app_lines_added"],
            "pairs": [
                {
                    "later_job": p["later_job"],
                    "cause": p["cause"],
                    "severity": p["severity"],
                    "evidence": p["evidence"],
                }
                for p in x["pairs"]
                if p["cause"] in ("coder", "brief", "william")
            ],
        }
        for x in corr_rows
        if x["kind_norm"] == "bug" and x["counted"] > 0
    ]

    return {
        "kind_summary": kind_summary,
        "matched_tokens": matched_tokens,
        "regression_bug_vs_feature_mult": bug_vs_feat_mult,
        "regression_n": len(bf_rows),
        "corr_by_kind": corr_by_kind,
        "corr_matched": corr_matched,
        "bug_fix_corrections": bug_fix_corrections,
    }


def main():
    dataset = json.loads((PROBE_DIR / "job_dataset.json").read_text(encoding="utf-8"))
    usable = [r for r in dataset if r["usable"]]

    # 1) Pooled with model as factor (all usable jobs)
    pooled_with_model = evaluate_stratum("pooled_with_model", usable, include_model=True, include_size_for=False)
    pooled_no_model = evaluate_stratum("pooled_no_model", usable, include_model=False, include_size_for=False)

    # Also pooled on post-P89 jobs (where For: size is defined)
    post_p89 = [r for r in usable if r["size_for"] != "pre-P89"]
    pooled_post_p89_model = evaluate_stratum("pooled_post_p89_with_model", post_p89, include_model=True, include_size_for=True)
    pooled_post_p89_nomodel = evaluate_stratum("pooled_post_p89_no_model", post_p89, include_model=False, include_size_for=True)

    # 2) Per size class (small, medium, large) — both with model and without model
    by_size = {}
    for sz in ("small", "medium", "large"):
        sub = [r for r in usable if r["size_for"] == sz]
        by_size[sz] = {
            "with_model": evaluate_stratum(f"size_{sz}_with_model", sub, include_model=True, include_size_for=False),
            "no_model": evaluate_stratum(f"size_{sz}_no_model", sub, include_model=False, include_size_for=False),
        }

    # 3) Per model (models with >= 20 usable jobs)
    by_model = {}
    for m in ("hydrogen", "sonnet", "sol", "opus", "neon"):
        sub = [r for r in usable if r["model"] == m]
        by_model[m] = evaluate_stratum(f"model_{m}", sub, include_model=False, include_size_for=False)
        # Also post-P89 subset for size_for comparison within model
        sub_p89 = [r for r in sub if r["size_for"] != "pre-P89"]
        if len(sub_p89) >= 12:
            by_model[m]["post_p89_size_for"] = eval_feature_set(*chrono_split(sub_p89, 0.2), ["size_for_num"])

    # 4) Bug vs feature analysis
    bf = analyze_bug_vs_feature(dataset)

    # 5) Recommended clean proxy (no brief_words overfit) & 15 worst misses for hand check
    train_all, test_all = chrono_split(usable, 0.2)
    test_jids = {r["job"] for r in test_all}
    clean_feats = ["log1p_touches_total_files", "h542_rubric"]
    recommended_with_model = eval_feature_set(train_all, test_all, clean_feats, pooled_with_model["model_levels"])
    recommended_no_model = eval_feature_set(train_all, test_all, clean_feats, None)

    best_model_spec = recommended_with_model
    X_all, y_all, kept_all = build_design(usable, best_model_spec["features"], pooled_with_model["model_levels"])
    preds_all = predict_ols(X_all, best_model_spec["beta"])

    residuals = []
    for r, yi, pi in zip(kept_all, y_all, preds_all):
        err = yi - pi
        residuals.append({
            "job": r["job"],
            "split": "holdout" if r["job"] in test_jids else "train",
            "title": r["title"],
            "model": r["model"],
            "size_for": r["size_for"],
            "kind_norm": r["kind_norm"],
            "actual_tokens": r["tokens_total"],
            "predicted_tokens": int(round(10.0 ** pi)),
            "ratio": (10.0 ** err),
            "abs_log10_err": abs(err),
            "turns": r["turns"],
            "sessions_total": r["sessions_total"],
            "post_attempts": r["post_attempts"],
            "post_returns": r["post_returns"],
            "post_questions": r["post_questions"],
            "touches_code_files": r["touches_code_files"],
            "touches_lines": r["touches_lines"],
            "brief_words": r["brief_words"],
            "post_lines_changed": r["post_lines_changed"],
            "post_files_changed": r["post_files_changed"],
            "touches_list": r["touches_list"],
        })
    residuals.sort(key=lambda d: d["abs_log10_err"], reverse=True)
    worst_15 = residuals[:15]

    # Write worst_15_dossier.txt with full brief & response for hand-checking
    handoffs = h542_extract.parse_handoffs()
    dossier_lines = [
        f"Best pooled+model proxy features: {best_model_spec['features']}",
        f"Train R^2={best_model_spec['train_r2']:.3f}, Holdout R^2={best_model_spec['test_r2']:.3f}, Holdout rho={best_model_spec['test_rho']:.3f}",
        "=" * 80,
    ]
    for rank, w in enumerate(worst_15, 1):
        ho = handoffs.get(w["job"], {})
        dossier_lines.append(
            f"\n#{rank} {w['job']} [{w['split']}] — {w['title']}\n"
            f"  model={w['model']} size_for={w['size_for']} kind={w['kind_norm']}\n"
            f"  actual={w['actual_tokens']:,} pred={w['predicted_tokens']:,} ratio={w['ratio']:.2f}x (|log10 err|={w['abs_log10_err']:.3f})\n"
            f"  turns={w['turns']} sessions={w['sessions_total']} attempts={w['post_attempts']} returns={w['post_returns']} questions={w['post_questions']}\n"
            f"  touches_code={w['touches_code_files']} touches_lines={w['touches_lines']} brief_words={w['brief_words']} post_lines={w['post_lines_changed']} post_files={w['post_files_changed']}\n"
            f"  touches={w['touches_list']}\n"
            f"  --- BRIEF (first 600 chars) ---\n{ho.get('brief_text', '')[:600]}\n"
            f"  --- RESPONSE (first 600 chars) ---\n{ho.get('response_text', '')[:600]}\n"
            + "-" * 80
        )
    (PROBE_DIR / "worst_15_dossier.txt").write_text("\n".join(dossier_lines), encoding="utf-8")

    summary = {
        "pooled_with_model": pooled_with_model,
        "pooled_no_model": pooled_no_model,
        "pooled_post_p89_with_model": pooled_post_p89_model,
        "pooled_post_p89_no_model": pooled_post_p89_nomodel,
        "recommended_with_model": recommended_with_model,
        "recommended_no_model": recommended_no_model,
        "by_size": by_size,
        "by_model": by_model,
        "bug_vs_feature": bf,
        "worst_15": worst_15,
    }
    (PROBE_DIR / "analysis_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Print crisp console summary
    def fmt(x):
        return f"{x:+.3f}" if x is not None else "  N/A"

    print("=== POOLED WITH MODEL FACTOR (n=%d, train=%d, holdout=%d) ===" % (
        pooled_with_model["n_total"], pooled_with_model["n_train"], pooled_with_model["n_test"]))
    b0 = pooled_with_model["baseline_model_only"]
    print(f"  Model-only baseline : train_R2={fmt(b0['train_r2'])} test_R2={fmt(b0['test_r2'])} test_rho={fmt(b0['test_rho'])} med_err={b0['test_med_factor']:.2f}x")
    print("  Top 10 single proxies (+model):")
    for s in pooled_with_model["singles"][:10]:
        print(f"    {s['features'][0]:32s} train_R2={fmt(s['train_r2'])} test_R2={fmt(s['test_r2'])} raw_tr_rho={fmt(s['raw_train_rho'])} raw_te_rho={fmt(s['raw_test_rho'])} med_err={s['test_med_factor']:.2f}x")
    for label, obj in [("Best 2 (+model)", pooled_with_model["best2"]), ("Best 3 (+model)", pooled_with_model["best3"])]:
        if obj:
            print(f"  {label:18s}: {obj['features']} -> train_R2={fmt(obj['train_r2'])} test_R2={fmt(obj['test_r2'])} test_rho={fmt(obj['test_rho'])} med_err={obj['test_med_factor']:.2f}x")

    print("\n=== POOLED NO MODEL (pure brief proxy, post-P89 n=%d) ===" % pooled_post_p89_nomodel["n_total"])
    for s in pooled_post_p89_nomodel["singles"][:8]:
        print(f"    {s['features'][0]:32s} train_R2={fmt(s['train_r2'])} test_R2={fmt(s['test_r2'])} raw_te_rho={fmt(s['raw_test_rho'])} med_err={s['test_med_factor']:.2f}x")
    for label, obj in [("Best 2 (no model)", pooled_post_p89_nomodel["best2"]), ("Best 3 (no model)", pooled_post_p89_nomodel["best3"])]:
        if obj:
            print(f"  {label:18s}: {obj['features']} -> train_R2={fmt(obj['train_r2'])} test_R2={fmt(obj['test_r2'])} test_rho={fmt(obj['test_rho'])} med_err={obj['test_med_factor']:.2f}x")

    print("\n=== PER SIZE CLASS (with model factor) ===")
    for sz in ("small", "medium", "large"):
        d = by_size[sz]["with_model"]
        b0 = d["baseline_model_only"]
        top1 = d["singles"][0] if d["singles"] else None
        b2 = d["best2"]
        print(f"  {sz:6s} (n={d['n_total']:2d}, te={d['n_test']:2d}): model_only te_R2={fmt(b0['test_r2'] if b0 else None)}")
        if top1:
            print(f"    top1 {top1['features'][0]:28s} tr_R2={fmt(top1['train_r2'])} te_R2={fmt(top1['test_r2'])} raw_te_rho={fmt(top1['raw_test_rho'])}")
        if b2:
            print(f"    best2 {str(b2['features']):45s} tr_R2={fmt(b2['train_r2'])} te_R2={fmt(b2['test_r2'])} te_rho={fmt(b2['test_rho'])}")

    print("\n=== PER MODEL (single & best2) ===")
    for m in ("hydrogen", "sonnet", "sol", "opus", "neon"):
        d = by_model[m]
        top1 = d["singles"][0] if d["singles"] else None
        b2 = d["best2"]
        print(f"  {m:10s} (n={d['n_total']:3d}, te={d['n_test']:2d}):")
        if top1:
            print(f"    top1 {top1['features'][0]:28s} tr_R2={fmt(top1['train_r2'])} te_R2={fmt(top1['test_r2'])} raw_te_rho={fmt(top1['raw_test_rho'])}")
        if b2:
            print(f"    best2 {str(b2['features']):45s} tr_R2={fmt(b2['train_r2'])} te_R2={fmt(b2['test_r2'])} te_rho={fmt(b2['test_rho'])}")

    print("\n=== BUG VS FEATURE (matched Touches size) ===")
    print(f"  Regression-adjusted bug/feature token ratio (n={bf['regression_n']}): {bf['regression_bug_vs_feature_mult']:.2f}x")
    for b, kd in bf["matched_tokens"].items():
        bug = kd.get("bug")
        feat = kd.get("feature")
        if bug and feat:
            print(f"  Tokens {b:9s}: bug n={bug['n']:2d} med={bug['med_tokens']/1e6:.2f}M vs feature n={feat['n']:2d} med={feat['med_tokens']/1e6:.2f}M (ratio={bug['med_tokens']/feat['med_tokens']:.2f}x)")
    for b, kd in bf["corr_matched"].items():
        bug = kd.get("bug")
        feat = kd.get("feature")
        if bug and feat:
            print(f"  H550 corr {b:9s}: bug n={bug['n_jobs']:2d} c+b={bug['coder']+bug['brief']} ({bug['coder_brief_per_1kL']:.2f}/1kL) cnt={bug['counted']} ({bug['counted_per_1kL']:.2f}/1kL) | feat n={feat['n_jobs']:2d} c+b={feat['coder']+feat['brief']} ({feat['coder_brief_per_1kL']:.2f}/1kL) cnt={feat['counted']} ({feat['counted_per_1kL']:.2f}/1kL)")

    print("\n=== WORST 15 MISSES ===")
    for i, w in enumerate(worst_15, 1):
        print(f"  {i:2d}. {w['job']} [{w['split']:7s}] {w['model']:8s} {w['size_for']:7s} {w['kind_norm']:13s} act={w['actual_tokens']/1e6:5.2f}M pred={w['predicted_tokens']/1e6:5.2f}M ({w['ratio']:5.2f}x) — {w['title'][:55]}")


if __name__ == "__main__":
    main()

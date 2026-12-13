#!/usr/bin/env python3
"""Extract pre-job candidate proxies for all merged jobs and join with token counts.

Reuses probes/H542-job-quality/extract_jobs.py (read-only import) and tools/dependency_map.py.
Writes:
  - probes/H549-token-burn-proxy/job_dataset.json
  - probes/H549-token-burn-proxy/job_dataset.csv
"""

from __future__ import annotations

import ast
import csv
import importlib.util
import json
import os
import pathlib
import re
import subprocess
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
dep_map = _load_module("dependency_map", REPO_ROOT / "tools/dependency_map.py")

GD_FUNC_RE = re.compile(r"^\s*(?:static\s+)?func\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", re.M)
PY_FUNC_RE = re.compile(r"^\s*(?:async\s+)?def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", re.M)
SH_FUNC_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*\(\s*\)\s*\{", re.M)

GEOM_RE = re.compile(
    r"(inference|plane_fit|fillet|push|loft|profiles|rotate|mirror|hole|move_tool|chamfer|arc|curve)",
    re.I,
)
UNDO_DOC_RE = re.compile(r"(document\.gd|history|replay|session\.py|undo)", re.I)

REPRODUCER_RE = re.compile(
    r"(\breproduc\w*\b|\.FCStd\b|\bfeedback bundle\b|\bbundle\b|\btraceback\b|\bsegfault\b|\bcrash(?:es|ed|ing)?\b|\bprobes/H\d+|\bsteps to\b|\bfails with\b|\brepro\b|\bWilliam'?s\s+(?:model|file|wall mount|bookcase|bundle)\b)",
    re.I,
)

BACKTICK_ID_RE = re.compile(r"`([A-Za-z_][A-Za-z0-9_]*(?::[A-Za-z_][A-Za-z0-9_]+)?(?:\(\))?)`")
FILE_FUNC_RE = re.compile(r"([A-Za-z0-9_./-]+\.(?:py|gd)):([A-Za-z_][A-Za-z0-9_]*)")


def normalize_size_for(for_raw: str) -> tuple[str, int | None]:
    s = (for_raw or "").strip().lower()
    if "small" in s:
        return "small", 1
    if "medium" in s:
        return "medium", 2
    if "large" in s:
        return "large", 3
    return "pre-P89", None


def normalize_kind(kind_raw: str | None, brief_kind: str | None, title: str) -> str:
    raw = (kind_raw or brief_kind or "").strip().lower()
    t = (title or "").strip().lower()
    if any(k in raw for k in ("investigation", "research", "probe", "measure", "trial", "digest", "audit")):
        return "investigation"
    if any(k in raw for k in ("test",)):
        return "test_fix"
    if any(k in raw for k in ("bug", "fix")):
        return "bug"
    if any(k in raw for k in ("tooling", "tools", "build", "process")):
        return "tooling"
    if any(k in raw for k in ("refactor", "cleanup", "tidy")):
        return "refactor"
    if any(k in raw for k in ("docs", "transcription", "design")):
        return "docs"
    if any(k in raw for k in ("feature", "behaviour", "behavior", "performance", "ui", "ux")):
        return "feature"
    # Fallback to title cues when Kind: was absent (older briefs)
    if re.search(r"\b(probe|investigat|measure|audit|digest|survey)\b", t):
        return "investigation"
    if re.search(r"\b(fix|bug|crash|broken|wrong|missing|vanish|reject|fail|stuck|leak)\b", t):
        if re.search(r"\b(test|suite|gate|flake|flaky)\b", t):
            return "test_fix"
        return "bug"
    if re.search(r"\b(test|suite|coverage)\b", t):
        return "test_fix"
    if re.search(r"\b(tool|board|hopper|job\.py|integrator|script|hook|metric|usage|bakeoff)\b", t):
        return "tooling"
    if re.search(r"\b(refactor|extract|split|clean|dedup|rename|simplify)\b", t):
        return "refactor"
    if re.search(r"\b(doc|readme|guide|proposal|decision|ruling)\b", t):
        return "docs"
    return "feature"


def parse_reading_path(brief_text: str) -> tuple[int, int, int]:
    """Return (has_reading_path, reading_path_words, reading_path_items)."""
    m = re.search(
        r"^(?:Reading path|Read first|Read)\s*:\s*(.+?)(?=\n(?:[A-Z][A-Za-z _-]+:|### )|\n\n|\Z)",
        brief_text,
        re.M | re.S | re.I,
    )
    if not m:
        return 0, 0, 0
    body = m.group(1).strip()
    words = len(body.split())
    # Count distinct path-like tokens (e.g. worker/foo.py, viewport/bar.gd, docs/baz.md)
    paths = set(re.findall(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+\.[A-Za-z0-9]+", body))
    if not paths:
        # Count comma/arrow/bullet-separated items
        items = [x.strip() for x in re.split(r"[,\n;→>-]+", body) if x.strip()]
        return 1, words, len(items)
    return 1, words, len(paths)


def batch_git_file_contents(specs: list[str]) -> dict[str, str | None]:
    """Read many <rev>:<path> blobs in one git cat-file --batch call."""
    if not specs:
        return {}
    unique = list(dict.fromkeys(specs))
    proc = subprocess.Popen(
        ["git", "cat-file", "--batch"],
        cwd=REPO_ROOT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    inp = ("\n".join(unique) + "\n").encode("utf-8")
    out, _ = proc.communicate(inp)

    result: dict[str, str | None] = {}
    pos = 0
    n = len(out)
    for spec in unique:
        nl = out.find(b"\n", pos)
        if nl == -1:
            result[spec] = None
            break
        header = out[pos:nl].decode("utf-8", errors="replace")
        pos = nl + 1
        if header.endswith(" missing") or " blob " not in header:
            result[spec] = None
            continue
        parts = header.split()
        size = int(parts[-1])
        blob = out[pos : pos + size]
        pos += size + 1  # trailing newline
        result[spec] = blob.decode("utf-8", errors="replace")
    return result


def count_lines_and_funcs(path: str, text: str | None) -> tuple[int, list[str]]:
    if not text:
        return 0, []
    lines = text.count("\n") + (0 if text.endswith("\n") else 1)
    if path.endswith(".py"):
        try:
            tree = ast.parse(text)
            funcs = [
                node.name
                for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            ]
            return lines, funcs
        except SyntaxError:
            return lines, PY_FUNC_RE.findall(text)
    if path.endswith(".gd"):
        return lines, GD_FUNC_RE.findall(text)
    if path.endswith(".sh"):
        return lines, SH_FUNC_RE.findall(text)
    return lines, []


def load_folder_guide_sizes() -> dict[str, tuple[int, int]]:
    guides = {
        "worker": REPO_ROOT / "worker/CLAUDE.md",
        "viewport": REPO_ROOT / "viewport/CLAUDE.md",
        "viewport/tools": REPO_ROOT / "viewport/tools/CLAUDE.md",
        "tools": REPO_ROOT / "tools/README.md",
    }
    sizes = {}
    for k, p in guides.items():
        if p.is_file():
            txt = p.read_text(encoding="utf-8", errors="replace")
            sizes[k] = (len(txt.splitlines()), len(txt.encode("utf-8")))
        else:
            sizes[k] = (0, 0)
    return sizes


def folder_guides_for_touches(touches: list[str], guide_sizes: dict[str, tuple[int, int]]) -> tuple[int, int]:
    needed = set()
    for p in touches:
        if p.startswith("worker/"):
            needed.add("worker")
        elif p.startswith("viewport/tools/"):
            needed.add("viewport")
            needed.add("viewport/tools")
        elif p.startswith("viewport/"):
            needed.add("viewport")
        elif p.startswith("tools/"):
            needed.add("tools")
    lines = sum(guide_sizes[k][0] for k in needed)
    nbytes = sum(guide_sizes[k][1] for k in needed)
    return lines, nbytes


def load_test_coverage_map() -> dict[str, set[str]]:
    """Map source file -> set of test files covering it in tests/test_coverage.json."""
    tc_path = REPO_ROOT / "tests/test_coverage.json"
    if not tc_path.exists():
        return {}
    tc = json.loads(tc_path.read_text(encoding="utf-8"))
    by_src: dict[str, set[str]] = defaultdict(set)
    for entry in tc.get("files", []):
        tfile = entry.get("file")
        if not tfile:
            continue
        for fn in entry.get("functions", []):
            if ":" in fn:
                src = fn.split(":", 1)[0]
                by_src[src].add(tfile)
    return by_src


def build_file_dependents_map() -> dict[str, set[str]]:
    """Count how many code files depend on each file using tools/dependency_map.py."""
    _files, _deps, used_by = dep_map.build_dependency_graph(REPO_ROOT)
    return used_by


def h542_rubric_score(touches: list[str]) -> tuple[int, int, int, int, int]:
    """Compute H542's exact 0-5 pre-job complexity rubric from Touches:."""
    code_files = [p for p in touches if h542_extract.is_app_code(p)]
    n_code = len(code_files)
    parts = set()
    for p in code_files:
        if p.startswith("worker/"):
            parts.add("worker")
        elif p.startswith("viewport/"):
            parts.add("viewport")
        elif p.startswith("tools/"):
            parts.add("tools")
    parts_crossed = len(parts)
    touches_freecad = int(any(p.startswith("worker/") for p in code_files))
    touches_undo = int(any(UNDO_DOC_RE.search(p) for p in code_files))
    touches_geom = int(any(GEOM_RE.search(p) for p in code_files))

    score = 0
    if n_code >= 4:
        score += 2
    elif n_code >= 2:
        score += 1
    if parts_crossed >= 2:
        score += 1
    if touches_freecad or touches_undo:
        score += 1
    if touches_geom:
        score += 1
    return score, n_code, parts_crossed, int(touches_freecad or touches_undo), touches_geom


def extract_features() -> list[dict]:
    jobs_rows = [
        json.loads(l)
        for l in (REPO_ROOT / "docs/metrics/jobs.jsonl").read_text(encoding="utf-8").splitlines()
        if l.strip()
    ]
    tok_data = json.loads((PROBE_DIR / "tokens_per_job.json").read_text(encoding="utf-8"))
    tok_by_job = {j["job"]: j for j in tok_data["jobs"]}
    handoffs = h542_extract.parse_handoffs()
    guide_sizes = load_folder_guide_sizes()
    cov_map = load_test_coverage_map()
    file_deps = build_file_dependents_map()

    # Pre-fetch all (merge^1:path) blobs in one batch call
    blob_specs = []
    job_touches: dict[str, list[str]] = {}
    for j in jobs_rows:
        jid = j["job"]
        tp = j.get("touches_predicted") or []
        # Clean wildcards/notes if any
        clean_tp = [p.strip() for p in tp if isinstance(p, str) and p.strip()]
        job_touches[jid] = clean_tp
        merge_sha = j.get("merge")
        if merge_sha:
            for p in clean_tp:
                blob_specs.append(f"{merge_sha}^1:{p}")

    blobs = batch_git_file_contents(blob_specs)

    # Cache callers lookups across jobs
    caller_cache: dict[tuple[str, str], tuple[int, int]] = {}

    def get_callers(rel_file: str, func_name: str) -> tuple[int, int]:
        key = (rel_file, func_name)
        if key in caller_cache:
            return caller_cache[key]
        try:
            _defs, resolved, _unres = dep_map.find_callers(REPO_ROOT, rel_file, func_name)
            total_c = len(resolved)
            code_c = sum(1 for (f, _ln, _line) in resolved if not dep_map.is_test_file(f))
            caller_cache[key] = (total_c, code_c)
        except (FileNotFoundError, ValueError):
            caller_cache[key] = (0, 0)
        return caller_cache[key]

    dataset = []
    for idx, j in enumerate(jobs_rows):
        jid = j["job"]
        tok = tok_by_job.get(jid, {})
        ho = handoffs.get(jid, {})
        brief_text = ho.get("brief_text", "")
        title = ho.get("title", "")
        touches = job_touches[jid]
        merge_sha = j.get("merge")

        # Lines and functions in Touches: files (measured at merge^1)
        touches_lines = 0
        touches_code_lines = 0
        touches_funcs_count = 0
        funcs_by_file: dict[str, set[str]] = {}
        for p in touches:
            txt = blobs.get(f"{merge_sha}^1:{p}") if merge_sha else None
            # If file didn't exist at merge^1, it's a new file -> 0 pre-job lines/funcs
            ln, fns = count_lines_and_funcs(p, txt)
            touches_lines += ln
            if h542_extract.is_app_code(p):
                touches_code_lines += ln
            touches_funcs_count += len(fns)
            if fns:
                funcs_by_file[p] = set(fns)

        # Find functions named in brief (pre-job) that exist in Touches: files
        named_pairs: set[tuple[str, str]] = set()
        # 1) From jobs.jsonl touches_functions['named'] (pre-job)
        tf = j.get("touches_functions") or {}
        if isinstance(tf, dict):
            for fpath, info in tf.items():
                if isinstance(info, dict):
                    for fn in info.get("named") or []:
                        named_pairs.add((fpath, fn))
        # 2) From explicit file:func mentions in brief
        for fpath, fn in FILE_FUNC_RE.findall(brief_text):
            if fpath in touches:
                named_pairs.add((fpath, fn))
        # 3) From backticked identifiers in brief matching a function defined in a Touches: file
        if funcs_by_file:
            for raw_id in BACKTICK_ID_RE.findall(brief_text):
                ident = raw_id.rstrip("()")
                if ":" in ident:
                    ident = ident.split(":", 1)[1]
                for fpath, fn_set in funcs_by_file.items():
                    if ident in fn_set:
                        named_pairs.add((fpath, ident))

        callers_total = 0
        callers_code = 0
        for fpath, fn in named_pairs:
            if fpath.endswith((".py", ".gd")) and (REPO_ROOT / fpath).is_file():
                tc, cc = get_callers(fpath, fn)
                callers_total += tc
                callers_code += cc

        # File-level dependents (importers/preloaders of Touches: files)
        dep_files = set()
        for p in touches:
            dep_files.update(file_deps.get(p, set()))
        dep_files -= set(touches)

        # Folder guides
        fg_lines, fg_bytes = folder_guides_for_touches(touches, guide_sizes)

        # Brief & reading path
        brief_words = len(brief_text.split()) if brief_text else 0
        brief_lines = len(brief_text.splitlines()) if brief_text else 0
        has_rp, rp_words, rp_items = parse_reading_path(brief_text)

        # Tests covering Touches: files (from tests/test_coverage.json)
        cov_tests = set()
        for p in touches:
            cov_tests.update(cov_map.get(p, set()))

        # Kind & reproducer
        kind_norm = normalize_kind(j.get("kind"), ho.get("kind_raw"), title)
        names_repro = int(bool(REPRODUCER_RE.search(brief_text)))

        # H542 features
        rubric, n_code, parts_crossed, touches_fc_undo, touches_geom = h542_rubric_score(touches)
        n_test = sum(1 for p in touches if h542_extract.is_test_code(p))
        size_for, size_for_num = normalize_size_for(ho.get("for_raw", ""))

        rec = {
            "seq": idx,
            "job": jid,
            "job_num": int(jid[1:]) if jid.startswith("H") and jid[1:].isdigit() else idx,
            "merged": j.get("merged"),
            "title": title,
            "agent": tok.get("agent", j.get("agent") or "unknown"),
            "model": tok.get("model", "unknown"),
            "usable": bool(tok.get("usable")),
            "drop_reason": tok.get("drop_reason"),
            "tokens_in": tok.get("tokens_in"),
            "tokens_in_uncached": tok.get("tokens_in_uncached"),
            "cached_read_tokens": tok.get("cached_read_tokens"),
            "tokens_out": tok.get("tokens_out"),
            "tokens_total": tok.get("tokens_total"),
            "turns": tok.get("turns"),
            "turns_usable": bool(tok.get("turns_usable")),
            "sessions_total": tok.get("sessions_total", 0),
            # Pre-job proxies
            "size_for": size_for,
            "size_for_num": size_for_num,
            "kind_norm": kind_norm,
            "kind_raw": j.get("kind") or ho.get("kind_raw") or "",
            "names_reproducer": names_repro,
            "touches_total_files": len(touches),
            "touches_code_files": n_code,
            "touches_test_files": n_test,
            "touches_lines": touches_lines,
            "touches_code_lines": touches_code_lines,
            "touches_functions": touches_funcs_count,
            "touches_named_funcs": len(named_pairs),
            "callers_of_touched_funcs": callers_total,
            "callers_code_of_touched_funcs": callers_code,
            "touches_file_dependents": len(dep_files),
            "folder_guides_lines": fg_lines,
            "folder_guides_bytes": fg_bytes,
            "brief_words": brief_words,
            "brief_lines": brief_lines,
            "has_reading_path": has_rp,
            "reading_path_words": rp_words,
            "reading_path_items": rp_items,
            "tests_covering_touches": len(cov_tests),
            "parts_crossed": parts_crossed,
            "touches_fc_undo": touches_fc_undo,
            "touches_geom": touches_geom,
            "h542_rubric": rubric,
            # Post-job reference (NEVER used as pre-job proxy)
            "post_lines_changed": j.get("lines"),
            "post_files_changed": j.get("files"),
            "post_attempts": j.get("attempts"),
            "post_returns": j.get("returns"),
            "post_questions": j.get("questions"),
            "touches_list": touches,
        }
        dataset.append(rec)

    (PROBE_DIR / "job_dataset.json").write_text(json.dumps(dataset, indent=2))
    csv_cols = [k for k in dataset[0].keys() if k != "touches_list"]
    with (PROBE_DIR / "job_dataset.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=csv_cols)
        w.writeheader()
        for r in dataset:
            w.writerow({k: r[k] for k in csv_cols})

    usable_n = sum(1 for r in dataset if r["usable"])
    print(f"Wrote {len(dataset)} jobs ({usable_n} usable) to job_dataset.json / .csv")
    print("Size_for breakdown (usable):", Counter(r["size_for"] for r in dataset if r["usable"]))
    print("Kind_norm breakdown (usable):", Counter(r["kind_norm"] for r in dataset if r["usable"]))
    print("Nonzero callers_of_touched_funcs (usable):", sum(1 for r in dataset if r["usable"] and r["callers_of_touched_funcs"] > 0))
    print("Nonzero tests_covering_touches (usable):", sum(1 for r in dataset if r["usable"] and r["tests_covering_touches"] > 0))
    return dataset


if __name__ == "__main__":
    extract_features()

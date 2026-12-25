#!/usr/bin/env python3
# runner: none
"""H840 (T602): Collect real bugs, measure which tests catch them, pick the Pareto-optimal merge test set,
and replay recent merges to verify before/after time and catch rate.

Subcommands:
  discover   List candidate real bugs from archive, git history, cloud reviews, and gate verdicts.
  collect    Put real bugs back, run tests to build/refresh tests/merge_test_corpus.json (supports --incremental).
  pick       Compute Pareto curves (with/without own test, holdout validation), pick set for --minutes N,
             optionally --write tests/dense_set.json.
  replay     Replay the last N app merges (default 20), comparing before vs after tests, minutes, and misses.
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
CORPUS_PATH = ROOT / "tests" / "merge_test_corpus.json"
DENSE_PATH = ROOT / "tests" / "dense_set.json"
INVENTORY_PATH = ROOT / "tests" / "test_inventory.json"
COVERAGE_PATH = ROOT / "tests" / "test_coverage.json"
SCENARIO_COST_PATH = ROOT / "tests" / "scenario_cost.json"
FC = "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"
GD = "/Applications/Godot.app/Contents/MacOS/Godot"

SAVE_UNDO_RE = re.compile(
    r"\b(save|saved|saving|re-?save|undo|redo|reopen|reopened|reopening|reload|reloaded|reloading|"
    r"journal|fcstd|restore point|keep napkin|both changed|outside edit|outside save|"
    r"freecad save|freecad's save|merge with a freecad|merge compares|merge gives|failed merge|can never merge|"
    r"corrupt|old file|data loss|work lost|autosave|recovery|save_check|project_files|"
    r"update_old_files|files\.json)\b",
    re.I,
)
SAVE_FILES = frozenset({
    "worker/session.py", "worker/export.py", "worker/journal_file.py",
    "worker/save_check.py", "worker/serve.py", "worker/restore_points.py",
    "worker/project_files.py", "worker/update_old_files.py",
})
VISUAL_ONLY_RE = re.compile(
    r"\b(colour|color|icon|label|status line|wording|cursor|hover|highlight|wave|fade|"
    r"grid|tooltip|font|padding|pill|focus|dark mode|light mode|appearance|button|bar|"
    r"preview|ghost|flicker|hatch|z-?fight|overlay|looks|motion|aesthetic|panel|scroll)\b",
    re.I,
)
BUG_RE = re.compile(
    r"\b(bug|fix|fixed|fixes|broken|crash|crashes|fail|fails|failed|lost|lose|wrong|fault|faults|"
    r"vanish|vanishes|stuck|missing|freeze|freezes|doesn't|don't|won't|can't|never|leftover|"
    r"drift|mismatch|corrupt|refuse|refused|unwanted|spurious|flicker|offset|stale|duplicate|"
    r"overlap|clip|leak|hang|hung|wipe|wiped|stray|seam|gap|re-?save)\b",
    re.I,
)
SKIP_SUBJ_RE = re.compile(
    r"(record response|record worker feedback|mark answered|godot \.uid|work list:|"
    r"record job metrics|unblock h\d|probes?:|readme|agents\.md|decision log|"
    r"models stamped|hand-?off|merge branch|sent together|update$|benchmark|probe|"
    r"share one|replace six|unify model history|use one-copy|derive restorepoint|"
    r"skip untouched|sweep-and-prune|stop writing model\.glb|update assembly placements|"
    r"recompute only|hash stored|compute drawings-only|doesn't build again|"
    r"builds the board's steps once|let each tool report|gather snaps only|"
    r"groups the boards' vertical planes once|hover finds its face without|"
    r"one properties request at a time|uses the board snapshots|keep the overlap answer|"
    r"clear out what nothing uses|keys 52 points|following pinned|step 0|step 1|step 2|"
    r"quicker saves on big models|prove a change faster|one owner for a board|"
    r"closed .native freecad properties|read the board list once|"
    r"no longer redraws the plans page|drops the tool's own key in brackets)",
    re.I,
)
CLOUD_REVIEW_HIDS = frozenset({"H833", "H834", "H837", "H838", "H842", "H817"})

# Weights: losing William's work counts most, broken geometry/actions next, visual/UI polish last.
SEVERITY_WEIGHT = {"data_loss": 4.0, "wrong_model": 2.0, "visual_ui": 1.0}


def git(cwd: Path, *args: str, check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=check)


def git_bytes(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True)


def common_git_dir(root: Path = ROOT) -> Path:
    r = git(root, "rev-parse", "--git-common-dir", check=True).stdout.strip()
    p = Path(r)
    return p if p.is_absolute() else (root / p).resolve()


def comitatus_dir() -> Path | None:
    env = os.environ.get("COMITATUS")
    if env and Path(env).is_dir():
        return Path(env)
    for parent in ROOT.parents:
        if (parent / "05_Jobs" / "Napkin").is_dir():
            return parent
    return None


def parse_handoff_archive() -> dict[str, dict]:
    org = comitatus_dir()
    if not org:
        return {}
    archive_path = org / "05_Jobs" / "Napkin" / "handoff-archive.md"
    if not archive_path.is_file():
        return {}
    text = archive_path.read_text(encoding="utf-8", errors="replace")
    meta = {}
    for entry in re.split(r"(?m)^(?=### H\d+)", text):
        m = re.match(r"^### (H\d+)\s*[—–-]\s*(.+)", entry)
        if not m:
            continue
        hid, title = m.group(1), m.group(2).strip()
        origin_m = re.search(r"(?m)^Origin:\s*(.+)", entry)
        origin = origin_m.group(1).strip() if origin_m else ""
        kind_m = re.search(r"Kind:\s*([^\n|]+)", entry)
        kind = kind_m.group(1).strip().lower() if kind_m else ""
        comb = title + " " + origin
        is_william = bool(re.search(
            r"william|feedback|hand check|user|2026-12-\d\d \d{6}", comb, re.I
        ))
        is_review = hid in CLOUD_REVIEW_HIDS or bool(
            re.search(r"review|audit|faults found by reading", comb, re.I)
        )
        is_save_undo = bool(SAVE_UNDO_RE.search(comb))
        is_bug = (
            any(w in kind for w in ("bug", "fix"))
            or hid in CLOUD_REVIEW_HIDS
            or hid in ("H825", "H828", "H830", "H802", "H804", "H794", "H796", "H788", "H785")
            or bool(BUG_RE.search(comb))
        )
        meta[hid] = {
            "hid": hid, "title": title, "origin": origin, "kind": kind,
            "william": is_william, "review": is_review, "save_undo": is_save_undo, "is_bug": is_bug,
        }
    return meta


def classify_commit_files(root: Path, parent: str, sha: str) -> tuple[list[str], list[str]]:
    r = git(root, "diff", "--name-only", parent, sha)
    if r.returncode != 0:
        return [], []
    files = [f for f in r.stdout.splitlines() if f]
    app = [
        f for f in files
        if (f.startswith("worker/") and f.endswith(".py") and not f.startswith(("worker/test_", "worker/scenario/")))
        or (f.startswith("viewport/") and f.endswith(".gd") and not f.startswith(("viewport/test_", "viewport/tests/")))
    ]
    tests = [
        f for f in files
        if f.startswith(("worker/test_", "worker/scenario/", "viewport/test_", "viewport/tests/", "tools/test_"))
    ]
    return app, tests


def own_test_units(test_files: list[str]) -> list[str]:
    units = []
    for f in test_files:
        if f.startswith("worker/scenario/") and f.endswith(".py"):
            name = Path(f).name
            if re.match(r"^\d\d_", name):
                units.append(f"scenario:{name}")
                units.append(f"scenario_deep:{name}")
        elif f.startswith("viewport/tests/quick/") and f.endswith(".gd"):
            units.append(f"quick:{Path(f).stem}")
        elif f.startswith(("worker/test_", "viewport/test_", "tools/test_")):
            units.append(f)
    return sorted(set(units))


def check_head_reverse(root: Path, parent: str, sha: str, app_files: list[str]) -> tuple[str, str]:
    missing = [f for f in app_files if not (root / f).is_file()]
    if missing:
        return "missing", f"file removed/moved ({missing[0]})"
    diff = git_bytes(root, "diff", sha, parent, "--", *app_files)
    if diff.returncode != 0 or not diff.stdout:
        return "empty", "empty app diff"
    if subprocess.run(["git", "apply", "--check", "-"], cwd=root, input=diff.stdout, capture_output=True).returncode == 0:
        return "head_reverse", "exact"
    if subprocess.run(["git", "apply", "--check", "-C1", "-"], cwd=root, input=diff.stdout, capture_output=True).returncode == 0:
        return "head_reverse_c1", "context-1"
    return "conflict", "patch conflict on HEAD"


def classify_severity(title: str, app_files: list[str], save_undo: bool, *, fail_text: str = "") -> str:
    """Classify bug severity honestly from what the bug/check actually breaks (H840)."""
    text = (title + " " + fail_text).lower()
    # Explicitly visual/UI/wording/drawing-text/table changes are NEVER data_loss
    if any(k in text for k in (
        "one table of commands", "higher-contrast", "wording", "status line", "icon",
        "hover", "colour", "color", "preview", "highlight", "cursor", "tooltip",
        "button", "label", "panel", "scroll", "wave", "grid", "zoom to fit",
        "sheet", "part sheets", "drawing set", "continuation sheet",
    )) and not any(k in text for k in ("save", "reopen", "reload", "merge", "undo", "corrupt", "old file", "lost")):
        return "visual_ui"
    if save_undo:
        return "data_loss"
    if all(f.startswith("viewport/") for f in app_files) and VISUAL_ONLY_RE.search(text):
        return "visual_ui"
    return "wrong_model"


def is_genuine_save_undo(subj: str, app_files: list[str], fail_text: str = "") -> bool:
    """True only when the bug itself (not just another commit in the same job or a broad file) is about
    saving, undo/redo, reopening, reloading, merging FreeCAD edits, restore points, or file loss."""
    text = (subj + " " + fail_text).lower()
    # Exclude UI/wording/drawing/command-table/geometry fixes that merely mention an unrelated word
    if any(k in text for k in (
        "one table of commands", "higher-contrast", "drawing sheet", "part sheets",
        "drawing set", "zoom to fit", "1-3/4", "button", "status line", "wave",
        "stray dots", "chamfer is refused", "rotate's one copy checks",
    )):
        return False
    if SAVE_UNDO_RE.search(text):
        return True
    # Only treat file touch as save/undo if it touches dedicated save/journal/restore/project files (not broad session/export alone)
    strict_save_files = {
        "worker/journal_file.py", "worker/save_check.py",
        "worker/restore_points.py", "worker/project_files.py", "worker/update_old_files.py",
    }
    return any(f in strict_save_files for f in app_files)


def load_gate_bugs(root: Path) -> tuple[list[dict], list[dict], dict[str, int]]:
    """Extract ONLY genuine app regressions caught by gates in .git/napkin-gate-verdicts.jsonl:
    - the same head never passed untouched in a later verdict row,
    - not a passed_on_rerun / timeout / workflow-tool flake,
    - rejected before landing on main (or fixed by a later app commit).
    Also returns flake_counts across all verdict rows."""
    path = common_git_dir(root) / "napkin-gate-verdicts.jsonl"
    if not path.is_file():
        return [], [], {}
    rows = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if raw.strip():
            try:
                rows.append(json.loads(raw))
            except json.JSONDecodeError:
                continue

    passed_heads: dict[str, int] = {}
    flake_counts: Counter[str] = Counter()
    for i, r in enumerate(rows):
        if r.get("verdict") == "pass" and r.get("head"):
            passed_heads[r["head"]] = max(passed_heads.get(r["head"], -1), i)
        for pr in (r.get("passed_on_rerun") or []):
            flake_counts[pr] += 1

    bugs, skipped = [], []
    seen_heads = set()
    quick_files = {p.stem for p in (root / "viewport/tests/quick").glob("*.gd")}
    quick_text = {
        p.stem: p.read_text(encoding="utf-8", errors="replace")
        for p in (root / "viewport/tests/quick").glob("*.gd")
    }
    scenario_models = {p.name for p in (root / "worker/scenario").glob("[0-9][0-9]_*.py")}

    def section_for(tag: str) -> str | None:
        sec = tag.split(":", 1)[0]
        if sec in quick_files:
            return sec
        for stem, txt in quick_text.items():
            if f'"{sec}"' in txt:
                return stem
        return None

    for i, row in enumerate(rows):
        if row.get("verdict") != "fail":
            continue
        head = row.get("head", "")
        if not head or head in seen_heads:
            continue
        seen_heads.add(head)
        raw_files = row.get("failed_files") or []
        raw_fails = [
            f for f in (row.get("failed") or [])
            if not re.match(r"^lane \d+: QUICK section ", f)
        ]
        # Flake check 1: same head passed untouched later!
        if passed_heads.get(head, -1) > i:
            for fl in (raw_fails[:2] or raw_files[:2] or ["unknown"]):
                flake_counts[fl[:80]] += 1
            skipped.append({"id": f"gate-{head[:8]}", "source": "gate", "reason": "flake_passed_later_untouched"})
            continue
        if not raw_files and not raw_fails:
            skipped.append({"id": f"gate-{head[:8]}", "source": "gate", "reason": "no_failing_check_logged"})
            continue
        if all("test_integrate" in x or "tools-integrate" in x for x in (raw_files + raw_fails)):
            skipped.append({"id": f"gate-{head[:8]}", "source": "gate", "reason": "workflow_tool_test_only"})
            continue
        # Flake check 2: viewport run took over / timeout anywhere in raw_fails
        if any("took over" in x or "exited 124" in x or "exited 143" in x or "did not finish" in x for x in raw_fails):
            for fl in raw_fails[:2]:
                flake_counts[fl[:80]] += 1
            skipped.append({"id": f"gate-{head[:8]}", "source": "gate", "reason": "timeout_or_load_flake"})
            continue
        if git(root, "cat-file", "-e", f"{head}^{{commit}}").returncode != 0:
            skipped.append({"id": f"gate-{head[:8]}", "source": "gate", "reason": "commit_gc_or_missing"})
            continue

        # Only count heads that were rejected (not on main) OR explicitly broke an app check fixed later.
        on_main = git(root, "merge-base", "--is-ancestor", head, "main").returncode == 0
        if on_main and any("field audit" in x or "parse failed" in x or "test_freecad_user_cfg" in x or "test_tools" in x or "test_featuretest" in x for x in (raw_fails + raw_files)):
            skipped.append({"id": f"gate-{head[:8]}", "source": "gate", "reason": "main_or_non_app_gate_failure"})
            continue
        # Exclude H771 test-culling branch field_audit runs (test-only branch)
        if "h771" in (row.get("branch") or "").lower():
            skipped.append({"id": f"gate-{head[:8]}", "source": "gate", "reason": "test_culling_branch_only"})
            continue

        caught = set()
        deep_caught = False
        for f in raw_files:
            if f.startswith("viewport/tests/quick/") and f.endswith(".gd"):
                stem = Path(f).stem
                if stem in quick_files:
                    caught.add(f"quick:{stem}")
            elif f == "worker/test_scenario.py":
                pass
            elif (root / f).is_file():
                caught.add(f)

        for fl in raw_fails:
            if "invariants deep" in fl:
                deep_caught = True
                m_mod = re.search(r"(\d\d_[\w]+\.py)", fl)
                if m_mod and m_mod.group(1) in scenario_models:
                    caught.add(f"scenario_deep:{m_mod.group(1)}")
                else:
                    caught.add("scenario_deep:__gate_deep__")
            elif fl.startswith("[worker-scenario"):
                m_mod = re.search(r"(\d\d_[\w]+\.py)", fl)
                if m_mod and m_mod.group(1) in scenario_models:
                    caught.add(f"scenario:{m_mod.group(1)}")
                elif "bookcase" in fl.lower():
                    caught.add("scenario:99_bookcase.py")
                elif "rounded on both faces" in fl.lower():
                    caught.add("scenario:87_fillet.py")
                else:
                    caught.add("scenario:__gate_scenario__")
            elif m := re.match(r"^\[(worker|tools|viewport)-([\w-]+?)\]", fl):
                ext = ".gd" if m.group(1) == "viewport" else ".py"
                cand = f"{m.group(1)}/test_{m.group(2)}{ext}"
                if (root / cand).is_file():
                    caught.add(cand)
            elif m := re.match(r"^\[([^\]]+)\]", fl):
                sec = section_for(m.group(1))
                if sec:
                    caught.add(f"quick:{sec}")
            elif "compare suites failed" in fl:
                caught.add("fulltest:recorded_suites")

        if not caught:
            skipped.append({"id": f"gate-{head[:8]}", "source": "gate", "reason": "unmapped_old_test"})
            continue

        p_out = git(root, "rev-parse", "--verify", f"{head}^").stdout.strip()
        app_files, _ = classify_commit_files(root, p_out, head) if p_out else ([], [])
        if on_main and not any(u.startswith(("scenario_deep:", "worker/test_save_check", "worker/test_both_changed", "fulltest:")) for u in caught):
            # If the commit actually landed on main untouched and wasn't a save/deep/fulltest regression, it wasn't fixed by a later app commit
            skipped.append({"id": f"gate-{head[:8]}", "source": "gate", "reason": "flake_landed_on_main"})
            continue

        subj = git(root, "show", "-s", "--format=%s", head).stdout.strip()
        fail_str = " ".join(raw_fails)
        # For gate bugs, save_undo comes strictly from what the failed check says (never the broad job title)!
        save_undo = bool(
            deep_caught
            or any(k in fail_str.lower() for k in ("save_check", "both_changed", "come_back", "reopen", "reload", "undo"))
        )
        sev = "data_loss" if save_undo else ("visual_ui" if (all(u.startswith("quick:") for u in caught) and VISUAL_ONLY_RE.search(fail_str)) or "save indicator" in fail_str.lower() else "wrong_model")
        bugs.append({
            "id": f"gate-{head[:8]}",
            "hid": (re.search(r"\b(H\d+)\b", subj) or [None, None])[1],
            "commit": head,
            "parent": p_out,
            "date": row.get("time", "")[:10],
            "title": (raw_fails[0] if raw_fails else subj)[:110],
            "commit_subject": subj[:100],
            "sources": ["gate"],
            "save_undo": save_undo,
            "severity": sev,
            "weight": SEVERITY_WEIGHT[sev],
            "replay_mode": "gate_verdict",
            "app_files": app_files,
            "own_tests": [],
            "gate_caught": sorted(caught),
            "raw_fails": raw_fails[:4],
        })
    return bugs, skipped, dict(flake_counts.most_common(40))


def discover_bugs(root: Path = ROOT) -> tuple[list[dict], list[dict]]:
    """Discover real bugs from archive/git (refs/merged + main) and gate verdicts."""
    h_meta = parse_handoff_archive()
    refs = git(root, "for-each-ref", "--format=%(refname)", "refs/merged/").stdout.splitlines()
    by_hid_refs: dict[str, list[str]] = defaultdict(list)
    for ref in refs:
        m = re.search(r"/h(\d+)-", ref.lower())
        if m:
            by_hid_refs[f"H{m.group(1)}"].append(ref)

    # Index main first-parent commits by H-id (case-insensitive!)
    main_by_hid: dict[str, list[tuple[str, str, str, str]]] = defaultdict(list)
    log_fp = git(root, "log", "--first-parent", "--format=%H\t%P\t%cs\t%s").stdout.splitlines()
    for line in log_fp:
        parts = line.split("\t", 3)
        if len(parts) < 4 or not parts[1]:
            continue
        sha, parents, date, subj = parts
        p1 = parents.split()[0]
        for h in set(re.findall(r"\b(h\d+)\b", subj, re.I)):
            main_by_hid[h.upper()].append((sha, p1, date, subj))

    candidates: list[dict] = []
    skipped: list[dict] = []
    seen_commits: set[str] = set()

    # Walk ALL bug H-jobs from archive (newest first)
    bug_hids = [
        h for h, m in sorted(h_meta.items(), key=lambda kv: -int(kv[0][1:]))
        if m["is_bug"] or m["save_undo"] or m["review"]
    ]

    for hid in bug_hids:
        meta = h_meta[hid]
        commit_list: list[tuple[str, str, str, str]] = []
        if hid in by_hid_refs:
            for ref in by_hid_refs[hid]:
                r_log = git(root, "log", "--no-merges", "--format=%H\t%P\t%cs\t%s", "-n", "15", ref).stdout.splitlines()
                for line in r_log:
                    parts = line.split("\t", 3)
                    if len(parts) < 4 or not parts[1]:
                        continue
                    sha, parents, date, subj = parts
                    if hid.lower() not in subj.lower() or SKIP_SUBJ_RE.search(subj):
                        continue
                    commit_list.append((sha, parents.split()[0], date, subj))
        if not commit_list and hid in main_by_hid:
            for sha, p1, date, subj in main_by_hid[hid]:
                if not SKIP_SUBJ_RE.search(subj):
                    commit_list.append((sha, p1, date, subj))

        if not commit_list:
            continue

        # Take up to 4 individual bug commits per multi-bug job (e.g., H833/H834/H837/H838/H842), else 1
        limit = 5 if (meta["review"] or meta["save_undo"]) else 2
        added_for_hid = 0
        for sha, p1, date, subj in commit_list:
            if sha in seen_commits or added_for_hid >= limit:
                continue
            app, tests = classify_commit_files(root, p1, sha)
            if not app:
                continue
            seen_commits.add(sha)
            # Skip huge non-bug feature commits unless explicitly a bug/fix/review/save_undo
            if len(app) > 10 and not (meta["review"] or meta["save_undo"] or "bug" in meta["kind"] or "fix" in meta["kind"]):
                skipped.append({"id": f"{hid}-{sha[:8]}", "hid": hid, "source": "archive", "reason": f"too_large_refactor ({len(app)} app files)"})
                continue

            mode, why = check_head_reverse(root, p1, sha, app)
            sources = []
            if meta["william"]:
                sources.append("william")
            if meta["review"]:
                sources.append("review")
            if not sources:
                sources.append("archive")
            save_undo = is_genuine_save_undo(subj, app)
            sev = classify_severity(subj, app, save_undo)

            entry = {
                "id": f"{hid}-{sha[:8]}",
                "hid": hid,
                "commit": sha,
                "parent": p1,
                "date": date,
                "title": subj[:110],
                "sources": sources,
                "save_undo": save_undo,
                "severity": sev,
                "weight": SEVERITY_WEIGHT[sev],
                "replay_mode": mode,
                "reverse_detail": why,
                "app_files": app,
                "own_tests": own_test_units(tests),
                "has_worker": any(f.startswith("worker/") for f in app),
                "has_viewport": any(f.startswith("viewport/") for f in app),
            }
            if mode in ("head_reverse", "head_reverse_c1"):
                candidates.append(entry)
                added_for_hid += 1
            elif mode == "conflict" and (save_undo or meta["review"] or meta["william"]) and date >= "2026-12-06":
                # Older or refactored save/undo, cloud-review, and William bugs can be replayed cleanly at their fix commit!
                entry["replay_mode"] = "historical_parent"
                candidates.append(entry)
                added_for_hid += 1
            else:
                skipped.append({
                    "id": f"{hid}-{sha[:8]}", "hid": hid, "date": date,
                    "sources": sources, "save_undo": save_undo,
                    "reason": f"{mode}: {why}",
                })

    gate_bugs, gate_skipped, flake_counts = load_gate_bugs(root)
    candidates.extend(gate_bugs)
    skipped.extend(gate_skipped)
    return candidates, skipped, flake_counts


# ---------------- Per-model scenario runner script (injected in temp worktree) ----------------
SCENARIO_PROBE_PY = r'''
import json, os, sys, time, traceback
from pathlib import Path
sys.dont_write_bytecode = True
HERE = Path(os.environ["SCENARIO_ROOT"]) / "worker"
sys.path.insert(0, str(HERE))
import test_load
import test_scenario
from scenario.context import Scenario

lane_spec = os.environ.get("SCENARIO_LANE", "1/1")
deep = os.environ.get("NAPKIN_SCENARIO_DEEP") == "1"
only_models = os.environ.get("SCENARIO_MODELS", "").strip()
out_path = os.environ["SCENARIO_OUT"]

import inspect
lane, count = map(int, lane_spec.split("/"))
modules = test_scenario.discover(HERE / "scenario")
if only_models:
    modules = test_scenario.select_models(modules, [m.strip() for m in only_models.split(",") if m.strip()])
costs = test_scenario.load_costs(modules, deep=deep) if (count > 1 and "deep" in inspect.signature(test_scenario.load_costs).parameters) else (test_scenario.load_costs(modules) if count > 1 else {})
for mname in modules:
    if mname not in costs and mname.startswith("99_outside_edits_"):
        costs[mname] = 35.0
names = test_scenario.plan_lanes(modules, count, costs)[lane - 1] if count > 1 else tuple(modules)

sig = inspect.signature(Scenario.__init__)
kw = {}
if "count_fixture" in sig.parameters:
    kw["count_fixture"] = False
if "deep" in sig.parameters:
    kw["deep"] = deep
ctx = Scenario(**kw)
rows = []
try:
    for name in names:
        r_before = list(ctx.R)
        t0 = time.perf_counter()
        err = ""
        try:
            with ctx.model(name):
                modules[name].run(ctx)
            level1_fail = ctx.model_failed[0]
            deep_fail = ctx.model_failed[1]
            check_fails = (ctx.R[1] - r_before[1]) - (1 if level1_fail else 0) - (1 if deep_fail else 0)
            # Count any non-deep check fail as level1 fail
            l1 = bool(level1_fail or (ctx.R[1] > r_before[1] and not deep_fail))
            # If both explicit check failed and deep failed, mark both
            if ctx.R[1] > r_before[1] and deep_fail and not level1_fail:
                # check if any non-deep failure occurred
                l1 = check_fails > 0
        except Exception:
            err = traceback.format_exc(limit=4)
            l1, deep_fail = True, False
            try:
                with ctx.not_checking():
                    ctx.S.sync(ctx.FIX)
            except Exception:
                pass
        dt = round(time.perf_counter() - t0, 3)
        rows.append({
            "model": name,
            "seconds": dt,
            "l1_failed": bool(l1),
            "deep_failed": bool(deep_fail),
            "total_failed": int(ctx.R[1] - r_before[1]) + (1 if err else 0),
            "error": err[:300],
        })
finally:
    ctx.S.close()
Path(out_path).write_text(json.dumps(rows))
'''


def apply_bug_to_tree(root: Path, tree: Path, bug: dict) -> tuple[bool, str]:
    """Put bug into detached worktree `tree`. Returns (ok, reason)."""
    mode = bug["replay_mode"]
    app = bug["app_files"]
    if mode in ("head_reverse", "head_reverse_c1"):
        diff = git_bytes(root, "diff", bug["commit"], bug["parent"], "--", *app)
        args = ["git", "apply", "-"] if mode == "head_reverse" else ["git", "apply", "-C1", "-"]
        r = subprocess.run(args, cwd=tree, input=diff.stdout, capture_output=True)
        if r.returncode != 0:
            return False, "apply_failed"
    elif mode == "historical_parent":
        r = git(tree, "checkout", bug["parent"], "--", *app)
        if r.returncode != 0:
            return False, "historical_checkout_failed"
    else:
        return True, "ok"

    # Anti-false-blame guard 1: every patched Python file must parse cleanly.
    for f in app:
        if f.endswith(".py"):
            try:
                ast.parse((tree / f).read_text(encoding="utf-8", errors="replace"), filename=f)
            except SyntaxError as e:
                return False, f"python_syntax_error ({f}:{e.lineno})"
    # Anti-false-blame guard 2: if viewport .gd patched, verify parsecheck passes.
    if any(f.endswith(".gd") for f in app):
        pr = subprocess.run(["bash", "tools/parsecheck.sh"], cwd=tree, capture_output=True, text=True, timeout=60)
        if pr.returncode != 0:
            return False, "gdscript_parse_error"
    return True, "ok"


def in_lane_cmd(cmd: list[str]) -> list[str]:
    """Always run heavy FreeCAD/Godot child commands through tools/lanes.py (P99) so we share the Mac cleanly."""
    lanes_py = ROOT / "tools" / "lanes.py"
    if lanes_py.is_file() and os.environ.get("TEST_LANES", "6") != "0":
        return ["nice", "-n", "10", sys.executable, str(lanes_py), "run", "--", *cmd]
    return ["nice", "-n", "10", *cmd]
def is_spurious_api_drift(output: str, bug: dict) -> bool:
    """Detect false-blame errors caused by putting an old bug back on newer code (ImportError / missing later symbol)."""
    if bug["replay_mode"] not in ("head_reverse", "head_reverse_c1"):
        return False
    if re.search(r"^(ImportError|ModuleNotFoundError|SyntaxError):", output, re.M):
        return True
    if "ImportError: cannot import name" in output:
        return True
    return False


def run_one_feature_test(tree: Path, test_file: str, tmpdir: Path, timeout: int = 420) -> tuple[str, float, str]:
    """Run one feature test file in `tree`. Returns (status: pass|fail|drift|timeout, seconds, tail)."""
    path = tree / test_file
    if not path.is_file():
        return "missing", 0.0, ""
    head = "\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[:5])
    m = re.search(r"runner:\s*([a-z0-9]+)", head)
    runner = m.group(1) if m else ("freecadcmd" if test_file.startswith("worker/") else ("godot" if test_file.startswith("viewport/") else "python3"))
    if runner == "none":
        return "skip", 0.0, ""

    tdir = tmpdir / re.sub(r"[^a-zA-Z0-9_-]", "_", test_file)
    tdir.mkdir(parents=True, exist_ok=True)
    env = dict(
        os.environ,
        TESTDIR=str(tdir), TMPDIR=str(tdir),
        CFFIXED_USER_HOME=str(tdir), XDG_DATA_HOME=str(tdir),
        XDG_CONFIG_HOME=str(tdir), XDG_CACHE_HOME=str(tdir),
        PYTHONDONTWRITEBYTECODE="1",
        CROSSING_BUDGET_S="20",
    )
    if runner == "freecadcmd":
        cmd = in_lane_cmd([FC, "-u", str(tdir / "user.cfg"), "-s", str(tdir / "system.cfg"), test_file])
    elif runner == "godot":
        cmd = in_lane_cmd([GD, "--headless", "--path", "viewport", "--log-file", str(tdir / "engine.log"),
               "--script", f"res://{test_file.removeprefix('viewport/')}"])
    else:
        cmd = [sys.executable, test_file]

    import signal as _sig
    log_path = tdir / "run.log"
    env["NAPKIN_IDLE_LOG"] = str(log_path)
    env["NAPKIN_IDLE_LIMIT"] = "45" if runner == "godot" else "240"
    t0 = time.monotonic()
    with log_path.open("w+", encoding="utf-8", errors="replace") as logf:
        proc = subprocess.Popen(cmd, cwd=tree, env=env, stdout=logf, stderr=subprocess.STDOUT, start_new_session=True)
        timed_out = False
        try:
            rc = proc.wait(timeout=max(600, timeout))
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(proc.pid, _sig.SIGTERM)
                proc.wait(timeout=3)
            except Exception:
                try:
                    os.killpg(proc.pid, _sig.SIGKILL)
                except OSError:
                    pass
                proc.wait()
            rc = -1
        logf.seek(0)
        out = logf.read()
    dt = round(time.monotonic() - t0, 2)
    if timed_out or "FAIL stopped: no output" in out:
        if runner == "godot" and "SCRIPT ERROR" in out:
            if "Invalid call. Nonexistent function" in out or "Invalid access to property" in out:
                return "drift", dt, out[-300:]
            return "fail", dt, "SCRIPT ERROR (hung headless Godot)"
        return "timeout", dt, "timeout"

    m_sum = re.search(r"^[A-Z][A-Z _-]* TESTS:\s*(\d+)\s+passed,\s*(\d+)\s+failed", out, re.M)
    has_se = "SCRIPT ERROR" in out
    passed = (rc == 0 and m_sum is not None and int(m_sum.group(2)) == 0 and not has_se)
    if passed:
        return "pass", dt, ""
    # If a bug causes headless Godot to fail with nonexistent method/property drift, detect it
    if is_spurious_api_drift(out, {"replay_mode": "head_reverse"}):
        return "drift", dt, out[-300:]
    if runner == "godot" and ("Invalid call. Nonexistent function" in out or "Cannot infer the type" in out):
        return "drift", dt, out[-300:]
    fails = [l for l in out.splitlines() if l.startswith(("FAIL", "SCRIPT ERROR", "Exception", "Traceback", "AssertionError"))][:4]
    return "fail", dt, " | ".join(fails)[:300]


def run_scenario_probe(tree: Path, tmpdir: Path, lanes: int = 4, deep: bool = False, models: list[str] | None = None) -> tuple[list[dict], bool]:
    """Run all (or selected) scenario models across `lanes` FreeCAD workers and return per-model results."""
    probe_script = tmpdir / "scenario_probe.py"
    probe_script.write_text(SCENARIO_PROBE_PY)
    results = []
    saw_drift = False

    def run_lane(k: int) -> tuple[list[dict], bool]:
        tdir = tmpdir / f"sc_lane_{k}"
        tdir.mkdir(parents=True, exist_ok=True)
        out_json = tdir / "out.json"
        env = dict(
            os.environ,
            TESTDIR=str(tdir), TMPDIR=str(tdir),
            CFFIXED_USER_HOME=str(tdir), XDG_DATA_HOME=str(tdir),
            XDG_CONFIG_HOME=str(tdir), XDG_CACHE_HOME=str(tdir),
            PYTHONDONTWRITEBYTECODE="1",
            SCENARIO_ROOT=str(tree),
            SCENARIO_LANE=f"{k}/{lanes}",
            SCENARIO_OUT=str(out_json),
            NAPKIN_SCENARIO_DEEP="1" if deep else "0",
            SCENARIO_MODELS=",".join(models) if models else "",
        )
        timeout = 480 if deep else 420
        try:
            p = subprocess.run(
                in_lane_cmd([FC, "-u", str(tdir / "user.cfg"), "-s", str(tdir / "system.cfg"), str(probe_script)]),
                cwd=tree, env=env, capture_output=True, text=True, timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return [], False
        out = p.stdout + "\n" + p.stderr
        if re.search(r"^(ImportError|ModuleNotFoundError|SyntaxError):", out, re.M):
            return [], True
        if out_json.is_file():
            return json.loads(out_json.read_text()), False
        return [], False

    with ThreadPoolExecutor(max_workers=lanes) as ex:
        futs = [ex.submit(run_lane, k) for k in range(1, lanes + 1)]
        for fut in as_completed(futs):
            rows, drift = fut.result()
            results.extend(rows)
            saw_drift = saw_drift or drift
    return results, saw_drift


def run_viewport_quick_probe(tree: Path, tmpdir: Path, head_quick_sections: set[str],
                             own_tests: list[str] | None = None, *, save_undo: bool = False) -> tuple[list[str], float, str]:
    """Run targeted quick sections (bug's own quick sections + core cross-cutting sections) in parallel
    windows (~15s total) and map QUICK FAIL lines to quick:<section>."""
    own_secs = [u.split(":", 1)[1] for u in (own_tests or ()) if u.startswith("quick:")]
    avail = {p.stem for p in (tree / "viewport/tests/quick").glob("*.gd")}
    core = (*CORE_QUICK_SECTIONS, *(SAVE_QUICK_SECTIONS if save_undo else ()))
    sections = []
    for s in [*own_secs, *core]:
        if s in avail and s not in sections:
            sections.append(s)
    if not sections:
        return [], 0.0, ""
    t0 = time.monotonic()
    caught: set[str] = set()

    def run_sec(sec: str) -> list[str]:
        sdir = tmpdir / f"q_{sec}"
        sdir.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ, TMPDIR=str(sdir), TEST_LANES="6", VIEWPORT_TEST_LIMIT="45")
        try:
            p = subprocess.run(
                ["bash", "tools/quicktest.sh", "--viewport-only", "--section", sec],
                cwd=tree, env=env, capture_output=True, text=True, timeout=90,
            )
        except subprocess.TimeoutExpired:
            return []
        out = p.stdout + "\n" + p.stderr
        if p.returncode != 0 or "QUICK FAIL" in out or "SCRIPT ERROR" in out:
            if sec in head_quick_sections:
                return [f"quick:{sec}"]
        return []

    with ThreadPoolExecutor(max_workers=min(4, len(sections))) as ex:
        for res in ex.map(run_sec, sections):
            caught.update(res)
    return sorted(caught), round(time.monotonic() - t0, 2), ""


def load_test_units(root: Path = ROOT) -> dict[str, dict]:
    """Build catalog of all candidate test units with measured seconds and dependencies."""
    units: dict[str, dict] = {}
    inv = json.loads(INVENTORY_PATH.read_text()) if INVENTORY_PATH.is_file() else {"files": []}
    for e in inv.get("files", []):
        f = e["file"]
        if f == "worker/test_scenario.py" or e.get("suite") == "viewport-quick":
            continue
        if (root / f).is_file():
            units[f] = {"kind": "feature", "suite": e.get("suite", "worker"), "seconds": round(float(e.get("seconds", 10.0)), 2)}
    # Include any untraced/new worker/viewport/tools tests not yet in inventory
    for pat, suite in (("worker/test_*.py", "worker"), ("viewport/test_*.gd", "viewport"), ("tools/test_*.py", "tools")):
        for p in sorted(root.glob(pat)):
            rel = p.relative_to(root).as_posix()
            if rel == "worker/test_scenario.py" or rel in units:
                continue
            head = "\n".join(p.read_text(encoding="utf-8", errors="replace").splitlines()[:5])
            if "runner: none" in head:
                continue
            units[rel] = {"kind": "feature", "suite": suite, "seconds": 12.0}

    # Individual scenario models (level-1 + incremental deep cost)
    sc_costs = json.loads(SCENARIO_COST_PATH.read_text()).get("models", {}) if SCENARIO_COST_PATH.is_file() else {}
    for p in sorted((root / "worker/scenario").glob("[0-9][0-9]_*.py")):
        name = p.name
        c = sc_costs.get(name, {})
        sec = round(float(c.get("seconds", 1.5)), 3)
        deep_sec = round(float(c.get("deep_seconds", sec * 2.5)), 3)
        # Parse requires=()
        reqs = []
        try:
            for node in ast.parse(p.read_text(encoding="utf-8", errors="replace")).body:
                if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "requires" for t in node.targets):
                    reqs = list(ast.literal_eval(node.value))
        except Exception:
            pass
        units[f"scenario:{name}"] = {"kind": "scenario", "model": name, "seconds": sec, "requires": [f"scenario:{r}" for r in reqs]}
        units[f"scenario_deep:{name}"] = {
            "kind": "scenario_deep", "model": name,
            "seconds": round(max(0.2, deep_sec - sec), 3),
            "requires": [f"scenario:{name}"] + [f"scenario:{r}" for r in reqs],
        }

    # Quick viewport sections (approximate per-section seconds from typical lane run: ~5s average)
    for p in sorted((root / "viewport/tests/quick").glob("*.gd")):
        units[f"quick:{p.stem}"] = {"kind": "quick", "section": p.stem, "seconds": 4.5}

    return units


def changed_functions_in_diff(root: Path, parent: str, sha: str, py_files: list[str]) -> tuple[set[str], set[str]]:
    """Map changed Python lines in parent..sha to `<file>:<qualname>` via AST.
    Returns (changed_funcs, fallback_whole_files) where fallback_whole_files had module-level edits or parse issues."""
    funcs: set[str] = set()
    whole: set[str] = set()
    for f in py_files:
        if not f.endswith(".py"):
            continue
        src_r = git(root, "show", f"{sha}:{f}")
        diff_r = git(root, "diff", "-U0", parent, sha, "--", f)
        if src_r.returncode != 0 or diff_r.returncode != 0:
            whole.add(f)
            continue
        try:
            tree = ast.parse(src_r.stdout, filename=f)
        except SyntaxError:
            whole.add(f)
            continue
        spans: list[tuple[int, int, str]] = []

        def walk_defs(node, prefix=""):
            for child in ast.iter_child_nodes(node):
                if isinstance(child, ast.ClassDef):
                    walk_defs(child, f"{prefix}{child.name}.")
                elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    qname = f"{prefix}{child.name}"
                    spans.append((child.lineno, getattr(child, "end_lineno", child.lineno), qname))
                    walk_defs(child, f"{qname}.")

        walk_defs(tree)
        changed_lines: set[int] = set()
        for line in diff_r.stdout.splitlines():
            m = re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", line)
            if m:
                start = int(m.group(1))
                cnt = int(m.group(2)) if m.group(2) is not None else 1
                for ln in range(start, start + max(1, cnt)):
                    changed_lines.add(ln)
        if not changed_lines:
            whole.add(f)
            continue
        for ln in changed_lines:
            # Find innermost enclosing def
            hits = [q for lo, hi, q in spans if lo <= ln <= hi]
            if hits:
                funcs.add(f"{f}:{hits[-1]}")
                # Also add bare method/func name if nested
                funcs.add(f"{f}:{hits[0]}")
            else:
                whole.add(f)
    return funcs, whole


def covering_tests_for_files(root: Path, app_files: list[str], own_tests: list[str],
                             parent: str = "", sha: str = "") -> list[str]:
    """Feature tests (non-scenario) covering changed functions (exact!) in `app_files`, plus untraced worker tests and `own_tests`."""
    cov = json.loads(COVERAGE_PATH.read_text()) if COVERAGE_PATH.is_file() else {"files": []}
    by_src: dict[str, set[str]] = defaultdict(set)
    by_fn: dict[str, set[str]] = defaultdict(set)
    traced = set()
    for e in cov.get("files", []):
        if e.get("functions"):
            traced.add(e["file"])
        for fn in e.get("functions", []):
            by_src[fn.partition(":")[0]].add(e["file"])
            by_fn[fn].add(e["file"])

    selected = set()
    py_app = [f for f in app_files if f.startswith("worker/") and f.endswith(".py")]
    has_worker = bool(py_app)
    has_viewport = any(f.startswith("viewport/") for f in app_files)

    if py_app and parent and sha:
        ch_fns, whole_files = changed_functions_in_diff(root, parent, sha, py_app)
        for fn in ch_fns:
            selected |= by_fn.get(fn, set())
        for f in whole_files:
            selected |= by_src.get(f, set())
        # If no test in coverage matched any changed function of a covered file, fall back to file level for safety
        for f in py_app:
            if f in by_src and not any(fn.startswith(f + ":") and fn in by_fn for fn in ch_fns):
                selected |= by_src[f]
    else:
        for f in py_app:
            selected |= by_src.get(f, set())

    if has_worker:
        for p in sorted((root / "worker").glob("test_*.py")):
            rel = p.relative_to(root).as_posix()
            if rel not in traced:
                head = "\n".join(p.read_text(encoding="utf-8", errors="replace").splitlines()[:5])
                if "runner: none" not in head:
                    selected.add(rel)
    if has_viewport:
        # Only run viewport/test_*.gd files that actually load/name one of the changed viewport scripts
        # (plus viewport/test_document.gd as a general doc/sync check and any own_tests), avoiding 17 unnecessary Godot boots!
        vp_stems = {Path(f).stem for f in app_files if f.startswith("viewport/")}
        vp_names = {f.removeprefix("viewport/") for f in app_files if f.startswith("viewport/")}
        for p in sorted((root / "viewport").glob("test_*.gd")):
            rel = p.relative_to(root).as_posix()
            if rel in own_tests or rel == "viewport/test_document.gd":
                selected.add(rel)
                continue
            txt = p.read_text(encoding="utf-8", errors="replace")
            if any(n in txt for n in vp_names) or any(f"{s}.gd" in txt for s in vp_stems):
                selected.add(rel)
    # Include current dense set files on worker bugs so every put-back bug checks the dense set + its covering tests
    if has_worker and DENSE_PATH.is_file():
        for df in json.loads(DENSE_PATH.read_text()).get("files", []):
            selected.add(df)
    for ot in own_tests:
        if not ot.startswith(("scenario:", "scenario_deep:", "quick:")):
            selected.add(ot)
    selected.discard("worker/test_scenario.py")
    # Skip 173s/91s monolith tests and unrelated >40s domain tests unless domain matches or in own_tests
    own_set = set(own_tests)
    app_str = " ".join(app_files).lower()
    for mono in SLOW_MONOLITH_TESTS:
        if mono in selected and mono not in own_set and not any(k in app_str for k in ("kept_shape", "partdesign")):
            selected.discard(mono)
    for dom_test, keywords in SLOW_DOMAIN_TESTS.items():
        if dom_test in selected and dom_test not in own_set and not any(k in app_str for k in keywords):
            selected.discard(dom_test)
    return sorted(f for f in selected if (root / f).is_file())


# Focused 26-model scenario probe set (~28 CPU s total = ~16s wall in 2 lanes, ONE FreeCAD boot per lane!):
# covers every major subsystem (selection, push, linked, mirror, rows, grain, assembly, new_boards, pose,
# chamfer, fillet, solid_tools, undo, visibility, promotion, deletion, fit, bookcase, ties, composite,
# history, loops, moved, save/reopen/reload) plus any own_tests scenario models.
PROBE_SCENARIO_MODELS = frozenset({
    "10_selection.py", "20_push.py", "30_linked_edits.py", "40_mirror_move.py",
    "50_pin_rows.py", "60_material_grain.py", "70_assembly.py", "80_new_boards.py",
    "85_board_pose.py", "87_chamfer.py", "87_fillet.py", "89_solid_tools.py",
    "90_mirrored_hole.py", "91_undo.py", "92_visibility.py", "95_source_promotion.py",
    "96_native_deletion.py", "97_plane_fit_refit.py", "98_plane_fit_identity.py",
    "99_bookcase.py", "99_cut_ties.py", "99_fit_composite.py", "99_grouped_undo.py",
    "99_mixed_loops.py", "99_reload_save_checks.py", "99_reopen_checks.py",
    "99_rows_and_copies.py", "99_save_checks.py",
})

FAST_DEEP_MODELS = [
    "10_selection.py", "20_push.py", "40_mirror_move.py", "70_assembly.py",
    "87_chamfer.py", "91_undo.py", "97_plane_fit_refit.py", "99_bookcase.py",
    "99_grouped_undo.py", "99_reload_save_checks.py", "99_reopen_checks.py", "99_save_checks.py",
]

CORE_QUICK_SECTIONS = ("after_refusal",)
SAVE_QUICK_SECTIONS = ("outside_save", "undo")

SLOW_MONOLITH_TESTS = frozenset({"worker/test_kept_shapes.py", "worker/test_partdesign_bodies.py"})
SLOW_DOMAIN_TESTS = {
    "worker/test_save_check.py": ("save", "journal", "export", "session", "restore", "project_files", "update_old"),
    "worker/test_curved_draw.py": ("curve", "arc", "face_grid", "draw", "sketch", "circle"),
    "worker/test_draft_arrays.py": ("array", "row", "move", "rotate", "mirror", "polar"),
    "worker/test_link_composite.py": ("link", "composite", "mirror", "row", "fit", "tie", "trim", "solid", "model"),
    "worker/test_undo_untouched.py": ("session", "undo", "history", "restore", "model", "journal"),
}


def measure_bug(root: Path, bug: dict, work_parent: Path, head_units: dict[str, dict], head_quick: set[str],
                scenario_lanes: int = 4, test_workers: int = 4) -> tuple[dict | None, str]:
    """Put one bug back in a fresh detached worktree and record every test unit that catches it."""
    if bug["replay_mode"] == "gate_verdict":
        caught = [u for u in bug.get("gate_caught", []) if u in head_units or u.startswith(("scenario_deep:", "scenario:", "fulltest:"))]
        # Refine generic scenario/__gate_* catches by running the scenario probe on the failing gate commit if recent
        if any(u.endswith(("__gate_deep__", "__gate_scenario__")) for u in caught) and bug.get("date", "") >= "2026-12-12":
            tree = work_parent / f"wt-{bug['id']}"
            tmpdir = work_parent / f"tmp-{bug['id']}"
            shutil.rmtree(tree, ignore_errors=True)
            shutil.rmtree(tmpdir, ignore_errors=True)
            tmpdir.mkdir(parents=True, exist_ok=True)
            if git(root, "worktree", "add", "--detach", "-q", str(tree), bug["commit"]).returncode == 0:
                try:
                    (tree / "scratch").mkdir(exist_ok=True)
                    want_deep = "scenario_deep:__gate_deep__" in caught
                    avail_models = {p.name for p in (tree / "worker/scenario").glob("[0-9][0-9]_*.py")}
                    models_to_run = [m for m in FAST_DEEP_MODELS if m in avail_models] if want_deep else None
                    rows, _ = run_scenario_probe(tree, tmpdir, lanes=scenario_lanes, deep=want_deep, models=models_to_run)
                    head_models = {p.name for p in (root / "worker/scenario").glob("[0-9][0-9]_*.py")}
                    refined = set()
                    for row in rows:
                        if row["model"] not in head_models:
                            continue
                        if row["l1_failed"]:
                            refined.add(f"scenario:{row['model']}")
                        if row["deep_failed"]:
                            refined.add(f"scenario_deep:{row['model']}")
                    if not refined and want_deep and "95_williams_door.py" in avail_models:
                        rows2, _ = run_scenario_probe(tree, tmpdir, lanes=1, deep=True, models=["95_williams_door.py"])
                        for row in rows2:
                            if row["l1_failed"]:
                                refined.add(f"scenario:{row['model']}")
                            if row["deep_failed"]:
                                refined.add(f"scenario_deep:{row['model']}")
                    if refined:
                        caught = [u for u in caught if not u.endswith(("__gate_deep__", "__gate_scenario__"))] + sorted(refined)
                finally:
                    subprocess.run(["pkill", "-KILL", "-f", re.escape(f"{tree}/")], capture_output=True)
                    git(root, "worktree", "remove", "--force", "--force", str(tree))
                    shutil.rmtree(tree, ignore_errors=True)
                    shutil.rmtree(tmpdir, ignore_errors=True)
                    git(root, "worktree", "prune")
        out = dict(bug)
        out["caught_by"] = sorted(set(caught))
        out["caught_by_without_own"] = sorted(set(caught))  # Gate caught with pre-existing tests
        out["check_seconds"] = {u: head_units[u]["seconds"] for u in out["caught_by"] if u in head_units}
        return out, "ok"

    tree = work_parent / f"wt-{bug['id']}"
    tmpdir = work_parent / f"tmp-{bug['id']}"
    shutil.rmtree(tree, ignore_errors=True)
    shutil.rmtree(tmpdir, ignore_errors=True)
    tmpdir.mkdir(parents=True, exist_ok=True)
    rev = "HEAD" if bug["replay_mode"] in ("head_reverse", "head_reverse_c1") else bug["commit"]
    r = git(root, "worktree", "add", "--detach", "-q", str(tree), rev)
    if r.returncode != 0:
        return None, f"worktree_add_failed: {r.stderr.strip()[:80]}"

    try:
        (tree / "scratch").mkdir(exist_ok=True)
        ok, reason = apply_bug_to_tree(root, tree, bug)
        if not ok:
            return None, reason

        caught: set[str] = set()
        check_seconds: dict[str, float] = {}
        drift_hits = 0
        run_count = 0

        # 1. Covering feature tests (non-scenario, exact function-level coverage!)
        feat_tests = covering_tests_for_files(root, bug["app_files"], bug["own_tests"], bug.get("parent", ""), bug.get("commit", ""))
        # Filter to tests existing in `tree`
        feat_tests = [t for t in feat_tests if (tree / t).is_file()]
        # Skip test_kept_shapes.py (173s) ONLY if not in own_tests? No — keep it if it covers app_files!
        # Give generous timeout (240s) for slow tests like test_kept_shapes.
        if feat_tests:
            with ThreadPoolExecutor(max_workers=test_workers) as ex:
                futs = {ex.submit(run_one_feature_test, tree, t, tmpdir, 420): t for t in feat_tests}
                for fut in as_completed(futs):
                    t = futs[fut]
                    status, dt, _detail = fut.result()
                    check_seconds[t] = dt
                    if status == "fail":
                        caught.add(t)
                        run_count += 1
                    elif status == "drift":
                        drift_hits += 1
                    elif status == "pass":
                        run_count += 1

        if drift_hits > 0 and run_count == 0:
            return None, "api_drift_on_head"

        # 2. Scenario models (for worker bugs) — focused 28-model probe + own_tests in ONE pass (deep for save/undo!)
        if bug.get("has_worker") and (tree / "worker/test_scenario.py").is_file():
            head_models = {p.name for p in (root / "worker/scenario").glob("[0-9][0-9]_*.py")}
            avail_models = sorted(p.name for p in (tree / "worker/scenario").glob("[0-9][0-9]_*.py"))
            own_sc = {ot.split(":", 1)[1] for ot in bug.get("own_tests", []) if ot.startswith("scenario:")}
            if bug.get("save_undo"):
                # Single pass with deep=True on FAST_DEEP_MODELS + own_sc (captures BOTH level-1 AND deep in one boot!)
                want_set = set(FAST_DEEP_MODELS) | own_sc
                l1_models = [m for m in avail_models if m in want_set]
                rows, saw_drift = run_scenario_probe(tree, tmpdir, lanes=min(3, scenario_lanes), deep=True, models=l1_models)
                if saw_drift and not rows:
                    return None, "scenario_api_drift_on_head"
                for row in rows:
                    mod = row["model"]
                    if mod not in head_models:
                        continue
                    check_seconds[f"scenario:{mod}"] = row["seconds"]
                    if row["l1_failed"]:
                        caught.add(f"scenario:{mod}")
                    if row["deep_failed"]:
                        caught.add(f"scenario_deep:{mod}")
            else:
                l1_models = [m for m in avail_models if m in PROBE_SCENARIO_MODELS or m in own_sc]
                rows, saw_drift = run_scenario_probe(tree, tmpdir, lanes=min(3, scenario_lanes), deep=False, models=l1_models)
                if saw_drift and not rows:
                    return None, "scenario_api_drift_on_head"
                for row in rows:
                    mod = row["model"]
                    if mod not in head_models:
                        continue
                    check_seconds[f"scenario:{mod}"] = row["seconds"]
                    if row["l1_failed"]:
                        caught.add(f"scenario:{mod}")

        # 3. Viewport quick sections (for viewport bugs)
        if bug.get("has_viewport"):
            q_caught, q_dt, _q_st = run_viewport_quick_probe(
                tree, tmpdir, head_quick, bug.get("own_tests"), save_undo=bool(bug.get("save_undo")),
            )
            for q in q_caught:
                caught.add(q)
            check_seconds["quick:targeted"] = q_dt

        own = set(bug.get("own_tests", []))
        out = dict(bug)
        out["caught_by"] = sorted(caught)
        out["caught_by_without_own"] = sorted(caught - own)
        out["check_seconds"] = check_seconds
        return out, "ok"
    finally:
        subprocess.run(["pkill", "-KILL", "-f", re.escape(f"{tree}/")], capture_output=True)
        git(root, "worktree", "remove", "--force", "--force", str(tree))
        shutil.rmtree(tree, ignore_errors=True)
        shutil.rmtree(tmpdir, ignore_errors=True)
        git(root, "worktree", "prune")


# ---------------- Pareto optimizer & curve ----------------
def effective_units_for(chosen: set[str], units: dict[str, dict]) -> set[str]:
    """Expand scenario requires dependencies."""
    out = set(chosen)
    changed = True
    while changed:
        changed = False
        for u in list(out):
            for req in units.get(u, {}).get("requires", ()):
                if req not in out and req in units:
                    out.add(req)
                    changed = True
    return out


def wall_seconds_for(chosen: set[str], units: dict[str, dict], *, lanes: int = 6,
                     parse_s: float = 6.0, viewport_wall_s: float = 72.0,
                     viewport_lanes: int = 6, busy_factor: float = 1.0) -> float:
    """Simulate realistic wall-clock seconds on this Mac (6 shared TEST_LANES).
    Parse runs first (~6s). Then 6 viewport lanes (~72s each on idle Mac) and all selected feature tests +
    scenario lanes share TEST_LANES=6 slots (LPT scheduling)."""
    eff = effective_units_for(chosen, units)
    jobs: list[float] = [viewport_wall_s * busy_factor] * viewport_lanes

    # Scenario models pack into `sc_lanes` parallel FreeCAD processes (plus ~3s fixture setup each)
    sc_models = {u.split(":", 1)[1] for u in eff if u.startswith(("scenario:", "scenario_deep:"))}
    if sc_models:
        model_costs = []
        for m in sorted(sc_models):
            c = units.get(f"scenario:{m}", {}).get("seconds", 1.5)
            if f"scenario_deep:{m}" in eff:
                c += units.get(f"scenario_deep:{m}", {}).get("seconds", 2.0)
            model_costs.append(c)
        sc_lanes = min(4, max(1, len(model_costs)))
        bins = [3.5] * sc_lanes  # fixture setup overhead per scenario process
        for c in sorted(model_costs, reverse=True):
            i = bins.index(min(bins))
            bins[i] += c
        jobs.extend(b * busy_factor for b in bins)

    for u in eff:
        if units.get(u, {}).get("kind") == "feature":
            jobs.append(units[u]["seconds"] * busy_factor)

    # Greedy LPT scheduling on `lanes` shared slots
    slots = [0.0] * max(1, lanes)
    for j in sorted(jobs, reverse=True):
        i = slots.index(min(slots))
        slots[i] += j
    return round(parse_s * busy_factor + max(slots), 1)


def score_set(chosen: set[str], bugs: list[dict], units: dict[str, dict], *,
              use_without_own: bool = True, include_viewport_quick: bool = True) -> dict:
    """Score a chosen test set on `bugs`. Viewport quick lanes always run in the gate, so quick:* catches count."""
    eff = effective_units_for(chosen, units)
    key = "caught_by_without_own" if use_without_own else "caught_by"

    def is_caught(b: dict) -> bool:
        c = set(b.get(key, []))
        if c & eff:
            return True
        if include_viewport_quick and any(u.startswith("quick:") for u in c):
            return True
        return False

    tot_w = sum(b["weight"] for b in bugs) or 1.0
    caught_bugs = [b for b in bugs if is_caught(b)]
    missed_bugs = [b for b in bugs if not is_caught(b)]
    save_bugs = [b for b in bugs if b.get("save_undo")]
    will_bugs = [b for b in bugs if "william" in b.get("sources", [])]
    save_will = [b for b in bugs if b.get("save_undo") or "william" in b.get("sources", [])]

    return {
        "n_bugs": len(bugs),
        "n_caught": len(caught_bugs),
        "pct_caught": round(100.0 * len(caught_bugs) / max(1, len(bugs)), 1),
        "weight_caught": round(sum(b["weight"] for b in caught_bugs), 1),
        "weight_total": round(tot_w, 1),
        "pct_weight": round(100.0 * sum(b["weight"] for b in caught_bugs) / tot_w, 1),
        "save_caught": sum(1 for b in save_bugs if is_caught(b)),
        "save_total": len(save_bugs),
        "save_pct": round(100.0 * sum(1 for b in save_bugs if is_caught(b)) / max(1, len(save_bugs)), 1),
        "william_caught": sum(1 for b in will_bugs if is_caught(b)),
        "william_total": len(will_bugs),
        "william_pct": round(100.0 * sum(1 for b in will_bugs if is_caught(b)) / max(1, len(will_bugs)), 1),
        "save_or_william_caught": sum(1 for b in save_will if is_caught(b)),
        "save_or_william_total": len(save_will),
        "save_or_william_pct": round(100.0 * sum(1 for b in save_will if is_caught(b)) / max(1, len(save_will)), 1),
        "missed_worst": [
            {"id": b["id"], "weight": b["weight"], "save_undo": b.get("save_undo"), "sources": b.get("sources"), "title": b["title"]}
            for b in sorted(missed_bugs, key=lambda x: (-x["weight"], -int(bool(x.get("save_undo"))), x["id"]))[:10]
        ],
    }


def greedy_pareto_order(bugs: list[dict], units: dict[str, dict], *,
                        use_without_own: bool = True, allow_deep: bool = False,
                        gate_bugs: list[dict] | None = None,
                        two_stage: bool = False) -> list[tuple[str, float, float, str]]:
    """Greedy weighted budgeted set cover: pick the test unit maximizing (new weighted bugs / incremental CPU seconds).
    When two_stage=True:
      Stage 1 maximizes honest catches (without own test) — general cross-cutting tests for unseen bugs first.
      Stage 2 fills remaining budget by catching previously encountered bugs (with own test) + verified gate bugs.
    Returns list of (unit, added_weight, incr_cpu_s, stage_tag)."""
    candidates = [
        u for u, info in units.items()
        if info["kind"] in ("feature", "scenario") or (allow_deep and info["kind"] == "scenario_deep")
    ]
    # Note: viewport quick lanes always run in quicktest.sh, so quick:* bugs are already covered by viewport lanes.
    chosen: set[str] = set()
    order: list[tuple[str, float, float, str]] = []
    remaining = set(candidates)

    def run_stage(pool: list[dict], key: str, tag: str, weight_scale: float = 1.0):
        uncovered = {
            i: b["weight"] * weight_scale
            for i, b in enumerate(pool)
            if not any(u.startswith("quick:") for u in b.get(key, []))
            and not (set(b.get(key, [])) & effective_units_for(chosen, units))
        }
        bug_sets: dict[str, set[int]] = defaultdict(set)
        for i, b in enumerate(pool):
            if i not in uncovered:
                continue
            for u in b.get(key, []):
                if u in units:
                    bug_sets[u].add(i)
        while uncovered and remaining:
            best_u = None
            best_ratio = 0.0
            best_gain = 0.0
            best_cost = 1.0
            for u in remaining:
                new_eff = effective_units_for(chosen | {u}, units) - effective_units_for(chosen, units)
                covered_now = set()
                for nu in new_eff:
                    covered_now |= bug_sets.get(nu, set())
                covered_now &= uncovered.keys()
                if not covered_now:
                    continue
                gain = sum(uncovered[i] for i in covered_now)
                cost = sum(units[nu]["seconds"] for nu in new_eff)
                ratio = gain / max(0.5, cost)
                if ratio > best_ratio or (ratio == best_ratio and cost < best_cost):
                    best_u, best_ratio, best_gain, best_cost = u, ratio, gain, cost
            if best_u is None:
                break
            new_eff = effective_units_for(chosen | {best_u}, units) - effective_units_for(chosen, units)
            chosen.update(new_eff)
            remaining.difference_update(new_eff)
            for nu in new_eff:
                for i in list(bug_sets.get(nu, set())):
                    uncovered.pop(i, None)
            order.append((best_u, round(best_gain, 1), round(best_cost, 2), tag))

    if two_stage:
        run_stage(bugs, "caught_by_without_own", "honest", 1.0)
        run_stage(bugs, "caught_by", "known", 1.0)
        if gate_bugs:
            run_stage(gate_bugs, "caught_by", "gate", 0.5)
    else:
        run_stage(bugs, "caught_by_without_own" if use_without_own else "caught_by",
                  "honest" if use_without_own else "known", 1.0)
    return order


def pick_for_budget(order: list[tuple], units: dict[str, dict], budget_s: float) -> set[str]:
    chosen: set[str] = set()
    for item in order:
        u = item[0]
        trial = chosen | {u}
        if wall_seconds_for(trial, units) <= budget_s:
            chosen = trial
    return effective_units_for(chosen, units)


def draw_ascii_curve(points: list[tuple[float, float]], width: int = 58, height: int = 12, title: str = "") -> str:
    """Draw a compact ASCII curve: seconds across, % weighted bugs caught up."""
    if not points:
        return "(no points)"
    max_x = max(p[0] for p in points)
    max_x = max(max_x, 360.0)
    grid = [[" " for _ in range(width)] for _ in range(height)]
    # Plot stepped curve
    pts = sorted(points)
    for col in range(width):
        x = max_x * col / (width - 1)
        y = 0.0
        for px, py in pts:
            if px <= x:
                y = max(y, py)
        row = height - 1 - min(height - 1, max(0, int(round(y / 100.0 * (height - 1)))))
        grid[row][col] = "*"
    lines = [title] if title else []
    for r in range(height):
        pct = int(round(100 * (height - 1 - r) / (height - 1)))
        lines.append(f"{pct:3d}% |{''.join(grid[r])}|")
    lines.append("     +" + "-" * width + "+")
    ticks = [0, int(max_x / 4), int(max_x / 2), int(3 * max_x / 4), int(max_x)]
    tick_line = "      "
    pos = 0
    for t in ticks:
        col = int(round(t / max_x * (width - 1)))
        label = f"{t}s"
        if col > pos:
            tick_line += " " * (col - pos)
        tick_line += label
        pos = max(pos, col) + len(label)
    lines.append(tick_line)
    return "\n".join(lines)


def cmd_discover(args):
    cands, skipped, flake_counts = discover_bugs(ROOT)
    put_back = [b for b in cands if b["replay_mode"] != "gate_verdict"]
    gate = [b for b in cands if b["replay_mode"] == "gate_verdict"]
    print(f"Discovered {len(put_back)} put-back bugs + {len(gate)} verified gate bugs ({len(skipped)} skipped):")
    print("  Put-back modes:", Counter(b["replay_mode"] for b in put_back))
    print("  Put-back sev:  ", Counter(b["severity"] for b in put_back))
    print("  Put-back save: ", sum(1 for b in put_back if b["save_undo"]),
          "William:", sum(1 for b in put_back if "william" in b["sources"]),
          "Reviews:", sum(1 for b in put_back if "review" in b["sources"]))
    print("  Gate bugs:     ", len(gate), "save:", sum(1 for b in gate if b["save_undo"]))
    print("  Skipped reasons:", Counter(s["reason"].split(":")[0] for s in skipped).most_common(12))
    print("  Top flaky checks:", list(flake_counts.items())[:8])
    if args.list:
        for b in cands[:args.limit]:
            fl = ("W" if "william" in b["sources"] else ".") + ("S" if b["save_undo"] else ".") + ("R" if "review" in b["sources"] else ".") + ("G" if "gate" in b["sources"] else ".")
            print(f"  {b['date']} {b['id']:16s} [{fl}] {b['replay_mode']:17s} w={int(b['weight'])} {b['title'][:62]}")


def cmd_collect(args):
    cands, skipped, flake_counts = discover_bugs(ROOT)
    existing = {}
    if args.incremental and CORPUS_PATH.is_file():
        old = json.loads(CORPUS_PATH.read_text())
        # Keep only non-gate bugs that are still valid (refresh gate_verdict + metadata from discover_bugs!)
        cand_by_id = {b["id"]: b for b in cands}
        for b in old.get("bugs", []):
            if b["id"] in cand_by_id:
                merged = dict(b)
                # Refresh corrected severity / save_undo / weight metadata without re-running!
                for k in ("save_undo", "severity", "weight", "sources", "title"):
                    merged[k] = cand_by_id[b["id"]][k]
                existing[b["id"]] = merged
        print(f"Incremental mode: keeping {len(existing)} valid measured bugs (pruned stale flakes)", flush=True)

    # Prioritize: 1) save/undo, 2) head_reverse (cleanest on HEAD!), 3) cloud reviews & William, 4) newest date first!
    def prio(b: dict):
        d = b.get("date") or "0000-00-00"
        inv_date = "".join(chr(ord("9") - ord(c) + ord("0")) if c.isdigit() else c for c in d)
        return (
            0 if b["save_undo"] else 1,
            0 if b["replay_mode"] in ("head_reverse", "head_reverse_c1") else (1 if b["replay_mode"] == "historical_parent" else 2),
            0 if "review" in b["sources"] else (1 if "william" in b["sources"] else 2),
            inv_date,
        )

    cands_sorted = sorted(cands, key=prio)
    if args.only_modes:
        allowed = set(args.only_modes.split(","))
        cands_sorted = [b for b in cands_sorted if b["replay_mode"] in allowed]
    if args.max_bugs:
        cands_sorted = cands_sorted[:args.max_bugs]

    units = load_test_units(ROOT)
    head_quick = {p.stem for p in (ROOT / "viewport/tests/quick").glob("*.gd")}
    work_parent = Path(tempfile.mkdtemp(prefix="napkin-h840-", dir=ROOT / "scratch"))
    # Clean any stale worktrees left by an earlier interrupted collect run.
    for stale in (ROOT / "scratch").glob("napkin-h840-*"):
        if stale != work_parent and stale.is_dir():
            for wt in stale.glob("wt-*"):
                git(ROOT, "worktree", "remove", "--force", "--force", str(wt))
            shutil.rmtree(stale, ignore_errors=True)
    git(ROOT, "worktree", "prune")
    measured: list[dict] = []
    extra_skipped: list[dict] = list(skipped)
    # Checkpoint & final merge: always keep ALL existing bugs from corpus when --incremental is set
    import threading
    lock = threading.Lock()
    all_measured = {b["id"]: b for b in existing.values()}
    to_run = [b for b in cands_sorted if b["id"] not in all_measured]
    if args.limit_new:
        to_run = to_run[:args.limit_new]
    print(f"Measuring {len(to_run)} bugs (existing corpus: {len(all_measured)}) in {work_parent}...", flush=True)
    done_n = [0]

    def _run_one(bug):
        t0 = time.monotonic()
        res, status = measure_bug(
            ROOT, bug, work_parent, units, head_quick,
            scenario_lanes=args.scenario_lanes, test_workers=args.test_workers,
        )
        dt = round(time.monotonic() - t0, 1)
        with lock:
            done_n[0] += 1
            idx = done_n[0]
            if res is None:
                extra_skipped.append({
                    "id": bug["id"], "hid": bug.get("hid"), "date": bug.get("date"),
                    "sources": bug.get("sources", []), "save_undo": bug.get("save_undo", False),
                    "reason": status,
                })
                print(f"[{idx}/{len(to_run)}] SKIP {bug['id']} ({status}) in {dt}s", flush=True)
            else:
                all_measured[res["id"]] = res
                print(
                    f"[{idx}/{len(to_run)}] OK   {bug['id']} [{bug['replay_mode']}] "
                    f"caught={len(res['caught_by'])} honest={len(res['caught_by_without_own'])} in {dt}s",
                    flush=True,
                )
            _write_corpus(units, list(all_measured.values()), extra_skipped, flake_counts)

    try:
        if args.parallel_bugs > 1:
            with ThreadPoolExecutor(max_workers=args.parallel_bugs) as ex:
                list(ex.map(_run_one, to_run))
        else:
            for bug in to_run:
                _run_one(bug)
    finally:
        shutil.rmtree(work_parent, ignore_errors=True)

    _write_corpus(units, list(all_measured.values()), extra_skipped, flake_counts)
    print(f"Saved {len(all_measured)} measured bugs ({len(extra_skipped)} skipped) to {CORPUS_PATH.relative_to(ROOT)}")


def _write_corpus(units: dict, bugs: list[dict], skipped: list[dict], flake_counts: dict | None = None):
    # Refresh unit seconds from median measured seconds across clean runs where available
    samples: dict[str, list[float]] = defaultdict(list)
    for b in bugs:
        for u, s in (b.get("check_seconds") or {}).items():
            if u in units and isinstance(s, (int, float)) and s > 0:
                samples[u].append(float(s))
    merged_units = {}
    for u, info in units.items():
        row = dict(info)
        if u.startswith("scenario:") and u in samples and len(samples[u]) >= 2:
            vals = sorted(samples[u])
            row["measured_seconds"] = round(vals[len(vals) // 2], 2)
            # Update uncosted scenario models (not in scenario_cost.json) with real measured timing!
            if row["seconds"] == 1.5 and row["measured_seconds"] > 2.0:
                row["seconds"] = row["measured_seconds"]
        merged_units[u] = row
    head = git(ROOT, "rev-parse", "HEAD").stdout.strip()
    data = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "head_commit": head,
        "ncpu": os.cpu_count() or 8,
        "units": merged_units,
        "bugs": bugs,
        "skipped": skipped,
        "skipped_summary": dict(Counter(s["reason"].split(":")[0] for s in skipped)),
        "flakiest_checks": flake_counts or {},
    }
    CORPUS_PATH.write_text(json.dumps(data, indent=2) + "\n")


# Fast general-purpose safety backbone (contracts, properties, followers, restore points + 19 fast scenario models)
# packed after Pareto picks when parallel lane capacity remains within the budget.
CORE_BACKBONE_FILES = [
    "worker/test_op_contracts.py",
    "worker/test_properties.py",
    "worker/test_followers.py",
    "worker/test_restore_points.py",
]

CORE_BACKBONE_MODELS = [
    "10_selection.py", "20_push.py", "30_linked_edits.py", "40_mirror_move.py",
    "50_pin_rows.py", "70_assembly.py", "80_new_boards.py", "87_chamfer.py",
    "87_fillet.py", "89_solid_tools.py", "91_undo.py", "95_source_promotion.py",
    "97_plane_fit_refit.py", "99_bookcase.py", "99_grouped_undo.py",
    "99_reload_save_checks.py", "99_reopen_checks.py", "99_rows_and_copies.py",
    "99_save_checks.py",
]


def cmd_pick(args):
    corpus = json.loads(CORPUS_PATH.read_text())
    units = corpus["units"]
    all_bugs = corpus["bugs"]
    put_back = [b for b in all_bugs if b["replay_mode"] != "gate_verdict"]
    gate_bugs = [b for b in all_bugs if b["replay_mode"] == "gate_verdict"]

    with_own_n = sum(1 for b in put_back if b.get("caught_by"))
    without_own_n = sum(1 for b in put_back if b.get("caught_by_without_own"))
    print(f"Headline corpus (put-back bugs): {len(put_back)} bugs "
          f"({with_own_n} caught WITH own test, {without_own_n} caught WITHOUT own test = new kind of bug)")
    print(f"  Save/undo: {sum(1 for b in put_back if b['save_undo'])}, "
          f"William: {sum(1 for b in put_back if 'william' in b['sources'])}, "
          f"Reviews: {sum(1 for b in put_back if 'review' in b['sources'])}")
    print(f"Verified gate bugs (scored apart): {len(gate_bugs)} bugs "
          f"({sum(1 for b in gate_bugs if b['save_undo'])} save/undo)")

    # Stratified 1/3 holdout split on put-back bugs (proves set doesn't overfit to old bugs)
    rng = random.Random(840)
    buckets = defaultdict(list)
    for b in put_back:
        buckets[(bool(b["save_undo"]), "william" in b["sources"], bool(b.get("caught_by_without_own")))].append(b)
    train, holdout = [], []
    for _k, items in sorted(buckets.items()):
        items = list(items)
        rng.shuffle(items)
        cut = max(1, len(items) // 3) if len(items) >= 3 else 0
        holdout.extend(items[:cut])
        train.extend(items[cut:])
    print(f"Holdout split (put-back): {len(train)} train (2/3), {len(holdout)} holdout (1/3)")

    order_train = greedy_pareto_order(train, units, two_stage=True, gate_bugs=gate_bugs)
    order_full = greedy_pareto_order(put_back, units, two_stage=True, gate_bugs=gate_bugs)

    print("\nGreedy pick order (Stage 1 = honest/unseen bugs, Stage 2 = previously encountered, Stage 3 = gate):")
    for idx, (u, gain, cost, tag) in enumerate(order_full, 1):
        print(f"  {idx:2d}. [{tag:6s}] {u:44s} +{gain:4.1f}w / {cost:5.1f}s")

    # Add compact general safety backbone (contracts/properties/followers/restore_points + fast scenario models)
    # after greedy picks if budget permits
    picked_set = {x[0] for x in order_full}
    picked_tr = {x[0] for x in order_train}
    backbone_extra = [
        (f, 0.0, units[f]["seconds"], "backbone")
        for f in CORE_BACKBONE_FILES if f in units
    ] + [
        (f"scenario:{m}", 0.0, units[f"scenario:{m}"]["seconds"], "backbone")
        for m in CORE_BACKBONE_MODELS if f"scenario:{m}" in units
    ]
    backbone_order = list(order_full) + [x for x in backbone_extra if x[0] not in picked_set]
    backbone_train = list(order_train) + [x for x in backbone_extra if x[0] not in picked_tr]

    # Evaluate Pareto curve across wall-clock budgets (including 2m=120s, 4m=240s, 6m=360s)
    # Note: viewport-only baseline is ~78s (6s parse + 72s 6 lanes).
    budgets = [80, 100, 120, 150, 180, 210, 240, 300, 360]
    pts_with_own, pts_honest = [], []
    print("\nBudget | Idle s | Busy s | Put-back w/ own     | Put-back w/o own (new) | Save+Will (w/ own) | Holdout (w/ / w/o) | Gate (apart)")
    for b_s in budgets:
        sel = pick_for_budget(backbone_order, units, b_s)
        sel_tr = pick_for_budget(backbone_train, units, b_s)
        idle_s = wall_seconds_for(sel, units, busy_factor=1.0)
        busy_s = wall_seconds_for(sel, units, busy_factor=1.6)
        sw = score_set(sel, put_back, units, use_without_own=False)
        sh = score_set(sel, put_back, units, use_without_own=True)
        sho_w = score_set(sel_tr, holdout, units, use_without_own=False)
        sho_h = score_set(sel_tr, holdout, units, use_without_own=True)
        sg = score_set(sel, gate_bugs, units, use_without_own=False)
        pts_with_own.append((idle_s, sw["pct_weight"]))
        pts_honest.append((idle_s, sh["pct_weight"]))
        print(
            f"{b_s:4d} s | {idle_s:6.1f} | {busy_s:6.1f} | "
            f"{sw['n_caught']:2d}/{sw['n_bugs']:2d} ({sw['pct_weight']:5.1f}% w) | "
            f"{sh['n_caught']:2d}/{sh['n_bugs']:2d} ({sh['pct_weight']:5.1f}% w)     | "
            f"{sw['save_or_william_caught']:2d}/{sw['save_or_william_total']:2d} ({sw['save_or_william_pct']:5.1f}%)    | "
            f"{sho_w['n_caught']:2d}/{sho_w['n_bugs']:2d} / {sho_h['n_caught']:2d}/{sho_h['n_bugs']:2d}        | "
            f"{sg['n_caught']:2d}/{sg['n_bugs']:2d} ({sg['pct_weight']:4.1f}%)"
        )

    print("\n" + draw_ascii_curve(pts_with_own, title="Pareto curve — PUT-BACK WITH OWN TEST (previously encountered bugs), weighted %:"))
    print("\n" + draw_ascii_curve(pts_honest, title="Pareto curve — PUT-BACK WITHOUT OWN TEST (new kind of bug), weighted %:"))

    # Detailed comparison for 2, 4, and 6 minutes
    for mins in (2.0, 4.0, 6.0):
        sel = pick_for_budget(backbone_order, units, mins * 60)
        sw = score_set(sel, put_back, units, use_without_own=False)
        sh = score_set(sel, put_back, units, use_without_own=True)
        sg = score_set(sel, gate_bugs, units, use_without_own=False)
        idle_s = wall_seconds_for(sel, units, busy_factor=1.0)
        busy_s = wall_seconds_for(sel, units, busy_factor=1.6)
        feats = sorted(u for u in sel if units[u]["kind"] == "feature")
        mods = sorted(u.split(":", 1)[1] for u in sel if units[u]["kind"] == "scenario")
        print(f"\n=== {mins:g}-minute set ({idle_s}s idle / {busy_s}s busy; {len(feats)} feature tests, {len(mods)} scenario models) ===")
        print(f"  Put-back WITH own test:    {sw['n_caught']}/{sw['n_bugs']} ({sw['pct_caught']}%, weighted {sw['pct_weight']}%); "
              f"Save: {sw['save_caught']}/{sw['save_total']} ({sw['save_pct']}%), William: {sw['william_caught']}/{sw['william_total']} ({sw['william_pct']}%), "
              f"Save+William: {sw['save_or_william_caught']}/{sw['save_or_william_total']} ({sw['save_or_william_pct']}%)")
        print(f"  Put-back WITHOUT own test: {sh['n_caught']}/{sh['n_bugs']} ({sh['pct_caught']}%, weighted {sh['pct_weight']}%); "
              f"Save: {sh['save_caught']}/{sh['save_total']} ({sh['save_pct']}%), William: {sh['william_caught']}/{sh['william_total']} ({sh['william_pct']}%)")
        print(f"  Verified gate bugs apart:  {sg['n_caught']}/{sg['n_bugs']} ({sg['pct_caught']}%, weighted {sg['pct_weight']}%)")
        if mins == args.minutes:
            if sw["save_or_william_pct"] < 80.0 or sw["save_pct"] < 80.0 or sw["william_pct"] < 80.0:
                print("  NOTE: Below 80% on at least one of save / William / combined — report this FIRST to William!")
            print("  Worst bugs let through to night (WITH own test):")
            for m in sw["missed_worst"][:8]:
                print(f"    w={int(m['weight'])} save={m['save_undo']} {m['sources']} {m['id']}: {m['title'][:72]}")

    # Evaluate P116 deep save/undo checks on the chosen models
    chosen = pick_for_budget(backbone_order, units, args.minutes * 60)
    chosen_feats = sorted(u for u in chosen if units[u]["kind"] == "feature")
    chosen_models = sorted(u.split(":", 1)[1] for u in chosen if units[u]["kind"] == "scenario")
    chosen_with_deep = set(chosen) | {f"scenario_deep:{m}" for m in chosen_models if f"scenario_deep:{m}" in units}
    deep_idle_s = wall_seconds_for(chosen_with_deep, units, busy_factor=1.0)
    deep_busy_s = wall_seconds_for(chosen_with_deep, units, busy_factor=1.6)
    deep_catches = [b["id"] for b in all_bugs if any(u.startswith("scenario_deep:") for u in b.get("caught_by", []))]
    print(f"\nP116 Save/Undo deep checks on chosen {len(chosen_models)} models: "
          f"{deep_idle_s}s idle / {deep_busy_s}s busy (vs {wall_seconds_for(chosen, units)}s ordinary); "
          f"caught deep-only gate regressions: {deep_catches}")

    # Determine which slow (>30s) covering tests earned their time vs should be deferred to night
    all_caught_units = set()
    for b in all_bugs:
        all_caught_units.update(b.get("caught_by", []))
    covering_max_s = 30
    # Keep worker/test_undo_untouched.py for save/undo merges as well; defer only genuinely zero-catch slow monoliths
    slow_earned = sorted(
        u for u, info in units.items()
        if info["kind"] == "feature" and info["seconds"] > covering_max_s
        and (u in chosen_feats or u in all_caught_units or u == "worker/test_undo_untouched.py")
        and u not in ("worker/test_kept_shapes.py", "worker/test_partdesign_bodies.py")
    )
    slow_deferred = sorted(
        u for u, info in units.items()
        if info["kind"] == "feature" and info["seconds"] > covering_max_s and u not in slow_earned
    )
    print(f"Covering policy (ordinary merge): covering tests <= {covering_max_s}s always run when their code changes;")
    print(f"  slow (>30s) earned covering tests kept: {slow_earned}")
    print(f"  slow (>30s) covering tests deferred to night (0 real bugs caught): {slow_deferred}")

    if args.write:
        out_dense = {
            "files": chosen_feats,
            "models": chosen_models,
            "lanes": 4,
            "budget_minutes": args.minutes,
            "covering_max_seconds": covering_max_s,
            "covering_keep": slow_earned,
            "covering_defer": slow_deferred,
            "scenario_on_worker_change": "dense_plus_changed",
        }
        DENSE_PATH.write_text(json.dumps(out_dense, indent=2) + "\n")
        print(f"\nWrote {len(chosen_feats)} files, {len(chosen_models)} models, and covering policy to {DENSE_PATH.relative_to(ROOT)}")


def cmd_replay(args):
    """Replay the last N app merges on main: compare tests chosen, idle/busy minutes, and misses before vs after."""
    sys.path.insert(0, str(ROOT / "tools"))
    import test_scope

    corpus = json.loads(CORPUS_PATH.read_text()) if CORPUS_PATH.is_file() else {"units": load_test_units(ROOT), "bugs": []}
    units = corpus["units"]
    # Real scenario timings: include measured ~35s for the 9 uncosted 99_outside_edits_* models
    all_sc_models = sorted(p.name for p in (ROOT / "worker/scenario").glob("[0-9][0-9]_*.py"))
    sc_costs = json.loads(SCENARIO_COST_PATH.read_text()).get("models", {}) if SCENARIO_COST_PATH.is_file() else {}
    full_sc_units = {}
    for m in all_sc_models:
        if m in sc_costs:
            s = float(sc_costs[m]["seconds"])
            ds = float(sc_costs[m].get("deep_seconds", s * 2.5))
        elif m.startswith("99_outside_edits_") or m == "99_mirrored_pair_rows.py":
            s = units.get(f"scenario:{m}", {}).get("measured_seconds", 36.0)
            ds = s * 1.8
        else:
            s = units.get(f"scenario:{m}", {}).get("measured_seconds", 3.0)
            ds = s * 2.2
        full_sc_units[f"scenario:{m}"] = {"kind": "scenario", "model": m, "seconds": round(s, 2), "requires": []}
        full_sc_units[f"scenario_deep:{m}"] = {"kind": "scenario_deep", "model": m, "seconds": round(max(0.5, ds - s), 2), "requires": [f"scenario:{m}"]}
    replay_units = {**units, **full_sc_units}

    # Old dense set from main (before H840)
    old_dense_r = git(ROOT, "show", "main:tests/dense_set.json")
    old_dense = json.loads(old_dense_r.stdout) if old_dense_r.returncode == 0 else json.loads(DENSE_PATH.read_text())
    new_dense = json.loads(DENSE_PATH.read_text())

    # Index gate failures by commit to see what failed on any replayed merge
    common = common_git_dir(ROOT)
    gate_fails_by_head: dict[str, set[str]] = defaultdict(set)
    vpath = common / "napkin-gate-verdicts.jsonl"
    if vpath.is_file():
        for raw in vpath.read_text(errors="replace").splitlines():
            if not raw.strip():
                continue
            try:
                r = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if r.get("verdict") == "fail" and r.get("head"):
                for f in r.get("failed_files") or []:
                    gate_fails_by_head[r["head"]].add(f)

    # Walk last N app merges on main
    log = git(ROOT, "log", "--first-parent", "--format=%H\t%P\t%cs\t%s", "-n", str(args.count * 4), "main").stdout.splitlines()
    rows = []
    for line in log:
        parts = line.split("\t", 3)
        if len(parts) < 4 or not parts[1]:
            continue
        sha, parents, date, subj = parts
        p1 = parents.split()[0]
        changed = [f for f in git(ROOT, "diff", "--name-only", p1, sha).stdout.splitlines() if f]
        app = [f for f in changed if not test_scope.is_tools_file(f)]
        if not app:
            continue

        # BEFORE: old dense + ALL covering tests + ALL 119 scenario models whenever test_scenario.py covered
        sel_old = test_scope.select_tests(str(ROOT), changed, base=p1, apply_budget=False) if "apply_budget" in test_scope.select_tests.__code__.co_varnames else test_scope.select_tests(str(ROOT), changed, base=p1)
        if sel_old["unmapped"]:
            before_feats = {u for u, info in replay_units.items() if info["kind"] == "feature"}
            before_sc = set(all_sc_models)
        else:
            before_feats = (set(old_dense["files"]) | set(sel_old["tests"])) - {"worker/test_scenario.py"}
            before_sc = set(all_sc_models) if "worker/test_scenario.py" in sel_old["tests"] else set(old_dense["models"])
        before_set = {f for f in before_feats if f in replay_units} | {f"scenario:{m}" for m in before_sc}
        if sel_old["deep"]:
            before_set |= {f"scenario_deep:{m}" for m in before_sc}

        # AFTER: new Pareto dense + ONLY earned covering tests + dense scenario models (+ changed scenario models, or all if test_scenario/context changed)
        if "apply_budget" in test_scope.select_tests.__code__.co_varnames:
            sel_new = test_scope.select_tests(str(ROOT), changed, base=p1, apply_budget=True)
            after_feats = (set(new_dense["files"]) | set(sel_new["tests"])) - {"worker/test_scenario.py"}
            if sel_new["unmapped"]:
                after_feats = {u for u, info in replay_units.items() if info["kind"] == "feature"}
                after_sc = set(all_sc_models)
            elif sel_new.get("all_scenarios"):
                after_sc = set(all_sc_models)
            else:
                after_sc = set(new_dense["models"]) | set(sel_new.get("scenario_models", []))
            after_deep = sel_new["deep"]
        else:
            # Preview using new_dense rules directly
            defer = set(new_dense.get("covering_defer", []))
            changed_set = set(changed)
            kept_cov = {t for t in sel_old["tests"] if t not in defer or t in changed_set}
            after_feats = (set(new_dense["files"]) | kept_cov) - {"worker/test_scenario.py"}
            changed_sc = {Path(f).name for f in changed if f.startswith("worker/scenario/") and re.match(r"^\d\d_", Path(f).name)}
            full_sc_trigger = any(f in ("worker/test_scenario.py", "worker/scenario/context.py") for f in changed) or bool(sel_old["unmapped"])
            if sel_old["unmapped"]:
                after_feats = {u for u, info in replay_units.items() if info["kind"] == "feature"}
            after_sc = set(all_sc_models) if full_sc_trigger else (set(new_dense["models"]) | changed_sc)
            after_deep = sel_old["deep"]

        after_set = {f for f in after_feats if f in replay_units} | {f"scenario:{m}" for m in after_sc}
        if after_deep:
            after_set |= {f"scenario_deep:{m}" for m in after_sc}

        b_idle = wall_seconds_for(before_set, replay_units, busy_factor=1.0)
        b_busy = wall_seconds_for(before_set, replay_units, busy_factor=1.6)
        a_idle = wall_seconds_for(after_set, replay_units, busy_factor=1.0)
        a_busy = wall_seconds_for(after_set, replay_units, busy_factor=1.6)

        # Check if any corpus bug from this commit would have been missed by AFTER
        commit_bugs = [b for b in corpus.get("bugs", []) if b.get("commit", "").startswith(sha[:8]) or (b.get("hid") and b["hid"] in subj)]
        let_through = []
        for b in commit_bugs:
            if b["replay_mode"] == "gate_verdict":
                continue
            cb = set(b.get("caught_by", []))
            if cb and not (cb & after_set) and not any(u.startswith("quick:") for u in cb):
                let_through.append(b["id"])

        rows.append({
            "date": date, "sha": sha[:8], "subj": subj[:48], "deep": after_deep,
            "b_feats": len(before_feats), "b_sc": len(before_sc), "b_idle": b_idle, "b_busy": b_busy,
            "a_feats": len(after_feats), "a_sc": len(after_sc), "a_idle": a_idle, "a_busy": a_busy,
            "let_through": let_through,
        })
        if len(rows) >= args.count:
            break

    print(f"Replay of last {len(rows)} app merges on main (idle / busy=1.6x wall-clock minutes):")
    print(f"{'Date':10s} {'SHA':8s} {'Deep':4s} | {'Before (f/sc, idle/busy)':26s} | {'After (f/sc, idle/busy)':25s} | {'Let through':12s} | Subject")
    for r in rows:
        lt = ",".join(r["let_through"]) if r["let_through"] else "-"
        print(
            f"{r['date']:10s} {r['sha']:8s} {('DEEP' if r['deep'] else 'ord '):4s} | "
            f"{r['b_feats']:2d}f/{r['b_sc']:3d}sc {r['b_idle']/60:4.1f}m/{r['b_busy']/60:4.1f}m   | "
            f"{r['a_feats']:2d}f/{r['a_sc']:3d}sc {r['a_idle']/60:4.1f}m/{r['a_busy']/60:4.1f}m  | "
            f"{lt:12s} | {r['subj']}"
        )
    ord_rows = [r for r in rows if not r["deep"]]
    deep_rows = [r for r in rows if r["deep"]]
    if ord_rows:
        print(f"\nOrdinary merges ({len(ord_rows)}): median before {sorted(r['b_idle'] for r in ord_rows)[len(ord_rows)//2]/60:.1f}m idle "
              f"-> after {sorted(r['a_idle'] for r in ord_rows)[len(ord_rows)//2]/60:.1f}m idle "
              f"({sorted(r['a_busy'] for r in ord_rows)[len(ord_rows)//2]/60:.1f}m busy)")
    if deep_rows:
        print(f"Save/undo deep merges ({len(deep_rows)}): median before {sorted(r['b_idle'] for r in deep_rows)[len(deep_rows)//2]/60:.1f}m idle "
              f"-> after {sorted(r['a_idle'] for r in deep_rows)[len(deep_rows)//2]/60:.1f}m idle "
              f"({sorted(r['a_busy'] for r in deep_rows)[len(deep_rows)//2]/60:.1f}m busy)")
    print(f"Total bugs let through across {len(rows)} merges: {sum(len(r['let_through']) for r in rows)}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    p_disc = sub.add_parser("discover")
    p_disc.add_argument("--list", action="store_true")
    p_disc.add_argument("--limit", type=int, default=80)

    p_col = sub.add_parser("collect")
    p_col.add_argument("--incremental", action="store_true")
    p_col.add_argument("--only-modes", default="", help="comma-separated replay_modes to run")
    p_col.add_argument("--max-bugs", type=int, default=150)
    p_col.add_argument("--limit-new", type=int, default=0, help="measure at most N new bugs in this run")
    p_col.add_argument("--parallel-bugs", type=int, default=1)
    p_col.add_argument("--scenario-lanes", type=int, default=4)
    p_col.add_argument("--test-workers", type=int, default=4)

    p_pick = sub.add_parser("pick")
    p_pick.add_argument("--minutes", type=float, default=4.0)
    p_pick.add_argument("--write", action="store_true")

    p_rep = sub.add_parser("replay")
    p_rep.add_argument("--count", type=int, default=20)

    args = p.parse_args(argv)
    if args.cmd == "discover":
        cmd_discover(args)
    elif args.cmd == "collect":
        cmd_collect(args)
    elif args.cmd == "pick":
        cmd_pick(args)
    elif args.cmd == "replay":
        cmd_replay(args)


if __name__ == "__main__":
    main()

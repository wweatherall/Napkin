#!/usr/bin/env python3
"""Extract per-job records, git blame 14-day survival, landmines, and partial work for H200+ merged jobs.

Rerunnable from the repo root or a linked worktree. Writes:
  probes/H542-job-quality/raw_jobs.json
  probes/H542-job-quality/correction_pairs.json
"""

from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

PROBE_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = PROBE_DIR.parent.parent


def git(*args: str, check: bool = True) -> str:
    res = subprocess.run(
        ["git", *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=check,
    )
    return res.stdout


def common_git_dir() -> pathlib.Path:
    p = pathlib.Path(git("rev-parse", "--git-common-dir").strip())
    if not p.is_absolute():
        p = (REPO_ROOT / p).resolve()
    return p


def is_app_code(path: str) -> bool:
    if path.startswith("worker/") and path.endswith(".py"):
        if path.startswith("worker/scenario/") or path.startswith("worker/tests/"):
            return False
        name = os.path.basename(path)
        return not name.startswith("test_")
    if path.startswith("viewport/") and path.endswith(".gd"):
        if path.startswith("viewport/tests/"):
            return False
        name = os.path.basename(path)
        return not name.startswith("test_")
    if path.startswith("tools/") and path.endswith(".py"):
        name = os.path.basename(path)
        return not name.startswith("test_")
    return False


def is_test_code(path: str) -> bool:
    if path.startswith("tests/") or path.startswith("viewport/tests/") or path.startswith("worker/scenario/") or path.startswith("worker/tests/"):
        return True
    name = os.path.basename(path)
    if (path.startswith("worker/") or path.startswith("tools/")) and name.startswith("test_") and path.endswith(".py"):
        return True
    if path.startswith("viewport/") and name.startswith("test_") and path.endswith(".gd"):
        return True
    return False


def parse_handoffs() -> dict[str, dict]:
    """Parse briefs and responses from docs/handoff-archive.md and docs/handoff/*.md."""
    texts: list[str] = []
    archive = REPO_ROOT / "docs" / "handoff-archive.md"
    if archive.exists():
        texts.append(archive.read_text(errors="replace"))
    handoff_dir = REPO_ROOT / "docs" / "handoff"
    if handoff_dir.exists():
        for p in sorted(handoff_dir.glob("*.md")):
            texts.append(p.read_text(errors="replace"))

    entries: dict[str, dict] = {}
    heading_re = re.compile(r"^### (H\d+)\s*[—–-]\s*(.+)$", re.M)
    for text in texts:
        matches = list(heading_re.finditer(text))
        for i, m in enumerate(matches):
            jid = m.group(1)
            title = m.group(2).strip()
            start = m.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            block = text[start:end].strip()

            # Split brief vs response (Response: or Result: or worker section)
            resp_match = re.search(r"^(?:Response|Worker response|Answer)\s*:", block, re.M | re.I)
            if resp_match:
                brief_text = block[: resp_match.start()]
                response_text = block[resp_match.start() :]
            else:
                brief_text = block
                response_text = ""

            meta_line = re.search(
                r"^Author:\s*([^|\n]+?)\s*\|\s*Date:\s*([^|\n]+?)\s*\|\s*Status:\s*([^|\n]+?)(?:\s*\|\s*For:\s*([^\n]+))?$",
                brief_text,
                re.M,
            )
            author = meta_line.group(1).strip() if meta_line else ""
            date_str = meta_line.group(2).strip() if meta_line else ""
            status = meta_line.group(3).strip() if meta_line else ""
            for_raw = (meta_line.group(4) or "").strip() if meta_line else ""

            kind_m = re.search(r"^Kind:\s*(.+)$", brief_text, re.M)
            kind_raw = kind_m.group(1).strip() if kind_m else ""

            refs_m = re.search(r"^References:\s*(.+?)(?=\n[A-Z][a-zA-Z ]+:|\n\n|\Z)", brief_text, re.M | re.S)
            references = refs_m.group(1).strip() if refs_m else ""

            result_m = re.search(r"^Result:\s*(.+)$", block, re.M)
            result_line = result_m.group(1).strip() if result_m else ""

            follow_ups = re.findall(r"^Follow-up:\s*(.+)$", block, re.M)
            changed_m = re.search(r"^Changed from the brief:\s*(.+?)(?=\n[A-Z][a-zA-Z ]+:|\n\n|\Z)", block, re.M | re.S)
            changed_from_brief = changed_m.group(1).strip() if changed_m else ""

            # Parse size and brand from For:
            for_low = for_raw.lower()
            size = "pre-P89" if for_low else "unknown"
            for s in ("large", "medium", "small"):
                if re.search(rf"\b{s}\b", for_low):
                    size = s
                    break
            brand_pinned = ""
            for b in ("claude", "codex", "gemini", "opus", "sonnet", "sol", "astra", "neon", "hydrogen"):
                if re.search(rf"\b{b}\b", for_low):
                    brand_pinned = b
                    break

            # Open questions in brief (question marks in Request/References or explicit Q-items)
            req_m = re.search(r"^Request\b.*$", brief_text, re.M | re.S)
            req_text = req_m.group(0) if req_m else brief_text
            brief_q_marks = req_text.count("?")
            brief_refs_jobs = sorted(set(re.findall(r"\bH\d+\b", brief_text)) - {jid})
            brief_refs_rulings = sorted(set(re.findall(r"\b[ADGIMPQUW]\d+[a-z]?\b", brief_text)))

            entries[jid] = {
                "job": jid,
                "title": title,
                "author": author,
                "date": date_str,
                "status": status,
                "for_raw": for_raw,
                "size": size,
                "brand_pinned": brand_pinned,
                "kind_raw": kind_raw,
                "references": references,
                "result_line": result_line,
                "follow_ups": follow_ups,
                "changed_from_brief": changed_from_brief,
                "brief_words": len(brief_text.split()),
                "response_words": len(response_text.split()),
                "brief_q_marks": brief_q_marks,
                "brief_refs_jobs": brief_refs_jobs,
                "brief_refs_rulings": brief_refs_rulings,
                "brief_text": brief_text,
                "response_text": response_text,
            }
    return entries


def normalize_model(model_raw: str | None, agent: str | None) -> tuple[str, str]:
    """Return (model_family, thinking_level)."""
    if not model_raw:
        return ("unknown", "unknown")
    m = model_raw.strip().lower()
    if "opus" in m:
        return ("opus", "default")
    if "sonnet" in m:
        return ("sonnet", "default")
    if "haiku" in m:
        return ("haiku", "default")
    if "astra" in m:
        return ("astra", "default")
    if "sol" in m:
        return ("sol", "default")
    if "terra" in m:
        return ("terra", "default")
    if "hydrogen" in m:
        lvl = "high" if "high" in m else ("low" if "low" in m else "medium")
        return ("hydrogen", lvl)
    if "neon" in m:
        lvl = "high" if "high" in m else ("low" if "low" in m else "medium")
        return ("neon", lvl)
    return (m, "unknown")


def normalize_kind(kind_raw: str | None, title: str) -> str:
    k = (kind_raw or "").strip().lower()
    t = title.lower()
    if k.startswith("bug") or k.startswith("fix"):
        return "bug"
    if k.startswith("refactor"):
        return "refactor"
    if k.startswith("feature"):
        return "feature"
    if k.startswith("research") or k.startswith("probe") or k.startswith("measure") or k.startswith("spike") or k.startswith("trial"):
        return "research"
    if k.startswith("design"):
        return "design"
    if k.startswith("tool") or k.startswith("workflow") or k.startswith("build") or k.startswith("principles") or k.startswith("feedback"):
        return "tooling"
    if k.startswith("perf"):
        return "performance"
    if k.startswith("test"):
        return "tests"
    if k.startswith("doc") or k.startswith("transcription"):
        return "docs"
    # Infer from title when kind is missing
    if any(w in t for w in ("fix ", "bug", "crash", "vanish", "broken", "wrong ", "reject", "fails", "fail ", "error", "mismatch", "doesn't", "won't", "can't")):
        return "bug"
    if any(w in t for w in ("refactor", "split ", "extract ", "clean up", "tidy", "simplify", "unify", "dedup", "consolidat")):
        return "refactor"
    if any(w in t for w in ("probe", "measure", "audit", "inventory", "digest", "benchmark", "investigate")):
        return "research"
    if any(w in t for w in ("hopper", "board", "metrics", "integrator", "job.py", "brief", "tooling", "hook", "coverage", "test_")):
        return "tooling"
    if any(w in t for w in ("design", "mockup", "mock-up", "proposal", "plan ")):
        return "design"
    return "feature"


def parse_merge_integrator(sha: str) -> tuple[str, str, int]:
    """Return (merge_integrator_session, merge_integrator_model, commit_unix_ts) for a merge commit."""
    if not sha:
        return ("unknown", "unknown", 0)
    try:
        out = git("show", "-s", "--format=%ct%n%B", sha)
    except subprocess.CalledProcessError:
        return ("unknown", "unknown", 0)
    lines = out.splitlines()
    ts = int(lines[0]) if lines and lines[0].isdigit() else 0
    body = "\n".join(lines[1:])
    m = re.search(r"Merged by tools/integrate\.py \(([^)]+)\)", body)
    session = m.group(1).strip() if m else "unknown"
    m2 = re.search(r"Co-Authored-By:\s*([^\n<]+)", body)
    co = m2.group(1).strip() if m2 else ""
    if "Opus" in co or "opus" in session.lower():
        model = "opus"
    elif "Sonnet" in co or "sonnet" in session.lower():
        model = "sonnet"
    elif "Gemini" in co or "gemini" in session.lower():
        model = "gemini"
    elif "Codex" in co or "codex" in session.lower():
        model = "codex"
    else:
        model = normalize_integrator(session)
    return (session, model, ts)


def normalize_integrator(raw: str) -> str:
    r = (raw or "").strip().lower()
    if not r or r == "unknown":
        return "unknown"
    if "hopper" in r:
        return "hopper"
    if "opus" in r or "claude" in r or "comitatus-03" in r or r.startswith("integrator-"):
        return "opus"
    if "sonnet" in r:
        return "sonnet"
    if "gemini" in r or "neon" in r or "hydrogen" in r:
        return "gemini"
    if "codex" in r or "sol" in r or "astra" in r:
        return "codex"
    if "william" in r:
        return "william"
    return r


def scan_landmines_and_domain(sha: str, response_text: str, changed_files: list[str]) -> dict:
    """Scan added app-code lines for landmines and domain flags (FreeCAD internals, geometry, undo/doc)."""
    landmines: dict[str, list[str]] = defaultdict(list)
    freecad_signals: set[str] = set()
    touches_geometry = False
    touches_undo_doc = False

    if sha:
        try:
            diff_text = git("diff", f"{sha}^1", sha, "--", "worker/", "viewport/", "tools/")
        except subprocess.CalledProcessError:
            diff_text = ""
    else:
        diff_text = ""

    cur_file = ""
    cur_app = False
    func_lines = 0
    func_name = ""
    func_file = ""
    func_max: tuple[int, str] = (0, "")

    added_code_lines: list[tuple[str, str]] = []
    app_added_count = 0
    app_deleted_count = 0
    test_added_count = 0

    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            if func_lines > 80:
                landmines["very_long_functions"].append(f"{func_file}:{func_name} (+{func_lines} lines)")
            func_lines = 0
            func_name = ""
            m = re.search(r" b/(.+)$", line)
            cur_file = m.group(1) if m else ""
            cur_app = is_app_code(cur_file)
            continue
        if line.startswith("+++") or line.startswith("---") or line.startswith("@@"):
            continue
        if line.startswith("+"):
            code = line[1:]
            if cur_app:
                app_added_count += 1
                added_code_lines.append((cur_file, code))

                # Domain flags
                if any(k in code for k in ("PartDesign::", "Part::", "App::", "recompute(", "openTransaction", "commitTransaction", "SubShapeBinder", "TopoShape", "makeFillet", "makeChamfer", "Placement", "Tip", "Group", "Sketcher::", "FreeCAD.")):
                    for kw in ("PartDesign::", "Part::", "App::", "recompute", "Transaction", "SubShapeBinder", "TopoShape", "Placement", "Sketcher::"):
                        if kw in code:
                            freecad_signals.add(kw)
                if any(k in code for k in ("Vector3", "Basis", "Transform3D", "dot(", "cross(", "normal", "plane", "intersect", "ray", "polygon", "arc", "bezier", "fillet", "chamfer", "loft", "sweep", "extrude", "bbox", "BoundBox")):
                    touches_geometry = True
                if any(k in code for k in ("undo", "redo", "openTransaction", "commitTransaction", "abortTransaction", "sync(", "replay", "Document", "save(", "autosave", "branch", "epoch", "history")):
                    touches_undo_doc = True

                stripped = code.strip()
                # Track function length in added code
                fm = re.match(r"^(?:def|func)\s+([A-Za-z0-9_]+)\s*\(", stripped)
                if fm:
                    if func_lines > 80:
                        landmines["very_long_functions"].append(f"{func_file}:{func_name} (+{func_lines} lines)")
                    func_name = fm.group(1)
                    func_file = cur_file
                    func_lines = 1
                elif func_name:
                    func_lines += 1
                    if func_lines > func_max[0]:
                        func_max = (func_lines, f"{func_file}:{func_name}")

                # 1. Test-only hooks in app code
                if not stripped.startswith("#") and re.search(r"\b(test_mode|_for_test|is_test|TEST_MODE|running_tests|headless_test)\b", code):
                    landmines["test_only_hooks"].append(f"{cur_file}: {stripped[:70]}")

                # 2. Broad excepts (Python)
                if cur_file.endswith(".py") and re.match(r"^except(?:\s+(?:Exception|BaseException)\b|\s*:)", stripped):
                    landmines["broad_excepts"].append(f"{cur_file}: {stripped[:70]}")

                # 3. Reaching through objects (4+ chained attributes or ._private on another object)
                if not stripped.startswith("#") and not stripped.startswith('"') and not stripped.startswith("'"):
                    if re.search(r"\b[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]*\b", code):
                        if not any(ok in code for ok in ("os.path.", "sys.", "Part.", "FreeCAD.", "Math.", "Vector3.", "Transform3D.", "Color.", "Input.", "DisplayServer.", "RenderingServer.")):
                            landmines["reaching_through_objects"].append(f"{cur_file}: {stripped[:70]}")
                    elif re.search(r"\b(?!self\b|cls\b)[a-z_][a-z0-9_]*\._[a-z][a-z0-9_]*\b", code):
                        landmines["reaching_through_objects"].append(f"{cur_file}: {stripped[:70]}")

                # 4. Magic numbers outside Tunables / constants
                if not stripped.startswith("#") and not re.match(r"^(?:const\s+)?[A-Z][A-Z0-9_]*\s*[:=]", stripped) and "tunable" not in code.lower():
                    nums = re.findall(r"(?<![A-Za-z0-9_.])(-?\d+\.\d+(?:e[+-]?\d+)?|\d+e[+-]?\d+)(?![A-Za-z0-9_])", code)
                    weird = [n for n in nums if n not in ("0.0", "1.0", "-1.0", "2.0", "0.5", "-0.5", "100.0", "0.001", "1000.0", "180.0", "360.0", "90.0")]
                    if weird and not any(k in code for k in ("Color(", "Vector3(", "Vector2(", "rad_to_deg", "deg_to_rad")):
                        landmines["magic_numbers"].append(f"{cur_file}: {weird[0]} in {stripped[:60]}")
            elif is_test_code(cur_file):
                test_added_count += 1
        elif line.startswith("-") and cur_app:
            app_deleted_count += 1

    if func_lines > 80:
        landmines["very_long_functions"].append(f"{func_file}:{func_name} (+{func_lines} lines)")

    # 5. Duplicated logic (exact repeated non-trivial 4-line windows in added app code)
    norm_lines = [(f, re.sub(r"\s+", " ", c.strip())) for f, c in added_code_lines if len(c.strip()) > 20 and not c.strip().startswith("#")]
    seen_blocks: dict[tuple[str, ...], str] = {}
    dup_hits = 0
    for i in range(len(norm_lines) - 3):
        blk = tuple(norm_lines[j][1] for j in range(i, i + 4))
        if blk in seen_blocks:
            dup_hits += 1
            if dup_hits <= 3:
                landmines["duplicated_logic"].append(f"{norm_lines[i][0]} duplicates {seen_blocks[blk]}: {blk[0][:50]}")
        else:
            seen_blocks[blk] = norm_lines[i][0]

    # 6. Skipped tests & 7. Not tried in the app (from response text)
    resp_low = (response_text or "").lower()
    if re.search(r"\b(skipped|skip(?:ping)?\s+test|not\s+run|napkin-no-windows|didn't\s+run\s+(?:the\s+)?quick|could(?:n't| not)\s+run\s+(?:the\s+)?quick)\b", resp_low):
        landmines["skipped_tests"].append("response notes skipped/unrun tests")
    if re.search(r"\b(not\s+tried\s+in\s+the\s+app|didn't\s+(?:open|launch|try)\s+(?:the\s+)?app|headless\s+only|without\s+opening\s+(?:a\s+)?window|windowless)\b", resp_low):
        landmines["not_tried_in_app"].append("response notes not tried in app")

    # Also check file names for undo/doc and freecad
    for f in changed_files:
        if any(k in f for k in ("document.gd", "history", "session.py", "model.py", "undo", "replay.py")):
            touches_undo_doc = True
        if any(k in f for k in ("inference.gd", "plane_fit.py", "fillet.py", "push.py", "loft.py", "profiles.py", "rotate.py", "mirror.py", "hole.py")):
            touches_geometry = True

    # Deduplicate and summarize landmines
    counts = {k: len(v) for k, v in landmines.items() if v}
    total = sum(counts.values())
    # Pick worst landmine by severity order
    severity = [
        "test_only_hooks",
        "broad_excepts",
        "very_long_functions",
        "duplicated_logic",
        "reaching_through_objects",
        "skipped_tests",
        "not_tried_in_app",
        "magic_numbers",
    ]
    worst = ""
    for k in severity:
        if landmines.get(k):
            worst = f"{k}: {landmines[k][0]}"
            break

    return {
        "app_lines_added": app_added_count,
        "app_lines_deleted": app_deleted_count,
        "test_lines_added": test_added_count,
        "freecad_signals": sorted(freecad_signals),
        "touches_freecad": bool(freecad_signals),
        "touches_geometry": touches_geometry,
        "touches_undo_doc": touches_undo_doc,
        "landmine_counts": counts,
        "landmine_total": total,
        "landmine_worst": worst,
    }


def detect_partial_work(job_id: str, handoff: dict, open_followups_text: str, all_handoffs: dict[str, dict]) -> dict:
    resp = (handoff.get("response_text") or "") + "\n" + (handoff.get("result_line") or "")
    resp_low = resp.lower()
    patterns = [
        r"\bleft\s+(?:for|out|to\s+a\s+later|as\s+a\s+follow-?up|untouched|unimplemented|open)\b",
        r"\bnot\s+done\b",
        r"\bkept\s+small\b",
        r"\bonly\s+part\b",
        r"\bdeferred\b",
        r"\bstopped\s+(?:at|short|after)\b",
        r"\bfollow-?up\s+(?:needed|job|left)\b",
        r"\bpartial(?:ly)?\b",
        r"\bremaining\s+(?:work|items|steps)\b",
    ]
    matched = [p for p in patterns if re.search(p, resp_low)]
    has_followup_lines = bool(handoff.get("follow_ups"))
    in_open_followups = bool(re.search(rf"^- {re.escape(job_id)}\b", open_followups_text, re.M))

    # Find later jobs that explicitly cite this job as a follow-up / continuation of partial work
    jnum = int(job_id[1:])
    jid_low = job_id.lower()
    later_followups = []
    for other_id, oh in all_handoffs.items():
        if not re.match(r"^H\d+$", other_id) or int(other_id[1:]) <= jnum:
            continue
        if job_id in oh.get("brief_refs_jobs", []):
            bt = oh.get("brief_text", "").lower()
            if (
                f"follow-ups#^{jid_low}" in bt
                or re.search(rf"(?:follow-?up|leftover|remaining|part\s*2|finish(?:ing)?|missed|deferred|left\s+out|left\s+by)\b.{{0,40}}\b{re.escape(jid_low)}\b", bt)
                or re.search(rf"\b{re.escape(jid_low)}\b.{{0,40}}(?:follow-?up|leftover|left\s+out|left\s+for|deferred|missed|part\s*2)", bt)
            ):
                later_followups.append(other_id)

    is_partial = bool(matched)
    return {
        "partial_work": is_partial,
        "partial_signals": len(matched),
        "has_followup_lines": has_followup_lines,
        "in_open_followups": in_open_followups,
        "followup_jobs": sorted(later_followups),
        "followup_needed": bool(later_followups) or (is_partial and in_open_followups),
    }


def compute_blame_survival(jobs_by_id: dict[str, dict]) -> tuple[dict[str, dict], list[dict]]:
    """Walk all first-parent commits touching worker/viewport/tools from earliest H200+ merge to HEAD.
    For each deleted/modified hunk in app code, run git blame --first-parent on parent^1 to attribute
    each changed/deleted line to the earlier commit (and job) that added it.
    """
    merge_to_job: dict[str, str] = {}
    job_ts: dict[str, int] = {}
    earliest_ts = 10**18
    earliest_sha = ""

    for jid, j in jobs_by_id.items():
        sha = j.get("merge")
        if sha:
            merge_to_job[sha] = jid
            ts = j.get("merge_ts", 0)
            job_ts[jid] = ts
            if ts and ts < earliest_ts:
                earliest_ts = ts
                earliest_sha = sha

    # Walk all first-parent commits from earliest_sha^1..HEAD touching worker/, viewport/, tools/
    log_out = git(
        "log",
        "--first-parent",
        "--reverse",
        "--format=%H\t%ct\t%s",
        f"{earliest_sha}^1..HEAD",
        "--",
        "worker/",
        "viewport/",
        "tools/",
    )
    commits = []
    for line in log_out.splitlines():
        if not line.strip():
            continue
        sha, ct_s, subj = line.split("\t", 2)
        commits.append((sha, int(ct_s), subj))

    # Map commit -> job id (from jobs.jsonl or subject fallback for small-fixes/direct commits)
    def commit_label(sha: str, subj: str) -> str:
        if sha in merge_to_job:
            return merge_to_job[sha]
        m = re.search(r"\b(H\d+)\b", subj)
        if m and m.group(1) in jobs_by_id and "Record job metrics" not in subj:
            return m.group(1)
        if "small-fixes" in subj.lower():
            return f"small-fixes:{sha[:7]}"
        return f"direct:{sha[:7]}"

    # For each commit, find deleted/modified hunks in app code and blame parent^1
    pair_lines: dict[tuple[str, str], int] = Counter()
    pair_files: dict[tuple[str, str], set[str]] = defaultdict(set)
    pair_meta: dict[tuple[str, str], dict] = {}
    job_changed_14d: Counter[str] = Counter()
    job_changed_any: Counter[str] = Counter()

    hunk_re = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@")

    for idx, (sha, ct, subj) in enumerate(commits):
        later_lbl = commit_label(sha, subj)
        try:
            diff_out = git("diff", "-U0", f"{sha}^1", sha, "--", "worker/", "viewport/", "tools/")
        except subprocess.CalledProcessError:
            continue

        # Collect deleted/modified ranges per app-code file
        file_ranges: dict[str, list[tuple[int, int]]] = defaultdict(list)
        cur_file = ""
        for line in diff_out.splitlines():
            if line.startswith("diff --git "):
                m = re.search(r" b/(.+)$", line)
                cur_file = m.group(1) if m else ""
            elif line.startswith("@@ ") and cur_file and is_app_code(cur_file):
                hm = hunk_re.match(line)
                if hm:
                    old_start = int(hm.group(1))
                    old_count = int(hm.group(2)) if hm.group(2) is not None else 1
                    if old_count > 0 and old_start > 0:
                        file_ranges[cur_file].append((old_start, old_start + old_count - 1))

        for fpath, ranges in file_ranges.items():
            # Build single git blame invocation with multiple -L args
            cmd = ["blame", "--first-parent", "--line-porcelain"]
            for a, b in ranges:
                cmd.extend(["-L", f"{a},{b}"])
            cmd.extend([f"{sha}^1", "--", fpath])
            try:
                blame_out = git(*cmd)
            except subprocess.CalledProcessError:
                continue

            for bline in blame_out.splitlines():
                if re.match(r"^[0-9a-f]{40} \d+ \d+", bline):
                    orig_sha = bline[:40]
                    orig_job = merge_to_job.get(orig_sha)
                    if not orig_job:
                        continue
                    if orig_job == later_lbl:
                        continue
                    orig_ts = job_ts.get(orig_job, 0)
                    if orig_ts and ct < orig_ts:
                        continue
                    days = (ct - orig_ts) / 86400.0 if orig_ts else 0.0
                    job_changed_any[orig_job] += 1
                    if days <= 14.0:
                        job_changed_14d[orig_job] += 1
                        key = (orig_job, later_lbl)
                        pair_lines[key] += 1
                        pair_files[key].add(fpath)
                        if key not in pair_meta:
                            pair_meta[key] = {
                                "source_job": orig_job,
                                "later_job": later_lbl,
                                "later_sha": sha,
                                "later_ts": ct,
                                "later_subject": subj,
                                "days_later": round(days, 2),
                            }

    survival_by_job: dict[str, dict] = {}
    pairs_list: list[dict] = []
    pairs_by_source: dict[str, list[dict]] = defaultdict(list)

    for (src, later), nlines in sorted(pair_lines.items(), key=lambda x: (int(x[0][0][1:]), -x[1])):
        rec = dict(pair_meta[(src, later)])
        rec["lines_changed"] = nlines
        rec["files"] = sorted(pair_files[(src, later)])
        pairs_list.append(rec)
        pairs_by_source[src].append(rec)

    for jid in jobs_by_id:
        survival_by_job[jid] = {
            "app_lines_changed_14d": job_changed_14d.get(jid, 0),
            "app_lines_changed_any": job_changed_any.get(jid, 0),
            "later_touchers_14d": pairs_by_source.get(jid, []),
        }

    return survival_by_job, pairs_list


def main() -> None:
    cgit = common_git_dir()
    jobs_raw = [json.loads(l) for l in (REPO_ROOT / "docs" / "metrics" / "jobs.jsonl").read_text().splitlines() if l.strip()]
    h200_rows = [j for j in jobs_raw if re.match(r"^H(\d+)$", j.get("job", "")) and int(j["job"][1:]) >= 200]
    h200_rows.sort(key=lambda j: int(j["job"][1:]))

    usage_rows = [json.loads(l) for l in (cgit / "napkin-usage.jsonl").read_text().splitlines() if l.strip()]
    attempts_rows = [json.loads(l) for l in (cgit / "napkin-job-attempts.jsonl").read_text().splitlines() if l.strip()]

    # Index usage by job: prefer merge event, fallback to last done/take/backfill
    usage_by_job: dict[str, list[dict]] = defaultdict(list)
    for u in usage_rows:
        if u.get("job"):
            usage_by_job[u["job"]].append(u)

    attempts_by_job: dict[str, list[dict]] = defaultdict(list)
    for a in attempts_rows:
        if a.get("job"):
            attempts_by_job[a["job"]].append(a)

    handoffs = parse_handoffs()
    followups_text = (REPO_ROOT / "docs" / "follow-ups.md").read_text(errors="replace") if (REPO_ROOT / "docs" / "follow-ups.md").exists() else ""

    # Build crude "later bug/fix brief mentions H###" map
    crude_mentions: dict[str, list[str]] = defaultdict(list)
    for jid, h in handoffs.items():
        if not re.match(r"^H\d+$", jid):
            continue
        k = normalize_kind(h.get("kind_raw"), h.get("title", ""))
        if k == "bug":
            jnum = int(jid[1:])
            for ref in h.get("brief_refs_jobs", []):
                if re.match(r"^H\d+$", ref) and int(ref[1:]) < jnum:
                    crude_mentions[ref].append(jid)

    jobs_by_id: dict[str, dict] = {}
    for row in h200_rows:
        jid = row["job"]
        h = handoffs.get(jid, {})
        u_list = usage_by_job.get(jid, [])
        merge_u = next((u for u in reversed(u_list) if u.get("event") == "merge"), None)
        done_u = next((u for u in reversed(u_list) if u.get("event") == "done"), None)
        any_u = merge_u or done_u or (u_list[-1] if u_list else {})
        return_events = [u for u in u_list if u.get("event") == "return"]

        # Model: pick first non-null model from merge -> done -> any
        model_raw = None
        for u in reversed(u_list):
            if u.get("model"):
                model_raw = u["model"]
                break
            if (u.get("session_metrics") or {}).get("model"):
                model_raw = u["session_metrics"]["model"]
                break

        agent = row.get("agent") or any_u.get("agent") or "unknown"
        model_fam, thinking_lvl = normalize_model(model_raw, agent)

        # Quota deltas (sum across done/return attempts, or take from merge_u)
        q5 = None
        qw = None
        qd = (merge_u or done_u or {}).get("quota_deltas") or {}
        for k, v in qd.items():
            if k.endswith("-5h"):
                q5 = v
            elif k.endswith("-weekly") or k.endswith("-7d"):
                qw = v

        sm = (merge_u or done_u or {}).get("session_metrics") or {}
        tokens_in = sm.get("input_tokens")
        tokens_out = sm.get("output_tokens")
        cache_read = sm.get("cache_read_tokens") or sm.get("cached_input_tokens") or 0
        reasoning_out = sm.get("reasoning_output_tokens") or 0
        turns = sm.get("turns")

        concurrency = (merge_u or done_u or {}).get("concurrency") or "unknown"
        overlaps = (merge_u or done_u or {}).get("overlaps") or []
        wall_time_s = (merge_u or done_u or {}).get("duration_s")
        review_s = (merge_u or {}).get("review_s")

        merge_sha = row.get("merge") or ""
        merge_int_raw, merge_int_norm, merge_ts = parse_merge_integrator(merge_sha)
        brief_int_raw = h.get("author", "")

        changed_files = row.get("changed_files") or []
        code_files = [f for f in changed_files if is_app_code(f)]
        parts = row.get("parts") or []
        code_parts = sorted({p for p in parts if p in ("worker", "viewport", "tools")})

        lm = scan_landmines_and_domain(merge_sha, h.get("response_text", ""), changed_files)
        pw = detect_partial_work(jid, h, followups_text, handoffs)

        kind_raw = row.get("kind") or h.get("kind_raw") or ""
        kind_norm = normalize_kind(kind_raw, h.get("title", ""))

        jobs_by_id[jid] = {
            "job": jid,
            "job_num": int(jid[1:]),
            "title": h.get("title", ""),
            "merged": row.get("merged", ""),
            "merge": merge_sha,
            "merge_ts": merge_ts,
            "agent": agent,
            "model_raw": model_raw or "unknown",
            "model": model_fam,
            "thinking": thinking_lvl,
            "brief_integrator_raw": brief_int_raw,
            "brief_integrator": normalize_integrator(brief_int_raw),
            "merge_integrator_raw": merge_int_raw,
            "merge_integrator": merge_int_norm,
            "for_raw": h.get("for_raw", ""),
            "size": h.get("size", "unknown"),
            "brand_pinned": h.get("brand_pinned", ""),
            "kind_raw": kind_raw,
            "kind": kind_norm,
            "quota_5h": q5,
            "quota_weekly": qw,
            "concurrency": concurrency,
            "concurrent": concurrency not in ("solo", "unknown"),
            "overlaps_count": len(overlaps),
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "cache_read_tokens": cache_read,
            "reasoning_out_tokens": reasoning_out,
            "turns": turns,
            "wall_time_s": wall_time_s,
            "lines_changed": row.get("lines") or 0,
            "files_changed": row.get("files") or 0,
            "code_files_changed": len(code_files),
            "changed_files": changed_files,
            "parts": parts,
            "code_parts": code_parts,
            "parts_crossed": len(code_parts),
            "departures": row.get("departures"),
            "touches_recall": row.get("touches_recall"),
            "attempts": row.get("attempts") or len(attempts_by_job.get(jid, [])) or 1,
            "returns": max(row.get("returns") or 0, len(return_events)),
            "regates": row.get("regates") or 0,
            "failed_gates": row.get("regates") or 0,
            "review_s": review_s,
            "minutes_to_merge": row.get("minutes_to_merge"),
            "questions_asked": row.get("questions") or 0,
            "brief_words": h.get("brief_words", 0),
            "brief_q_marks": h.get("brief_q_marks", 0),
            "brief_effort": row.get("brief_effort"),
            "crude_bug_mentions": sorted(set(crude_mentions.get(jid, []))),
            "result_line": h.get("result_line", ""),
            **lm,
            **pw,
        }

    print(f"Extracted {len(jobs_by_id)} jobs. Running git blame survival across first-parent history...", flush=True)
    survival, pairs = compute_blame_survival(jobs_by_id)
    for jid, s in survival.items():
        j = jobs_by_id[jid]
        j.update(s)
        added = j["app_lines_added"]
        j["app_survival_14d"] = round(1.0 - s["app_lines_changed_14d"] / added, 4) if added > 0 else None

    (PROBE_DIR / "raw_jobs.json").write_text(json.dumps(list(jobs_by_id.values()), indent=2))
    (PROBE_DIR / "correction_pairs.json").write_text(json.dumps(pairs, indent=2))
    print(f"Done! Wrote {len(jobs_by_id)} jobs and {len(pairs)} 14-day modification pairs.", flush=True)


if __name__ == "__main__":
    main()

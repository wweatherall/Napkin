#!/usr/bin/env python3
"""Record merged job and brief metrics, show the scorecard, and turn findings into follow-ups (T186).

  record H0NN       a row a merge missed (commit it)
  record-pr N...    a GitHub pull request merged from Claude Code on the web (Duet, H636): fixes its H job's row, or
                    adds a PR<N> row when it has none (--historical: doesn't advance the review schedule)
  backfill          seed historical rows once; they feed the scorecard without advancing the review schedule
  card              the last 20 jobs against the 20 before
  coupling          rewrite docs/metrics/coupling.json: code files missed by 3+ of the last 20 briefs (H341)
  findings --mutation <results> [--previous-mutation <prior>]
                    follow-ups from an exported mutation run; dismissed findings stay closed

Merges (tools/integrate.py) record each job in docs/metrics/jobs.jsonl with its reading cost (H339); a recording or
measuring error is printed and the merge goes on. Findings become follow-ups every 10 recorded merges; the review
every review_every merges appears in William's to-dos (cadence and margin in tools/hopper_settings.toml)."""

import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
import csv
from datetime import datetime
import fcntl
import hashlib
import json
from math import isclose
from pathlib import Path
import re
from statistics import mean, median
import subprocess
import sys
from tempfile import NamedTemporaryFile

import handoff
import hopper_settings
import integrator
import job
from protocol_map import _load_op_contracts
import sort_decision_log

JOBS = "docs/metrics/jobs.jsonl"
FOLLOW_UPS = "docs/follow-ups.md"
READING_COST = "tests/reading_cost.json"
COUPLING = "docs/metrics/coupling.json"
ARCHIVE = "docs/handoff-archive.md"
H561_CSV = "probes/H561-cost-per-lasting-job/per_job_lasting_cost.csv"
H562_CSV = "probes/H562-william-time/items_william_time.csv"
WEEKS_PER_MONTH = 52.0 / 12.0
TIERS = ("0-1", "2-3", "4-5")
BUG_ORIGIN_CAUSES = ("coder", "brief")
FINISHES_NOTE = ("A job that finishes another's leftovers (Finishes: in its brief) is counted in that job's row "
                 "(\"H625 + H626\") and charged to its model and tier; partial = responses that said they were partly done.")
ORIGIN_NOTE = "Note: bugs found after a review are counted at the next one (origins arrive with later fix jobs)."
JOB_ID = r"H\d+"
DUET = "duet"   # Claude Code on the web, run through Duet: its jobs arrive as GitHub pull requests (H636)
DUET_FIELDS = ("model", "thinking", "quota_5h", "quota_weekly")   # the PR's, not the local usage log's
CO_AUTHOR = re.compile(r"(?mi)^Co-Authored-By:\s*Claude\s+([A-Za-z]+(?:\s+[\d.]+)?)\s*<")
RESPONSE_BRANCH = re.compile(r"(?m)^Response\b[^\n]*?\bbranch:?\s+`?([\w.-]+/[\w./-]+?)`?(?=[\s,;)]|$)")
HANDOFF_HEADING = re.compile(rf"(?m)^### ({JOB_ID})\b[^\n]*")
MERGE_BRANCH = re.compile(rf"^Merge [^\s:]*?\b({JOB_ID})(?:[-:/\s]|$)", re.I)
FEEDBACK_HEADING = re.compile(rf" — ({JOB_ID}) \(([^,]+), ")
METRIC_LINE = re.compile(r"^- (metrics-[\w-]+) \([^)]*\): ")
WINDOW = 20
FIND_EVERY = 10
PARTS = {"viewport", "worker", "tools", "docs"}
TEST_SUFFIXES = {".py", ".gd", ".sh"}


def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""


def json_file(path, default):
    text = read(path)
    return json.loads(text) if text else default


def json_lines(path, *, tolerate_partial=False):
    rows = []
    for line in read(path).splitlines(keepends=True):
        if line.strip() and (not tolerate_partial or line.endswith("\n")):
            rows.append(json.loads(line))
    return rows


def git(root, *args):
    result = job.git(root, *args)
    if result.returncode:
        raise RuntimeError(f"git {args[0]} failed: {result.stderr.strip()}")
    return result.stdout


def at(root, ref, path):
    return job.git(root, "show", f"{ref}:{path}").stdout


@contextmanager
def locked(root):
    path = Path(job.common_dir(root)) / "napkin-job-metrics.lock"
    with path.open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        yield


def handoffs(text):
    headings = list(HANDOFF_HEADING.finditer(text))
    return {m[1]: text[m.start():next_heading.start() if next_heading else len(text)]
            for m, next_heading in zip(headings, headings[1:] + [None])}


def feedback_entries(text):
    entries = defaultdict(list)
    for title, lines in job.parse_feedback_entries(text):
        match = FEEDBACK_HEADING.search(title)
        if match:
            entries[match[1]].append((title, match[2], [line for line in lines if line.startswith("- ")]))
    return entries


def feedback_link(title, jid):
    return f"[[worker-feedback#{title}|{jid} worker feedback]]"


def field(text, name):
    match = re.search(rf"(?m)^(?:[-*] )?{re.escape(name)}:[ \t]*(.+)$", text)
    return match[1].strip() if match else None


def file_kind(path):
    p = Path(path)
    if path.startswith(("tests/", "worker/scenario/")) and p.suffix not in TEST_SUFFIXES:
        return "fixture/reference"
    if (path.startswith(("tests/", "worker/scenario/", "viewport/tests/"))
            or p.name.startswith("test_")):
        return "test"
    if p.suffix in {".md", ".rst", ".txt"} or path.startswith(("docs/", "03_Past_Decisions/")):
        return "doc"
    return "code"


def score_touches(brief, paths):
    predicted = sorted(handoff.touches(brief))
    missed = {path: file_kind(path) for path in sorted(paths)
              if not any(handoff._covers(p, path) for p in predicted)}
    unused = [p for p in predicted if not any(handoff._covers(p, path) for path in paths)]
    code = sum(file_kind(path) == "code" for path in paths)
    recall = (code - sum(kind == "code" for kind in missed.values())) / code if code else None
    return {"touches_predicted": predicted, "touches_missed": missed, "touches_unused": unused,
            "touches_recall": recall}


def _function_spans(path, text):
    """{name: (first line, last line)} of each function in a .py or .gd file's text (methods by their own name)."""
    spans = {}
    if path.endswith(".py"):
        import ast
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return spans
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                spans.setdefault(node.name, (node.lineno, node.end_lineno or node.lineno))
    elif path.endswith(".gd"):
        lines = text.split("\n")
        starts = [(i + 1, m[1]) for i, l in enumerate(lines) if (m := re.match(r"(?:static\s+)?func\s+(\w+)", l))]
        for k, (line, name) in enumerate(starts):
            spans.setdefault(name, (line, (starts[k + 1][0] - 1) if k + 1 < len(starts) else len(lines)))
    return spans


def _changed_lines(root, merge, path):
    """Line numbers on the merge's side that the job's branch added or changed in one file."""
    out = set()
    for m in re.finditer(r"(?m)^@@ -\S+ \+(\d+)(?:,(\d+))? @@",
                         git(root, "diff", "-U0", "--no-renames", f"{merge}^1...{merge}^2", "--", path)):
        first, count = int(m[1]), int(m[2]) if m[2] is not None else 1
        out.update(range(first, first + max(count, 1)))
    return out


def score_touch_functions(root, merge, brief, paths):
    """How well a brief's named functions (`main.gd (redo)`) predicted what the job changed in those files, for
    judging BUILD_THE_TOUCHES (William, 2026-12-04). Only files the brief names functions in are scored: per file,
    the functions it named and the functions the job changed; recall = named and changed / changed."""
    named = {p: sorted(f) for p, f in handoff.touches_named(brief).items() if f and p in paths}
    detail, hit, changed_total = {}, 0, 0
    for path, funcs in named.items():
        try:
            spans = _function_spans(path, at(root, f"{merge}^2", path))
            lines = _changed_lines(root, merge, path)
        except Exception:
            continue
        # a class and its method both contain a changed line: count the innermost (shortest span) only
        changed = set()
        for line in lines:
            inside = [(b - a, n) for n, (a, b) in spans.items() if a <= line <= b]
            if inside:
                changed.add(min(inside)[1])
        changed_total += len(changed)
        hit += len(changed & set(funcs))
        detail[path] = {"named": funcs, "changed": sorted(changed)}
    return {"touches_functions": detail or None,
            "touches_function_recall": hit / changed_total if changed_total else None}


def fail_cases(brief, names):
    """Credit cases with a Check reference to a name in the test inventory."""
    match = re.search(r"(?m)^What can fail(?: \([^\n]*\))?:[ \t]*([^\n]*(?:\n(?!\s*$)[^\n]+)*)", brief)
    if not match:
        return None
    body = match[1].strip()
    cases = re.split(r"\n\s*[-*] |\n\s*\d+[.)] ", "\n" + body)
    if len(cases) == 1:
        cases = body.split(";")
    cases = [case.strip() for case in cases if case.strip()]
    hit = 0
    for case in cases:
        check = re.search(r"\bChecks?:\s*(.+)", " ".join(case.split()), re.I)
        if check and any(name in names for name in re.findall(r"`([^`]+)`", check[1])):
            hit += 1
    return {"hit": hit, "total": len(cases)}


def brief_effort(brief):
    value = field(brief, "Brief effort")
    if not value:
        return None
    return {key: (int(raw) if raw.isdecimal() else raw == "true")
            for key, raw in re.findall(r"\b(files_read|questions|revisions|full)=(\d+|true|false)\b", value)}


def inventory(root):
    return json_file(root / "tests/test_inventory.json", {}).get("checks", [])


def _diff_numstat(root, merge, span=None):
    """Return (paths_total_dict, app_lines_added, app_lines_deleted) from the merge base of the two parents, or over
    span ("base...head": a pull request, which GitHub may have merged with no merge commit)."""
    from integrate import IGNORED

    data = git(root, "diff", "--numstat", "-z", "--no-renames", span or f"{merge}^1...{merge}^2", "--")
    paths = {}
    app_added = 0
    app_deleted = 0
    for item in data.split("\0"):
        if not item:
            continue
        added, deleted, path = item.split("\t", 2)
        if (path.startswith(IGNORED) or path in {job.FEEDBACK_FILE, JOBS, "docs/dependency-map.md"}
                or path.endswith(".uid")):
            continue
        a = int(added) if added.isdecimal() else 0
        d = int(deleted) if deleted.isdecimal() else 0
        paths[path] = a + d
        if job._is_app_code(path):
            app_added += a
            app_deleted += d
    return paths, app_added, app_deleted


def branch_diff(root, merge):
    """Use the merge base of the two parents, so main-only commits and merge bookkeeping stay out."""
    return _diff_numstat(root, merge)[0]


def _return_notes_for(state, events):
    """Collect deduplicated return notes for one job from queue state and events (no unrelated jobs/transcripts)."""
    notes = []
    for text in state.get("return_notes") or ():
        if isinstance(text, str) and text.strip():
            notes.append(text)
    for ev in events:
        if ev.get("kind") in ("returned", "reassigned"):
            text = ev.get("text")
            if isinstance(text, str) and text.strip():
                notes.append(text)
    if not notes and isinstance(state.get("notes"), str) and state["notes"].strip():
        notes.append(state["notes"])
    return list(dict.fromkeys(notes))


def attempt_stats(jid, attempts, queue, merged_at):
    entries = {(row.get("attempt") or row["started"]): row for row in attempts
               if row.get("job") == jid and row["started"] <= merged_at}
    rows = sorted(entries.values(), key=lambda row: row["started"])
    state = queue.get("jobs", {}).get(jid, {})
    events = [event for event in queue.get("events", [])
              if event.get("job") == jid and event.get("at", merged_at) <= merged_at]
    kinds = Counter(event["kind"] for event in events)
    returns = max(sum(row["reason"] == "returned" for row in rows), kinds["returned"], state.get("return_count", 0))
    questions = state.get("question_count")
    if questions is None and (kinds["answered"] or kinds["taken"]):
        questions = kinds["answered"]
    return {
        "minutes_to_merge": round((merged_at - rows[0]["started"]) / 60) if rows else None,
        "attempts": len(rows) if rows else None,
        "returns": returns if rows or events or returns else None,
        "return_notes": _return_notes_for(state, events),
        "questions": questions,
        "agent": rows[-1]["agent"] if rows else state.get("agent"),
        "routed": (rows[-1].get("routed") if rows else None) or state.get("routed") or "rule",
        "passed_over": kinds["passed_over"] or None,
    }


NEW_FIELDS = (
    "model", "thinking", "brief_integrator", "brief_integrator_model",
    "merge_integrator", "merge_integrator_model", "score", "routed",
    "quota_5h", "quota_weekly", "app_lines_added", "app_lines_deleted",
)


def _thinking_for_model(model):
    if not model:
        return None
    m = model.strip().lower()
    if "high" in m:
        return "high"
    if "medium" in m:
        return "medium"
    if "low" in m:
        return "low"
    return "default"


def _load_usage_by_job(root):
    by_job = defaultdict(list)
    path = Path(job.common_dir(root)) / "napkin-usage.jsonl"
    for row in json_lines(path, tolerate_partial=True):
        jid = row.get("job")
        if jid:
            by_job[jid].append(row)
    return by_job


def _usage_stats(usage_rows):
    model = None
    thinking = None
    for row in reversed(usage_rows):
        if model is None:
            model = row.get("model") or (row.get("session_metrics") or {}).get("model")
        if thinking is None and row.get("thinking"):
            thinking = row.get("thinking")
        if model is not None and thinking is not None:
            break
    if thinking is None:
        thinking = _thinking_for_model(model)

    final_row = next((r for r in reversed(usage_rows) if r.get("event") == "merge"), None)
    if final_row is None:
        final_row = next((r for r in reversed(usage_rows) if r.get("event") == "done"), None)
    quota_rows = [r for r in usage_rows if r.get("event") == "return"]
    if final_row is not None:
        quota_rows.append(final_row)
    if not quota_rows:
        fallback = next((r for r in reversed(usage_rows) if r.get("quota_deltas")), None)
        if fallback is not None:
            quota_rows = [fallback]

    q5_total, has_q5 = 0.0, False
    qw_total, has_qw = 0.0, False
    for row in quota_rows:
        qd = row.get("quota_deltas") or {}
        for k, v in qd.items():
            if not isinstance(v, (int, float)):
                continue
            if k.endswith("-5h"):
                q5_total += v
                has_q5 = True
            elif k.endswith("-weekly") or k.endswith("-7d"):
                qw_total += v
                has_qw = True
    return {
        "model": model,
        "thinking": thinking,
        "quota_5h": round(q5_total, 6) if has_q5 else None,
        "quota_weekly": round(qw_total, 6) if has_qw else None,
    }


def _parse_iso_ts(raw):
    if isinstance(raw, (int, float)):
        return float(raw)
    if not raw or not isinstance(raw, str):
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _build_transcript_index():
    """Scan local Claude, Codex, and Gemini transcripts for merge and brief-authoring tool calls."""
    merge_events = []
    brief_events = []
    home = Path.home()

    def add_event(ts, agent, model, cmd, is_merge, is_brief):
        if ts is None or not model:
            return
        if is_merge:
            merge_events.append((ts, agent, model, cmd))
        if is_brief:
            brief_events.append((ts, agent, model, cmd))

    for p in (home / ".claude" / "projects").glob("*/*.jsonl"):
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if ("MERGE_JOB" not in txt and "MERGE_THE_BATCH" not in txt and "integrate.py" not in txt
                and "docs/handoff/" not in txt and "PICK_UP_A_TO_DO" not in txt):
            continue
        cur_model = None
        for line in txt.splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("type") == "assistant":
                msg = row.get("message") or {}
                m = msg.get("model") if isinstance(msg, dict) else None
                if isinstance(m, str) and m and m != "<synthetic>":
                    cur_model = m
                ts = _parse_iso_ts(row.get("timestamp"))
                content = msg.get("content") if isinstance(msg, dict) else None
                for b in content if isinstance(content, list) else ():
                    if not isinstance(b, dict) or b.get("type") != "tool_use":
                        continue
                    tname = b.get("name", "")
                    inp = b.get("input") or {}
                    cmd = str(inp.get("command") or inp.get("file_path") or inp.get("path") or "")
                    is_m = tname in ("Bash", "bash") and any(k in cmd for k in ("MERGE_JOB", "MERGE_THE_BATCH", "integrate.py"))
                    is_b = ((tname in ("Write", "Edit", "MultiEdit") and "docs/handoff/" in cmd)
                            or (tname in ("Bash", "bash") and ("PICK_UP_A_TO_DO" in cmd or "docs/handoff/" in cmd)))
                    add_event(ts, "claude", cur_model, cmd, is_m, is_b)

    codex_dir = Path(integrator.os.environ.get("CODEX_SESSIONS_DIR", home / ".codex" / "sessions")).expanduser()
    for p in codex_dir.rglob("rollout-*.jsonl") if codex_dir.is_dir() else ():
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if ("MERGE_JOB" not in txt and "MERGE_THE_BATCH" not in txt and "integrate.py" not in txt
                and "docs/handoff/" not in txt and "PICK_UP_A_TO_DO" not in txt):
            continue
        cur_model = None
        for line in txt.splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("type") in ("session_meta", "turn_context"):
                m = (row.get("payload") or {}).get("model")
                if isinstance(m, str) and m:
                    cur_model = m
            elif row.get("type") == "response_item":
                pl = row.get("payload") or {}
                if pl.get("type") in ("function_call", "custom_tool_call"):
                    cmd = str(pl.get("arguments") or pl.get("input") or "")
                    ts = _parse_iso_ts(row.get("timestamp"))
                    is_m = any(k in cmd for k in ("MERGE_JOB", "MERGE_THE_BATCH", "integrate.py"))
                    is_b = "PICK_UP_A_TO_DO" in cmd or ("docs/handoff/" in cmd and ("apply_patch" in str(pl.get("name", "")) or "cat >" in cmd or "write" in cmd.lower()))
                    add_event(ts, "codex", cur_model, cmd, is_m, is_b)

    agy_dir = Path(integrator.os.environ.get("AGY_BRAIN_DIR", home / ".gemini" / "antigravity-cli" / "brain")).expanduser()
    for p in agy_dir.glob("*/.system_generated/logs/transcript.jsonl") if agy_dir.is_dir() else ():
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if ("MERGE_JOB" not in txt and "MERGE_THE_BATCH" not in txt and "integrate.py" not in txt
                and "docs/handoff/" not in txt and "PICK_UP_A_TO_DO" not in txt):
            continue
        for line in txt.splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("type") == "PLANNER_RESPONSE":
                m = row.get("model")
                ts = _parse_iso_ts(row.get("created_at") or row.get("timestamp"))
                for tc in row.get("tool_calls") or ():
                    tname = tc.get("name", "")
                    cmd = str(tc.get("args") or "")
                    is_m = tname == "run_command" and any(k in cmd for k in ("MERGE_JOB", "MERGE_THE_BATCH", "integrate.py"))
                    is_b = ((tname in ("write_file", "edit_file") and "docs/handoff/" in cmd)
                            or (tname == "run_command" and "PICK_UP_A_TO_DO" in cmd))
                    add_event(ts, "gemini", m, cmd, is_m, is_b)

    merge_events.sort(key=lambda e: e[0])
    brief_events.sort(key=lambda e: e[0])
    return {"merge": merge_events, "brief": brief_events}


def _match_merge_model(transcript_index, ts, jid, holder):
    if not transcript_index or ts is None:
        return None
    cands = [e for e in transcript_index["merge"]
             if ts - 900 <= e[0] <= ts + 30
             and (holder in e[3] or jid in e[3] or jid.lower() in e[3]
                  or "MERGE_THE_BATCH" in e[3] or "--batch" in e[3])]
    if not cands:
        return None
    cands.sort(key=lambda e: (0 if holder in e[3] else 1, 0 if jid.lower() in e[3].lower() else 1, abs(ts - e[0])))
    return cands[0][2]


def _brief_creation_ts(root, jid):
    res = job.git(root, "log", "--diff-filter=A", "-n", "1", "--format=%ct", "--", f"docs/handoff/{jid}-*.md")
    out = res.stdout.strip()
    if out.isdigit():
        return int(out)
    return None


def _expected_agent(author):
    low = (author or "").lower()
    if any(k in low for k in ("claude", "comitatus-03", "opus-integrator", "integrator-opus")):
        return "claude"
    if "gemini" in low:
        return "gemini"
    if "codex" in low:
        return "codex"
    return None


def _match_brief_model(root, transcript_index, jid, brief_author):
    if not transcript_index:
        return None
    ts = _brief_creation_ts(root, jid)
    want_agent = _expected_agent(brief_author)
    pool = [e for e in transcript_index["brief"] if not want_agent or e[1] == want_agent]
    if ts is not None:
        cands = [e for e in pool if ts - 86400 <= e[0] <= ts + 60 and f"{jid}-" in e[3]]
        if not cands:
            cands = [e for e in pool if ts - 600 <= e[0] <= ts + 30]
        if cands:
            cands.sort(key=lambda e: (0 if f"{jid}-" in e[3] else 1, abs(ts - e[0])))
            return cands[0][2]
    else:
        cands = [e for e in pool if f"{jid}-" in e[3]]
        if cands:
            return cands[-1][2]
    return None


def _model_from_lock(lock_data, holder):
    if not lock_data or not holder or holder == "unknown":
        return None
    if lock_data.get("holder") == holder and lock_data.get("model"):
        return lock_data["model"]
    for entry in reversed(lock_data.get("holders") or ()):
        if entry.get("holder") == holder and entry.get("model"):
            return entry["model"]
    return None


def _integrator_fields(root, jid, merge, epoch, original, lock_data, transcript_index, *, historical=False):
    brief_author = (field(original, "Author") or "").split("|", 1)[0].strip() or "unknown"
    if brief_author.lower().startswith("hopper"):
        brief_model = "hopper"
    else:
        brief_model = _model_from_lock(lock_data, brief_author)
        if not brief_model and historical:
            brief_model = _match_brief_model(root, transcript_index, jid, brief_author)
        brief_model = brief_model or "unknown"

    msg = git(root, "show", "-s", "--format=%B", merge)
    m = re.search(r"Merged by tools/integrate\.py \(([^)]+)\)", msg)
    merge_holder = m[1].strip() if m else ((lock_data or {}).get("holder") or "unknown")
    merge_model = _model_from_lock(lock_data, merge_holder) if not historical else None
    if not merge_model and historical:
        merge_model = _match_merge_model(transcript_index, int(epoch), jid, merge_holder)
    if not merge_model and not historical:
        merge_model = _model_from_lock(lock_data, merge_holder)
    merge_model = merge_model or "unknown"

    return {
        "brief_integrator": brief_author,
        "brief_integrator_model": brief_model,
        "merge_integrator": merge_holder,
        "merge_integrator_model": merge_model,
    }


BRIEF_FIELDS = ("departures", "freecad", "origins", "finishes", "partial")


def brief_fields(brief):
    """The row's fields read from the job's brief and response (BRIEF_FIELDS): what `refresh` rewrites."""
    from integrate import RESPONSE_HEADING, _response_body, changed_from_brief, origins, partial_marks, response_values

    response = _response_body(brief)
    original = RESPONSE_HEADING.split(brief, maxsplit=1)[0]
    return dict(
        departures=len(changed_from_brief(brief)) if response else None,
        freecad=" ".join(response_values(response, "From FreeCAD")) if response else None,
        origins=[o for o in origins(brief) if o["job"]] if (field(original, "Kind") or "").lower() in ("bug", "fix") else [],
        finishes=handoff.finishes(original),
        partial=bool(partial_marks(brief)) if response else None,
    )


def refresh_rows(root, jids=None, *, min_job=200):
    """Re-read BRIEF_FIELDS from the archive as it is now (a parser fix, a Finishes line added later: H634) for
    the named jobs, or every H200+ row; the rest of each row stays. Returns {job: {field: (old, new)}}."""
    path = root / JOBS
    rows = json_lines(path)
    briefs = handoffs(read(root / ARCHIVE))
    changes = {}
    for row in rows:
        jid = row.get("job")
        if (jids is not None and jid not in jids) or (jids is None and _job_num(jid) < min_job) or jid not in briefs:
            continue
        fresh = brief_fields(briefs[jid])
        diff = {k: (row.get(k), v) for k, v in fresh.items() if k not in row or row.get(k) != v}
        if diff:
            row.update(fresh)
            changes[jid] = diff
    if changes:
        write_rows(path, rows)
    return changes


def merge_row(root, jid, merge, regates, attempts, queue, names, *, historical=False,
              usage_by_job=None, lock_data=None, transcript_index=None, span=None):
    from integrate import RESPONSE_HEADING, _response_body

    when = git(root, "show", "-s", "--format=%ct %cI", merge).strip()
    epoch, stamp = when.split()
    brief = handoffs(at(root, merge, ARCHIVE)).get(jid, "")
    if not brief and historical:
        brief = handoffs(read(root / ARCHIVE)).get(jid, "")
    if not brief:
        for path in git(root, "ls-tree", "-r", "--name-only", merge, "--", handoff.FOLDER).splitlines():
            if Path(path).name.startswith(jid + "-"):
                brief = at(root, merge, path)
                break
    original = RESPONSE_HEADING.split(brief, maxsplit=1)[0]
    feedback = feedback_entries(at(root, merge, job.FEEDBACK_FILE))[jid]
    paths, app_added, app_deleted = _diff_numstat(root, merge, span)
    if usage_by_job is None:
        usage_by_job = _load_usage_by_job(root)
    if lock_data is None:
        lock_data = integrator.read(integrator.lock_path(root)) or {}
    row = attempt_stats(jid, attempts, queue, int(epoch))
    row.update(
        job=jid, merge=merge, merged=stamp, kind=field(original, "Kind"),
        regates=regates, files=len(paths), lines=sum(paths.values()), changed_files=sorted(paths),
        parts=sorted({p.split("/", 1)[0] for p in paths} & PARTS),
        feedback=[feedback_link(title, jid) for title, _, _ in feedback],
        fail_cases_hit=fail_cases(original, names), brief_effort=brief_effort(original),
        score=job.touches_score(handoff.touches(original))[0],
        app_lines_added=app_added,
        app_lines_deleted=app_deleted,
    )
    row.update(brief_fields(brief))
    row.update(_usage_stats(usage_by_job.get(jid, ())))
    row.update(_integrator_fields(root, jid, merge, epoch, original, lock_data, transcript_index, historical=historical))
    if feedback:
        row["agent"] = feedback[-1][1]
        resubmits = sum(title.endswith(", resubmit)") for title, _, _ in feedback)
        row["returns"] = max(row["returns"] or 0, resubmits)
    row.update(score_touches(original, paths) if re.search(r"(?m)^Touches:", original) else
               dict.fromkeys(("touches_predicted", "touches_missed", "touches_unused", "touches_recall")))
    try:
        row.update(score_touch_functions(root, merge, original, paths))
    except Exception:
        row.update(touches_functions=None, touches_function_recall=None)
    if historical:
        row["backfilled"] = True
    return row


def merge_jobs(root, ref="HEAD"):
    """Read first-parent history in merge order, including scratch branches that archived a job."""
    log = git(root, "log", "--first-parent", "--merges", "--reverse", "--format=%H%x00%s", ref)
    for line in log.splitlines():
        merge, subject = line.split("\0", 1)
        diff = git(root, "diff", "--unified=0", f"{merge}^1", merge, "--", ARCHIVE)
        ids = re.findall(rf"(?m)^\+### ({JOB_ID})\b", diff)
        branch = MERGE_BRANCH.match(subject)
        if branch:
            ids.append(branch[1].upper())
        for jid in dict.fromkeys(ids):
            yield jid, merge


def append_rows(root, merges, *, historical=False, transcript_index=None):
    path = root / JOBS
    rows = json_lines(path)
    have = {row["job"] for row in rows}
    attempts = json_lines(Path(job.common_dir(root)) / job.ATTEMPTS_FILE, tolerate_partial=True)
    queue = job.read_state(job.state_path(root))
    names = {check["name"] for check in inventory(root)}
    usage_by_job = _load_usage_by_job(root)
    lock_data = integrator.read(integrator.lock_path(root)) or {}
    added = []
    for jid, ref, regates in merges:
        if jid not in have:
            merge = git(root, "rev-parse", "--verify", ref + "^{commit}").strip()
            added.append(merge_row(root, jid, merge, regates, attempts, queue, names,
                                   historical=historical, usage_by_job=usage_by_job,
                                   lock_data=lock_data, transcript_index=transcript_index))
            have.add(jid)
    if added:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("ab", buffering=0) as stream:
            for row in added:
                stream.write((json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode())
    return added


def write_rows(path, rows):
    """Rewrite jobs.jsonl whole, atomically."""
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
        for row in rows:
            tmp.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
        tmp_path = Path(tmp.name)
    tmp_path.replace(path)


def fetch_pr(root, number):
    """The pull request as `gh pr view` gives it."""
    out = subprocess.run(["gh", "pr", "view", str(number), "--json",
                          "number,title,headRefName,baseRefOid,headRefOid,mergeCommit,mergedAt,createdAt,state,body,commits"],
                         cwd=root, capture_output=True, text=True)
    if out.returncode:
        raise RuntimeError(f"gh pr view {number}: {out.stderr.strip()}")
    return json.loads(out.stdout)


def duet_model(info):
    """The model a PR's session reports in its Co-Authored-By lines ("Opus 5.5"), or None."""
    texts = [info.get("body") or ""] + [c.get("messageBody") or "" for c in info.get("commits") or ()]
    found = Counter(m for text in texts for m in CO_AUTHOR.findall(text))
    return found.most_common(1)[0][0] if found else None


def pr_jobs(info, briefs):
    """(taken, named): the H jobs whose rows become the PR's, and every H job it names. A Response that names the
    PR's branch names its job (PR #9 is H616, though its title says H611); else the title's H ids do. A named job is
    taken unless its Response names another branch: then another coder's work landed (H611: opus-coder's, not
    PR #8's). A body's H ids are left out: they're mostly references (PR #10's names H600)."""
    head = info.get("headRefName") or ""
    named = [jid for jid, brief in briefs.items() if head and head in RESPONSE_BRANCH.findall(brief)]
    named = named or list(dict.fromkeys(re.findall(rf"\b({JOB_ID})\b", info.get("title") or "")))
    taken = [jid for jid in named if jid in briefs and set(RESPONSE_BRANCH.findall(briefs[jid])) <= {head}]
    return taken, named


def record_pr(root, number, *, historical=False, fetch=fetch_pr):
    """Record a merged pull request from Claude Code on the web (Duet, H636) as coder `duet`: its jobs' rows get
    its coder, or, with none, a PR<number> row from its merge commit (a PR merge diffs against main as it was).
    Its quota isn't on this machine, so the row has none. Returns (jobs taken, the PR row's id or None)."""
    info = fetch(root, number)
    merge = (info.get("mergeCommit") or {}).get("oid")
    if info.get("state") != "MERGED" or not merge:
        raise RuntimeError(f"PR #{number} isn't merged")
    span = f"{info.get('baseRefOid')}...{info.get('headRefOid')}"
    for commit in (merge, info.get("baseRefOid"), info.get("headRefOid")):
        if not commit or job.git(root, "cat-file", "-e", commit + "^{commit}").returncode:
            raise RuntimeError(f"PR #{number}'s commit {(commit or '?')[:8]} isn't in this repository: git fetch first")
    path = root / JOBS
    rows = json_lines(path)
    by_job = {row["job"]: row for row in rows}
    taken, named = pr_jobs(info, handoffs(read(root / ARCHIVE)))
    taken = [jid for jid in taken if jid in by_job]
    fields = dict(agent=DUET, model=duet_model(info), thinking=None, quota_5h=None, quota_weekly=None,
                  pr=number, pr_created=info.get("createdAt"))
    for jid in taken:
        by_job[jid].update(fields)
    own = None
    if not taken:
        own = f"PR{number}"
        if own not in by_job:
            by_job[own] = merge_row(root, own, merge, None, [], {"jobs": {}}, set(), historical=True,
                                    usage_by_job={}, lock_data={}, transcript_index=None, span=span)
            by_job[own]["merged"] = datetime.fromisoformat(info["mergedAt"].replace("Z", "+00:00")).isoformat()
            if not historical:
                by_job[own].pop("backfilled", None)
            rows.append(by_job[own])
        by_job[own].update(fields, title=info.get("title"), for_jobs=named, score=None)   # no brief: no tier
    path.parent.mkdir(parents=True, exist_ok=True)
    write_rows(path, rows)
    return taken, own


def _job_num(jid):
    m = re.fullmatch(r"H(\d+)", jid or "")
    return int(m[1]) if m else 0


def backfill_fields(root, *, min_job=200, transcript_index=None):
    """Populate NEW_FIELDS on existing H200+ rows in docs/metrics/jobs.jsonl."""
    path = root / JOBS
    rows = json_lines(path)
    if not rows:
        return 0
    if transcript_index is None:
        transcript_index = _build_transcript_index()
    attempts = json_lines(Path(job.common_dir(root)) / job.ATTEMPTS_FILE, tolerate_partial=True)
    queue = job.read_state(job.state_path(root))
    names = {check["name"] for check in inventory(root)}
    usage_by_job = _load_usage_by_job(root)
    lock_data = integrator.read(integrator.lock_path(root)) or {}
    updated = 0
    for row in rows:
        if _job_num(row.get("job")) < min_job:
            continue
        fresh = merge_row(root, row["job"], row["merge"], row.get("regates", 0), attempts, queue, names,
                          historical=True, usage_by_job=usage_by_job, lock_data=lock_data,
                          transcript_index=transcript_index)
        changed = False
        for key in NEW_FIELDS:
            if row.get("agent") == DUET and key in DUET_FIELDS:
                continue
            if key not in row or row.get(key) != fresh[key]:
                row[key] = fresh[key]
                changed = True
        if changed:
            updated += 1
    if updated:
        write_rows(path, rows)
    return updated


def aggregate(rows, key, operation):
    values = [row[key] for row in rows if row.get(key) is not None]
    return operation(values) if values else None


def trends(rows):
    return {
        "files touched (median)": aggregate(rows, "files", median),
        "jobs crossing viewport + worker": aggregate(
            [{"crosses": {"viewport", "worker"} <= set(row["parts"])}
             for row in rows if row.get("parts") is not None], "crosses", mean),
        "returns per job": aggregate(rows, "returns", mean),
        "departures from the brief per job": aggregate(rows, "departures", mean),
        "minutes to merge (median)": aggregate(rows, "minutes_to_merge", median),
        "brief Touches recall (code files)": aggregate(rows, "touches_recall", mean),
    }


RATE_METRICS = {"jobs crossing viewport + worker", "brief Touches recall (code files)"}


def trend_text(rows, before):
    def display(label, value):
        if value is None:
            return "—"
        return f"{value:.0%}" if label in RATE_METRICS else f"{value:.2f}".rstrip("0").rstrip(".")

    prior = trends(before)
    return [f"{label}: {display(label, value)} vs {display(label, prior[label])}"
            for label, value in trends(rows).items()]


def missed_files(rows, *, code_only=False):
    misses = defaultdict(list)
    for row in rows:
        for path, kind in (row.get("touches_missed") or {}).items():
            if not code_only or kind == "code":
                misses[path].append(row["job"])
    return dict(sorted(misses.items(), key=lambda item: (-len(item[1]), item[0])))


def mutation_data(result):
    """Count killed and covered mutants, using the same denominator as kill_matrix.py."""
    counts = defaultdict(Counter)
    for row in result:
        counts[row["id"].split(":", 1)[0]][row["status"]] += 1
    return {path: [t["killed"], t["killed"] + t["survived"]] for path, t in counts.items()}


def load_mutation(path):
    if path.suffix == ".jsonl":
        return mutation_data(json_lines(path, tolerate_partial=True))
    return mutation_data(json_file(path, {})["mutants"])


def file_score(counts):
    killed, covered = counts
    return killed / covered if covered else None


def rigour(root):
    checks = inventory(root)
    rulings = sort_decision_log.read_entries(sort_decision_log.ruling_dirs(root))
    active = {ident for ident, entry in rulings.items() if entry["meta"].get("Status") == "Active"}
    vocabulary = r"\b[A-Z]\d+[a-z]?\b"
    covered = {ident for check in checks for ident in re.findall(vocabulary, check["name"])}
    fields = [spec["kind"]
              for contract in _load_op_contracts(root).values()
              for spec in contract["fields"].values()]
    known = contract_kinds(read(root / "worker/op_contracts.py"))
    comparisons = {check["name"] for check in checks
                   if re.search(r"\bP21\b", check["name"]) and "FreeCAD" in check["name"]}
    prediction_checks = {ident for name in comparisons for ident in re.findall(r"\bP21 ([\w.-]+)\b", name)}
    predictions = set()
    for path in (root / "viewport").rglob("*.gd"):
        predictions.update(re.findall(r"(?m)^\s*#+\s*P21 prediction: ([\w.-]+)\b", read(path)))

    def count(numerator, denominator):
        return f"{numerator / denominator:.0%} ({numerator} of {denominator})" if denominator else "—"

    yield f"Active rulings with a named check: {count(len(active & covered), len(active))}"
    yield f"Op fields checked inside: {count(sum(kind in known for kind in fields), len(fields))}"
    p21 = (f"{len(predictions & prediction_checks)} of {len(predictions)} declared predictions"
           if predictions else f"{len(comparisons)} named comparison{'s' if len(comparisons) != 1 else ''}, "
                               "prediction count unavailable")
    yield f"Viewport predictions compared with FreeCAD (P21): {p21}"
    results = []
    for lane in ("worker", "viewport"):
        directory = root / "scratch/mutation"
        if lane == "viewport":
            directory /= "viewport"
        snapshot = json_file(directory / "job-metrics-scores.json", {})
        if not snapshot:
            suffix = "_viewport" if lane == "viewport" else ""
            path = root / f"tests/kill_matrix{suffix}.json"
            if path.exists():
                snapshot = {"run": path.name, "scores": load_mutation(path)}
        if snapshot:
            killed = sum(pair[0] for pair in snapshot["scores"].values())
            total = sum(pair[1] for pair in snapshot["scores"].values())
            results.append(f"{lane} {count(killed, total)} [{snapshot['run']}]")
    yield "Mutation catch rate (last run): " + (", ".join(results) or "—")


def contract_kinds(source):
    """Count only explicit field kinds; the fallback accepts any object."""
    import ast

    known = set()
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Compare) or len(node.ops) != 1:
            continue
        if not isinstance(node.left, ast.Name) or node.left.id != "kind":
            continue
        right = node.comparators[0]
        if isinstance(node.ops[0], ast.Eq) and isinstance(right, ast.Constant):
            known.add(right.value)
        if isinstance(node.ops[0], ast.In) and isinstance(right, (ast.Tuple, ast.List)):
            known.update(part.value for part in right.elts if isinstance(part, ast.Constant))
    return known


def ordered(rows):
    return sorted(rows, key=lambda row: datetime.fromisoformat(row["merged"]).timestamp())


def origin_faults_by_model(rows):
    """Count {model: Counter(cause: n)} from recorded origins, keyed by the origin job's model."""
    by_job = {r["job"]: r for r in rows if r.get("job")}
    counts = {}
    for row in rows:
        for orig in row.get("origins") or []:
            ojid = orig.get("job")
            cause = orig.get("cause") or "unknown"
            orow = by_job.get(ojid) if ojid else None
            model = (_coder_model(orow) if orow.get("agent") == DUET else
                     orow.get("model") or orow.get("agent") or "unknown") if orow else "unknown"
            counts.setdefault(model, Counter())[cause] += 1
    return counts


_MODEL_LABELS = (
    ("sonnet", "Sonnet"),
    ("opus", "Opus"),
    ("haiku", "Haiku"),
    ("hydrogen", "Hydrogen"),
    ("neon", "Neon"),
    ("sol", "Sol"),
    ("astra", "Astra"),
    ("luna", "Luna"),
    ("terra", "Terra"),
)


def _short_model_name(model, agent=None):
    """The model's table label: "Opus", "Sol"...; a Duet row's is "Opus (duet)" or "unknown (duet)" (H636), so the
    web route has its own line even on a model the local coders use too."""
    raw = (model or "").strip()
    low = raw.lower()
    label = next((label for needle, label in _MODEL_LABELS if needle in low), raw)
    if agent == DUET:
        return f"{label or 'unknown'} (duet)"
    return label or (agent or "unknown")


def _coder_model(row):
    return _short_model_name(row.get("model"), row.get("agent"))


def _score_tier(score):
    if score is None:
        return None
    if 0 <= score <= 1:
        return "0-1"
    if 2 <= score <= 3:
        return "2-3"
    if 4 <= score <= 5:
        return "4-5"
    return None


def _load_h561(root):
    path = Path(root) / H561_CSV
    if not path.is_file():
        return {}
    with path.open(encoding="utf-8", newline="") as stream:
        return {row["job"]: row for row in csv.DictReader(stream) if row.get("job")}


def _load_h562_bugs(root):
    path = Path(root) / H562_CSV
    if not path.is_file():
        return Counter()
    with path.open(encoding="utf-8", newline="") as stream:
        return Counter(row["attr_job"] for row in csv.DictReader(stream) if row.get("attr_job"))


def _bug_counts_by_job(root, all_rows):
    counts = _load_h562_bugs(root)
    for row in all_rows:
        for orig in row.get("origins") or []:
            if orig.get("cause") in BUG_ORIGIN_CAUSES and orig.get("job"):
                counts[orig["job"]] += 1
    return counts


def weekly_ratios(all_rows):
    """{agent or "*": (weekly quota per 5-hour quota, rows)} from H200+ rows with both readings (H634). Rows whose
    weekly reads 0 count too: whole-percent readings round both ways, and leaving the zeros out would bias it up."""
    sums = defaultdict(lambda: [0.0, 0.0, 0])
    for row in all_rows:
        q5, qw = row.get("quota_5h"), row.get("quota_weekly")
        if q5 and qw is not None and _job_num(row.get("job")) >= 200:
            for key in {row.get("agent") or "*", "*"}:
                acc = sums[key]
                acc[0] += qw
                acc[1] += q5
                acc[2] += 1
    return {key: (w / f, n) for key, (w, f, n) in sums.items() if f}


def _weekly(row, hist, ratios):
    """(weekly quota, estimated) for one row: its own reading, else the H561 history's, else (reading 0 or none
    while the 5-hour reading isn't) 5-hour x its agent's weekly-per-5-hour ratio, so a cheap job never reads free."""
    qw = row.get("quota_weekly")
    if qw is None and hist.get("usable_quota") == "True" and hist.get("own_weekly_pct"):
        qw = float(hist["own_weekly_pct"]) / 100.0
    q5 = row.get("quota_5h")
    ratio = ratios.get(row.get("agent") or "*") or ratios.get("*")
    if not qw and q5 and ratio:
        return q5 * ratio[0], True
    return qw, False


def finish_roots(rows):
    """{job: the H200+ job whose leftovers it finishes, followed down the Finishes chain (H628 -> H626 -> H625)}."""
    by_job = {r["job"]: r for r in rows if _job_num(r.get("job")) >= 200}
    roots = {}
    for jid, row in by_job.items():
        seen = {jid}
        while row.get("finishes") in by_job and row["finishes"] not in seen:
            seen.add(row["finishes"])
            row = by_job[row["finishes"]]
        roots[jid] = row["job"]
    return roots


def _enrich_cost_rows(root, rows, *, all_rows=None):
    """One cost row per job, except that a job which finishes another's leftovers (Finishes:, H634) is folded into
    that job's row: its quota, bugs and partial marks are added there and charged to that job's model and tier."""
    all_rows = all_rows if all_rows is not None else rows
    h561 = _load_h561(root)
    bugs = _bug_counts_by_job(root, all_rows)
    ratios = weekly_ratios(all_rows)
    roots = finish_roots(all_rows)
    by_job = {r["job"]: r for r in all_rows}

    def base(row):
        jid = row.get("job")
        hist = h561.get(jid, {})
        score = row.get("score")
        if score is None and str(hist.get("score", "")).isdigit():
            score = int(hist["score"])
        qw, estimated = _weekly(row, hist, ratios)
        return {
            "job": jid,
            "model": _short_model_name(row.get("model") or hist.get("model_raw") or hist.get("model"), row.get("agent")),
            "tier": _score_tier(score),
            "quota_weekly": qw,
            "estimated": int(estimated),
            "bugs": bugs.get(jid, 0),
            "partial": int(bool(row.get("partial"))),
            "routed": row.get("routed") or "rule",
        }

    groups = {}
    for row in rows:
        jid = row.get("job")
        if _job_num(jid) < 200 and not row.get("pr"):
            continue
        groups.setdefault(roots.get(jid, jid), []).append(base(row))
    out = []
    for head, members in groups.items():
        if len(members) == 1 and members[0]["job"] == head:
            out.append(members[0])
            continue
        lead = next((m for m in members if m["job"] == head), None) or base(by_job[head])
        names = [m["job"] for m in members]
        known = [m["quota_weekly"] for m in members if m["quota_weekly"] is not None]
        out.append(dict(
            lead,
            job=" + ".join(names) if head in names else " + ".join(names) + f" (finishing {head})",
            quota_weekly=sum(known) if known else None,
            estimated=sum(m["estimated"] for m in members),
            bugs=sum(m["bugs"] for m in members),
            partial=sum(m["partial"] for m in members),
        ))
    return out


def estimate_note(cost_rows, all_rows):
    """How the weekly quota was estimated, when any row here was (H634)."""
    n = sum(r.get("estimated", 0) for r in cost_rows)
    if not n:
        return ""
    ratios = weekly_ratios(all_rows)
    parts = [f"{agent} {ratio:.3f} (n={count})" for agent, (ratio, count) in sorted(ratios.items()) if agent != "*"]
    return (f"Weekly quota estimated (est.) for {n} job{'s' if n != 1 else ''} whose weekly reading was 0 (whole "
            f"percents) but whose 5-hour reading wasn't: 5-hour x the agent's weekly/5-hour ratio from rows with both "
            f"readings: {', '.join(parts)}.")


def _cost_rates(settings):
    m = settings or hopper_settings.load()["metrics"]
    per_bug = m["william_minutes_per_bug"] * m["william_dollars_per_hour"] / 60.0
    per_week = m["plan_dollars_per_month"] / WEEKS_PER_MONTH
    return per_bug, per_week


def _summarize_group(group_rows, per_bug, per_week):
    n = len(group_rows)
    qws = [r["quota_weekly"] for r in group_rows if r["quota_weekly"] is not None]
    avg_qw = mean(qws) if qws else None
    bugs = sum(r["bugs"] for r in group_rows)
    w_cost = (bugs / n) * per_bug if n else 0.0
    q_cost = avg_qw * per_week if avg_qw is not None else None
    total = (q_cost + w_cost) if q_cost is not None else None
    return {"n": n, "avg_qw": avg_qw, "bugs": bugs, "william_cost": w_cost, "quota_cost": q_cost, "total_cost": total,
            "partial": sum(r.get("partial", 0) for r in group_rows),
            "estimated": sum(r.get("estimated", 0) for r in group_rows)}


def _est(stat):
    """" (2 est.)" when a group's weekly quota includes estimated readings."""
    return f" ({stat['estimated']} est.)" if stat.get("estimated") else ""


def _tier_rule_averages(all_cost_rows, per_bug, per_week):
    by_tier = defaultdict(list)
    for row in all_cost_rows:
        if row["tier"] and row["routed"] != "random":
            by_tier[row["tier"]].append(row)
    return {tier: _summarize_group(rows, per_bug, per_week) for tier, rows in by_tier.items()}


def _worth_a_look(all_cost_rows, tier_avgs, per_bug, per_week):
    by_mt = defaultdict(list)
    for row in all_cost_rows:
        if row["routed"] == "random" and row["tier"]:
            by_mt[(row["model"], row["tier"])].append(row)
    lines = []
    for (model, tier), rows in sorted(by_mt.items()):
        if len(rows) < 3:
            continue
        stat = _summarize_group(rows, per_bug, per_week)
        t_stat = tier_avgs.get(tier)
        if (stat["total_cost"] is not None and t_stat and t_stat["total_cost"] is not None
                and stat["total_cost"] < t_stat["total_cost"]):
            lines.append(f"worth a look: {model} on {tier}, ${stat['total_cost']:.2f} vs ${t_stat['total_cost']:.2f}, n={len(rows)}")
    return lines


def _fmt_pct(val):
    return f"{val * 100:.2f}%" if val is not None else "—"


def _fmt_usd(val):
    return f"${val:.2f}" if val is not None else "—"


def _model_table_lines(cost_rows, per_bug, per_week, *, indent=""):
    if not cost_rows:
        return [f"{indent}(none)"]
    overall = _summarize_group(cost_rows, per_bug, per_week)
    all_avg_str = _fmt_pct(overall["avg_qw"])
    by_model = defaultdict(list)
    for row in cost_rows:
        by_model[row["model"]].append(row)
    lines = [
        f"{indent}Model           n  Wk%/job (avg {all_avg_str})   Bugs  Partial  William $/job  Quota $/job  Total $/job"
    ]
    ordered_models = sorted(by_model.items(), key=lambda kv: (
        _summarize_group(kv[1], per_bug, per_week)["total_cost"] is None,
        _summarize_group(kv[1], per_bug, per_week)["total_cost"] or 0.0,
        -len(kv[1]),
        kv[0],
    ))
    for model, mrows in ordered_models:
        s = _summarize_group(mrows, per_bug, per_week)
        lines.append(
            f"{indent}{model:<14} {s['n']:>2}  {_fmt_pct(s['avg_qw']):>7} (vs {all_avg_str:>6})  "
            f"{s['bugs']:>4}  {s['partial']:>7}  {_fmt_usd(s['william_cost']):>13}  {_fmt_usd(s['quota_cost']):>11}  "
            f"{_fmt_usd(s['total_cost']):>11}{_est(s)}"
        )
    return lines


def _format_cost_section(title, cost_rows, per_bug, per_week):
    lines = [f"{title} (n={len(cost_rows)})"]
    lines.extend(_model_table_lines(cost_rows, per_bug, per_week, indent="  "))
    for tier in TIERS:
        trows = [r for r in cost_rows if r["tier"] == tier]
        if trows:
            lines.append(f"  Tier {tier} (n={len(trows)})")
            lines.extend(_model_table_lines(trows, per_bug, per_week, indent="    "))
    return lines


def _format_random_section(window_rows, all_rows, per_bug, per_week):
    tier_avgs = _tier_rule_averages(all_rows, per_bug, per_week)
    lines = ["Randomly routed jobs"]
    rand_win = [r for r in window_rows if r["routed"] == "random"]
    lines.append("  Since last review:")
    if not rand_win:
        lines.append("    (none)")
    else:
        for r in rand_win:
            t_stat = tier_avgs.get(r["tier"]) if r["tier"] else None
            t_str = f"{_fmt_pct(t_stat['avg_qw'])} / {_fmt_usd(t_stat['total_cost'])}" if t_stat else "—"
            lines.append(
                f"    {r['job']} ({r['model']}, tier {r['tier'] or '—'}): wk {_fmt_pct(r['quota_weekly'])}{_est(r)}, "
                f"bugs {r['bugs']}, partial {r['partial']}, total "
                f"{_fmt_usd(_summarize_group([r], per_bug, per_week)['total_cost'])} (tier rule avg: {t_str})"
            )
    by_mt = defaultdict(list)
    for r in all_rows:
        if r["routed"] == "random":
            by_mt[(r["model"], r["tier"] or "—")].append(r)
    lines.append("  Running averages by model (all H200+):")
    if not by_mt:
        lines.append("    (none)")
    else:
        for (model, tier), mrows in sorted(by_mt.items()):
            s = _summarize_group(mrows, per_bug, per_week)
            t_stat = tier_avgs.get(tier)
            t_str = f"{_fmt_pct(t_stat['avg_qw'])} / {_fmt_usd(t_stat['total_cost'])}" if t_stat else "—"
            lines.append(
                f"    {model} on {tier} (n={s['n']}): wk {_fmt_pct(s['avg_qw'])}{_est(s)}, bugs {s['bugs']}, "
                f"partial {s['partial']}, total {_fmt_usd(s['total_cost'])} (tier rule avg: {t_str})"
            )
    for line in _worth_a_look(all_rows, tier_avgs, per_bug, per_week):
        lines.append("  " + line)
    return lines


def _compact_model_summary(cost_rows, per_bug, per_week):
    by_model = defaultdict(list)
    for r in cost_rows:
        by_model[r["model"]].append(r)
    parts = []
    for model, mrows in sorted(by_model.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        s = _summarize_group(mrows, per_bug, per_week)
        parts.append(f"{model} {_fmt_usd(s['total_cost'])} (n={s['n']})")
    return ", ".join(parts)


def _compact_table(label, cost_rows, per_bug, per_week):
    if not cost_rows:
        return f"{label}: (none)"
    overall = _summarize_group(cost_rows, per_bug, per_week)
    all_avg = _fmt_pct(overall["avg_qw"])
    def row_str(sub_rows):
        by_m = defaultdict(list)
        for r in sub_rows:
            by_m[r["model"]].append(r)
        items = []
        for model, mrows in sorted(by_m.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            s = _summarize_group(mrows, per_bug, per_week)
            items.append(
                f"{model} n={s['n']} wk={_fmt_pct(s['avg_qw'])}{_est(s)} (avg {all_avg}) "
                f"bugs={s['bugs']} partial={s['partial']} W={_fmt_usd(s['william_cost'])} Q={_fmt_usd(s['quota_cost'])} tot={_fmt_usd(s['total_cost'])}"
            )
        return "; ".join(items)
    parts = [f"{label} (n={len(cost_rows)}, avg wk {all_avg}): {row_str(cost_rows)}"]
    for tier in TIERS:
        trows = [r for r in cost_rows if r["tier"] == tier]
        if trows:
            t_avg = _fmt_pct(_summarize_group(trows, per_bug, per_week)["avg_qw"])
            parts.append(f"Tier {tier} (n={len(trows)}, avg wk {t_avg}): {row_str(trows)}")
    return " | ".join(parts)


def card(root, rows, *, out=print):
    rows = ordered(rows)
    current, prior = rows[-WINDOW:], rows[-2 * WINDOW:-WINDOW]
    out(f"Last {len(current)} jobs vs the {len(prior)} before (now vs before)")
    for line in trend_text(current, prior):
        out("  " + line)
    out(f"\nFiles most often missed by briefs (last {len(current) + len(prior)} jobs)")
    recent = prior + current
    for path, jids in missed_files(recent).items():
        changed = sum(path in row.get("changed_files", []) for row in recent)
        out(f"  {path}: missed {len(jids)}, changed in {changed} jobs")
    out("\nHow rigorous are the rules")
    for line in rigour(root):
        out("  " + line)
    feedback = feedback_entries(read(root / job.FEEDBACK_FILE))
    highest = {key: max((row.get(key) or 0 for row in recent), default=0) for key in ("returns", "departures")}
    for row in recent:
        reasons = [key for key, most in highest.items() if most and row.get(key) == most]
        if reasons:
            out(f"\n{row['job']} ({', '.join(reasons)})")
            for title, _, lines in feedback[row["job"]]:
                out(f"  {feedback_link(title, row['job'])}")
                for line in lines:
                    out("  " + line)
    out("\nBug origins by origin job's model")
    by_model = origin_faults_by_model(rows)
    if not by_model:
        out("  (none recorded yet)")
    else:
        causes = ("coder", "brief", "design", "older", "unknown")
        for model in sorted(by_model, key=lambda m: (-sum(by_model[m].values()), m)):
            c = by_model[model]
            parts = [f"{k}: {c[k]}" for k in causes if c[k]] + [
                f"{k}: {v}" for k, v in sorted(c.items()) if k not in causes and v
            ]
            out(f"  {model}: {sum(c.values())} ({', '.join(parts)})")
    settings = hopper_settings.load()["metrics"]
    per_bug, per_week = _cost_rates(settings)
    review_every = settings["review_every"]
    all_cost = _enrich_cost_rows(root, rows, all_rows=rows)
    live_rows = [r for r in rows if not r.get("backfilled")]
    win_source = live_rows[-review_every:] if live_rows else rows[-review_every:]
    win_cost = _enrich_cost_rows(root, win_source, all_rows=rows)
    out("")
    for line in _format_cost_section("Per-model cost (all H200+ jobs)", all_cost, per_bug, per_week):
        out(line)
    out("")
    for line in _format_cost_section(f"Per-model cost (last {review_every} jobs)", win_cost, per_bug, per_week):
        out(line)
    out("")
    for line in _format_random_section(win_cost, all_cost, per_bug, per_week):
        out(line)
    out("  " + ORIGIN_NOTE)
    if note := estimate_note(all_cost, rows):
        out("  " + note)
    out("  " + FINISHES_NOTE)


def evidence_feedback(feedback, jids, path=None, *, summary=False):
    parts = []
    basenames = re.compile(rf"(?<![\w./-])(?:{re.escape(path)}|{re.escape(Path(path).name)})(?![\w./-])") if path else None
    for jid in dict.fromkeys(jids):
        for title, _, lines in feedback[jid]:
            parts.append(feedback_link(title, jid))
            for line in lines:
                answer = re.sub(r"^- \*\*.*?\*\*\s*", "", line)
                if basenames and basenames.search(line):
                    parts.append(f"“{line.removeprefix('- ')}”")
                elif summary and answer:
                    parts.append(f"“{answer[:177].rstrip()}…”" if len(answer) > 180 else f"“{answer}”")
    return " ".join(parts)


def metric_key(kind, value):
    token = hashlib.sha256(value.encode()).hexdigest()[:12]
    return f"metrics-{kind}-{token}"


def coupling_data(rows):
    """Code files missed by the briefs of 3+ of the last WINDOW jobs, each with the jobs that missed it and the files
    those briefs did list that it changed alongside (H341). Generated; a file drops out when it stops being missed."""
    recent = ordered(rows)[-WINDOW:]
    out = {}
    for path, jids in missed_files(recent, code_only=True).items():
        if len(jids) < 3:
            continue
        with_ = Counter()
        for row in recent:
            if row["job"] in jids:
                with_.update(p for p in row.get("touches_predicted") or [] if p in (row.get("changed_files") or []))
        out[path] = {"missed_in": jids, "changed_with": dict(with_.most_common(5))}
    return out


def write_coupling(root, rows):
    path = Path(root) / COUPLING
    text = json.dumps(coupling_data(rows), indent=1, sort_keys=True) + "\n"
    if read(path) != text:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def findings_from_rows(rows, margin):
    recent, prior = rows[-WINDOW:], rows[-2 * WINDOW:-WINDOW]
    if len(prior) < WINDOW or margin is None:
        return
    old = trends(prior)
    for label, current in trends(recent).items():
        previous = old[label]
        if current is None or previous is None:
            continue
        drop = previous - current if label == "brief Touches recall (code files)" else current - previous
        threshold = previous * margin
        if drop > 0 and (drop >= threshold or isclose(drop, threshold)):
            now, before = (f"{v:.1%}" if label in RATE_METRICS else f"{v:.2f}" for v in (current, previous))
            recent_ids = [row["job"] for row in recent]
            prior_ids = [row["job"] for row in prior]
            text = (f"Worsening scorecard measure: {label}, {now} vs {before}. "
                    f"Evidence: {', '.join(recent_ids)} vs {', '.join(prior_ids)}.")
            yield metric_key("trend", label), text, recent_ids + prior_ids, None


def findings_from_mutation(rows, scores, before, run):
    for path, counts in sorted(scores.items()):
        score = file_score(counts)
        previous = file_score(before.get(path, (0, 0)))
        if score is None:
            continue
        jids = [row["job"] for row in rows if path in row.get("changed_files", [])][-WINDOW:]
        evidence = f" Evidence: {run} ({counts[0]} of {counts[1]} covered mutants killed)."
        if jids:
            evidence += f" Recent changes: {', '.join(jids)}."
        if score < .5:
            yield metric_key("mutation-low", path), f"Mutation catch rate below 50% in `{path}`: {score:.1%}." + evidence, jids, path
        if previous is not None and (previous - score > .10 or isclose(previous - score, .10)):
            yield (metric_key("mutation-drop", path),
                   f"Mutation catch rate fell in `{path}`: {previous:.1%} to {score:.1%}." + evidence, jids, path)


class FollowUps:
    """Maintain open entries in the existing list; Git history remembers closed finding IDs."""

    def __init__(self, root):
        from integrate import FOLLOW_UPS_HEADER

        self.root = root
        self.path = root / FOLLOW_UPS
        self.original = read(self.path)
        self.lines = (self.original or FOLLOW_UPS_HEADER).splitlines()
        history = git(root, "log", "--first-parent", "-p", "-G", r"^- metrics-", "--format=", "--", FOLLOW_UPS)
        past = [line[1:] for line in history.splitlines() if line.startswith("+- metrics-")]
        self.seen = {match[1] for line in self.lines + past if (match := METRIC_LINE.match(line))}

    def add(self, key, text, date):
        if key in self.seen:
            return
        if key.startswith("metrics-review-"):
            self.lines = [line for line in self.lines if not line.startswith("- metrics-review-")]
        self.lines = [line for line in self.lines if line != "(none)"]
        self.lines.append(f"- {key} ({date}): {' '.join(text.split())} ^{key}")
        self.seen.add(key)

    def findings(self, candidates, feedback, date):
        for key, title, jids, path in candidates:
            sources = evidence_feedback(feedback, jids, path)
            self.add(key, " ".join(filter(None, (title, sources))), date)

    def review(self, rows, before, feedback, date, *, all_rows=None, settings=None):
        first, last = rows[0]["job"], rows[-1]["job"]
        jids = {row["job"] for row in rows}
        links = [f"[[follow-ups#^{key}|{key.split('-')[1]} finding]]"
                 for line in self.lines if (match := METRIC_LINE.match(line))
                 if not (key := match[1]).startswith("metrics-review-")
                 and jids.intersection(re.findall(rf"\b{JOB_ID}\b", line))]
        settings = settings if settings is not None else hopper_settings.load()["metrics"]
        per_bug, per_week = _cost_rates(settings)
        scope_all = all_rows if all_rows is not None else rows
        cost_all = _enrich_cost_rows(self.root, scope_all, all_rows=scope_all)
        cost_win = _enrich_cost_rows(self.root, rows, all_rows=scope_all)
        tier_avgs = _tier_rule_averages(cost_all, per_bug, per_week)
        worth = _worth_a_look(cost_all, tier_avgs, per_bug, per_week)
        totals = _compact_model_summary(cost_win, per_bug, per_week)
        headline = f"Review of jobs {first} to {last}"
        if totals:
            headline += f": {totals}"
        if worth:
            headline += "; " + "; ".join(worth)
        body_parts = [". ".join(trend_text(rows, before)) + "."]
        if links:
            body_parts.append("Findings: " + ", ".join(links) + ".")
        body_parts.append(_compact_table("All H200+", cost_all, per_bug, per_week) + ".")
        body_parts.append(_compact_table(f"Last {len(rows)}", cost_win, per_bug, per_week) + ".")
        rand_lines = [l.strip() for l in _format_random_section(cost_win, cost_all, per_bug, per_week)]
        body_parts.append(" | ".join(rand_lines) + ".")
        body_parts.append(ORIGIN_NOTE)
        if note := estimate_note(cost_all, scope_all):
            body_parts.append(note)
        if any(" + " in r["job"] or "finishing" in r["job"] for r in cost_win):
            body_parts.append(FINISHES_NOTE)
        sources = evidence_feedback(feedback, [row["job"] for row in rows], summary=True)
        if sources:
            body_parts.append("Coder feedback: " + sources)
        self.add(f"metrics-review-{last}", headline + ". " + " ".join(body_parts), date)

    def write(self):
        text = "\n".join(self.lines) + "\n"
        if text == self.original or not any(METRIC_LINE.match(line) for line in self.lines):
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        scratch = self.root / "scratch"
        scratch.mkdir(exist_ok=True)
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=scratch, delete=False) as stream:
            temporary = Path(stream.name)
            try:
                stream.write(text)
                stream.close()
                if read(self.path) != self.original:
                    raise RuntimeError(f"{FOLLOW_UPS} changed while computing findings")
                temporary.chmod(0o644)
                temporary.replace(self.path)
            finally:
                temporary.unlink(missing_ok=True)


def findings(root, rows, *, added=None, mutation=None, settings=None):
    """Check every crossed live-merge boundary, or the current window when explicitly requested."""
    settings = settings if settings is not None else hopper_settings.load()["metrics"]
    review_every = settings["review_every"]
    margin = settings.get("finding_margin")
    rows = ordered(rows)
    feedback = feedback_entries(read(root / job.FEEDBACK_FILE))
    today = datetime.now().astimezone().date().isoformat()
    follow = FollowUps(root)
    if added is None:
        follow.findings(findings_from_rows(rows, margin), feedback, today)
    live = [row for row in rows if not row.get("backfilled")]
    positions = {row["job"]: i for i, row in enumerate(rows)}
    last_review = len(live) - len(live) % review_every
    boundaries = ([last_review] if last_review else []) if added is None else range(len(live) - len(added) + 1, len(live) + 1)
    for ordinal in boundaries:
        current = live[ordinal - 1]
        last = positions[current["job"]] + 1
        if ordinal % FIND_EVERY == 0 and added is not None:
            follow.findings(findings_from_rows(rows[:last], margin), feedback, current["merged"][:10])
        if ordinal % review_every == 0:
            first = positions[live[ordinal - review_every]["job"]]
            follow.review(rows[first:last], rows[max(0, first - review_every):first], feedback, current["merged"][:10],
                          all_rows=rows[:last], settings=settings)
    if mutation is not None:
        scores, before, run = mutation
        follow.findings(findings_from_mutation(rows, scores, before, run), feedback, today)
    follow.write()


def measure_reading(root, added, out=print):
    """Measure each added job's reading cost into tests/reading_cost.json; a failure is printed, never raised (H339)."""
    try:
        import reading_cost

        path = Path(root) / reading_cost.OUTPUT
        data = json_file(path, {"jobs": []})
        rows = data.setdefault("jobs", [])
        repository = reading_cost.Repository(root)
        for row in added:
            try:
                new = reading_cost.collect(repository, row["job"])["jobs"][0]
            except Exception as exc:
                out(f"reading cost for {row['job']} failed: {exc}")
                continue
            rows[:] = [old for old in rows if old.get("job") != new["job"]] + [new]
            if "missing_transcript" in new:
                out(f"reading cost for {new['job']}: {new['missing_transcript']}")
        rows.sort(key=lambda r: int(re.sub(r"\D", "", r["job"]) or 0))
        reading_cost.save_snapshot(path, data)
    except Exception as exc:
        out(f"reading cost measuring failed (merge stands): {exc}")


def record_committed(root, merges, out=print):
    """After a successful merge, commit the generated files separately and fail open."""
    root = Path(root)
    paths = (JOBS, FOLLOW_UPS, READING_COST, COUPLING)
    if not merges:
        return
    try:
        with locked(root):
            if git(root, "status", "--porcelain", "--untracked-files=all", "--", *paths):
                raise RuntimeError("metrics files have pending changes")
            try:
                added = append_rows(root, merges)
                if not added:
                    return
                try:
                    settings = hopper_settings.load()["metrics"]
                    n = sum(not row.get("backfilled") for row in json_lines(root / JOBS))
                    first = n - len(added) + 1
                    if any(i % FIND_EVERY == 0 or i % settings["review_every"] == 0 for i in range(first, n + 1)):
                        findings(root, json_lines(root / JOBS), added=added, settings=settings)
                except Exception as exc:
                    out(f"job metrics findings failed: {exc}")
                try:
                    write_coupling(root, json_lines(root / JOBS))
                except Exception as exc:
                    out(f"coupling.json failed: {exc}")
                measure_reading(root, added, out)
                git(root, "add", "--", *[path for path in paths if (root / path).exists()])
                git(root, "-c", "core.hooksPath=.githooks", "commit", "-q", "--only", "-m",
                    "Record job metrics: " + ", ".join(row["job"] for row in added),
                    "--", *[path for path in paths if (root / path).exists()])
            except Exception:
                for path in paths:
                    if not job.git(root, "cat-file", "-e", f"HEAD:{path}").returncode:
                        job.git(root, "restore", "--source=HEAD", "--staged", "--worktree", "--", path)
                    else:
                        job.git(root, "reset", "-q", "--", path)
                        (root / path).unlink(missing_ok=True)
                raise
    except Exception as exc:
        out(f"job metrics recording failed (merge stands): {exc}")


def after_mutation(root, directory, results):
    """Use the preceding run in this lane as the baseline and keep it in scratch."""
    if not results:
        return
    path = directory / "job-metrics-scores.json"
    scores = mutation_data(results)
    run = f"{directory.relative_to(root)}/results.jsonl at {datetime.now().astimezone().isoformat(timespec='seconds')}"
    with locked(root):
        previous = json_file(path, {}).get("scores", {})
        findings(root, json_lines(root / JOBS), mutation=(scores, previous, run))
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"run": run, "scores": scores}) + "\n", encoding="utf-8")
        tmp.replace(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    record = commands.add_parser("record", help="add a row for a merged job")
    record.add_argument("job", metavar="H0NN")
    record.add_argument("--merge", metavar="COMMIT")
    record.add_argument("--regates", type=int)
    record_pr_cmd = commands.add_parser("record-pr", help="record merged pull requests from Duet (H636)")
    record_pr_cmd.add_argument("numbers", metavar="N", type=int, nargs="+")
    record_pr_cmd.add_argument("--historical", action="store_true", help="don't advance the review schedule")
    commands.add_parser("backfill", help="add missing historical rows")
    commands.add_parser("card", help="print the scorecard")
    commands.add_parser("coupling", help="rewrite docs/metrics/coupling.json from jobs.jsonl")
    find = commands.add_parser("findings", help="write new findings and any due review")
    find.add_argument("--mutation", type=Path, help="current mutation journal or kill matrix")
    find.add_argument("--previous-mutation", type=Path, help="prior mutation journal or kill matrix")
    args = parser.parse_args(argv)
    if args.command == "findings" and args.previous_mutation and not args.mutation:
        parser.error("--previous-mutation requires --mutation")
    top = job.git(Path.cwd(), "rev-parse", "--show-toplevel")
    if top.returncode:
        parser.error("run inside the Napkin repository")
    root = Path(top.stdout.strip())
    try:
        if args.command == "card":
            card(root, json_lines(root / JOBS))
            return 0
        with locked(root):
            if args.command == "findings":
                mutation = None
                if args.mutation:
                    previous = load_mutation(args.previous_mutation) if args.previous_mutation else {}
                    mutation = load_mutation(args.mutation), previous, str(args.mutation)
                findings(root, json_lines(root / JOBS), mutation=mutation)
            elif args.command == "coupling":
                write_coupling(root, json_lines(root / JOBS))
            elif args.command == "record-pr":
                for number in args.numbers:
                    taken, own = record_pr(root, number, historical=args.historical)
                    print(f"PR #{number}: " + (f"{', '.join(taken)} now duet" if taken else f"recorded as {own}"))
            elif args.command == "record":
                if not re.fullmatch(JOB_ID, args.job):
                    raise ValueError(f"expected a job ID, got {args.job!r}")
                merge = args.merge or dict(merge_jobs(root)).get(args.job)
                if not merge:
                    raise RuntimeError(f"no merge found for {args.job}")
                rows = append_rows(root, [(args.job, merge, args.regates)])
                if rows:
                    findings(root, json_lines(root / JOBS), added=rows)
                print(f"{args.job}: {'recorded' if rows else 'already recorded'}")
            else:
                transcript_index = _build_transcript_index()
                rows = append_rows(root, [(jid, merge, None) for jid, merge in merge_jobs(root)],
                                   historical=True, transcript_index=transcript_index)
                updated = backfill_fields(root, transcript_index=transcript_index)
                print(f"Backfilled {len(rows)} jobs, updated {updated} rows")
    except (KeyError, OSError, ValueError, RuntimeError) as exc:
        print(f"job metrics: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

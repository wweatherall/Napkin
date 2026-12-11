#!/usr/bin/env python3
"""Record merged job and brief metrics, show the scorecard, and turn findings into follow-ups (T186).

  record H0NN       a row a merge missed (commit it)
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
from datetime import datetime
import fcntl
import hashlib
import json
from math import isclose
from pathlib import Path
import re
from statistics import mean, median
import sys
from tempfile import NamedTemporaryFile

import handoff
import hopper_settings
import job
from protocol_map import _load_op_contracts
import sort_decision_log

JOBS = "docs/metrics/jobs.jsonl"
FOLLOW_UPS = "docs/follow-ups.md"
READING_COST = "tests/reading_cost.json"
COUPLING = "docs/metrics/coupling.json"
ARCHIVE = "docs/handoff-archive.md"
JOB_ID = r"H\d+"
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


def branch_diff(root, merge):
    """Use the merge base of the two parents, so main-only commits and merge bookkeeping stay out."""
    from integrate import IGNORED

    data = git(root, "diff", "--numstat", "-z", "--no-renames", f"{merge}^1...{merge}^2", "--")
    paths = {}
    for item in data.split("\0"):
        if not item:
            continue
        added, deleted, path = item.split("\t", 2)
        if (path.startswith(IGNORED) or path in {job.FEEDBACK_FILE, JOBS, "docs/dependency-map.md"}
                or path.endswith(".uid")):
            continue
        paths[path] = int(added) + int(deleted) if added.isdecimal() and deleted.isdecimal() else 0
    return paths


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
        "questions": questions,
        "agent": rows[-1]["agent"] if rows else state.get("agent"),
        "passed_over": kinds["passed_over"] or None,
    }


def merge_row(root, jid, merge, regates, attempts, queue, names, *, historical=False):
    from integrate import RESPONSE_HEADING, _response_body, changed_from_brief, response_values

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
    response = _response_body(brief)
    original = RESPONSE_HEADING.split(brief, maxsplit=1)[0]
    feedback = feedback_entries(at(root, merge, job.FEEDBACK_FILE))[jid]
    paths = branch_diff(root, merge)
    row = attempt_stats(jid, attempts, queue, int(epoch))
    row.update(
        job=jid, merge=merge, merged=stamp, kind=field(original, "Kind"),
        regates=regates, files=len(paths), lines=sum(paths.values()), changed_files=sorted(paths),
        parts=sorted({p.split("/", 1)[0] for p in paths} & PARTS),
        departures=len(changed_from_brief(brief)) if response else None,
        freecad=" ".join(response_values(response, "From FreeCAD")) if response else None,
        feedback=[feedback_link(title, jid) for title, _, _ in feedback],
        fail_cases_hit=fail_cases(original, names), brief_effort=brief_effort(original),
    )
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


def append_rows(root, merges, *, historical=False):
    path = root / JOBS
    rows = json_lines(path)
    have = {row["job"] for row in rows}
    attempts = json_lines(Path(job.common_dir(root)) / job.ATTEMPTS_FILE, tolerate_partial=True)
    queue = job.read_state(job.state_path(root))
    names = {check["name"] for check in inventory(root)}
    added = []
    for jid, ref, regates in merges:
        if jid not in have:
            merge = git(root, "rev-parse", "--verify", ref + "^{commit}").strip()
            added.append(merge_row(root, jid, merge, regates, attempts, queue, names, historical=historical))
            have.add(jid)
    if added:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("ab", buffering=0) as stream:
            for row in added:
                stream.write((json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode())
    return added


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

    def review(self, rows, before, feedback, date):
        first, last = rows[0]["job"], rows[-1]["job"]
        jids = {row["job"] for row in rows}
        links = [f"[[follow-ups#^{key}|{key.split('-')[1]} finding]]"
                 for line in self.lines if (match := METRIC_LINE.match(line))
                 if not (key := match[1]).startswith("metrics-review-")
                 and jids.intersection(re.findall(rf"\b{JOB_ID}\b", line))]
        text = f"Review of jobs {first} to {last}. " + ". ".join(trend_text(rows, before)) + "."
        if links:
            text += " Findings: " + ", ".join(links) + "."
        sources = evidence_feedback(feedback, [row["job"] for row in rows], summary=True)
        if sources:
            text += " Coder feedback: " + sources
        self.add(f"metrics-review-{last}", text, date)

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
            follow.review(rows[first:last], rows[max(0, first - review_every):first], feedback, current["merged"][:10])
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
                rows = append_rows(root, [(jid, merge, None) for jid, merge in merge_jobs(root)], historical=True)
                print(f"Backfilled {len(rows)} jobs")
    except (KeyError, OSError, ValueError, RuntimeError) as exc:
        print(f"job metrics: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

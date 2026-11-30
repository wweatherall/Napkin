#!/usr/bin/env python3
"""Merged job metrics, scorecard, and follow-ups in isolated Git fixtures."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import chdir, redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import integrate
import integrator
import job
import job_metrics as metrics

RESULTS = []
SCRATCH = Path(__file__).resolve().parents[1] / "scratch"
SCRATCH.mkdir(exist_ok=True)


def check(name, ok, detail=""):
    RESULTS.append(bool(ok))
    if not ok or "-v" in sys.argv:
        print(("PASS " if ok else "FAIL ") + name + (f"  {detail}" if not ok and detail else ""))


def write(root, name, text):
    file = root / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding="utf-8")


def git(root, *args):
    return metrics.git(root, *args).strip()


def repo(root):
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "tester@example.invalid")
    git(root, "config", "user.name", "Tester")
    write(root, "docs/handoff-archive.md", "# Archive\n")
    write(root, "docs/agent-handoff.md", "# Handoff\n\n## Open exchanges\n\n## Archived\n")
    write(root, "03_Past_Decisions/decision-log.md", "# Log\n")
    write(root, metrics.JOBS, "")
    git(root, "add", ".")
    git(root, "commit", "-qm", "base")


LABEL = "2026-11-29 22:28 — H401 (codex, session, first submit)"
BODY = """### H401 — Fixture
Author: Tester | Date: 2026-11-29 | Status: answered | For: either

Kind: feature
Brief effort: files_read=4 questions=1 revisions=2 full=false

Touches: tools/fixture.py (new)

What can fail:
- The fixture may drop the corner. Check: `checks the corner`.
- Saving needs a reopen check.

Response — Codex, 2026-11-29:

From FreeCAD: a native corner survives

Changed from the brief: use the fixture runner.
"""


def prepare(root):
    repo(root)
    git(root, "checkout", "-qb", "codex/h401-fixture")
    write(root, "tools/fixture.py", "x = 1\n")
    write(root, "docs/handoff/H401-fixture.md", BODY)
    write(root, job.FEEDBACK_FILE, f"### {LABEL}\n- **How was it?** tools/fixture.py was easy to change.\n")
    write(root, "tools/gate.sh", "#!/bin/sh\necho gate: passed\n")
    (root / "tools/gate.sh").chmod(0o755)
    write(root, "tests/test_inventory.json", '{"checks":[{"file":"tools/test_fixture.py","name":"checks the corner"}]}')
    git(root, "add", ".")
    git(root, "commit", "-qm", "H401 job")
    git(root, "checkout", "-q", "main")
    write(root, "main-only.md", "exclude main's edit\n")
    git(root, "add", ".")
    git(root, "commit", "-qm", "main moves")
    stamp = datetime.fromisoformat("2026-11-29T22:30:00-07:00").timestamp()
    trials = [dict(job="H401", attempt=1, started=stamp-240, agent="claude", reason="returned"),
              dict(job="H401", attempt=2, started=stamp-120, agent="codex", reason="done")]
    write(root, ".git/" + job.ATTEMPTS_FILE, "".join(json.dumps(t) + "\n" for t in trials + trials[-1:]))
    write(root, ".git/napkin-jobs.json", json.dumps(
        {"jobs": {"H401": {"state": "done", "branch": "codex/h401-fixture"}},
         "events": [{"job": "H401", "kind": "answered", "at": stamp - 140}]}))
    integrator.take(integrator.lock_path(root), "tester", out=lambda *_: None)


with TemporaryDirectory(dir=SCRATCH) as temp:
    root = Path(temp)
    prepare(root)
    said = StringIO()
    with chdir(root), redirect_stdout(said), patch.dict(os.environ, {"GIT_COMMITTER_DATE": "2026-11-29T22:30:00-07:00"}):
        paused = integrate.main(["codex/h401-fixture", "--as", "tester", "--no-gate"])
        done = integrate.main(["--continue", "--regate", "--as", "tester"])
    rows = metrics.json_lines(root / metrics.JOBS)
    check("an actual merge records a single committed row after a resumed gate", paused == done == 0 and len(rows) == 1,
          said.getvalue())
    if rows:
        row = rows[0]
        expected = dict(job="H401", kind="feature", agent="codex", minutes_to_merge=4, attempts=2, returns=1,
                        regates=1, files=3, lines=4, parts=["tools"], departures=1, questions=1,
                        freecad="a native corner survives", feedback=[f"[[worker-feedback#{LABEL}|H401 worker feedback]]"],
                        touches_predicted=["tools/fixture.py"], touches_unused=[],
                        touches_missed={"tests/test_inventory.json": "fixture/reference", "tools/gate.sh": "code"},
                        touches_recall=0.5, fail_cases_hit={"hit": 1, "total": 2},
                        brief_effort={"files_read": 4, "questions": 1, "revisions": 2, "full": False},
                        merged="2026-11-29T22:30:00-07:00")
        check("the row joins merge, brief, attempt and feedback evidence", all(row.get(k) == v for k, v in expected.items()),
              row)
        check("Git stores the row and the original two-parent merge remains reachable",
              json.loads(git(root, "show", "HEAD:" + metrics.JOBS)) == row
              and len(git(root, "show", "-s", "--format=%P", row["merge"]).split()) == 2)
        check("recording uses the merge's parents after the branch has been deleted",
              not git(root, "branch", "--list", "codex/h401-fixture") and
              set(metrics.branch_diff(root, row["merge"])) == set(row["changed_files"]))
        write(root, metrics.JOBS, "")
        (root / ".git" / job.ATTEMPTS_FILE).unlink()
        with patch.object(sys, "argv", ["job_metrics.py", "backfill"]), chdir(root), redirect_stdout(StringIO()):
            rc = metrics.main()
        historic = metrics.json_lines(root / metrics.JOBS)
        check("backfill finds archived jobs from git and omits lost attempts and gate counts",
              rc == 0 and len(historic) == 1 and historic[0]["backfilled"] and historic[0]["regates"] is None
              and historic[0]["attempts"] is None and historic[0]["minutes_to_merge"] is None
              and historic[0]["touches_missed"] == row["touches_missed"], historic)
        write(root, metrics.JOBS, "")
        with ThreadPoolExecutor(max_workers=4) as pool:
            def record():
                with metrics.locked(root):
                    metrics.append_rows(root, [("H401", row["merge"], 1)])
            list(pool.map(lambda _: record(), range(8)))
        check("concurrent recorders append one whole line per job", len(metrics.json_lines(root / metrics.JOBS)) == 1)


with TemporaryDirectory(dir=SCRATCH) as temp:
    root = Path(temp)
    prepare(root)
    output = StringIO()
    with chdir(root), redirect_stdout(output), patch.object(metrics, "append_rows", side_effect=PermissionError("fixture denial")):
        integrate.main(["codex/h401-fixture", "--as", "tester", "--no-gate"])
        done = integrate.main(["--continue", "--as", "tester"])
    check("a failing recorder says why and the committed merge stands",
          done == 0 and "fixture denial" in output.getvalue()
          and len(git(root, "show", "-s", "--format=%P").split()) == 2
          and not git(root, "status", "--porcelain"), output.getvalue())


with TemporaryDirectory(dir=SCRATCH) as temp:
    root = Path(temp).resolve()
    repo(root)
    write(root, ".git/napkin-jobs.json", json.dumps(
        {"jobs": {"H401": {"state": "waiting", "agent": "codex", "branch": "codex/h401-fixture", "question_pending": True}},
         "events": [{"job": "H401", "kind": "answered", "at": 100},
                    {"job": "H401", "kind": "returned", "at": 101}]}))
    with patch.object(job, "record_journal"), patch.object(job, "record_usage"):
        answered = job.answer(root, "H401", "yes", now=102, out=lambda *_: None)
        returned = job.return_job(root, "H401", "try another case", now=103, out=lambda *_: None)
    state = job.read_state(job.state_path(root))
    entry = state["jobs"]["H401"]
    check("an answer and a return persist their counts, seeded from recent queue history",
          answered and returned and entry["question_count"] == entry["return_count"] == 2, entry)
    counts = metrics.attempt_stats("H401", [], {"jobs": state["jobs"]}, 104)
    check("the recorder still reads both counts after events age out",
          counts["returns"] == counts["questions"] == 2, counts)
    missing = metrics.attempt_stats("H999", [], {}, 104)
    check("a historical job with neither attempts nor queue events leaves its counts blank",
          all(missing[field] is None for field in ("attempts", "returns", "questions", "minutes_to_merge")), missing)


scores = metrics.score_touches(
    "Touches: viewport/tools/, worker/unused.py",
    {"viewport/tools/move.gd", "worker/serve.py", "worker/test_serve.py", "tests/reference/press.json", "docs/guide.md"})
check("Touches scoring distinguishes missed code, tests, fixtures and docs, and unused predictions",
      scores == {"touches_predicted": ["viewport/tools/", "worker/unused.py"], "touches_unused": ["worker/unused.py"],
                 "touches_missed": {"worker/serve.py": "code", "worker/test_serve.py": "test",
                                    "tests/reference/press.json": "fixture/reference", "docs/guide.md": "doc"},
                 "touches_recall": 0.5}, scores)


def sample(n):
    now = datetime(2026, 11, 1, tzinfo=timezone.utc)
    return [dict(job=f"H{j+1:03}", merged=(now + timedelta(hours=j)).isoformat(),
                 files=5 if j < 20 else 8, lines=15, parts=["worker", "viewport"] if j % 2 == 0 else ["worker"],
                 returns=0 if j < 20 else 1, departures=0, minutes_to_merge=j, touches_recall=0.8,
                 touches_missed={"worker/shared.py": "code"} if j in {1, 6, 8} else {},
                 changed_files=["worker/shared.py", "worker/weak.py"] if j in {1, 6, 8} else []) for j in range(n)]


def sample_feedback(root):
    write(root, job.FEEDBACK_FILE, "\n".join(
        f"### 2026-11-29 23:00 — {jid} (codex, test, first submit)\n"
        f"- **How was it?** worker/shared.py was missing from Touches.\n"
        f"- **Improvements?** worker/weak.py needs a fixture.\n"
        for jid in ("H002", "H007", "H009")))


with TemporaryDirectory(dir=SCRATCH) as temp:
    root = Path(temp)
    repo(root)
    sample_feedback(root)
    rows = sample(40)
    write(root, metrics.JOBS, "".join(json.dumps(row) + "\n" for row in rows))
    out = []
    metrics.card(root, metrics.json_lines(root / metrics.JOBS), out=out.append)
    check("the card compares medians, crossover rates, returns and Touches recall from fixed rows",
          {"  files touched (median): 8 vs 5", "  jobs crossing viewport + worker: 50% vs 50%",
           "  returns per job: 1 vs 0", "  minutes to merge (median): 29.5 vs 9.5",
           "  brief Touches recall (code files): 80% vs 80%"} <= set(out), out)
    margin = list(metrics.findings_from_rows(rows, .20))
    strict = list(metrics.findings_from_rows(rows, .80))
    check("relative worsening respects the margin, and any increase from zero counts",
          any("files touched" in item[1] for item in margin) and not any("files touched" in item[1] for item in strict)
          and any("returns per job" in item[1] for item in strict))

    settings = {"review_every": 10, "finding_margin": .20}
    metrics.findings(root, rows[:20], settings=settings)
    content = (root / metrics.FOLLOW_UPS).read_text()
    check("a file missed three times creates one finding with all evidence links and relevant quotes",
          content.count("Hidden coupling") == 1 and "missed in H002, H007, H009" in content
          and content.count("worker/shared.py was missing from Touches.") == 3
          and all(f"[[worker-feedback#2026-11-29 23:00 — {jid} (codex, test, first submit)|" in content
                  for jid in ("H002", "H007", "H009")), content)
    metrics.findings(root, rows[:20], settings=settings)
    check("repeating findings leaves the result byte-for-byte unchanged", (root / metrics.FOLLOW_UPS).read_text() == content)
    git(root, "add", metrics.FOLLOW_UPS)
    git(root, "commit", "-qm", "write findings")
    write(root, metrics.FOLLOW_UPS, "\n".join(line for line in content.splitlines() if "Hidden coupling" not in line) + "\n")
    git(root, "add", metrics.FOLLOW_UPS)
    git(root, "commit", "-qm", "dismiss finding")
    metrics.findings(root, rows[:20], settings=settings)
    check("a dismissed finding is not recreated after its line is removed",
          "Hidden coupling" not in (root / metrics.FOLLOW_UPS).read_text())

    scores = {"worker/weak.py": [4, 10], "worker/shared.py": [5, 10]}
    before = {"worker/weak.py": [4, 10], "worker/shared.py": [6, 10]}
    def matrix(name, values):
        write(root, name, json.dumps({"mutants": [
            {"id": f"{path}:{i}", "status": "killed" if i < kill else "survived"}
            for path, (kill, total) in values.items() for i in range(total)]}))
        return metrics.load_mutation(root / name)
    metrics.findings(root, rows[:20], settings=settings,
                     mutation=(matrix("current.json", scores), matrix("prior.json", before), "fixture run"))
    content = (root / metrics.FOLLOW_UPS).read_text()
    check("mutation evidence flags <50% and a 10 percentage point drop, linking jobs that changed each file",
          "below 50% in `worker/weak.py`: 40.0%" in content and "fell in `worker/shared.py`: 60.0% to 50.0%" in content
          and content.count("fixture run") == 2 and content.count("worker/weak.py needs a fixture.") >= 3, content)


for cadence in (10, 20):
    with TemporaryDirectory(dir=SCRATCH) as temp:
        root = Path(temp)
        repo(root)
        rows = sample(20)
        settings = {"review_every": cadence, "finding_margin": .20}
        for n in (9, 10, 19, 20):
            metrics.findings(root, rows[:n], added=[rows[n-1]], settings=settings)
            text = metrics.read(root / metrics.FOLLOW_UPS)
            boundary = 20 if n == 20 else 10 if n >= 10 and cadence == 10 else None
            ids = [line.split()[1] for line in text.splitlines() if line.startswith("- metrics-review-")]
            check(f"review cadence {cadence}, after merge {n}, has only the current review",
                  ids == ([f"metrics-review-H{boundary:03}"] if boundary else []), ids)


print(f"JOB METRICS TESTS: {sum(RESULTS)} passed, {len(RESULTS) - sum(RESULTS)} failed")
sys.exit(0 if all(RESULTS) else 1)

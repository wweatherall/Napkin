#!/usr/bin/env python3
"""tools/job.py digest_brief (H422): each listed feedback entry carries its two answers, cut to about 300
characters, and the read-back at merge still finds exactly the listed keys.
Summary line: JOB DIGEST TESTS: N passed, M failed."""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import job

RESULTS = []
VERBOSE = "-v" in sys.argv[1:] or "--verbose" in sys.argv[1:]


def check(name, ok, detail=""):
    RESULTS.append(bool(ok))
    if not ok or VERBOSE:
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else f": {detail}"))


long = "word " * 200
text = f"""# Worker feedback

### 2026-12-10 10:00 — H900 (claude, s1, first submit)
- **How was working on this job in our code base?** Smooth.
- **Any improvements you can think of?** {long}

### 2026-12-10 11:00 — H901 (codex, s2, resubmit)
- **How was the review round: were the return notes clear, and what would have avoided the return?** Clear.
- **Any improvements you can think of?** None.
"""
entries = job.parse_feedback_entries(text)
keys = [k for k, _ in entries]
brief = job.digest_brief("H999", keys, "2026-12-10", answers=dict(entries))
lines = brief.splitlines()
i = lines.index(job.FEEDBACK_KEY_PREFIX + keys[0])

check("the read-back finds exactly the listed keys", job.digest_keys(brief) == keys, job.digest_keys(brief))
check("the first answer sits indented under its key", lines[i + 1] == "  - **How was working on this job in our code base?** Smooth.",
      lines[i + 1:i + 3])
check("a long answer is cut to about 300 characters", lines[i + 2].startswith("  - **Any improvements")
      and len(lines[i + 2]) <= job.FEEDBACK_ANSWER_CHARS + 4 and lines[i + 2].endswith("…"), len(lines[i + 2]))
check("a resubmit's answers come too", "were the return notes clear" in brief and "None." in brief, brief)
check("without answers, only the keys are listed (as before)",
      job.digest_brief("H999", keys, "2026-12-10").count("- **") == 0)

repo = tempfile.mkdtemp(prefix="digest-closed-")
try:
    for cmd in (
        ["git", "init", "-q", "-b", "main"],
        ["git", "config", "user.email", "t@t"],
        ["git", "config", "user.name", "t"],
        ["git", "commit", "-q", "--allow-empty", "-m", "H900: own commit"],
        ["git", "commit", "-q", "--allow-empty", "-m", "H902: fix H900's gripe"],
    ):
        subprocess.run(cmd, cwd=repo, check=True)
    sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=repo, check=True,
                         capture_output=True, text=True).stdout.strip()
    closed_brief = job.digest_brief("H999", keys, "2026-12-10", answers=dict(entries), root=repo)
    check("a merged commit closing a feedback item is named beside its key and stripped by digest_keys",
          f"{keys[0]} (closed in {sha})" in closed_brief and job.digest_keys(closed_brief) == keys,
          (sha, closed_brief))
finally:
    shutil.rmtree(repo, ignore_errors=True)

passed = sum(RESULTS)
print(f"JOB DIGEST TESTS: {passed} passed, {len(RESULTS) - passed} failed")
sys.exit(0 if passed == len(RESULTS) else 1)

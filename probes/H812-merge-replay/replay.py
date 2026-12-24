#!/usr/bin/env python3
"""H812: what would today's selection have chosen for past batch merges?

For each gate in .git/napkin-gate-verdicts.jsonl that ran without a selection, takes the commit it gated and the
commit main stood at before it landed (main's reflog: "merge <gated commit>: Fast-forward"), and prints
what changed, what tools/test_scope.py select now chooses, the seconds it took, and whether every feature test that
failed there (first run or final) is among the chosen ones.
  python3 probes/H812-merge-replay/replay.py [how many]      from the code base's checkout; reads only
"""
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, "tools")
from test_scope import classify, is_tools_file, select_tests  # noqa: E402


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True).stdout


def feature_failures(row):
    """Test files of the feature suites that failed, first runs included ("[worker-both_changed] FAIL ...")."""
    found = {f for f in row.get("failed_files", []) if "/tests/quick/" not in f}
    for name in row.get("failed", []) + row.get("passed_on_rerun", []):
        suite = re.match(r"\[?(worker|tools|viewport)-([\w-]+?)(?:-\d+)?(?:\]|$)", name)
        if suite:
            found |= {p for p in (f"{suite[1]}/test_{suite[2]}.py", f"{suite[1]}/test_{suite[2]}.gd") if Path(p).is_file()}
    return sorted(found)


rows, seen = [], set()
common = git("rev-parse", "--git-common-dir").strip()
for line in open(Path(common) / "napkin-gate-verdicts.jsonl"):
    row = json.loads(line)
    if "line" in row and row.get("logs") not in seen:
        seen.add(row.get("logs"))
        rows.append(row)
landed = {}         # gated commit -> main before it
for line in open(Path(common) / "logs/refs/heads/main"):
    who, _, what = line.partition("\t")
    if what.startswith("merge ") and "Fast-forward" in what:
        landed[who.split()[1]] = who.split()[0]
dense = json.loads(Path("tests/dense_set.json").read_text())["files"]
total = len(git("ls-files", "worker/test_*.py", "tools/test_*.py", "viewport/test_*.gd").split())
picked = [r for r in rows if "no selection" in r["line"]]
for row in picked[-(int(sys.argv[1]) if len(sys.argv) > 1 else 10):]:
    head = row["head"]
    base = landed.get(head)
    if base is None:
        print(row["time"][5:16], head[:8], row["verdict"], "never landed: no base to compare with")
        continue
    changed = [f for f in git("diff", "--name-only", "--no-renames", "-z", base, head).split("\0") if f]
    sel = select_tests(".", changed)
    app = [f for f in changed if not is_tools_file(f)]
    failed = feature_failures(row)
    scenario = "worker/test_scenario.py" in sel["tests"]
    if not app: what = "tools only"
    elif sel["unmapped"]: what = "everything (unmapped: " + ", ".join(sel["unmapped"][:3]) + ")"
    else: what = f"{len(set(sel['tests']) | set(dense))} of {total} test files, scenario {'all models' if scenario else 'dense'}"
    missed = [f for f in failed if app and not sel["unmapped"] and f not in sel["tests"] and f not in dense and
              not (f == "worker/test_scenario.py")]
    print(f"{row['time'][5:16]} {base[:8]}..{head[:8]} {row['verdict']} {row['seconds']} s | {len(app)} app files: "
          f"{', '.join(Path(f).name for f in app[:6])}{' ...' if len(app) > 6 else ''} | {what} | deep {sel['deep']} | "
          f"feature failures: {failed or 'none'}{' MISSED ' + str(missed) if missed else ''}")

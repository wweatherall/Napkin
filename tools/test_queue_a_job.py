#!/usr/bin/env python3
"""Checks for tools/QUEUE_A_JOB.py (the parts that don't touch the log or git)."""
import importlib.util
import os
import sys

spec = importlib.util.spec_from_file_location("queue_a_job", os.path.join(os.path.dirname(__file__), "QUEUE_A_JOB.py"))
q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)

passed = fails = 0


def check(name, ok):
    global passed, fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += not ok
    passed += ok


check("reads the new ID from log.py's row", q.item_id("| T187 | Op contracts check... | Open |") == "T187")
check("no ID when log.py printed no row", q.item_id("refused: something") is None)
s = q.stub("T187", "Checks planes; and more", "the mutation run")
check("stub is headed with the ID and first clause", s.startswith("# T187: Checks planes (draft)"))
check("stub has the sections to fill in", all(h in s for h in ("## What changes", "## Examples", "## Checks")))
check("stub says what it's queued after", s.rstrip().endswith("Queued after the mutation run."))
check("stub without --after says nothing about it", "Queued after" not in q.stub("T1", "x", ""))
m = q.message("T187", "contract-kinds", ["Co-Authored-By: X <x@y>"])
check("commit says Architecture-Impact none", "Architecture-Impact: none - docs and work list only" in m)
check("commit subject names the job", m.startswith("T187: queue contract kinds, with its draft"))
check("trailers come last after a blank line", m.endswith("\n\nCo-Authored-By: X <x@y>\n"))
print(f"QUEUE A JOB TESTS: {passed} passed, {fails} failed")
sys.exit(1 if fails else 0)

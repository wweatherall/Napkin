#!/usr/bin/env python3
"""tools/README.md's `(--help)` marks stay true (H422): every tool so marked runs with `--help`, exits 0 and prints
something, within a few seconds. Summary line: README HELP TESTS: N passed, M failed."""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = 10
RESULTS = []
VERBOSE = "-v" in sys.argv[1:] or "--verbose" in sys.argv[1:]


def check(name, ok, detail=""):
    RESULTS.append(bool(ok))
    if not ok or VERBOSE:
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else f": {detail}"))


def marked(readme):
    """The tools a README line names first and marks `(--help)`."""
    out = []
    for line in readme.splitlines():
        m = re.match(r"- `([\w.]+\.py)`", line)
        if m and line.rstrip().endswith("(`--help`)"):
            out.append(m.group(1))
    return out


def run_help(tool, folder=HERE):
    try:
        r = subprocess.run([sys.executable, os.path.join(folder, tool), "--help"], capture_output=True, text=True,
                           timeout=TIMEOUT, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return None, "timed out"
    return r.returncode, (r.stdout + r.stderr).strip()


tools = marked(open(os.path.join(HERE, "README.md"), encoding="utf-8").read())
check("the README marks some tools (--help)", len(tools) > 5, tools)
for tool in tools:
    rc, said = run_help(tool)
    check(f"{tool} --help exits 0 and says something", rc == 0 and said, f"rc={rc} {said[-300:]}")

passed = sum(RESULTS)
print(f"README HELP TESTS: {passed} passed, {len(RESULTS) - passed} failed")
sys.exit(0 if passed == len(RESULTS) else 1)

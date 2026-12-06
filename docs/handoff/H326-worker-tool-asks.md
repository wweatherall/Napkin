### H326 — The tool fixes workers asked for in H322's digest

Author: Claude (integrator) | Date: 2026-12-06 | Status: open | For: medium

Item: T257

References: T257, H322 (the digest: docs/handoff-archive.md, its recommendations), P73 (mechanical consequences
need no question), C05 (can it just be a Python script?).

Reading path: H322's response in docs/handoff-archive.md; each tool named below.

Touches: tools/gate.sh, tools/RUN_THE_NIGHT_TESTS.sh, tools/mutate.py, tools/brief_touches.py,
tools/compare_suites.py, tools/job.py, tools/freecad_probe.py (new), tools/README.md, tools/test_test_scope.py.

Request:
1. gate.sh's verdict names the failing test file(s), not only the suite summary line (H321's triage then finds them).
2. RUN_THE_NIGHT_TESTS.sh: NIGHT_SKIP_MUTATION=1 skips the mutants, and NIGHT_RECORD=<path> writes the JSON line
   there instead of .git/napkin-night.jsonl (testing only, P02).
3. mutate.py: --modules on ordinary runs; --score journals resume instead of truncating; timeouts counted apart
   from kills in the summary.
4. tools/freecad_probe.py: run a probe script in freecadcmd with isolated -u/-s config, print the first Python
   traceback plainly; --gui opens FreeCAD, runs the script, saves activeView().saveImage to a path, and quits.
5. brief_touches.py adds tests/op_creations.json for op contract changes, viewport/model_files.gd for tools that
   keep per-model state, and tools/gate.sh when tools/test_scope.py's gate plan changes.
6. compare_suites.py: an option comparing fused geometry per component, for split/fuse suites.
7. The hopper wrote a new feedback digest job (H324, 14 entries) while H322's was done but not merged, so the two
   read much of the same feedback. Don't write a digest job while another is open, in progress or done.

Checks: tools/test_test_scope.py and the tools quick test; try 2 and 4 by hand and show their output.

Result line: one line per item: done, or why not.

Kind: tools

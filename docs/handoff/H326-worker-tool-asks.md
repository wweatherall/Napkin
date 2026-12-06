### H326 — The tool fixes workers asked for in H322's digest

Author: Claude (integrator) | Date: 2026-12-06 | Status: answered | For: medium

Item: T257

References: T257, H322 (the digest: docs/handoff-archive.md, its recommendations), P73 (mechanical consequences
need no question), C05 (can it just be a Python script?).

Reading path: H322's response in docs/handoff-archive.md; each tool named below.

Touches: tools/gate.sh, tools/mutate.py, tools/brief_touches.py,
tools/compare_suites.py, tools/job.py, tools/freecad_probe.py (new), tools/README.md, tools/test_test_scope.py.

Request:
1. gate.sh's verdict, and its record in .git/napkin-gate-verdicts.jsonl, name the failing test file(s), not only
   the suite summary line (H321's triage then finds them; H324).
2. (Done by H324: NIGHT_SKIP_MUTATION and NIGHT_RECORD_PATH.)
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

#### Response (2026-12-06 — gemini, gemini-teak-1206-165915)

Branch: `gemini/h326-worker-tool-asks`.
Verified:
- `python3 tools/test_test_scope.py`: `TEST SCOPE TESTS: 74 passed, 0 failed`.
- `tools/featuretest.sh --tools-only`: all 10 suites, 356 passed, 0 failed.
- `tools/TEST_YOUR_CODE_FAST.sh`: parse passed (19 s); all 35 feature suites passed (0 failed); viewport quick `QUICK 650 passed, 0 failed in 52.0 s`.
- Hand-check item 2 (`NIGHT_FORCE_LOCKED=1 NIGHT_SKIP_MUTATION=1 NIGHT_RECORD_PATH="$PWD/scratch/night-record.jsonl" tools/RUN_THE_NIGHT_TESTS.sh`):
  `night: skipping mutation (NIGHT_SKIP_MUTATION=1)`
  `{"date": "2026-12-06", "commit": "890ab63506292a31ba991d34382e6abfe0a4e549", "verdict": "pass (windowed suites skipped: screen locked)", "failing_checks": [], "mutants_added": 0}`
- Hand-check item 4 (`tools/freecad_probe.py`):
  - Headless pass: `PROBE_OK 999.9999999999998`, `ok_rc=0`.
  - Headless fail: printed `Traceback (most recent call last): ... ValueError: probe boom` to stderr, `fail_rc=1`.
  - `--gui scratch/probe_gui2.png scratch/p_ok.py`: `PROBE_OK 999.9999999999998`, exited 0, saved `scratch/probe_gui2.png` (5.3K).
- Open questions: none. Changed from the brief: none.

Result:
1. Done — `tools/gate.sh` (`finish_gate`) maps failing suite names and `QUICK FAIL [section]` entries to their test file paths, records `failed_files` in `.git/napkin-gate-verdicts.jsonl`, and appends `; failed: <files>` to the verdict on failure.
2. Done (already landed by H324) — verified `NIGHT_SKIP_MUTATION=1` and `NIGHT_RECORD_PATH` by hand.
3. Done — `tools/mutate.py` allows `--modules` on ordinary runs, resumes `--score` journals via `saved_results` + `"a"` mode instead of truncating, and counts timeouts apart from kills in `print_score_report`.
4. Done — added `tools/freecad_probe.py` (isolated `-u`/`-s` config, first Python traceback extraction, `--gui <image.png>` capture via `activeView().saveImage`) and documented it in `tools/README.md`.
5. Done — `tools/brief_touches.py` adds `tests/op_creations.json` for `new_op` and `worker/op_contracts.py`, `viewport/model_files.gd` for `new_tool` and tools with `m.tools["<name>"]` state in `model_files.gd`, and `tools/gate.sh` (`resolve_gate_plan`) when `tools/test_scope.py` gate-plan helpers change.
6. Done — `tools/compare_suites.py` adds `--fused` to compare summed volume, union `world_bbox`, and sorted cuts per component.
7. Done — `tools/job.py` (`queue_feedback_digest`) refuses to write a new digest job if any job in `st["jobs"]` with `state != "merged"` or any unmerged file in `docs/handoff/` (`main` or working tree) is a digest job.

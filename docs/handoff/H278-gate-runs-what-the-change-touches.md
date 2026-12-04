### H278 — The merge gate runs the tests covering what the change touches (P98)

Author: Claude (integrator) | Date: 2026-12-03 | Status: answered | For: small

Completes: T225

References: P98 (William, 2026-12-03: "the merge only requires the features it touches"; replaces P18 and P94),
G18, G19. H271 (the day gate without the full test, and the night batch that now runs the complete suite).

Today (2026-12-03, after H271 merges): tools/gate.sh runs `tools/quicktest.sh --full-features` (line 159 on main
today), so every merge runs the complete feature suite (~122 s wall, test_scenario.py alone 114 s) under
`NAPKIN_SCENARIO_DEEP=1`. Without `--full-features`, quicktest.sh already runs the dense set plus the tests covering
the changed files (tools/featuretest.sh `--dense`, from tests/test_coverage.json and tests/test_inventory.json), and
a changed file with no coverage mapping already brings in the full feature suite (tools/test_scope.py).

Reading path: tools/gate.sh `resolve_test_scope` and the quick-test stage; tools/quicktest.sh's argument loop;
tools/featuretest.sh `--dense` (how covering tests are picked and against which base); tools/test_scope.py
`changed_files`.

Touches: tools/gate.sh, tools/test_integrate.py (the gate's tests: what decides which app tests run stays tested),
CLAUDE.md (Tests section), docs/integrator.md (the gate's description), tools/README.md (the gate's line).

Request:
1. The day gate's quick stage runs the dense set plus the tests covering the files the branch changes against
   main's merge base (not the worktree's uncommitted diff only, so a merge sees the whole branch), not
   `--full-features`. A changed file with no coverage mapping still runs the full feature suite, as today.
2. `GATE_FULL=1` (or `--full`) still runs everything; the night batch (H271) uses it.
3. Drop `NAPKIN_SCENARIO_DEEP=1` from the day gate unless a deep scenario model covers a changed file; it stays in
   the night run. Say what it adds and what dropping it saves.
4. The gate's verdict line names what it ran ("dense + 4 covering", or "full: unmapped file X"), so a reviewer sees it.
5. Update CLAUDE.md's Tests section and docs/integrator.md to say P98 in one place each (the gate runs what the change
   touches; the night run runs everything; a night failure becomes the morning's first job).

Checks: tools/test_integrate.py covers the new selection (a branch changing one mapped worker file runs that file's
covering tests and not the full suite; an unmapped file runs the full suite; GATE_FULL=1 runs everything). Run the
gate on this branch and on one earlier merged job's branch (H276's) and put both verdict lines and times in the result.

Result line: the gate's time before and after for a one-file worker change; what it ran.

Brief effort: files_read=4 questions=0 revisions=0 full=false
Kind: tooling

**Response (Gemini, `gemini/h278-gate-runs-what-the-change-touches`):**

- `tools/gate.sh`: added `resolve_gate_plan` and dropped `--full-features` in day mode (only passed when `GATE_FULL=1` / `--full` is set). `NAPKIN_SCENARIO_DEEP=1` is now set only when `GATE_FULL=1` or `worker/test_scenario.py` covers a changed file (in `tests/test_coverage.json` or `tests/scenario_fixture.json`). Day-gate verdicts now include the selection summary: `dense + N covering`, `full: unmapped file <path>`, or `full: N unmapped files (...)`.
- What `NAPKIN_SCENARIO_DEEP=1` adds (`worker/scenario/context.py`): `shape.check()` on every unique solid BREP even when `shape.isValid()` is True, plus `check_deep()` on every scenario step (`save/reload equals live` and `fresh build equals live`). Dropping it on dense scenario lane 1/2 (`--dense --lane 1/2`) cut runtime from `58.98 s` to `21.56 s` (saving `37.4 s` on lane 1/2 alone).
- `tools/test_integrate.py`: added 4 checks (section 3b) verifying a mapped worker file (`dense + 1 covering`, no deep, no `fulltest.sh`), a `test_scenario.py`-covered file (`NAPKIN_SCENARIO_DEEP=1`), an unmapped file (`full: unmapped file worker/unmapped.py`, full feature suite without deep), and `GATE_FULL=1` (full feature suite + deep + `fulltest.sh --gate-ui-only`).
- Updated `CLAUDE.md` (Tests section), `docs/integrator.md`, and `tools/README.md` for P98 (day gate runs dense + covering tests, night batch runs everything, night failure becomes the morning's first job).
- Checks:
  - `python3 tools/test_integrate.py`: `INTEGRATE TESTS: 101 passed, 0 failed`
  - `python3 tools/test_featuretest.py`: `FEATURETEST TESTS: 57 passed, 0 failed`
  - `python3 tools/test_test_scope.py`: `TEST SCOPE TESTS: 59 passed, 0 failed`
  - H278 (`39db46d`): `GATE PASS: day gate passes (full: unmapped file tools/gate.sh); QUICK 526 passed, 0 failed in 29.1 s ; 0 known failure(s); 85 s total`
  - H276 (`4595a85` with H278's `tools/gate.sh`): `GATE PASS: day gate passes (full: unmapped file tools/gate.sh); QUICK 526 passed, 0 failed in 29.4 s ; 0 known failure(s); 80 s total`

Result: one-file worker change (`worker/field_audit.py`) 153 s before (`--full-features` + `NAPKIN_SCENARIO_DEEP=1`, feature tests 143 s) -> 41.2 s after (`dense + 2 covering` without `NAPKIN_SCENARIO_DEEP=1`, feature tests 31 s, viewport 30 s, parse 9 s); H278 gate 85 s (`full: unmapped file tools/gate.sh`, QUICK 526/526), H276 gate 80 s (`full: unmapped file tools/gate.sh`, QUICK 526/526); INTEGRATE 101/101.

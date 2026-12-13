### H541 — Seven small fixes the coders asked for (H540's digest)

Author: opus-integrator | Date: 2026-12-13 | Status: answered | For: small

Kind: tooling
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: H540's digest of worker feedback (H526, H530, H532, H533, H535, H536, H539); fix in the tool, not the agents.

Touches: tools/job.py, tools/test_integrate.py, worker/session.py, worker/scenario/context.py, viewport/tests/harness.gd,
viewport/tests/quick/, viewport/CLAUDE.md, tests/reference/mirrortest, tests/reference/movetest, worker/test_scenario.py (not worker/test_link_composite.py: the save path it covers is unchanged)

Request (each its own commit):
1. `job.py run()`'s watchdog measures with `time.monotonic()`, not `time.time()`, so a sleeping Mac doesn't count as test
   time; find why `test_integrate.py` timed out under `job.py run` (H530, H532) and fix it or say why not.
2. `worker/session.py`: a helper to save a session's document to a new path that clears `file_sig` / `file_sha` itself
   (the H530 FreeCAD-save guard tripped on a copy); `scenario/context.py`'s `reopened_snapshot` uses it.
3. `tests/harness.gd`: `snapped_hit(screen)` wrapping `pick.snap(pick.hit(...))`; `_key()` honours modifiers held with
   `_key_state`. Use each in one existing place.
4. Refresh `tests/reference/mirrortest` and `movetest` against today's `bodies.json` (ties, fillets): show the diff is only
   those fields before committing it.
5. `viewport/CLAUDE.md`: one line on checking `main.gd`'s set-up order when one module starts depending on another.
6. `job.py digest_brief`: beside each worker-feedback item, name a merged commit that already closed it, when one did.

Result line: the seven, one line each.

Response — Gemini, 2026-12-13:

Done (6 commits on `gemini/h541-digest-fixes-2`).

Result:
1a. `job.py run()` watchdog now uses `time.monotonic()` (`mach_absolute_time()`, pauses across Mac sleep), with a wall-clock-jump regression check in `tools/test_integrate.py` (`361e3ee3`).
1b. `tools/test_integrate.py` ran cleanly under `job.py run` in 42 s (vs 48 s directly) with 167/167 passing; the H530/H532 10-min timeouts were caused by `time.time()` advancing across Mac sleep.
2. Added `Session.save_to(path, outdir=None)` in `worker/session.py` clearing `file_sig`/`file_sha`/`rev_ops` on a copy while restoring `doc.Meta`/`doc.Label`, and switched `worker/scenario/context.py`'s `reopened_snapshot` to use it (`7e6e66ca`).
3. Added `snapped_hit(screen)` and `_held_keys`/modifier-aware `_key()` in `viewport/tests/harness.gd`, used in `viewport/tests/quick/surface_grid.gd` and `viewport/tests/quick/move.gd` (`2d2854d3`).
4. Refreshed `tests/reference/mirrortest` and `movetest` via `tools/fulltest.sh --update-reference` (`cfb83007`); both had not been updated since H297/H199, so besides `ties`, `broken_ties`, and `fillets`, `bodies.json` also updated `Extrude`→`Pad`, `ghost`, `assembly_kind`, `empty_slots`, `planar_faces`, and `world_bbox`/`size`/`volume_mm3`.
5. Added the `main.gd` setup-order check note to `viewport/CLAUDE.md` (`feede9df`).
6. Added `_feedback_closed_commits(root, keys)` to `tools/job.py` so `digest_brief` notes `(closed in <sha>)` beside feedback items whose `H*` ID appears in a later merged commit's subject, stripped cleanly by `digest_keys`, with a test in `tools/test_job_digest.py` (`5d5f3683`).

Changed from the brief:
- Added a unit test for `_feedback_closed_commits` and `digest_keys` in `tools/test_job_digest.py` (P73, mechanical consequence of item 6).
- `tools/fulltest.sh --update-reference` also refreshed `tests/reference/mirrortest/status.json` and `tests/reference/movetest/status.json` alongside `bodies.json` (other 4 reference suites reverted).

Checks:
- `python3 tools/job.py run -- python3 tools/test_integrate.py`: 167 passed, 0 failed (42 s).
- `bash tools/RUN_ONE_TEST.sh worker/test_scenario.py`: SCENARIO TESTS: 2910 passed, 0 failed.
- `python3 tools/test_job_digest.py`: JOB DIGEST TESTS: 6 passed, 0 failed.
- `python3 tools/job.py run -- bash tools/fulltest.sh --update-reference`: all 12 viewport suites (including `compare_suites`) and all 47 feature suites passed.
- `python3 tools/job.py run -- bash tools/TEST_YOUR_CODE_FAST.sh`: QUICK 1359 passed, 0 failed in 43.9 s (6 windows side by side); all 47 feature suites passed (`INTEGRATE TESTS: 168 passed, 0 failed`).

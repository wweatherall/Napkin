### H541 — Seven small fixes the coders asked for (H540's digest)

Author: opus-integrator | Date: 2026-12-13 | Status: open | For: small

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

### H244 — T194: one composite test for the worker link and saving

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: either

References: T194 (draft: docs/proposals/T194-composite-link-and-saving.md), T193's rules
(docs/proposals/T193-score-a-composite.md, "Rules for the composite jobs"), W13, H172.

Reading path: the drafts; worker/test_serve.py, worker/test_model_units.py, worker/test_outside_save.py,
worker/test_length_protocol.py (whole: you're distilling them); worker/serve.py's timers and file watch.

Touches: worker/test_link_composite.py (new), and worker/serve.py or worker/session.py only to make a timer's
interval settable for tests (documented, defaults unchanged).

Request: the draft. Old files stay (T193's rules). A shortened timer is a setting, never a race.

FreeCAD first: not a FreeCAD feature; skip.

Checks: kept N of M against the four files' targets, with the lost list; the composite's clean time; the
behaviours list.

What can fail: the worker doesn't start or a port is taken (a named check failure, as test_serve does today);
a file-watch event arrives late under load (wait on the event with a timeout, never a fixed sleep).

Response: Added `worker/test_link_composite.py` (112 named checks) distilling `worker/test_serve.py` (34 checks),
`worker/test_length_protocol.py` (3 checks), `worker/test_model_units.py` (22 checks), and
`worker/test_outside_save.py` (53 checks) into one scripted session.
- **Settable timers in `worker/serve.py` (defaults unchanged at 0.25 s):** `SERVE_IDLE_SAVE_S` and `SERVE_WATCH_S`
  (with `select.select` using `min(IDLE_SAVE_S, WATCH_S)`), documented in `serve.py`.
- **Waits replaced:** `SERVE_WATCH_S=0.02` shortens the 2-look outside-save settle from 0.5 s to 0.04 s while still
  waiting on `outside_save` events with a 10 s timeout (`wait_outside`); `SERVE_IDLE_SAVE_S=0.02` shortens autosave
  quiet from 0.25 s to 0.02 s so negative timer checks sleep 0.08 s (4x `IDLE_SAVE_S`, down from 1.0 s), negative
  outside-save checks wait 0.15 s (7.5x `WATCH_S`, down from 1.0 s), and the held-deleted check sleeps 0.05 s
  (>2x `IDLE_SAVE_S`, down from 0.5 s); `SERVE_IDLE_EXIT=0.2` shortens idle-exit from 2 s to 0.2 s.
- **Startup & fixture reuse:** one persistent `freecad_helper.py` starts in parallel with Worker 1; `m_cold`
  is copied from `m_live` after the 52 saves instead of repeating 52 sync+flushes; `replay.py` one-off runs in
  parallel with the `SERVE_STATUS_FILE=1` worker.
- **Clean time:** `8.01 s` standalone (vs ~40 s for the four files combined; median `8.151 s` across 666 mutation runs).
- **Mutation score (`targets-h244-link.json`, 1,380 targets):** kept **666 of 666** active targets (**0 lost**):
  `worker/assembly.py` 3/3, `worker/common.py` 23/23, `worker/export.py` 88/88, `worker/length_input.py` 40/40,
  `worker/materials.py` 7/7, `worker/plane_fit.py` 31/31, `worker/session.py` 474/474. 714 targets were skipped as
  stale (digest mismatch against `results.jsonl`: `worker/serve.py` 311 from this job's timer-override edit, plus
  `worker/model.py` 186, `worker/op_contracts.py` 142, `worker/push.py` 55, `worker/paint.py` 16,
  `worker/visibility.py` 4 from prior `main` commits).
- **Behaviours covered (112 checks):** socket buffered-event ordering, `SERVE_PORT_FILE`, multi-window `hello`/protocol
  version/`seq` echo/unknown `replay`, per-window `open`/`sync`/`already_open`/`focus`/refused `sync`/`bye`,
  `read_only` `save_failed` + non-retrying timer + `flush` retry, `unreadable`/`missing`/`Window.drop`/`Worker.kill`+`restart`,
  `SERVE_IDLE_EXIT`, `drawing` one-shot export + `read_only` retry, `SERVE_STATUS_FILE=1` + `oplog.name` default + one-off
  `replay.py` `status.json`, `length` protocol + P21 round-trip, `set_units` + rebuild past 20 undo steps + floor-copy
  rebuild + undo + pre-T66/corrupt `NapkinUnits` + outside-save reload/`keep_mine` units, and all outside-save cases
  (quiet reload, `SIGSTOP`+pending sync held, `keep_mine` aside copy, `flush` while held, older-rev external open/reload,
  undo before reload, rejected-op reload, unreadable/corrupt-XML/deleted/export-blocked reloads, 52-save `NapkinOps` Meta +
  XML escaping + fallbacks + `Session` Meta save rollback + property-only closed edit).

Result: `TEST_YOUR_CODE_FAST.sh` passed (`parse` 6 s, `QUICK` 525/525 in 41.3 s, all 62 feature suites passed including
`LINK COMPOSITE TESTS: 112 passed, 0 failed`); standalone `worker/test_link_composite.py` 8.01 s; `mutate.py --score`
kept 666 of 666 active targets (714 stale skipped, 0 lost).

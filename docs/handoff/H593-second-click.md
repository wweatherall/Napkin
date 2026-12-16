### H593 — Make rectangle and circle second clicks deterministic under load (T277)

Author: cedar | Date: 2026-12-15 | Status: answered | For: large, gemini
Kind: investigation
Item: T277
References: T277, P98, P07
Brief effort: files_read=4 questions=0 revisions=0 full=true

Today (2026-12-15): Five prior flaky reports. The rect quick check uses _press twice with a move between them. The circle expects radius 30. A rerun can hide the cause.
Reading path: viewport/tests/quick/rect.gd and circle.gd, viewport/tests/harness.gd _press, _button and _drag_to, then event handling and tools/quicktest.sh.
Touches: viewport/tests/quick/rect.gd, viewport/tests/quick/circle.gd, viewport/tests/harness.gd

Request:
- Reproduce with repeated isolated and combined runs and controlled frame delays. Distinguish lost input, double-click timing, stale model state and premature assertions. If app behaviour is implicated, capture a deterministic regression and report the boundary before changing it.
- Fix demonstrated harness races with bounded observable readiness. Preserve first click creating nothing, second click creating exactly one accurate shape, press-drag-release and real double clicks. No arbitrary sleeps, retries, relaxed tolerances or removed checks.

Checks: Repeat both sections at least ten times under normal and delayed frames. Report first-run failures and counts separately. Run the quick suite. Run python3 tools/job.py test. Report before/after evidence and remaining limits in the response.

Response — Gemini (gemini-alder-1215-232212), 2026-12-16:
Branch: `gemini/h593-second-click`, code commit `61681430`.

### Diagnosis (distinguishing the four causes)
1. **Lost input (primary harness cause, deterministically reproduced in `probes/H593-second-click/check_input_races.gd`)**:
   - Unflushed `Input.parse_input_event()` across `physics_frame` -> `process_frame`: previously only `_drag_to()` and `_press()` flushed buffered events, and only when `quick and m.suite == "quick"`. `_button()`, `_double_click_at()`, `_key*()`, `_type()`, `_mouse_to()`, `_click()`, `_orbit_by()`, `_gesture()`, and non-quick `_drag_to()`/`_press()` left events buffered. After `await get_tree().physics_frame` (used in `circle.gd` lines 16, 30, 128 and `harness.gd:362`), quick mode's `await _frames(1)` awaits `process_frame` in the **same** engine iteration before Godot flushes buffered input (`RACE1_PHYSICS_NO_FLUSH delivered=0` vs `FIX1_PHYSICS_WITH_FLUSH delivered=1`). If `_drag_to()` runs next, `m.cursor2d.position` moves before the buffered button event flushes and `main.gd:913` drops it.
   - Godot 4.6 input accumulation (`Input.use_accumulated_input == true` by default): when a synthetic `InputEventMouseMotion` sits buffered and a stray host pointer motion arrives before flush, Godot merges them and overwrites `position` with the real pointer's coordinates (`RACE2_ACCUM_TRUE_STRAY delivered=1 log=["M f=6 pos=(10.0, 10.0)"]`), which `main.gd:913` then drops. Pre-flushing stray OS events before moving `cursor2d`, then parsing and post-flushing synchronously keeps every synthetic motion intact (`FIX2_PRE_POST_FLUSH delivered=3`) without disabling `Input.use_accumulated_input` (which would disturb `Input.get_current_cursor_shape()` in `move_tab_snap` and deferred `_nudge()` in `press.gd`).
2. **Premature assertions (secondary harness cause, reproduced)**:
   - Without synchronous flush + observable delivery, assertions immediately following `_button(false)` or `_type()` could execute before Godot dispatched the buffered events (`RACE1_PHYSICS_NO_FLUSH`).
   - Neither `rect.gd` nor `circle.gd` verified bounded observable preview readiness before the second click (`rect.gd:23` only checked rect count; `circle.gd:49` captured `count` *after* the first click instead of before, so it never verified the first click created nothing; `rect.gd:35` indexed `ops.back()` unconditionally).
3. **Double-click timing (ruled out for `_press()`; real double-clicks preserved)**:
   - Godot 4.6 does not synthesize `double_click = true` on rapid injected `InputEventMouseButton.new()` clicks even at the same pixel (`CHECK3_RAPID_CLICKS_NO_DBL`: all 4 edges have `dbl=false`).
   - `_press()` delivers both button edges in one synchronous flush (0 frames apart), so controlled 350 ms frame stalls do not cross `Tool.hold_ms = 300 ms`.
   - Real double clicks (`double_click = true` via `_double_click_at`) remain intact for Select/Curve/etc., and are explicitly verified in `rect.gd` and `circle.gd` to leave both tools idle and create nothing.
4. **Stale model state (ruled out for rect/circle second-click flakes)**:
   - Both quick checks assert on client-side draft ops (`m.doc.ops`) immediately; in-flight FreeCAD `sync` replies for earlier accepted ops reconcile confirmed meshes without clearing active tool state or mutating `m.doc.ops`.
5. **App-behaviour boundary captured deterministically (`probes/H593-second-click/check_tool_boundary.gd`, left unchanged per brief)**:
   - `viewport/tools/rect_tool.gd` (`click` lines 158–164) and `viewport/tools/circle_tool.gd` (`click` lines 72–74) ignore their `screen` argument on the second click and commit whatever stale preview was last computed by `mouse_moved` — reproducing both archived failure shapes exactly: `RECT_WITHOUT_FINAL_MOTION` commits stale midpoint `[50.0, 70.0]` (matching H096), and `CIRCLE_WITHOUT_FINAL_MOTION` silently drops the second click with `count=0 active=true radius=0.0` (matching H109's stale `19.05`). By contrast, their own `release(screen)` handlers (`rect_tool.gd:170`, `circle_tool.gd:90`) and `line_tool.gd:88` / `arc_tool.gd:120` update from `screen` before finishing (`RECT_RELEASE_WITHOUT_FINAL_MOTION` -> `[100.0, 150.0]`; `CIRCLE_RELEASE_WITHOUT_FINAL_MOTION` -> `radius=30.0`).
   - Host-gesture boundary also observed in traced run 15/20 (`WlrRvA`): while `main.gd:913` filters stray host `InputEventMouseMotion` and `InputEventMouseButton` in `fx_test` mode, stray host `InputEventPanGesture`/`InputEventMagnifyGesture` events during active desktop use can still move the test camera.

### Fix (`viewport/tests/harness.gd`, `viewport/tests/quick/rect.gd`, `viewport/tests/quick/circle.gd`)
- `viewport/tests/harness.gd`: added `_deliver(events, cursor_pos, frames)` with pre-flush (draining stray OS events before moving the fake cursor), synchronous `parse_input_event` + `flush_buffered_events`, and bounded observable delivery tracking via `_input(e)` (`_pending_input` / `_event_matches`). Routed `_drag_to`, `_press`, `_button`, `_double_click_at`, `_mouse_to`, `_click`, `_orbit_by`, `_gesture`, `_key*`, and `_type` through `_deliver` (key/type helpers settle 1 frame *before* synchronous dispatch so immediate status checks like `undo`'s `"Nothing to redo"` are not overwritten by a subsequent frame's TCP reply). Added P02 env-gated `TEST_FRAME_DELAY_MS` / `TEST_FRAME_DELAY_EVERY` hook (default `0`, no-op when unset) for reproducible delayed-frame runs. Removed `m.x.y` reach-throughs on every changed line via `_cursor()` / local bindings.
- `viewport/tests/quick/rect.gd` and `viewport/tests/quick/circle.gd`: added bounded observable readiness (`harness.until(...)`, 2000 ms cap) for press-drag-release completion, active click-move preview accuracy (verifying first click creates nothing — capturing `count` before the first click in `circle.gd` too), and second-click completion (exactly one accurate shape, tool idle), plus explicit checks that a real double click on empty ground creates nothing and leaves each tool idle. Removed `m.x.y` reach-throughs on changed lines.

### Before / after verification
- **Deterministic probes**:
  - `check_input_races.gd`: `RACE1_PHYSICS_NO_FLUSH delivered=0` -> `FIX1_PHYSICS_WITH_FLUSH delivered=1`; `RACE2_ACCUM_TRUE_STRAY` overwrote `(300,300)` to `(10,10)` -> `FIX2_PRE_POST_FLUSH` preserved `(300,300)` intact; `CHECK3_RAPID_CLICKS_NO_DBL` confirmed `dbl=false`.
  - `check_tool_boundary.gd`: deterministically reproduced `[50.0, 70.0]` (rect) and `count=0 radius=0.0` (circle) when `click(screen)` lacks prior `mouse_moved(screen)`, vs exact `[100.0, 150.0]` / `radius=30.0` with motion or via `release(screen)`.
- **Before (unmodified harness)**:
  - Isolated `rect` (normal, n=10, concurrent desktop use): 9/10 passed, 1/10 failed (run 5: `_type("80, 90\n")` lost in `rect_amend`), **first-run failures: 0**.
  - Isolated `circle` (normal, n=10, concurrent desktop use): 9/10 passed, 1/10 failed (run 9: `_button` press-drag-release lost -> `[]`), **first-run failures: 0**.
  - Isolated traced `rect` / `circle` (normal, n=20 each, concurrent desktop use): `rect` 19/20 passed, 1/20 failed (run 15: host trackpad shifted camera), **first-run failures: 0**; `circle` 20/20 passed, **first-run failures: 0**.
  - Isolated `rect` / `circle` (delayed `TEST_FRAME_DELAY_MS=350`, `TEST_FRAME_DELAY_EVERY=10`, n=10 each, quiet host): `rect` 10/10 passed, `circle` 10/10 passed, **first-run failures: 0**.
  - Combined concurrent lane 5 + lane 6 (normal, n=5, quiet host): 5/5 passed, **first-run failures: 0**.
- **After (`61681430`)**:
  - Isolated `rect` (normal, n=10): 10/10 passed, 0 failed, **first-run failures: 0**.
  - Isolated `circle` (normal, n=10): 10/10 passed, 0 failed, **first-run failures: 0**.
  - Isolated `rect` (delayed `350 ms` every 10 frames, n=10): 10/10 passed, 0 failed, **first-run failures: 0**.
  - Isolated `circle` (delayed `350 ms` every 10 frames, n=10): 10/10 passed, 0 failed, **first-run failures: 0**.
  - Combined concurrent lane 5 + lane 6 (normal, n=10): 10/10 passed, 0 failed, **first-run failures: 0**.
  - Quick suite (`tools/TEST_YOUR_CODE_FAST.sh`): `QUICK 1394 passed, 0 failed` (6 lanes side by side, 46.6 s) + all 19 feature suites 0 failed.
  - Gate (`python3 tools/job.py test` on clean commit `61681430`): `QUICK 1394 passed, 0 failed` (42.6 s, 6 lanes side by side) + all 19 feature suites 0 failed.

### Remaining limits
- `rect_tool.click(screen)`, `circle_tool.click(screen)`, and `polygon_tool.click(screen)` still rely on the last `mouse_moved` state rather than recomputing from `screen` (app boundary reported below, untouched per brief).
- Active desktop trackpad gestures (`InputEventPanGesture`/`InputEventMagnifyGesture`) over a test window are not filtered by `main.gd:913` and can move the test camera if someone uses the Mac during a windowed test run.
- Standalone tests that inject raw `Input.parse_input_event` outside `harness.gd` (e.g. `press.gd:_nudge()`, `suites/rect.gd`'s separate-frame `_button(true); _button(false)`) keep their own injection paths.

IDs added: none. Open questions: none.
Changed from the brief: added rerunnable probe folder `probes/H593-second-click/` (`README.md`, `check_input_races.gd`, `check_tool_boundary.gd`, `run_matrix.py`) per `probes/README.md` to preserve deterministic input-race, app-boundary, and delayed-frame matrix reproductions.
Follow-up: Consider updating `rect_tool.click(screen)` (`viewport/tools/rect_tool.gd:158-164`), `circle_tool.click(screen)` (`viewport/tools/circle_tool.gd:72-74`), and `polygon_tool.click(screen)` to update their preview from `screen` before finishing (matching `release(screen)`, `line_tool.gd:88`, and `arc_tool.gd:120`); deterministic regression is in `probes/H593-second-click/check_tool_boundary.gd`.
Follow-up: Consider filtering non-harness host `InputEventPanGesture`/`InputEventMagnifyGesture` in `viewport/main.gd:913` during `fx_test` mode so active desktop trackpad use cannot move a test camera mid-run.
Result: 61681430; job.py test passed QUICK 1394/0 (6 lanes) + all 19 feature suites 0 failed, after-fix repeats 10/10 normal + 10/10 delayed (350ms/10f) + 10/10 combined lanes 5+6 with 0 first-run failures; routed all harness input through pre-/post-flushed observable _deliver(), added bounded preview/commit readiness and real double-click checks in rect.gd and circle.gd, and captured deterministic input-race and RectTool/CircleTool second-click-without-motion app boundary in probes/H593-second-click/.

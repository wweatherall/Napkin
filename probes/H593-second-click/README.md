# H593 — Second-click determinism and input-delivery probe (T277)

Measures and distinguishes the four candidate causes of flaky second clicks in `viewport/tests/quick/rect.gd` and `viewport/tests/quick/circle.gd` (lost input, double-click timing, stale model state, premature assertions), plus the `rect_tool` / `circle_tool` click-without-motion app boundary. Findings are in H593's Response and Result.

## Scripts

1. `check_input_races.gd` — deterministic Godot 4.6 input-delivery probe (windowed, no focus):
   - `RACE1_PHYSICS_NO_FLUSH` / `FIX1_PHYSICS_WITH_FLUSH`: proves an unflushed `Input.parse_input_event()` after `physics_frame` is still undelivered (`delivered=0`) after `await process_frame` (same engine frame), and fixed by synchronous `Input.flush_buffered_events()`.
   - `RACE2_ACCUM_TRUE_STRAY` / `FIX2_PRE_POST_FLUSH`: proves Godot's default `Input.use_accumulated_input = true` merges a stray OS `InputEventMouseMotion` into a buffered synthetic motion, overwriting its position (so `main.gd` drops it), and pre-/post-flushing around each synthetic event keeps the synthetic coordinates intact without disturbing `Input.get_current_cursor_shape()`.
   - `CHECK3_RAPID_CLICKS_NO_DBL`: proves rapid back-to-back injected clicks at the same pixel do not synthesize `double_click = true`.
2. `check_tool_boundary.gd` — deterministic headless regression for `RectTool` and `CircleTool`:
   - Reproduces both archived failure shapes when `click(screen)` arrives without a preceding `mouse_moved(screen)` (`RECT_WITHOUT_FINAL_MOTION` commits stale `[50.0, 70.0]`; `CIRCLE_WITHOUT_FINAL_MOTION` ignores the click with `radius=0.0`), contrasting with `release(screen)` which already updates from `screen`.
   - Verifies first click creates nothing, press-drag-release commits accurately, and `double_click` is a no-op on both tools.
3. `run_matrix.py` — repeated isolated (`normal` and `delayed` via `TEST_FRAME_DELAY_MS` / `TEST_FRAME_DELAY_EVERY`) and `combined` (concurrent lanes 5 & 6) runner that reports first-run failures and counts separately.

## How to rerun

```bash
# Deterministic Godot 4.6 input-race probe
/Applications/Godot.app/Contents/MacOS/Godot --audio-driver Dummy --position 1000,600 --resolution 400x300 --script probes/H593-second-click/check_input_races.gd

# Deterministic RectTool / CircleTool app-boundary regression (headless)
/Applications/Godot.app/Contents/MacOS/Godot --headless --path viewport --script ../probes/H593-second-click/check_tool_boundary.gd

# 10x isolated normal runs
python3 tools/job.py run -- python3 probes/H593-second-click/run_matrix.py normal 10

# 10x isolated delayed-frame runs (350 ms stall every 10 frames, crossing Tool.hold_ms=300)
python3 tools/job.py run -- python3 probes/H593-second-click/run_matrix.py delayed 10 350 10

# 10x combined lane 5 + lane 6 concurrent runs
python3 tools/job.py run -- python3 probes/H593-second-click/run_matrix.py combined 10
```

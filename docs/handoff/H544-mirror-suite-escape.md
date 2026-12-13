### H544 — Mirror suite: Escape twice after a typed value (T349)

Author: Claude (integrator) | Date: 2026-12-13 | Status: answered | For: small

Item: T349
Completes: T349
Kind: test fix
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: T319 (H395) keeps the last typed distance highlighted in the measure box after a move, and one Escape now
clears that kept value first. `viewport/tests/suites/mirror.gd` still presses Escape once after a typed value to leave
a group (after M2, M3 and at the end), so the gesture goes stale and mirrortest records 8 ops, not 10 (H504). H541 had
refreshed mirrortest with this in it (every board shifted 100 mm); that refresh is reverted (1b7b2c2a).

Touches: viewport/tests/suites/mirror.gd, tests/reference/mirrortest

Request:
1. Keep T319's behaviour. In `mirror.gd`, press Escape twice where a typed value is still in the box before the Escape
   meant to leave a group (a comment on the first saying it clears the kept distance, T319).
2. Run the Mirror suite (`tools/fulltest.sh`, mirrortest): 10 ops, boards where the reference has them
   (b3 x 720, b4 690, b5 -110, b6 -80, b1 -120, b2 -150). Then refresh `tests/reference/mirrortest` and show its diff
   changes only fields that moved on main since H297 (ties, fillets, Extrude→Pad and the like), never a position or
   size; if one changes, stop and say which.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`; mirrortest matches its refreshed reference.

Response —
1. Kept T319's behaviour. In `viewport/tests/suites/mirror.gd`, added a preceding `KEY_ESCAPE` with `# clear the kept distance (T319)` before the group-leaving `KEY_ESCAPE` after `M2_edit_original`, `M3_edit_copy`, and `M5d_flipped_moved`.
2. Ran `tools/fulltest.sh`: `mirrortest` recorded 10 ops and all 6 boards matched the reference positions (`b3` x 720, `b4` 690, `b5` -110, `b6` -80, `b1` -120, `b2` -150), `world_bbox`, `size`, `volume_mm3`, `stock_frame.origin`, and `stock_frame.sizes`. Refreshed `tests/reference/mirrortest/bodies.json` and `status.json`: the diff only adds `broken_ties`, `fillets`, `ghost`, `ties`, updates `stock_frame.extrusion` (`Extrude`→`Pad`, `Extrude001`→`Pad001`), and updates IDs/timings/`-0.0` normal signs—zero position or size changes. `compare_suites.py` reports `mirrortest same | 6 boards, 10 ops`.

Result:
`tools/TEST_YOUR_CODE_FAST.sh` passed (`QUICK 1359 passed, 0 failed in 41.4 s`, all 47 feature suites passed). `mirrortest` matches its refreshed reference (`6 boards, 10 ops`). Committed on `gemini/h544-mirror-suite-escape` (`95192b5c`).

Resolution:

### H544 — Mirror suite: Escape twice after a typed value (T349)

Author: Claude (integrator) | Date: 2026-12-13 | Status: open | For: small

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

Resolution:

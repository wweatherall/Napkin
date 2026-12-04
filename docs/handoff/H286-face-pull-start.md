### H286 — A board pulled from a face starts at that face's corner nearest its component's origin (A48)

Author: Claude (integrator) | Date: 2026-12-03 | Status: queued (after H274) | For: medium

Completes: T231

References: A48 (Tentative, William, 2026-12-03: "From an existing board, my first thought is relative to that face
given that it will be part of that component; if it decomposes then from a corner nearest the origin"), A47, H273
(which placed a face pull at the face's lowest corner in its own axes, and asked).

Today (2026-12-03, after H273 and H274): worker/push.py `_board_pose` places a board pulled from a face at the
face's lowest corner in the face's own axes, in world terms, whatever board the face belongs to. A47: whatever holds
an object holds its position.

Reading path: worker/push.py `_board_pose`, `_new_board_op`, `_resolve_push_target` (where the face's board is
known); worker/move.py `op_make_unique`, `op_detach`, `op_make_component` (what "separated from the component"
means in the code); worker/scenario/85_board_pose.py (H273's pose checks).

Touches: worker/push.py (`_board_pose` only), worker/move.py (`op_make_unique`, `op_detach` only),
worker/scenario/85_board_pose.py.

Request:
1. First say what happens today when a board is pulled from another board's face: does it join that board's
   component (A48 assumes it does)? If it doesn't, stop and ask the integrator before changing anything (`job.py wait
   --scope`): A48 rests on it.
2. A board pulled from a face of a board in a component: its start is the face's corner nearest the component's own
   origin, measured in the component's frame (so copies of the component agree).
3. When that board is separated from the component (make unique, detach, or whatever step 1 finds), its start moves to
   its corner nearest the model's origin; the board doesn't move in the world.
4. A face pull from a board in no component keeps H273's rule. Say whether that case exists after step 1.

Checks: extend worker/scenario/85_board_pose.py: a face pull on a component board starts at the face's corner nearest
the component's origin; after separating it, at its corner nearest the model's origin; world boxes unchanged
throughout. `tools/TEST_YOUR_CODE_FAST.sh` passes.

Result line: what step 1 found; the start before and after separating, for one example.

Brief effort: files_read=3 questions=1 revisions=0 full=false
Kind: feature

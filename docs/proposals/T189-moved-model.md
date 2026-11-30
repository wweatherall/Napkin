# T189: the same model, moved, gives the same answers (draft)

From docs/proposals/dense-tests.md, "New dense tests" 1. William, 2026-11-30: "You can make this a job now, as
well as tests 1 through 3."

## Why
One model gives 4-6 complete answers to compare, with no per-check code: the transform is the check. It aims at
the errors LLMs make that a hand-written expected value misses: a swapped axis, a flipped sign, a dropped
transform, an x where a y belongs, a normal treated as a point.

## What changes
1. **Kinds for vectors.** tests/op_contracts.json gives every `[number, number, number]` field a kind that says
   how it moves: `Point` (moves and turns) or `Direction` (turns only), and every `[number, number]` field one
   that says it's plane-local (doesn't move with the model; the plane carries it). T185's Plane, FaceRef and
   Target already say what's inside them. test_op_contracts.py checks every vector field has one of these kinds.
2. **`transform_ops(ops, T)`** in worker/scenario/ (a helper module, e.g. scenario/moved.py): moves every op
   field by its contract kind, for T a translation, a 90 degree turn about x, y or z, or a mirror. Generic: a new
   op type needs no new code, only its contract.
3. **A scenario model `99_moved.py`** (no `requires`): builds a varied piece (boards on faces, a push/pull, a
   hole, an arc or circle, an assembly row, a fit, a mirror move), then builds the transformed op list in fresh
   sessions for each T and compares with the original: every op accepted; the same ids; each board's volume;
   each board's world box transformed by T (90 degree turns keep boxes axis-aligned, so the comparison is exact
   to 1e-3); grain transformed by T; materials and groups equal.

## Expect real findings
- A plane given only by a normal gets its in-plane axes from a fixed rule. Turned, the rule may pick different
  axes, so a rect's `size` lands differently. If so, that's a finding to report (the plane should carry its x,
  or the rule should be stated), not something to hide by comparing sorted sizes.
- A mirror flips winding: arcs, polygons, and anything with a handedness. A failure here is likely a real bug.
Each finding goes in the response with the op and T that showed it; the worker fixes it if it's small and
plainly wrong, otherwise lists it under `Follow-up:`.

## Checks
- `moved: <T>: every op accepted`, `moved: <T>: volumes equal`, `moved: <T>: boxes transformed`,
  `moved: <T>: grain transformed`, `moved: <T>: materials and groups equal`, for each T.
- `op contracts: every vector field says how it moves`.
- Sanity: the helper's own check that T then T's inverse gives the op list back.

# T190: every step keeps the invariants (draft)

From docs/proposals/dense-tests.md, "New dense tests" 2. After T188 (both touch the scenario runner).

## Why
The scenario models make about 120 steps and check what each step meant to do. Nothing checks, after each step,
what must always be true. One checker written once gives ~120 steps times ~8 checks, and it catches a step
that does its own job but breaks something else.

## What changes
1. `Scenario.step()` (worker/scenario/context.py) runs an invariant checker after each step's own checks:
   - every board is a valid solid (`isValid()`), volume finite and positive
   - every op has a status entry; no op is in a state other than ok or a recorded refusal
   - every board has a material and a unit grain vector
   - boards the step's ops don't name keep their id and snapshot (use `only()`; a step declares the boards it
     may change, defaulting to the ids its ops name)
   - groups name only boards that exist
2. Checks are summarised, not one line per step: on failure, the step name and the invariant; on pass, one
   line per model ("invariants: 14 steps, 112 checks").
3. **Level 2 adds the expensive ones** (`--deep`, run in the pre-merge test, not level 1): after each step,
   save and reload equals live, and a fresh build of the op list so far equals live. Today only 93_story checks
   these, once at the end.
4. Report the time added to the scenario test by 1 (target under 10%) and by `--deep`.

## Checks
- `invariants: <model>: <n> steps kept every invariant` per model.
- A planted-break check: a test op that changes an unnamed board is reported by the checker
  (`invariants: an unnamed board changed is caught`).
- `--deep`: `invariants deep: <model>: reload and fresh build equal live at every step`.

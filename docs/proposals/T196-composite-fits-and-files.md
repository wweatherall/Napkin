# T196: the fit and file tests folded into dense scenario models (draft)

From T193's request (William, 2026-11-30). Measure with T193's `--targets-from` and `--score`, and follow its "Rules for the composite jobs" (old tests
stay; behaviours keep named checks; report kept N of M and time; don't edit dense_set.json or the gate).

## The group (2026-11-30 run)
| File | Catches | Alone | Seconds |
|---|---|---|---|
| test_native.py | 1,989 | 77 | 4.6 |
| test_plane_fit.py | 1,850 | 59 | 0.8 |
| test_drawing_moves.py | 776 | 58 | 0.6 |
| test_floor_copy.py | 1,328 | 20 | 1.4 |
About 7 s; 214 mutants only one of them catches. test_native is in the dense set today; the others aren't.

## What changes
As T195: score the dense set against the group's targets first, then fold the lost catches into scenario
models (fits, native features, the floor copy, drawings that move with boards). If test_native's file checks
(mesh files per board, the .FCStd contents) don't fit a scenario model, a small composite file is fine.

## Checks
Kept N of M against the group's targets; time added; whether test_native can then leave the dense set; the
behaviours list.

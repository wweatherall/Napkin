# T195: the editing tests folded into dense scenario models (draft)

From T193's request (William, 2026-11-30). Measure with T193's `--targets-from` and `--score`, and follow its "Rules for the composite jobs" (old tests
stay; behaviours keep named checks; report kept N of M and time; don't edit dense_set.json or the gate).

## The group (2026-11-30 run)
| File | Catches | Alone | Seconds |
|---|---|---|---|
| test_combos.py | 1,560 | 12 | 2.6 |
| test_arrays.py | 1,493 | 30 | 1.1 |
| test_generations.py | 918 | 52 | 1.4 |
| test_cut_ties.py | 1,508 | 18 | 2.6 |
| test_branch_ids.py | 619 | 19 | 0.4 |
About 8 s; 131 mutants only one of them catches. Most of what they catch the scenario already catches.

## What changes
The unique checks become steps in scenario models (new `99_*` models or added steps to existing ones that
aren't in level 2), in the scenario's style: a real model built step by step, many checks per step. Start
from the targets' lost list: score the existing dense set first (it already keeps most), then add only what
the lost list needs.

## Checks
Kept N of M against the group's targets (dense set plus the new models); time added to the scenario lanes
(target under 1.5 s); the behaviours list.

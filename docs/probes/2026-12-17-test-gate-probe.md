# Test gate probe, 2026-12-17

Goal (William, 2026-12-17): cut the full gate (`GATE_FULL=1`) from about 10 minutes to 5 with about the same coverage.
Measured here on Linux, 4 cores, FreeCAD 1.1.4, **no Godot** (so every Godot number below is an estimate from the
handoff archive and suite timings, not a measurement). William was asleep; the calls marked "best call" were made
without him.

## How the full gate is built

`TEST_BEFORE_MERGING.sh` → `tools/gate.sh`. With `GATE_FULL=1`:

1. **Quick stage** (`tools/quicktest.sh --full-features`): parse check, then in parallel
   - feature tests (`tools/featuretest.sh`): every `worker/test_*.py`, `tools/test_*.py`, `viewport/test_*.gd`,
     `FEATURE_JOBS` at a time (cores − 2), with `NAPKIN_SCENARIO_DEEP=1`;
   - quick viewport run: 6 Godot windows (`viewport/tests/quick_runner.gd`, `QUICK_LANES`).
2. **Full stage** (`tools/fulltest.sh --gate-ui-only`): 12 Godot suites in 4 lanes, each with its own worker
   (recorded: face, move, mirror, infer, hole, zfight; targeted: undo, snap, rect, shell, join, reject), then the
   reference comparison and field audit.

About 31 Godot launches per full gate: 6 quick lanes + 12 suites + 11 headless `viewport/test_*.gd` + 2 extra
`test_regions.gd` runs from scenario models `99_arcs` and `99_regions`.

## Where the time goes

Measured, feature stage, deep, `FEATURE_JOBS=4 TEST_LANES=4`: **736 s** wall.
- `worker/test_scenario.py --deep` was **one process of 707 s**. Everything else finished long before it
  (348 s of process time across all other feature tests; slowest: save_check 23 s, drawing 22 s, op_contracts 19 s).
- Inside the deep scenario run (657 s, 293 steps): invariants 54 s, deep checks 449 s. The deep check at each
  checked sync does a save/reopen comparison and a fresh build from the op list.
- 1369 deep checks covered only 830 distinct op lists; the 539 repeats cost 147 s (509 of them, 138 s, inside the
  same model). On three sampled models a fresh build was about 57% of a deep check.
- Largest single model deep: `97_plane_fit_refit` about 50 s, then `99_board_history` 43, `99_polar_rows` 39.
  That is the floor for any lane split.

Godot side (estimated, from `docs/handoff-archive.md` gate totals and `fulltest.sh` lane notes): quick viewport
36–78 s; full stage suites at `--fast` 2–7 s each, about 30–60 s for the stage including worker start and compare.
On William's Mac (8 cores, `FEATURE_JOBS=6`) the deep scenario is the same single process, so the feature stage
is bound by it there too.

## What changed in this branch (measured)

1. **Scenario in lanes, started first** (`tools/featuretest.sh`). A full run splits `test_scenario.py` into
   `SCENARIO_FULL_LANES` lanes (default `2 × FEATURE_JOBS`) and starts them before the other feature tests, so the
   longest work begins at once. `SCENARIO_FULL_LANES=1` keeps the old single process. Day-gate dense lanes are
   unchanged.
2. **Per-model timings for lane planning** (`worker/test_scenario.py`, `tests/scenario_cost.json`). Costs are kept
   per model (a stale model no longer throws away the others), and deep runs plan with `deep_seconds`
   (`--update-cost --deep` records them). All 75 models re-timed here.
3. **Deep fresh-build reuse** (`worker/scenario/context.py`). Within one model, a fresh build of an op list already
   built is reused; the live model is still compared at every check and save/reopen is unchanged.

Result, same machine and settings: **736 s → 257 s** feature stage (8 scenario lanes, 53–73 s each). Scenario
results identical: 3033 passed, the same 5 failures as before, all from this environment (no Godot for
`99_arcs`/`99_regions`, three save-failure checks that root ignores). Other environment-only failures here, same in
baseline: viewport tests and godot_logging (no Godot), worker-drawing, worker-link_composite,
tools-freecad_user_cfg.

Estimated on the Mac: feature stage about 3–4 min (12 lanes, bound by the largest models and Godot quick lanes
sharing cores) plus full stage 30–60 s, so the full gate should land near **4–5 min**, down from about 10.
Not measured; the first Mac gate run is the check.

Coverage risk: the fresh-build reuse assumes a fresh build depends only on its op list (no op reads external files;
checked). Reuse is scoped to one model, so models stay independent.

## Proposals (not implemented; Godot side untested here)

| Idea | Expected saving | Coverage risk |
|---|---|---|
| Start the full-stage suites (`fulltest.sh --gate-ui-only`) as soon as the quick viewport lanes finish, overlapping the feature tail, instead of after the whole quick stage | 30–60 s | None; needs a free worker and CPU check on the Mac |
| Run `test_regions.gd` once: drop it from `99_arcs`/`99_regions` or skip the `viewport-regions` feature test in a full run | 10–20 s (two Godot launches) | Low if the scenario models keep their FreeCAD checks |
| Deal quick viewport sections to lanes by measured time, not by count | 10–30 s on the slowest lane | None |
| Order the other feature tests by `tests/test_inventory.json` seconds, longest first | 10–20 s tail | None |
| Fold the recorded suites whose cases repeat quick sections (face↔push/faces, move↔move, mirror↔mirrorgroup, hole↔hole, undo, snap, rect, reject) into those sections' reference comparisons, or move them to the night run | 30–60 s and 6–8 Godot launches | Medium: the recorded suites compare against stored references; keep that comparison wherever the case lands |
| Lower the deep check to every Nth sync on long models, full deep at night | 60+ s more | Medium: fewer save/reopen checks per gate |

Best call (William asleep): I kept to changes I could measure here and left the Godot reshuffles as proposals,
because the brief asked for those only when clearly mechanical. `worker/test_scenario.py` is also touched by H600;
the overlap is small (argument parsing and the cost helpers) but may need a merge.

## Second pass: less work, not more lanes (2026-12-17 afternoon)

William's steer: lanes are fine, but the aim is less total work. Merge tests that each build from new to check one
thing into fewer tests that stack actions, with about the same coverage. Measured as CPU time (user + system of
every child process), same machine and settings as above (`NAPKIN_SCENARIO_DEEP=1 FEATURE_JOBS=4 TEST_LANES=4`).

**Feature stage: 1016 s CPU on main → 688 s on this branch (−32%)**, wall 799 s → 265 s. Same results: scenario
3033 passed with the same 5 environment-only failures, every other FreeCAD-side test file the same as main.
Godot is not installed here, so the Godot side below is untested and its saving is not in that number.

### What was merged or deleted, and where its coverage lives now

| Removed or merged | What it covered | Where that is still checked |
|---|---|---|
| Deep checks repeated on a step that only changes numbers (another fit value, another move length) in kinds of ops the model already deep-checked | save/reload and fresh build equal live at that step | the first step of that kind in the same model gets the full deep check; every step still gets the step invariants. Kinds keep op types, fields, flags and behaviour words (`type`, `mode`, `kind`, `property`, `cut_type`, `depth_type`, `preset`): 161 of 860 distinct deep checks skipped |
| Save/reload repeated on an op list already reloaded with the same live state and accepted ops (undo, redo, back to the fixture) | save/reload equals live | the earlier reload of the same state; recorded as a pass "same state as an earlier reload" |
| `viewport/tests/suites/rect.gd` (`--recttest`) | click-click, press-drag and a wobbly click (I29) | `tests/quick/rect.gd` §1, which asserts the same three |
| `suites/snap.gd` (`--snaptest`) | midpoint, edge, corner, grid, own face ignored, push snapping to another board's height (I03b, I23) | `tests/quick/snap.gd` §4 |
| `suites/undo.gd` (`--undotest`) | 22 undos, rebuild at the 21st (A28) | `tests/quick/undo.gd` §6 |
| `suites/reject.gd` (`--rejecttest`) | a failure joins earlier actions that built on it (T16, Q7) | `tests/quick/reject.gd` §7 |
| `suites/shell.gd` (`--shelltest`) | switch to a new model and back (T8) | `tests/quick/models.gd` §9 |
| `suites/join.gd` (`--jointest`) | rectangle on a face pushed out joins the board, B makes a new one, saved indicator (I04b, T13, T19) | `tests/quick/push.gd` §2 |

The six targeted suites asserted nothing: they printed "want" lines that `fulltest.sh` grepped, while the quick
sections above assert the same things on the shared quick model. Removing them saves six Godot launches, a worker
start each lane fewer, and the full stage drops from four lanes to three (`face infer`, `move hole`, `mirror zfight`).
**Untested here (no Godot):** `viewport/test_suite_flags.gd`, `tests.gd`, `harness.gd` (two helpers only the
deleted suites used) and `fulltest.sh --gate-ui-only` need one Mac run.

### Why not half yet, and what would get there

The rest of the CPU is real work: 75 scenario models each building their fixture and steps (about 195 s), their
invariants (58 s), the remaining deep checks (276 s), and about 190 s of other feature tests (`test_integrate` 79 s
of git fixtures is the largest). Options, each needing William's call:

| Option | Saving (CPU) | Trade |
|---|---|---|
| Deep checks at night only (the night run already runs the full gate deep); the day full gate runs dense | about 276 s → reaches half | save/reload and fresh-build bugs found next morning, not at merge |
| Make `content_sha256` in the worker's save faster (`finalize_fcstd`; `ET.canonicalize` was 30 s of the 38 s of saves in four heavy models) | about 60–90 s | app code, also speeds every save for William; needs its own job |
| Stack `test_integrate`'s git fixtures (one repo, many checks) | about 30–40 s | a large rewrite of a test file other jobs edit often |
| Fold the six recorded suites into quick sections, keeping their reference comparisons | Godot launches, not measured here | medium; needs Godot to test |

### Decided with William, 2026-12-17 14:00Z

- **Deep save checks run at night.** The night run sets `GATE_DEEP_ALL=1` and deep-checks every model. A full gate
  (`GATE_FULL=1`) runs them only when a change calls for them, as the day gate does (`tools/test_scope.py select`:
  `worker/test_scenario.py` covers a changed file, or a save/undo file changed).
- **The 48-hole run stays.** I had cut `worker/test_partdesign_bodies.py`'s hole run to 6 holes (66 s → 10 s); William
  uses it as a benchmark, so it is back as on main.

**Full gate feature stage now: 1016 s CPU on main → 481 s (−53%)**, wall 799 s → 206 s, same settings, 48-hole run
included. Scenario 2941 passed (the deep save/reload checks are the 92 that moved to the night run) with the same 5
environment-only failures; every other FreeCAD-side test file the same as main. Godot side still untested here.

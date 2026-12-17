# Deletion probe, 2026-12-17: where Napkin's code can shrink

William asked (Dec 17, overnight): find simplifications, conceptual clarity and decoupling, not code golf. The test
gate is a separate job (its own write-up). This probe made three small cuts on branch
`claude/napkin-deletion-probe-cev3jr` and ranks the bigger ones it did not make.

Measured as lines of `.py`, `.gd` and `.sh` files tracked by git.

| Folder | main (1daffcd) | this branch |
|---|---:|---:|
| tools/ | 36,004 | 34,891 |
| worker/ | 42,055 | 41,917 |
| viewport/ | 44,662 | 44,662 (untouched: no Godot tonight) |
| probes/ | 23,793 | 24,765 (four one-off tools moved in) |

Whole branch: 16 files, +126 / −399.

## Done on this branch (one commit each, so any can be cherry-picked alone)

1. **worker/rows.py: one Draft row builder** (−138 net, 1,821 → 1,683). The ortho row, polar row and their
   component versions were four copies of the same build: pick fresh ids, prepare a link or body source, make the
   Draft array, set label/placement/props, record members, hide the source. Now one `_make_draft_row` and one
   `_make_component_row` take a small `build` callable from `_ortho_build` or `_polar_build`; the four old methods
   stay as two-line wrappers, so `move.py` and `rotate.py` are unchanged. Member records share `_row_members`, which
   the two PartDesign pattern rows use too. Risk: medium (rows are in many scenarios). Tested: see below.
2. **tools: dead helpers out, one-off measures moved to probes/** (−153 / +18 in tools). Removed functions nothing
   calls: `job.py quota_wait_for`, `job_metrics.py branch_diff`, `launch.py applescript`,
   `sort_decision_log.py _qt_rows_in`, and `org_todos.py priority_lines` with the ten helpers only it used.
   Moved `key_audit.py` (H538), `codex_tokens.py` (H482), `count_kind_tests.py` (H499) and `front_sim.py` (H186) to
   their job's `probes/` folder, keeping William's rule that probes stay (2026-11-30); each runs from there. If he'd
   rather delete them, that is another −1,000 lines. Risk: low. Tested: tools suite, and each moved script run once.
3. **worker/rows.py: two unused imports.**

`tools/dependency_map.py --check` and `tools/protocol_map.py --check` pass.

## Ranked: not done, worth doing

Ranked by (lines saved × clarity gained) ÷ risk. "Tools" means agent workflow; "app" means what William uses.

### App code

1. **Retire `worker/update_old_files.py` (≈1,236 lines + its test file).** It rewrites files saved in older layouts
   (T201). Once William's own models have been opened and saved once, it does nothing. Needs his word that no old
   file is left (a decision, not a code question), and `session.py` imports its tables, so those move first. Its test
   file is fenced by H600 tonight. Risk: low once confirmed; a model older than the cut would fail to open.
2. **circle_tool.gd and polygon_tool.gd share ≈60 identical lines** (centre pick, radius drag, typed value, draft).
   A shared base or helper after H610 lands (both files are fenced by it). Then `ui.gd`: ≈87 lines of repeated
   toolbar and floating-strip boilerplate could be one button/strip builder. Needs Godot to test. Risk: medium.
3. **Op contracts repeat field lists** (`profiles.py` profile_cut/profile_add share 22 lines; model/move/paint
   repeat `ensures`). The cause is that `op_contracts._extract_contracts` reads contracts with `ast.literal_eval`,
   so contracts can't name a shared field set. Allowing a named set (like `shared_fact()`) removes the copies and
   the drift risk. Risk: low, `test_op_contracts` (502 checks) covers it.
4. **worker/loft.py**: the apex path and the multi-section path each decide "base board or new board" and each build
   and validate the loft (≈45 lines). `fillet.py` has two such pairs (≈40). The rest of `rows.py` has three smaller
   repeats (≈50). Risk: low to medium, covered by test_scenario.
5. **property_panel.gd** has a 17-line repeat (946/1042); fold it in when T345 (linked values in Properties)
   rewrites those fields.

### Tools and workflow

1. **Split `tools/job.py` (6,004 lines) by role and drop subcommands nobody runs.** It holds the hopper, the
   worker flow, timing, metrics hooks and windows. Splitting by role (coder, integrator, watcher) means an agent
   reads one part, which is William's real cost. Which subcommands to drop should come from
   `.git/napkin-usage.jsonl` on his Mac (not readable here). Risk: medium; `test_integrate` and the lock tests cover
   the parts G15 says need tests.
2. **The measurement stack (≈6,000 lines)**: `job_metrics.py` 1,486, `reading_cost.py` 1,132 (H216, perhaps
   replaced by `quota_5h` in jobs.jsonl), `mutate.py` 1,369, `line_trace.py` 512, `bakeoff.py` 591. Keep what
   William still reads; move the rest to probes/. Needs his answer on which numbers he looks at.
3. **Hopper pictures** (`hopper_workshop.py` 613 + `hopper_picture.py` 320) are decoration drawn in the hopper
   window. Cut if he doesn't look at them.
4. **`sort_decision_log.py` legacy table code (≈300 lines)**: `row_to_*`, `_atomize_section_rows`,
   `_legacy_rows_in` turn hand-added table rows into entry files. If rows are only ever added with
   `RECORD_A_DECISION.py` now, this can go, but `integrate.py` uses `tables()` for merges, so cut carefully.
5. **probes/ is 24,800 lines.** The agent-cost probes (H542, H549, H550, H554, H561, H562) are finished analyses.
   They cost nothing at run time, only search noise; leave them unless William relaxes the keep-probes rule.

### Small leftovers

Unused imports found by pyflakes in `drawing.py`, `session.py`, `move.py`, `rotate.py`, `model.py`,
`update_old_files.py`, `mutate.py`, `freecad_probe.py`. Some may be imported for side effects (FreeCAD modules
register types on import), so check each before removing. Several are in files fenced tonight.

## Fenced tonight (H600, H605, H610, H611 in flight)

Not touched: `worker/push.py`, `plane_fit.py`, the scenario and native/combos/undo/field-audit/runs/update tests,
`viewport/tools/*_tool.gd` for arc, circle, fillet, guide, hole, line, move, polygon, push, rect, rotate, and the
document/presenter/main/worker_client scripts. Items 2 and 5 under App code wait for those jobs.

## How it was tested

No Godot here (the release host was blocked), so viewport/ was left alone. FreeCAD 1.1.3 from conda-forge (the repo
expects 1.1.4). Every `worker/test_*.py` and `tools/test_*.py` was run with `tools/RUN_ONE_TEST.sh` on main and on
this branch and the summaries compared.

Result: identical on both. Worker: every suite passes except `test_scenario` (2,941 passed, the same 5 failures on
main: `99_arcs.py`, `99_regions.py` and three failed-save checks, which likely need FreeCAD 1.1.4 and a non-root
user) and `test_drawing` / `test_link_composite`, which don't finish here on either. Tools: the same results on
both, including `test_godot_logging` (needs Godot) and two `test_sweep` failures already on main.

# Deletion probe, 2026-12-17: making the app's own code easier to work on

William asked (Dec 17): simplifications, conceptual clarity and decoupled tools in the app itself, the FreeCAD worker
and the Godot viewport. Dormant side code (the old-file converter, workflow and measuring tools) is out of scope:
it sits unused and doesn't slow app work. An earlier tools cut on this branch was reverted for that reason.

Branch `claude/napkin-deletion-probe-cev3jr`, one commit per cut so any can be taken alone.

| | main (1daffcd) | this branch |
|---|---:|---:|
| worker/ (all .py) | 42,055 | 41,779 (−276; 9 files, +350 / −626) |
| viewport/ | 44,662 | 44,662 (untouched: Godot can't run here) |

## Done (worker, each tested with FreeCAD)

The cuts name one idea once instead of repeating it, which matters more than the line count: a fix to that idea now
lands in one place.

1. **rows.py: one Draft row builder** (−138). Straight rows, round rows and their component versions were four
   copies of one build (fresh ids, prepare the source, make the array, set its props, record members, hide the
   source). Now `_make_draft_row` / `_make_component_row` take a small build function from `_ortho_build` or
   `_polar_build`; the old four names stay as two-line wrappers, so `move.py` and `rotate.py` didn't change.
2. **loft.py: one place picks the board and builds the loft** (−56). The apex loft, the section loft and the sweep
   each chose the board (a face's body or a new board) and built and checked the loft in their own copy. Now
   `_on_board`, `_on_new_board`, `_loft_first_section`, `_make_loft`.
3. **"A new feature goes in under the row's pattern"** (−11). Pad, pocket and hole each stepped a row host's Tip
   back past its pattern and re-seated the feature under it. Now `Model.under_row` and `Model.seat_feature`.
4. **Fillet, chamfer, hole and profile share their board checks** (−16). `Model.edit_solid` ("no solid yet") and
   `Model.add_edited` (the board plus its family when the edit is inside a shared definition) replace six copies;
   `_set_chamfer` and `_chamfer_other` replace two copies inside `op_chamfer`.
5. **rows.py: shortening a row and dropping a station** (−27). Deleting a row member repeated renumbering the
   records, shortening a straight row and removing a point row's station (four copies). Now `_shifted_entries`,
   `_shorten_straight_row`, `_drop_station`.
6. **One helper takes a row's pattern out of its board** (−18). Turning a linear row into a point row, a component
   row into an assembly, and a polar row into a Draft row each stripped the pattern and its axis by hand. Now
   `_strip_pattern`.
7. **World poses of circle, polygon and rect sketches use `parent_placement`** (−10) instead of three hand loops.

Risk: medium for 1 and 6 (rows are in many scenarios), low for the rest. No behaviour or message changes.

## Proposed, not done

### Viewport (needs Godot to test; Godot couldn't run here)

1. **circle_tool.gd and polygon_tool.gd share about 60 identical lines** (centre pick, radius drag, typed radius,
   draft). One shared helper or base. Both files change in PR #3 (H610), so do this after it merges.
2. **ui.gd builds its toolbar groups and floating strips by hand** (three 10–17 line copies for button groups at
   276/339/386, three for floating panels at 546/645/731). A `_tool_button()` and `_floating_panel()` pair would
   take ~80 lines and make adding a tool a one-liner.
3. **push_tool.gd repeats an 8-line block three times** (912/1183/1392) and shares 12 lines with
   property_panel.gd (429 vs 1293). After PR #3.
4. **property_panel.gd's fit controls are built twice** (946 and 1042, 17 identical lines). Fold in when T345
   (linked values in Properties) rewrites those fields.
5. **measure_box.gd 170/185, save_prompts.gd 235/261, guide_tool.gd 138/157**: small pairs, 9–11 lines each.

### Worker

1. **Op contracts repeat field lists** (`profiles.py` profile_cut/profile_add, 21 lines; the `ensures` lists in
   model/move/paint). The cause: `op_contracts._extract_contracts` reads contracts with `ast.literal_eval`, so a
   contract can't name a shared field set. Allowing a named set, like `shared_fact()`, removes the copies. Waits on
   PR #3, which changes `op_contracts.py`.
2. **push.py 445/815** (14 lines) and **rows.py recounts 878/955** (11 lines). push.py is in PR #3.
3. **Unused imports** in `model.py` (Frame), `move.py` (row_host), `rotate.py` (row_kind), `session.py` (Part,
   unit) and an unused local in `drawing.py`. Left alone: harmless, and some FreeCAD imports register types.

### Bigger idea worth a decision

The worker's `Model` is one class built from 22 `*Actions` mixins that all reach each other through `self`
(rows, assembly, move and rotate call each other's private helpers). That's why helpers like `_strip_pattern` can
live anywhere and still be found, and also why it's hard to see what a file depends on. A rule like "a mixin calls
only `Model`'s public helpers and its own" would make each tool file readable alone. Not something to change
overnight.

## How it was tested

FreeCAD 1.1.3 from conda-forge (the repo expects 1.1.4); no Godot. Each cut ran the scenarios and tests for the code
it touched (listed in its commit). The whole worker suite ran on main and on this branch and the summaries were
compared.

Result: the same as main for every worker test file. `test_scenario` gives 2,941 passed and the 5 failures main
has here (`99_arcs`, `99_regions` and three failed-save checks, which likely need FreeCAD 1.1.4 and a non-root user);
`test_drawing` and `test_link_composite` don't finish here on either.

Does a refactor leave the same FreeCAD document? Runs tests on two commits and compares every object property after every call of the methods you name (H495's result; H494 did the same by hand).

From the repo root, outside the sandbox:

    python3 tools/job.py run -- python3 probes/H495-compare-commits/compare.py <claiming commit> HEAD \
        --methods deletion.DeleteActions.op_delete \
        probes/H495-compare-commits/delete_cases.py worker/test_draft_arrays.py "worker/test_scenario.py --deep"

- `compare.py`: unpacks both commits with `git archive` (nothing is checked out), runs each script on both side by side,
  prints SAME or DIFFERENT with the properties that differ. Any op method taking `(self, op)` can be named.
- `dump.py`: what runs inside freecadcmd, wrapping the methods. The code compared isn't changed.
- `delete_cases.py`: every kind of row, alone and in an assembly, with its first, middle, last or all copies deleted.
  The scenarios delete no polar copies. For another op, write a script like it.
- `feature_cases.py` (H496): cuts, pulls, separate pieces, fillets, chamfers and fits on all eight kinds of board,
  inside and outside the row. Use it with `push.PushActions.op_push_pull`, `model.Model.op_new_board`,
  `model.Model.op_resize_stock`, `fillet.FilletActions.op_fillet`, `fillet.FilletActions.op_chamfer`,
  `model.Model.op_fit` and `move.MoveActions.op_move`. The other ops in a case aren't compared unless you name them.
- `shown_cases.py` (H497): 65 models, every kind of board and row. One CASE line each for the Properties panel,
  breadcrumbs, drawing page, Visibility and step-back ghosts, as made and after hiding, renaming, stepping back, turning
  and typing into each panel field. Use it with `model.Model.op_property_edit`, `naming.NamingActions.op_rename`,
  `visibility.VisibilityActions.op_hide` and `model.Model.op_set_board_tip`. `SHOWN_FULL=1` prints the whole answers.

`compare.py` also compares the lines a script prints that start with `CASE `.

The scenarios make random IDs (99_branch_ids, 99_edit_composite), so `--deep` compared with itself shows DIFFERENT for
about 13 objects' IDs and some sketch geometry: run old vs old too and look for anything beyond that.

Shapes are compared by type, solid and face counts, volume (0.01 mm³) and bounds (0.001 mm).

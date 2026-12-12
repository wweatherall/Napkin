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

Shapes are compared by type, solid and face counts, volume (0.01 mm³) and bounds (0.001 mm).

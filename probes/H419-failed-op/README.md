FreeCAD's undo/redo lists and its application-wide active transaction around a failed op, op by op and undo by undo; findings in docs/handoff/H419-failed-op-transaction.md (Result) and `Session._close_transaction`.

Run: `python3 tools/freecad_probe.py probes/H419-failed-op/trace.py` (uses `../H416-undo-tree.py`'s ops). Before
H419 the `after px` line shows `active ('px', N)` and the first undo line shows `px` opened on top of the undo list.

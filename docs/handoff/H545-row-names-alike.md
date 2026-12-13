### H545 — Row names in Properties read alike for every kind (T351)

Author: Claude (integrator) | Date: 2026-12-13 | Status: answered | For: small

Item: T351
Completes: T351
Kind: bug
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: H497 follow-up. `worker/naming.py` `row_name` treats a row's label as given by the user unless it is one
of its defaults (`_row_label(row)`, or `"<named_after's Label> row"`). The polar row's label (`b polar row`) and a
component's row label (`b row`) aren't recognised as defaults for their kinds, so Properties shows them as if typed,
while a linear row shows the fallback `Array of 4 Rectangular board`.

Touches: worker/naming.py (`row_name`), worker/board_kinds.py (`RowAnswers`), worker/test_undo_untouched.py

Request:
1. Every kind's default label is recognised, so an unrenamed row of any kind (linear, ortho, draft, polar, polar link,
   legacy, a component's row) reads `Array of N <member name>` in Properties. Do it through
   `RowAnswers.named_after` (and, if a kind's default label has its own form like `<x> polar row`, one more answer on
   `RowAnswers` naming it), not a chain of `if` on kinds in naming.py: the kind table is where kinds differ.
2. A row William renamed keeps his name.
3. A worker test over each kind: unrenamed reads `Array of N ...`; renamed reads the given name.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.

Response —
Added `RowAnswers.label_suffix` (`LABEL_SUFFIXES = ("row", "polar row", None)`) in `worker/board_kinds.py`, set `polar` to `named_after="host", label_suffix="polar row"`, `polar_link` to `label_suffix="polar row"`, and `legacy` to `named_after=None, label_suffix=None`. Updated `ModelNames.row_name()` in `worker/naming.py` to build default labels from `answers.label_suffix` applied to both `named_after` and the `SSSource` body (covering component rows whose `Base` is a component definition). Added `label_suffix` validation in `worker/test_board_kinds.py` and per-kind unrenamed/renamed row-label tests in `worker/test_undo_untouched.py`.

Changed from the brief:
- `worker/test_board_kinds.py`: added `LABEL_SUFFIXES` check for the new required `RowAnswers.label_suffix` field (mechanical consequence of adding a required `RowAnswers` column).

Result:
`tools/TEST_YOUR_CODE_FAST.sh` passed on `14dc9e8f` (QUICK 1360/1360 in 73.3 s; BOARD KINDS 212/212, FIELD AUDIT 30/30, LINK COMPOSITE 133/133, OP CONTRACTS 491/491, PROPERTY 133/133, SCENARIO 1205/1205 & 1705/1705, UNDO UNTOUCHED 36/36, UPDATE OLD FILES 25/25, HANDOFF 38/38, READ WILLIAMS FEEDBACK 10/10).

Resolution:

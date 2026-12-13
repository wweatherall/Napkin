### H545 — Row names in Properties read alike for every kind (T351)

Author: Claude (integrator) | Date: 2026-12-13 | Status: open | For: small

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

Resolution:

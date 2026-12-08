### H377 — A unique piece in a row keeps its slot's position from the row's math (I103 c)

Author: Claude (integrator) | Date: 2026-12-08 | Status: open | For: medium

Item: T301

References: I103 and its note (c) (William, 2026-12-08: "We should have the intelligence in our app to make this work.
We could have the position tied to the array math so it is transparent."), I28 (Make unique), Q29, A55, A56, G04.

Today: Make unique (`worker/move.py` `op_make_unique`, ~line 547) gives a board its own features and "keeps its place
in an array": on a LinearPattern row it removes the slot from the pattern and gives the new Body a fixed
`Placement` (`copy.Placement = member_placement`, ~line 690); on a Draft row it places the piece from the slot's
placement once. So changing the row's spacing or count afterwards leaves the unique piece where it was. Rows bind
their members' positions with expressions in `worker/rows.py` `array_follow` (holder position + Step x index + nudge).

Reading path: worker/move.py `op_make_unique` (both row kinds); worker/rows.py `array_follow`, `_remove_linear_slot`;
worker/move.py `op_array_number` (what changing a row's count does).

Touches: worker/move.py, worker/rows.py, worker/scenario/99_unique_row.py (new).

Request: a piece made unique from a row (LinearPattern or Draft) keeps its position bound to the row's math, as a
member is (`array_follow`-style expressions on the row's Step and its index), so a later change of spacing moves it
with its slot and it stays transparent: nothing new to see or set. Its slot stays empty in the pattern. Changing the
count: the unique piece keeps its index; a count that drops below its index leaves it where its index puts it (say so in
the response). The unique piece stays in the row's group (I103 5).
Checks: scenario 99_unique_row (6 shelves, shelf 3 unique, spacing changed: it moves with slot 3; count 6 to 8: it stays
at index 3, 7 linked shelves plus it; its own edit doesn't reach the others; undo; reopen).

What can fail:
- An expression cycle (the unique Body's placement reading the row that no longer lists it): recompute must stay clean.
- Reopen: the bound position survives (expressions are saved).

Result line: what binds the unique piece's position.

Kind: feature
Brief effort: files_read=3 questions=0 revisions=0 full=false

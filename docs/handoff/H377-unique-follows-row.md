### H377 — A unique piece in a row keeps its slot's position from the row's math (I103 c)

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: medium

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

Response: branch claude/h377-unique-follows-row; tests: scenario 99_unique_row 21 pass, quick (TEST_YOUR_CODE_FAST) 857 viewport + features pass. Nothing open.

Result: a made-unique LinearPattern slot's Placement.Base expressions read `<host>.Placement.Base + u * <row>.Offset (or Length/(Occurrences-1) in Extent mode) * index + a fixed leftover` (worker/rows.py `_bind_external_to_draft_row`). Slot stays out of the pattern; spacing edit moves it with slot 3; Number 6 to 8 keeps it at index 2 (x 200); reopen and recompute clean. Scenario 99_unique_row 21 pass; quick 857 + features pass.

Changed from the brief: Draft ortho/point rows already follow their row's math (existing bindings), so only the LinearPattern binding was changed; worker/move.py untouched. A count dropping below the unique piece's index still deletes it (existing, tested in 99_array_number: "a removed copy goes even when made unique"), so no "stays where its index puts it" case arises. Merged gaps in Spacings are recomputed by the spacing edit's _rebuild_linear_spacings; a raw FreeCAD Offset edit leaves the merged gap fixed, as before.

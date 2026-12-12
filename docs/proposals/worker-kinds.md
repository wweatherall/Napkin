# Worker kinds: ask the board, don't test it (H481, architecture review item 3)

Status: done: every column merged (H481, H492–H497). Author: claude, 2026-12-11.

## The problem
A board is one of eight kinds (`board_kinds.board_kind`: body, link, mirror, and the linear/ortho/point/polar/polar-link
stations), and a row is one of six (`row_kind`). Callers settle "which kind is this?" themselves, by reading `SSRole`,
`SSArrayKind`, `TypeId` or calling `row_kind(`. Counted over the non-test worker files (grep of
`SSRole ==/getattr`, `.TypeId`, `row_kind(`, `is_native_row(`, `SSArrayKind`, `SSKind`, comments excluded): **about 270
lines in 14 files**; the heaviest are rows.py 32, board_kinds.py 32 (its own business), object_properties.py 30,
model.py 30, assembly.py 30, push.py 28, naming.py 16, plane_fit.py 14, fillet.py 14, move.py 18 (11 after the pilot).
Many of those are `TypeId` checks on features and groups, not boards; the board and row tests are the part to move.

## The tax today
A new kind must be taught to every file that tests kinds, and nothing says which files, so a miss shows up as a wrong
model, not an error.

| Feature | What it added | Worker files (non-test) it had to touch |
|---|---|---|
| H317 (Draft ortho/point rows) | two row kinds | 13: assembly, deletion, export, mirror, model, move, naming, object_properties, plane_fit, push, session, visibility, update_old_files (plus 8 scenarios and 3 test files patched) |
| H371 (polar copies) | one row kind | 9: board_kinds, deletion, export, model, object_properties, rotate, rows, serve, visibility |

Expected after the whole plan: a kind is one entry per column in `board_kinds.py` (a table row of answers), its own
module for what is genuinely new (as `rotate.py`/`rows.py` are), and `test_board_kinds.py` fails until every column
is answered. Estimate for the next kind: **2-3 files** (board_kinds, the kind's module, serve for the version),
down from 9-13. This is an estimate from the file lists above, not a measurement; the pilot is the first evidence.

## The columns: questions a kind answers
Each is a question callers now answer by testing. Sites are lines mentioning the machinery (non-test worker files).

| # | Question | Answered by | Sites today | State |
|---|---|---|---|---|
| 1 | How does it move? (placement, mirror base, row spacing, station point; is the row native) | `RowAnswers.native`, `point_stations`; `BoardRef.motion_path` | 57 | done (H481 pilot, H492) |
| 2 | How does it detach from its row? | `DETACH_PLANS`, `BoardRef.detach_plan` | 16 | done (H493) |
| 3 | How is it made unique? | `UNIQUE_PLANS`, `BoardRef.unique_plan`; `BoardRef.holders` (the groups and components listing it) | 13 (+ the `g.TypeId` group tests in move.py 595-802) | done (H494) |
| 4 | How is it deleted? (middle copy of a row, a definition, an original promoted) | `DELETE_PLANS`, `BoardRef.delete_plan`; `BoardRef.assemblies` (the ones it leaves) | 8 tests in 4 defs | done (H495) |
| 5 | How is it named, listed and shown? (labels, Properties panel, bodies.json) | `SHOWN_ANSWERS`, `BoardRef.shown`; `RowAnswers.named_after/panel/typed/unlocked/is_link_array`; `is_assembly`, `is_definition`, `is_row_host`, `is_outside_feature` | ~64, half of them feature and drawing types, which stay | done (H497) |
| 6 | Where does a feature go? (inside entered row / outside) | `FEATURE_ANSWERS`, `BoardRef.features`; `inside_target`, `outside_scope/mode/frame/tip`, `placed_definition`, `definition_frame`; `RowAnswers.piece_stacks` | 61, mostly asking already; the tests left were in push.py 28, plane_fit.py 14 (fillet.py's 14 are feature types, not boards) | done (H496) |
| 7 | How does its shape read? | `world_shape`, `upstream_shape`, `visible_bounds` | already asked | done (H340) |

## Order of jobs, one column each
1. **H481 (this): column 1 pilot in move.py.**
2. Column 1 elsewhere: rows.py, assembly.py, model.py (the rest of the "moves" sites; the biggest single cluster).
3. Column 2: detach.
4. Column 3: make unique, with move.py's group tests (`TypeId in (DocumentObjectGroup, Part)`) answered by a
   `holder` question on the board.
5. Column 4: delete.
6. Column 6: push.py, fillet.py, plane_fit.py ask where a feature goes.
7. Column 5: naming, properties, export, visibility.

**Plan: 6 jobs after the pilot (7 counting it).** Each job: one column, one table in `board_kinds.py`, move's callers
to ask, extend `test_board_kinds.py` so a kind with no answer fails, recorded suites and scenarios unchanged.
Jobs 2 and 7 touch many files, so by P63 they should be split by file if another job holds the same ones. They don't
need to wait for each other (different columns), but 2 and 3 both edit move.py.

## The pilot (column 1, move.py)
In `board_kinds.py`:
- `ROW_ANSWERS`: a table, row kind -> `RowAnswers(native, point_stations)`, and `row_answers(obj)` (`NOT_A_ROW` for a
  non-row). A row kind named by `row_kind()` but missing from the table raises `KeyError`; it cannot default.
- `BoardRef.is_plain_body`: a board that is its own Body (replaces `is_body and SSRole == "body"`).

In `move.py`: `is_native_row(x)` x3 -> `row_answers(x).native`; `row_kind(arr) == "point"` x2 ->
`row_answers(arr).point_stations`; `getattr(obj, "SSRole") == "body"` x2 -> `ref.is_plain_body`.

**Kind tests in move.py: 18 before, 11 after** (the same grep as above). The 11 left are not board kinds or belong to
later columns: 6 `TypeId` on features and groups (220, 235, 595, 670, 741, 799), the `rect-profile` sketch role,
the component `SSKind` (402), the pattern lookup (672/677), and `mirror-input` (850), the last four for jobs 3-4.

`worker/test_board_kinds.py` (28 checks, no worker needed): every row kind has an answer in every column, a row
kind missing from the table raises, each station kind is named, and `is_plain_body` separates body from
definition, link, mirror and station.

## Principles
G04 (live relationships) is why rows stay native and answer by kind rather than being flattened; G14 (simplest FreeCAD
file) means no new objects for any of this, it is all Python-side. C03/C05: a table and a test, no framework.

## Not measured
The recorded suites and move scenarios are the claim for "same behaviour": run result in the job's Result line.

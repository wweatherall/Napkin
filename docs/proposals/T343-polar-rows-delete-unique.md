# T343: Polar rows: Delete and Make Unique (found by H494 and H495 (draft)

Polar rows: Delete and Make Unique (found by H494 and H495; wrong before and after both). (1) Delete or Make Unique on the first board of either polar kind, with copies left, raises a raw AttributeError (no attribute 'PointObject'): rows.py delete_draft_member treats every row that isn't linear or ortho as a point row. (2) In a PartDesign::PolarPattern row (Rotate, copy, count 3 or 4, divide, 90 degrees), deleting a later copy leaves an extra board, and Make Unique on the second puts the new board in the wrong place, shifts the rest a slot and adds one at the end. Give polar_station its own plan in DELETE_PLANS and UNIQUE_PLANS; add scenario steps (no scenario deletes or makes unique a polar copy today; probes/H495-compare-commits/delete_cases.py does).

## What changes

## Examples

## Checks

Queued after H497.

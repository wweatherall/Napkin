### H274 — A47 step 2: an array or an assembly holds its position; the first member sits at zero inside it

Author: Claude (integrator) | Date: 2026-12-02 | Status: queued (after H273) | For: large

Covers: T183 (step 2 of 3)

References: A47 (William, 2026-12-02), and his mark-up of the array mock-ups
(https://claude.ai/artifact/T5vhFtGKpFtG6LukboyFMY, option A with B's nudge along the row's axis): "the board has no
position and the array subsumes it"; "I would prefer it to make copy 2 the original, we can try this one out and see
how it works"; a nudge "when we bump an item in an array in the dimension that the array is offset"; a moved copy "is a
copy until it is made unique"; an empty slot shown dashed "only visible when inside array"; an assembly's zero board is
"the one you started with if you shift/cmd click and then the one in the corner closest to origin in a group
selection". docs/proposals/T183-placements.md "A real gap" (why the trial's row take-over failed, and its patch in
probes/H270-placement-inventory/row_takeover_attempt.patch).

Reading path: worker/move.py `new_array`, `array_follow`, row and assembly moves, make unique; worker/deletion.py
(delete's take-over); worker/assembly.py; viewport/property_panel.gd (row rows); how the viewport draws a row's members
and "inside" a group (search for the enter-group / isolate mode in viewport/).

(H276 retires worker/test_arrays.py: the T183 report's `test_arrays.py` check is fixed in its twin in
worker/scenario/99_edit_composite.py.)

Touches: worker/move.py, worker/deletion.py, worker/assembly.py, worker/scenario/
(95_source_promotion, 96_native_deletion, 99_assembly_rows, a new numbered file), viewport/property_panel.gd, the
viewport file that draws a row while inside it (one dashed outline per empty slot), viewport/tests/ (a quick-test step).

Request:
1. An array holds the row's position and its gap (no separate `Origin`): the first board sits at zero inside it and
   copy N at (N−1) × gap. Moving the first board moves the array.
2. The first board deleted or made unique: copy 2 becomes the original; the array's position moves to copy 2's place,
   the slots renumber, and nothing on screen moves. (This is what the trial's 10-line patch got wrong: renumber, don't
   offset the start.) William will try it in use.
3. A copy bumped along the row's own axis stays in its slot with a nudge, one number along that axis, kept when the
   gap changes or the row moves. Moved any other way it leaves the row: same name, still a copy sharing the original's
   shape until made unique; its slot stays empty and nothing else moves.
4. An empty slot is drawn as a dashed outline only while you are inside the array; otherwise nothing shows.
5. The Properties panel (William: "I would prefer the word offset to position"; "the item that is highest in the
   hierarchy should hold the position"): only the top holder shows Position; anything inside a holder shows its
   Offset from it. A row shows its Position, gap and count; the first board shows Offset 0,0,0; a copy in its slot
   shows its Offset greyed (from the row) with its slot and nudge; a copy out of the row shows its own Offset from
   whatever holds it (or Position if nothing does). The same for assembly members.
6. An assembly holds its position; one member sits at zero in it: the first picked when it was made by shift/cmd-click,
   else (a box selection) the member in the corner closest to the origin; the others hold their place relative to it.
   If that member is deleted or leaves, the next takes over and nothing on screen moves. Mirrored members (whose hidden
   sources have no Placement of their own) move once with the assembly.
7. Point arrays: Napkin has none yet; build none. A47 says each copy will read its place off its point, and the points
   stay hidden in Napkin (the copy stands for its point).

Checks: the five checks the report lists as "a real gap" pass; a new scenario file covers row take-over (delete and
make unique), a nudge kept across a gap change, a copy moved off the row (name, link, empty slot), and both ways an
assembly picks its zero member; a quick-test step shows the dashed slot inside a row and not outside it; the full
feature suite and the full test pass.

Result line: what the row and assembly hold now; the take-over as built; the checks added.

Brief effort: files_read=6 questions=6 revisions=0 full=false
Kind: feature

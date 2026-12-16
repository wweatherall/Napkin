# Model history • following a move across a fork

William’s December 15 sketch shows two forks. In the second drawing a single old action joins the current path. The dot above that source stays hollow. That distinction matters because applying one operation and restoring the old branch produce different models (U01, U09).

## What Napkin shows today

![The current Model history panel, after applying one step](T348/current.png)

In the December 15 test the bench rail moved +15 mm, then +11 mm. Undo twice and move −23 mm. Apply only the +11 mm move. The result is −12 mm relative to the fork. Restoring the old +11 mm step would instead put the rail at +26 mm.

Both moves read “Move Bench rail · 11 mm”. The active line stops at the branch header. Only 7 pixels separate the two paths. The return line is squeezed between the edge and the current path. The 12-pixel resting rail is even denser. The earlier T348 notes about 40-pixel rows describe the panel, while rail ticks are 14 pixels apart.

## Draft from the running Godot prototype

| Before applying | After applying only +11 mm |
|---|---|
| ![Two forks, each with two inactive steps](T348/before.png) | ![The +11 mm source connects to its new copy, leaving +15 mm inactive](T348/after.png) |

These are captures of an isolated copy with one extra earlier fork to match the sketch. The app on main is unchanged.

- Give the active path one fixed lane. Bend older paths to the left so repeated forks use the same space. A filled dot on a dashed path marks the source of a replay. A solid return meets the new copy. The original source remains restorable.
- Use a green ring and a pale row for the current step. Reserve amber for pending work and red for refusals. Highlight both ends of a return on hover. The line records provenance and is never an extra undo edge.
- Align the action text across lanes. Show direction when known. For general moves prefer an axis and signed distance, or a vector in the detail view. Keep the full hit area and the picture modes from U07. Label the collapse control explicitly.
- Keep the resting rail narrow. Widen only when inspecting history. Short forks should be immediately legible. Long ones can fold to an action count, with an indicator for a return.

## Before implementation

The draft exercises two *successive* forks. Its two lanes are insufficient for nested forks and concurrent returns. Test a branch inside a branch, a folded source, two replay batches, scroll boundaries, both docks and transparent mode before settling lane allocation. Check the abbreviated branch label in the small panel. Retain the existing undo, redo, save, apply and restore semantics.

On the same 1280 × 800 test window the existing and prototype Model history scenarios each passed 43 checks. A 500-action scroll displayed 18 rows on main and 22 in the prototype. In one run the 95th percentile paint time rose from 1.02 to 1.31 ms. The comparison is a design check, not a performance guarantee.

## References

T348, T371, H569, William’s December 13 feedback (222510 and 230324) and December 15 drawing. The earlier GPT idea used 24-pixel rows, a pinned current step and a key. The draft uses 32-pixel text rows and keeps the existing offscreen locator so the model gets more space.

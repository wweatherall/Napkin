# H828 — Undo without building again what it has just put back (T584)

What FreeCAD's recompute after an undo costs, what each way of shortening it leaves wrong, and which objects it builds.
Findings: below, and H828's Result. Every object is compared (volume, area, faces, edges, box, place, every number and
text property, FreeCAD's element names, touched and error flags), and every board's world shape.

    probes/H828-undo/run.sh "now clean candidate valid" "door stack" "walk jumps refused" [out dir] [lanes]

Three FreeCADs at most, each in one of the Mac's shared test lanes; `lanes` splits the walk's steps, and the jumps, between runs. Modes (what is marked clean before the recompute): `now` nothing; `clean` everything;
`candidate` sketches and PartDesign features; `valid` the same, but not a step with an error; `cuts` candidate and
trims; `solids` cuts and Bodies; `worker` the worker as it is. The modes patch the worker, so they mean the same on
any later version, and `now` still measures the full recompute.

- `walk`: after every step, undo it, compare with the step before, do it again, compare. Door 51 steps, stack 49.
- `jumps`: 1, 2, 3, 5, 8, 12 and 18 back with a new Move in the same sync, against a fresh build; saved and reopened.
- `refused`: actions refused at once, and ones refused after FreeCAD has rebuilt the board.

The stack is one board, 20 pockets of different depths, fillet, chamfer, fillet, then a cut, a side push and a
thickness change.

## Findings (2026-12-24, CPU ms, one run each, load 10-25)

Before H823 was merged in:

| Recompute after undo | Door, 51 undos | Stack, 49 undos | Wrong |
|---|---|---|---|
| `now` | 3,048 | 3,108 | nothing |
| `candidate` | 2,773 | 511 | nothing |
| `cuts` | 2,650 | - | nothing |
| `solids` | 2,498 | - | a row, undoing step 39 |
| `clean` | 13 | - | the mirrored board b22, undoing the Moves at steps 34 and 35 |

With H823, the whole sync, `now` against `worker` (the change as merged): door 4,646 -> 3,916, slowest 735 -> 659;
stack 3,737 -> 515, slowest 1,479 -> 41. Nothing wrong in either, nor in the jumps or the refusals.

- The door's time is its trims: 23 `Part::Cut` rebuilt, 2.7 of 3.0 s. Marking them clean doesn't help: FreeCAD
  rebuilds a cut when anything it reads was rebuilt. Undoing a hide (steps 27, 28, 50) costs 0.2 to 0.4 s this way.
- A refused action's abort puts a fillet's shape back but not its error, so `candidate` leaves the fillet marked as
  failed. `valid` is right, and saves about 0.1 of 0.45 s on the stack, nothing on actions refused at once.

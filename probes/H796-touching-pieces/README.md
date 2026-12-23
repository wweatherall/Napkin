Measures what a Trim reads as one copy of a row that has cuts across it (T564); findings below and in H796's Result.

Run a script with `./run.sh <script.py>` (freecadcmd, clean settings), or `./show.sh` for its `##` lines only.

- `probe.py` (`BUNDLE=<ops.json>`): the pieces a "Piece of Boolean" filter let through in op 73 of William's bundle
  2026-12-22 221019. Board 14's had Board 20 too, the stub that touches it: distance 8.5e-14, shared volume 0. It prints
  nothing about filters now that the filter is gone; run it on 182e020b to see it.
- `small.py` (`ONLY=<part of a name>`): the same in small rows, with a board trimmed and with it cutting. On 182e020b a
  rail that cut a plain board took its stub's share too (107500 left, 115000 right), and any trimmed board of a straight
  row with a cut across it was refused. `want` is wrong for "edge to edge": a straight row of touching boards reads as one
  solid until it goes to points.
- `after.py` (`PART=small`, `CASE`, `THEN`): copies made unique, deleted, hidden or trimmed afterwards; `PART=bundle
  BUNDLE=<ops.json>` compares op 73 with plain cuts, board by board (equal).
- `op74.py` (`BUNDLE=<ops.json>`): op 74 is refused rightly. Its four stubs cut Board 5 at op 19 and share nothing with any
  target since.
- `primitives.py`: which native booleans pick one box's part out of a compound. Part::Common is empty, and valid, when
  the solids overlap or meet over part of a face; a Cut with an empty tool fails; a MultiFuse refuses one solid.
- `hidden.py`: a copy hidden in a row on points that has a cut across it has an empty world shape, also on 182e020b.

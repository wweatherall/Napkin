What a Trim does to the boards it cuts: their sizes, ties, links and dependency loops, before H784 and after it. Findings: brief H784's Result and the ruling it adds.

Run from the checkout: `probes/H784-trim-steps/run.sh <script.py> <case ...>`. Each case is its own freecadcmd, all at once,
printed in order. Nothing is written to a model. `NAPKIN_ROOT=<another checkout>` runs its worker (with `OLD=1`: a worker
from before H784 refuses the new field).

- `repro.py`: the built door and table (`probes/builds/`) replayed. `OLD=1` sends their Trims as they were made, else as the
  window sends them now. Cases: door_after_stiles, door_after_rails, mirror_*, table, table_one_by_one, table_longer_legs,
  row_copy, row_mirror. About 25 s for six at once.
- `structure.py`: the structure tried by hand on the door before it was built (cases link, binder, mutual).
- `stub.py`: William's own door from his feedback bundles (`NAPKIN_FEEDBACK`, read only). `b221102`, `b221346`: the top rail
  after each action (the stub past the stile). `d221102`, `d221346`: the whole door both ways, every board compared, with times.

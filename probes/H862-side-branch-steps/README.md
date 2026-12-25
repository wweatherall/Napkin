What telling which boards a typed size changed costs (H862).

A Properties edit used to say it had changed every board, so every board listed it as its own step. `Model._apply` now
compares each board's shape before and after: FreeCAD's own handle and place first, sizes only for a shape built again.
On 80 boards (half with a rounded edge) one typed size took 67.7 ms, 61.4 ms without the comparison. Measuring every
board's box, volume and area before and after had cost about 100 ms more.

    D=$(mktemp -d); WORKER=$PWD/worker freecadcmd -u $D/u.cfg -s $D/s.cfg probes/H862-side-branch-steps/marks_cost.py

# H699 board ties: the H687 door rebuilt with ties on, a stile moved 2"; findings in H699's Result.

`door_ops.py` builds the H687 five-panel door's ops as a person would draw them with H699's ties on (stiles; six rails
each drawn from the left stile's face to the right's, bottom and top from the corner; five panels drawn in the
openings 1/2" up; a tenon pulled off each rail end; each stile trimmed by every rail, `follow: true`).
`door_trial.py` builds it, lists every tie, moves the left stile 2" out and prints what changed.

Run from the Napkin checkout:

    T=$(mktemp -d); /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd -u $T/u.cfg -s $T/s.cfg probes/H699-ties/door_trial.py

Result (2026-12-20): every rail 2" longer (its tenon moved with its end), every panel 2" wider, the left stile's
mortises still where the tenons are (volume 687.625 in³ before and after); the move took 1.5-1.8 s with the
worker's whole refresh, 29 ties on 13 boards.

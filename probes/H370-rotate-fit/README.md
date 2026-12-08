# H370: what a live fit does when Rotate turns its board or its target alone; findings in worker/rotate.py (`fit_partner`) and H370's Result.

`refit_after_turn.py` builds a shelf fitted (Butt to plane) to a side, switches off Rotate's refusal, and turns one
of the two. Refit follows every small turn (G04): a valid solid whose square end reaches the side's face plane at its
new angle (that plane can meet the shelf just past a turned side's edge). A quarter turn of the shelf leaves the side's
face behind it: refit pauses the fit and the shelf stays 400 mm away. Rotate refuses that one turn (G10).
Results: `refit_after_turn.out.txt`.

Rerun from the Napkin checkout: `python3 tools/freecad_probe.py probes/H370-rotate-fit/refit_after_turn.py`

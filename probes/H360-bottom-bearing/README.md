Measures worker/profiles.py's `profile_cut` on an inside corner as a router bit with a bottom bearing (William, 2026-12-07), and `profile_add`, on a floor with a wall; findings are in [results.md](results.md) and the H360 brief's Result line.

## How to rerun

From the repo root: `python3 tools/freecad_probe.py probes/H360-bottom-bearing/probe.py`

`probe.py` builds a 200 x 120 x 24 board with a 24 x 60 wall (a straight one, and an L) through the real ops and prints each case's volume change, validity and the wall's face area.

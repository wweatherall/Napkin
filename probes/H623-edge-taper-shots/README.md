# H623 edge taper shots

Measures: board edge widths near, middle and far from the camera (the H623 taper, `EDGE_TAPER` in viewport/presenter.gd).
Findings: the brief's Result (H623). `before-*` is main's shader, `after-*` is with the taper.

Rerun: copy `h623_taper.gd` into `viewport/tests/quick/`, run `tools/quicktest.sh --section h623_taper --shots=<dir>`,
then delete the copy. The shots are `h623_near.png`, `h623_mid.png` (6 m), `h623_far.png` (20 m).
The regression check for the taper is `viewport/tests/quick/line_taper.gd` (`--section line_taper`).

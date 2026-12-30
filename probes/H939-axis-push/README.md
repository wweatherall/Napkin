# H939 — Axis-locked Push/Pull screenshots

Captured by `tools/quicktest.sh --section left_hand_keys:axis_push_lights --shots=probes/H939-axis-push`:

- `axis_push_before.png`: Push/Pull started on an upright 45° diagonal face (normal `(0.707, 0.707, 0)`), pulling perpendicular before locking an axis. Left-hand overlay lights **D (Red axis)** and **A (Green axis)** while dimming **W (Blue)** and **S**.
- `axis_push_locked.png`: After pressing **D**, **D (Red axis)** is outlined as selected, **A (Green axis)** remains lit, **W** remains dim, the dashed red axis guide appears, the tooltip reads `red axis (locked)`, and the preview sweeps every face corner equally along the red axis.

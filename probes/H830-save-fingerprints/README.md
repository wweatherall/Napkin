# H830 — Save fingerprints and drawings-only FreeCAD re-save detection (T584, T585)

Measures `Session.save()` (whole save, `finalize_fcstd`, content fingerprint, `model_digest`, `_build_gui_document`) and command-line FreeCAD re-save detection (`nothing`, `move_view`, `change_pad`, `rename_board`) on William's five-panel door (`tests/door/william-five-panel-door.json`, 17 boards, 164 objects, Plans page) and the 200-board fixture (`tests/scenario_fixture.json` x 40, 200 boards, 1,731 objects, Plans page). Findings are in H830's Response and `before.json` / `after.json`.

## How to rerun

```sh
H830_MODELS=door H830_OUT=scratch/door.json python3 tools/freecad_probe.py probes/H830-save-fingerprints/bench.py
H830_MODELS=big200 H830_OUT=scratch/big200.json python3 tools/freecad_probe.py --timeout 300 probes/H830-save-fingerprints/bench.py
```

## Results (median of 3 runs, CPU ms)

| Metric | Door before (`fc74546c`) | Door after (`H830`) | 200 boards before (`fc74546c`) | 200 boards after (`H830`) |
|---|---:|---:|---:|---:|
| Whole `Session.save()` | 358.6 | 119.0 | 3,845.2 | 1,150.7 |
| `finalize_fcstd` | 311.3 | 70.0 | 3,421.6 | 753.0 |
| Content fingerprint | 101.6 | 2.6 | 1,061.8 | 28.3 |
| `model_digest` at save | 76.7 | 0.0 (on demand) | 821.6 | 0.0 (on demand) |
| `_build_gui_document` | 28.2 | 3.2 | 262.9 | 32.2 |
| `freecad_save_info` on re-save | 178.7 | 100.2–133.5 | 2,153.9 | 1,055.2–1,425.4 |
| Re-save `nothing` / `move_view` `drawings_only` | `False` / `False` | `True` / `True` | `False` / `False` | `True` / `True` |
| Re-save `change_pad` / `rename_board` `drawings_only` | `False` / `False` | `False` / `False` | `False` / `False` | `False` / `False` |

# H934 — Rounded measurements in the box and tooltip

Pictures of rounded (`~`) lengths in `mm:1` showing 2-decimal mm values (trailing zeros dropped) in the measurements box and tooltip, verifying no clipping or overlap (T679).

- `guide_rounded.png`: Guide dragged 1.35 mm in `mm:1` shows `Parallel guide  ~1 mm (1.35 mm)` in the tooltip and `~1 mm (1.35 mm)` in the measurements box.
- `rect_rounded_pair.png`: Rectangle with a long pair of rounded lengths (`~100 mm (100.35 mm), ~50 mm (50.45 mm)`) expands the measurements box cleanly without overlapping `Dimensions` or clipping.

## Rerun

```bash
tools/quicktest.sh --section bugs_we_met:rounded_measurement_shows_decimals --shots=probes/H934-typed-pushes-and-decimals
```

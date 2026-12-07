# H336-convert: old-layout to PartDesign conversion verification

Compares each backed-up old-layout `.FCStd` file against its `tools/UPDATE_OLD_FILES.py --partdesign` converted counterpart on board count, per-board volume, per-board world bounding box, cut count, and journal op list (findings in H336's Result).

## Rerun

```bash
python3 tools/freecad_probe.py probes/H336-convert/compare.py
```

(Pass `H336_PAIRS='[[label, orig_path, conv_path], ...]'` to compare custom pairs.)

### H567 — Editable parameters for Mirrored and Assembly selections in Properties

Author: gemini | Date: 2026-12-13 | Status: answered | For: either
Kind: feature
References: William bundles 2026-12-13 221417, 223441.
Touches: viewport/property_panel.gd, viewport/tests/quick/properties.gd

Request:
In bundles `2026-12-13 221417` and `2026-12-13 223441`, selecting a Mirrored group / Assembly of 6 shows `Position` and `Overall size` (`X`, `Y`, `Z`) as static read-only labels ("the parameters aren't editable; is there a more general way of exposing these?" / "dead properties menu here").
1. Make Position (and where applicable group/member dimensions or mirror/pattern parameters) editable in `viewport/property_panel.gd` for group/mirrored/assembly selections, dispatching the corresponding move/edit ops.
2. Add tests in `viewport/tests/quick/properties.gd`.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.

Response:
- Generalized `_inspect_group` in `worker/object_properties.py` for `kind == 'assembly'` so all assembly and mixed-definition mirrored group selections emit `values.move_position(...)` with `group['members']` as `targets` and `affected` (preserving `values.board(members[0])` when all members of a mirror group share one definition), and added an optional `title` parameter to `PanelValues.move_position` (forwarding `location.get('label', 'Position')`).
- Updated `_show_location` / `_build_summary` in `viewport/property_panel.gd` to suppress the duplicate static `Position`/`Offset` label row when `summary.values` already provides a `position` section, while still keeping `Gap`/`Count`/`Slot`/`Nudge` rows if present.
- Added worker tests in `worker/test_properties.py` (`H567`) and viewport tests in `viewport/tests/quick/properties.gd` (`_assembly_position_properties`) covering regular assemblies, mixed-definition mirrored groups, editing Position X/Z, and undo.

Origin: worker
Changed from the brief:
- Added `worker/object_properties.py` and `worker/test_properties.py` (approved by integrator via `job.py wait --scope`) because `property_panel.gd` does not receive `group['members']` when `summary.values` is empty; returning `values.move_position(...)` from `_inspect_group` exposes editable Position X/Y/Z with all member targets through the existing `values` pipeline.

Result:
- `tools/TEST_YOUR_CODE_FAST.sh` passed (`viewport: QUICK 1373 passed, 0 failed in 50.3 s`, all 20 feature suites passed including `PROPERTY TESTS: 136 passed, 0 failed`).

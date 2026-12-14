### H-new-3 — Editable parameters for Mirrored and Assembly selections in Properties

Author: gemini | Date: 2026-12-13 | Status: open | For: either
Kind: feature
References: William bundles 2026-12-13 221417, 223441.
Touches: viewport/property_panel.gd, viewport/tests/quick/properties.gd

Request:
In bundles `2026-12-13 221417` and `2026-12-13 223441`, selecting a Mirrored group / Assembly of 6 shows `Position` and `Overall size` (`X`, `Y`, `Z`) as static read-only labels ("the parameters aren't editable; is there a more general way of exposing these?" / "dead properties menu here").
1. Make Position (and where applicable group/member dimensions or mirror/pattern parameters) editable in `viewport/property_panel.gd` for group/mirrored/assembly selections, dispatching the corresponding move/edit ops.
2. Add tests in `viewport/tests/quick/properties.gd`.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.

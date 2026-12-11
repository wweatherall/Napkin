### H450 — The negative axes' gaps as a live setting

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: small

Kind: feature
Brief effort: files_read=3 questions=0 revisions=0 full=true

References: H440 (gaps on round marks, `presenter.AXIS_GAP_FRAC` 0.1), I63 (live preferences, `preferences.gd`).
William, 2026-12-11: *"Regarding the grid lines, they look more stable now. Could you make a run able setting for
them."*

Today: the gap width is a constant (`viewport/presenter.gd` line 54, sent to `line.gdshader` as `gap_frac`).

Reading path: `viewport/preferences.gd` (DEFAULTS, LIMITS) → `viewport/live_preferences.gd` → `viewport/presenter.gd`
(`AXIS_GAP_FRAC`, line 436) → `viewport/tests/quick/preferences.gd`.

Touches: viewport/preferences.gd, viewport/live_preferences.gd, viewport/presenter.gd,
viewport/tests/quick/preferences.gd

Request:
1. A preference `AXIS_GAP_FRAC` (default 0.1; 0 = solid axes; a sensible upper limit) that changes the axes the
   moment the preferences file is saved, like the others.
2. If the faint far-away gaps (H440's follow-up) want their own setting (the coarsest level shown, or a fade
   distance), add it beside; say why.

What can fail:
- Change it in the file: the gap width changes without a restart; 0 gives a solid axis
  (`Check: viewport/tests/quick/preferences.gd`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`.

### H450 — The negative axes' gaps as a live setting

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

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

#### Response (sonnet-coder, claude-teak-1211-075017, 2026-12-11)

Branch `claude/h450-axis-gap-setting`, commit `ceaad0db`.

`preferences.json` now takes `tuning.AXIS_GAP_FRAC` (default 0.1, range 0 to 0.5). Saving the file re-gaps both windows' negative axes within the 0.5 s poll, no restart; 0 is a solid axis (the shader skips gaps at 0, `line.gdshader` `gap_frac > 0.0`). The status line says `Preferences: AXIS_GAP_FRAC 0.3` like the others; out of range is refused and keeps the last good value. `presenter.gd` keeps the constant as the built-in default and holds the live value as a static (`Presenter.axis_gap_frac`, the `Ties.lock_ms` pattern); `Presenter.set_axis_gap_frac` sets it on every live axis material (weak references, so a freed presenter's materials drop out). No new `m.x.y` reach-through: `live_preferences.gd` calls the static.

Request 2: no second setting. The far-away gaps already fade with the grid's own minor fade (`gap_minor_fade` = the grid's `minor_fade`, and the coarsest level is the grid's ladder below the axis length), so the axis gaps and the grid lines thin out together. A separate fade distance would let them disagree, which is what H440 set out to stop; if William wants the faint gaps sooner or later, the grid's fade is the one knob, and it's a separate job.

Test: `tests/quick/preferences.gd` checks the default 0.1 on `AxisNegX`, a live 0.3 with its status line, 0 (solid), 0.9 refused (keeps 0), and the default back when the key is left out. Planted fault (setter not touching materials): 3 fail. Note for the next test writer: the poll compares mtime and size, so two writes in the same second must differ in length (my first 0.25 matched the previous file's byte count and was never seen).

Changed from the brief: none beyond the four Touches.
For the integrator: no decision IDs; `Tunables` table in the decision log may want an AXIS_GAP_FRAC row.
Result: ceaad0db; quick 1225/0 viewport, feature tests green (PREFERENCES 201/0); preferences section 20/0.

### H546 — The slicer list as a preference (T352)

Author: Claude (integrator) | Date: 2026-12-13 | Status: answered | For: small

Item: T352
Completes: T352
Kind: feature (preferences)
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: H507 follow-up. `viewport/menus.gd` tries `SLICERS` in order (D03: Cura first) to open a 3MF; the list is a
constant, so someone whose slicer isn't on it, or who prefers another first, can't change it.

Touches: viewport/preferences.gd, viewport/menus.gd, viewport/test_preferences.gd, viewport/tests/quick/preferences.gd

Request:
1. `preferences.gd`: a top-level `"slicers"` in `DEFAULTS` (today's list, in today's order) beside `units` and `tuning`,
   validated in `load_from` like the others: a list of non-empty strings; anything else falls back to the default and
   says so the way a bad tuning value does. `write_defaults` writes it, so it shows in preferences.json for editing.
2. `menus.gd` reads the preference where it reads `SLICERS` today (tests still set `slicers` themselves); a change to
   preferences.json applies without a restart, as the tunables do.
3. `test_preferences.gd`: default, a custom order, and a bad value.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.

Response — `slicers` is a top-level preference (default = the old list, Cura first), validated in `load_from` (list of non-empty strings; otherwise keeps the last good list and reports "slicers must be a list of app names"), written by `write_defaults`, and shows in the "Preferences: ..." status when changed. `live_preferences._apply_preferences` hands it to `m.menus.slicers`, so a change applies without a restart; `Menus.SLICERS` is now `Preferences.DEFAULTS["slicers"]`. Tests: `_test_slicers` in test_preferences.gd (default, custom order, bad values, missing, write_defaults) and a quick step in quick/preferences.gd.

Resolution: Done. Quick test green (1361 passed, 0 failed). Result: merged-ready on claude/h546-slicers-preference.

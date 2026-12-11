### H471 — Preferences: an outside edit of the same length within a second is still seen

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: small

Kind: bug
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: H467, H450 (AXIS_GAP_FRAC applies on save); G01.

Today: `viewport/preferences.gd` notices an edit to `preferences.json` by mtime and size. A save that keeps the size
within the same second (0.1 → 0.2) is missed, by the app and by `test_preferences.gd`'s `write_text`.

Touches: viewport/preferences.gd, viewport/test_preferences.gd, viewport/tests/quick/preferences.gd

Request:
1. When mtime and size match, still notice a changed content cheaply (a hash of the file, read only when the poll
   would otherwise say "same"? or always: it's small; say which and why).
2. The test writes a same-length change within one second and sees it; plant the fault first (old poll fails it).

What can fail:
- Same-length edit seen (`Check: viewport/test_preferences.gd`).
- An unchanged file costs no reapply.

Result line: the check before and after.

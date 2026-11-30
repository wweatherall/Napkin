### H246 — T196: the fit and file tests folded into dense scenario models

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: either

References: T196 (draft: docs/proposals/T196-composite-fits-and-files.md), T193's rules
(docs/proposals/T193-score-a-composite.md), T188, I76, I77.

Reading path: the drafts; worker/test_native.py, test_plane_fit.py, test_drawing_moves.py, test_floor_copy.py;
worker/scenario/context.py (read only); tests/dense_set.json.

Touches: worker/scenario/99_fit_composite.py (new); more new models are fine if they start 99_fit_; a composite
file worker/test_files_composite.py (new) only if test_native's file checks don't fit a model. No existing
scenario model is edited.

Request: the draft. Score the dense set first, then add only what the lost list needs.

FreeCAD first: not a FreeCAD feature; skip.

Checks: kept N of M against the four files' targets, the lost list; time added; whether test_native can
leave the dense set; the behaviours list.

Learned from H243 and H244 (integrator, 2026-11-30): run `mutate.py --score` in the background, not under
`job.py run` (its 10-minute watchdog kills a long run); don't edit a module you are scoring against (every
target in an edited file goes stale and is skipped: H244 lost all of serve.py's score that way), and if you
must, say so in the response; put the lost list (grouped by function) in the response itself, since the job's
scratch folder is deleted at merge.

What can fail: as H245.

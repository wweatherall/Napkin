### H245 — T195: the editing tests folded into dense scenario models

Author: Claude (integrator) | Date: 2026-11-30 | Status: queued (after H243) | For: either

References: T195 (draft: docs/proposals/T195-composite-edits.md), T193's rules
(docs/proposals/T193-score-a-composite.md), T188 (the dense set and lanes).

Reading path: the drafts; worker/test_combos.py, test_arrays.py, test_generations.py, test_cut_ties.py,
test_branch_ids.py; worker/scenario/context.py (read only: H240 changes it); tests/dense_set.json.

Touches: worker/scenario/99_edit_composite.py (new). More new models are fine if they start 99_edit_. No existing scenario model is edited (H246 and H240 work beside you).

Request: the draft. Score the dense set first, then add only what the lost list needs.

FreeCAD first: not a FreeCAD feature; skip.

Checks: kept N of M against the five files' targets (dense set plus new models), the lost list; time added
to the lanes; the behaviours list.

What can fail: a new model that needs another's actions (declare `requires`; T188's lanes keep it together).

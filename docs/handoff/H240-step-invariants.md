### H240 — T190: every step of every scenario model keeps the invariants

Author: Claude (integrator) | Date: 2026-11-30 | Status: answered | For: either

References: T190 (draft: docs/proposals/T190-step-invariants.md, read it first), docs/proposals/dense-tests.md
"New dense tests" 2. After H238, which changes the same runner.

Reading path: the draft; worker/scenario/context.py (`Scenario.step`, `snap`, `only`, `ok`);
worker/test_scenario.py; 93_story.py (the reload and fresh-build checks done once today).

Touches: worker/scenario/context.py, worker/test_scenario.py, tools/gate.sh, worker/CLAUDE.md.

Request: the draft's four changes. The checker is written once and applies to every step (P44: per-model
copies defeat it). A step that intends to change boards beyond the ones its ops name says so; don't loosen
the invariant.

FreeCAD first: Part.Shape.isValid() and check() are FreeCAD's own validity tests; use them.

Checks: the draft's, each named, plus the times added.

What can fail: an existing model breaks an invariant on clean code (that's a finding: report the model and step;
fix if small, else Follow-up, with the invariant marked known for that step only, never switched off).

#### Response — Claude (claude-ash-1130-075942), 2026-11-30

Branch codex/h240-step-invariants, commit 02ec1ff. Codex wrote the checker and deep mode before running out of
credits. I kept them, and replaced the unused per-call helper with one hook on `Session.sync`, so every sync a model
makes (about 290, in any session, new models included) is checked, not only `step()`'s.

Verified (quick test passed on 02ec1ff; scenario 844/0 at level 1, 876/0 deep):
- `invariants: <model>: <n> steps kept every invariant` for every model.
- `invariants: an unnamed board changed is caught`, and `invariants: planted change undoes back to the fixture`.
- `invariants deep: <model>: reload and fresh build equal live at every step` for every model.
- Time, one unsharded scenario run: main 11.4-11.6 s; level 1 15.1-15.2 s (+31%, **misses the 10% target**);
  deep 72 s (invariants 4.1 s + deep 56.8 s). The level-1 cost is mostly a board snapshot before and after each sync
  (about 4 ms a snapshot) and FreeCAD validity (about 1.2 s). I did not cache snapshots between syncs: models edit
  FreeCAD directly between them.
- The gate itself was not run; deep was run by setting the same variable gate.sh now sets.

Findings (the invariants on clean code):
- 94_legacy_visibility, hide: hiding `shelf` in a pre-T28 file also hid its linked copy `shelf2`
  (`hasattr` on an App::Link answers for its source). Fixed; named check `old file: hiding a board leaves its
  unnamed linked copy shown`.
- 99_arcs, 99_circle, 99_plane_fit_flush, reload: grain on a square or tilted face changed axis on reopen, because
  edge lengths tied but for round-off. Fixed in `board_axes`; covered by the deep reload checks.
- 98_plane_fit_identity `f_side`: the test sent an old-format `face=4`, which was refused and unchecked; saving then
  made the file refuse to reopen. The op now uses a current face.

Changed from the brief: Touches four files; also edited worker/paint.py and worker/visibility.py; the brief's "fix if
small" (Codex had asked scope for these two and got no answer).
Changed from the brief: Touches four files; also edited numbered scenario models (`affects` declarations, the 94
check, the 98 op, 97's call counter ignoring the checker's rebuilds); the brief's "a step that intends to change
boards beyond the ones its ops name says so".

Follow-up: a refused op in an old format, once saved in the journal, makes the whole file refuse to open ("saved by an
older Napkin"; session.py `_check_no_legacy_ops`). Today's viewport doesn't send such ops, so the risk looks low.
Follow-up: cut level-1 invariant time (a cheaper `snap` volume/bounds read) if +3.6 s matters.
For the integrator: the gate's full feature suite is now deep, about 57 s more scenario work spread over its lanes.

Result: 02ec1ff; quick test passed, scenario 844 level 1 and 876 deep, 0 failed; invariants after every scenario sync, deep mode in the gate, grain-tie and legacy-hide fixes

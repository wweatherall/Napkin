### H240 — T190: every step of every scenario model keeps the invariants

Author: Claude (integrator) | Date: 2026-11-30 | Status: queued (after H238) | For: either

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

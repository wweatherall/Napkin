### H591 — Preserve profile orientation and offsets under turns and reflections (T273)

Author: cedar | Date: 2026-12-15 | Status: open | For: large, gemini
Kind: investigation
Item: T273
Completes: T273
References: T273, A03, P111
Brief effort: files_read=5 questions=0 revisions=0 full=true

Today (2026-12-15): 99_moved accepts two known wrong boxes. A 140 by 90 rectangle turned 90 degrees about Z still spans 140 along X. An offset polygon mirrored across X lands 26 mm low in Y. scenario.moved imports appear confined to tests.
Reading path: worker/scenario/99_moved.py _probe_frame and its two cases, worker/scenario/moved.py transform_ops, worker/test_op_contracts.py, worker/common.py plane construction. Trace the actual move and mirror paths independently.
Touches: worker/scenario/moved.py, worker/scenario/99_moved.py, worker/test_op_contracts.py (not worker/test_scenario.py: scenario-local changes only)

Request:
- First separate a test transformation error from a modelling defect. Compare actual FreeCAD geometry with independently transformed original corners or vertices under both operations. Exercise the real application operations as controls. Report which path breaks.
- Fix the scenario transformation as indicated. Carry implicit axes through rotations and account for handedness, local offsets and winding on reflection. Keep original operation inputs unchanged. Replace legacy acceptance with strict checks against independent geometry, including an inverse transform and a non-axis-aligned control. Do not change saved model interpretation to make a helper pass. If production breaks, supply a minimal failing regression and identify the responsible code before broadening scope.

Checks: Run worker/test_scenario.py with --models 99_moved.py under FreeCAD plus worker/test_op_contracts.py. Verify no tolerated FINDING for either case. Expected rect bounds (-114,13,31) to (-24,153,41), polygon Y 36.587 to 59.413 within existing tolerance. Run python3 tools/job.py test. Report before/after evidence and remaining limits in the response.

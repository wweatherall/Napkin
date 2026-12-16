### H592 — Verify fresh shop drawings and exercise the actual PDF renderer (T274)

Author: cedar | Date: 2026-12-15 | Status: open | For: large, gemini
Kind: investigation
Item: T274
Completes: T274
References: T274, G02, H249
Brief effort: files_read=6 questions=0 revisions=0 full=true

Today (2026-12-15): viewport/main.gd already passes model_path and prefers FreeCAD’s python. drawing.py reads the FCStd journal. The bookcase scenario uses python3 and skips PDF and PNG on this Mac because it probes CairoSVG.
Reading path: viewport/main.gd export_drawing and _run_drawing_script, worker/serve.py drawing sync, worker/drawing.py, worker/test_drawing.py PYTHON and worker/scenario/99_bookcase.py compose_drawing and check_drawing.
Touches: worker/scenario/99_bookcase.py, worker/test_drawing.py, worker/drawing.py, worker/test_drawing_ids.py (not worker/test_scenario.py: scenario-local changes only)

Request:
- Reproduce the skip first. Exercise File > Drawing on a fresh disposable model through live sync with no old status.json or generated outputs, then edit and export again. Verify dimensions and journal revision, cut list and destination names. Report any difference between UI and test paths.
- Align the bookcase interpreter and checks with the real renderer. Require valid PDF and PNG from a clean directory on this supported Mac. Preserve SVG, cut-list, hidden board and missing journal checks. No false pass from stale files or unrelated Cairo availability. Fix confirmed drawing defects in scope.

What can fail:
- A sync reply arrives before current geometry and journal are on disk. Check: `worker/test_drawing.py` verify the edited revision and dimensions with no legacy inputs.
- Missing or failed renderer leaves stale output. Check: `worker/scenario/99_bookcase.py` and the missing-journal negative case.
Checks: Run python3 worker/test_drawing.py and the FreeCAD scenario worker/test_scenario.py --models 99_bookcase.py. Show actual PDF and PNG checks ran. Run python3 tools/job.py test. Report before/after evidence and remaining limits in the response.

### H513 — Leaving a model is one path with one guarantee

Author: comitatus-03 (integrator) | Date: 2026-12-12 | Status: answered | For: medium

Kind: bug
Brief effort: files_read=4 questions=0 revisions=0 full=false

Builds on: H511 (the prompt words), H507 (serve.py)

References: T342; G09; W13 (one worker for every window); H511 (the failed-save prompt's words).

Reading path: `viewport/save_prompts.gd` (Close waits for the save and asks on failure) →
`viewport/model_files.gd` switch_model and reset_model_state → `worker/serve.py` (the idle save, line ~565) →
docs/protocol.md (save).

Touches: viewport/model_files.gd, viewport/save_prompts.gd, worker/serve.py, viewport/tests/quick/leave_model.gd (new), worker/test_link_composite.py

Request:
1. A probe first. Switch models (New, Open, a recent file) while an edit is still unsent or unconfirmed, and while the
   old model's save fails (a read-only folder). Write down what is lost or not reported.
   What it is for: Close protects work but switching models doesn't, and switching is the more common way to leave.
2. Give New, Open, recent, Close and Quit one leave-model step: send what's unsent, wait for the worker's save, and
   ask on failure as Close does. Only then reset the document.
3. In `serve.py` the autosave waits for 0.25 s of quiet across all windows, so work in one window can put off another
   model's save. Add a per-model longest-unsaved time after which that model saves anyway. Make it a tunable in the
   decision log's Tunables table.
4. A quick test in `viewport/tests/quick/leave_model.gd`: switching with an unconfirmed edit keeps it in the saved
   file, and a failed save asks before switching. A worker test: a busy window doesn't hold off another model's save
   past the tunable.

What can fail:
- A switch with an unsent edit loses it.
- A failed save on switch goes unreported.

Result line: what the probe found, and the step every way of leaving now goes through.


Response:
- Probe (read, not run in a window): `switch_model` reset the document at once. `Document.reset` drops `dirty`, so an
  edit not yet sent was lost, and an unconfirmed one was left to the worker's idle save with no save-failed report
  reaching the new model's window (the old model's `owners` entry goes; the failure had nobody to tell).
- One step: `save_prompts.request_leave(then)`. Quit/Close (`request_close`) and `files.switch_model` (New, Open, recent)
  all go through it: flush the units box, `doc.begin_close()` (sends what's unsent, waits, worker `flush`), on a
  failed save the Close question (Retry / Close without saving / Cancel), then `then` (close the window, or enter the new model).
- Worker: `SERVE_MAX_UNSAVED_S` (5 s, Tunables row) - `unsaved_since` per path; busy windows no longer hold a model's save off past it.
- Tests: quick section `leave_model` (unconfirmed edit kept; failed save asks, Cancel stays, then switches), worker check in
  test_link_composite.py. Quick green.

Changed from the brief:
- Tests outside Touches that switched models and then waited on `m.doc.opened` now also wait on `not m.prompts.leaving()`
  (harness.gd, quick_runner.gd, models, move, outside_save, preferences, save_failure, units, suites/shell); status_line waits for the save first;
  outside_save drops a faked pending outside save before a switch and clears the broken-file one at its end (leaving waits on an open outside save, as Close does).
- docs/protocol.md and viewport/CLAUDE.md one line each.
- `m.prompts.request_leave` in model_files is a reach-through: main.gd (not in Touches) would need to hand model_files the prompts.
- The status line still says "saving X before closing…" while a switch waits (status.gd not in Touches).

Result: switching models was lossless only by luck; New, Open, recent files, Close and Quit now all go through `request_leave`: send, wait for the save, ask on failure, then leave.

### H513 — Leaving a model is one path with one guarantee

Author: comitatus-03 (integrator) | Date: 2026-12-12 | Status: queued (after H511, H507) | For: medium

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

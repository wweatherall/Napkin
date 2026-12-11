### H436 — Window cleanup 1b: one owner for the status line (architecture plan Phase 1b)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium

Kind: refactor
Brief effort: files_read=8 questions=0 revisions=0 full=true

Completes: T329 (in part: Phase 1b)

References: `docs/proposals/architecture-plan.md` Phase 1b; architecture review 2026-12-11 Part 1 item 2
(`ui_sync.text` is written from seven files). William, 2026-12-11: *"queue up 1A, 1B, and 2A."* G13, G20.

Today: the status line (`ui_sync`) is written from `main.gd`, `history.gd`, `model_files.gd`, `save_prompts.gd`,
`worker_process.gd`, `measure_box.gd` and `ui.gd`, each with its own colours; which message wins depends on order.

Reading path: `docs/proposals/architecture-plan.md` (Phase 1b) → every `ui_sync.text` writer (grep) →
`viewport/rejections.gd` → `viewport/palette.gd` → the quick sections that read the status line.

Touches: viewport/status.gd (new), viewport/main.gd, viewport/history.gd, viewport/model_files.gd,
viewport/save_prompts.gd, viewport/worker_process.gd, viewport/measure_box.gd, viewport/ui.gd, viewport/palette.gd,
viewport/tests/quick/status_line.gd (new)

Request:
1. First record today's message sequences as checks (opening, saving, a rejection, waiting for FreeCAD, a worker
   restart, a typed value FreeCAD works out): what the line says, in what colour, in what order.
2. Then one `status.gd` owns the line and its colours (from the palette); every other file asks it. Its priority
   between messages is written down in one place.
3. What you see doesn't change, except where step 1's checks show two writers fighting: name each such case.

What can fail:
- Step 1's checks pass before and after the move (`Check: viewport/tests/quick/status_line.gd`).
- No file but `status.gd` writes `ui_sync.text` (`Check: viewport/tests/quick/status_line.gd`, a grep check).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`; the new quick section.

Response — Codex, 2026-12-11

Branch `codex/h436-status-line-owner`, tested code `0f8f7c92`. The baseline commit `a0aae335` passed all 27 checks for opening, saving, rejection, FreeCAD catch-up, worker restart and worker-evaluated lengths. The final section passed all 29 checks in light and dark appearance. Its source check found eight scripts with direct status writes at the baseline and zero outside `status.gd` at the tested commit.

`status.gd` owns the label and its priority rules, with colours from `palette.gd`. The save indicator beside it continues to show disk state.

Behaviour choices: Opening could carry over the previous error colour, so a new open starts with the theme's quiet colour (G20).
Behaviour choices: Length evaluation and errors could carry over green from a confirmation, so evaluation uses the quiet colour and length errors use red (G20).
Behaviour choices: A late length error could replace a rejection, so the error only updates its own evaluation message (G10).
Behaviour choices: A routine sync confirmation could overwrite the message about saving before close, so the closing message keeps the line through routine confirmation (G09).
Behaviour choices: Canceling a close could erase a newer rejection, so Cancel only clears its own closing message (G10).

Changed from the brief: `viewport/test_units.gd` and `viewport/tests/quick/preferences.gd` now set up status through its owner; these fixtures had direct label writes.
Changed from the brief: `viewport/CLAUDE.md` now identifies the status line owner; Godot generated both new scripts' `.uid` files and the commit hook regenerated `docs/dependency-map.md`.

Follow-up: The baseline and clean quick logs both report a pre-existing Push/Pull feature-test script error at `viewport/test_tool_context.gd:815`. The test invokes the removed `Presenter.drop_confirmed_drafts` method and still exits successfully.

Result: 0f8f7c92; clean quick gate 1193 viewport checks with zero failures, status section 29/0 in light and dark; status text, palette colours and message priority have one owner.

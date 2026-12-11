### H436 — Window cleanup 1b: one owner for the status line (architecture plan Phase 1b)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: queued (after H435) | For: medium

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

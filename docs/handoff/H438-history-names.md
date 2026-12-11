### H438 — Name each history by what it is: model history, and board, array, component history (architecture review item 4)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: queued (after H431) | For: small

Kind: refactor
Brief effort: files_read=5 questions=0 revisions=0 full=true

Completes: T329 (in part: Part 1 item 4)

References: architecture review 2026-12-11 Part 1 item 4 ("history" means six things). William, 2026-12-11:
*"Ooh, we could do component history, board history, array history, etc. Call it by what it is. And then model
history is the whole thing."* G05 (one name per idea), U01, U04, U06, U07.

Today: the global tree is "History" (H429-H431: `history_tree.gd`, `history_rail.gd`, `history_panel.gd`); a board's
steps in Properties are "History (Step K of N)" (`property_panel.gd`, H424); `history.gd` is really "apply FreeCAD's
answer" (it dissolves in Phase 3a; leave its name alone here).

Reading path: `viewport/history_tree.gd`, `viewport/history_rail.gd`, `viewport/history_panel.gd` →
`viewport/property_panel.gd` (the History block) → `viewport/CLAUDE.md`, `worker/CLAUDE.md` (where they're named).

Touches: viewport/history_tree.gd, viewport/history_rail.gd, viewport/history_panel.gd, viewport/property_panel.gd,
viewport/document.gd, viewport/main.gd, viewport/ui.gd, viewport/CLAUDE.md, worker/CLAUDE.md,
viewport/tests/quick/properties.gd

Request:
1. What you read in the app: the global panel and rail say **Model history**. The Properties block says what the
   selected thing is: **Board history** for a board; **Array history**, **Component history** (a group of boards,
   A53), and so on, where those get a history block; name each by the kind `board_kinds` reports.
2. In the code: rename the three files to `model_history_tree.gd`, `model_history_rail.gd`,
   `model_history_panel.gd` (and their classes, signals and the guides' lines). Leave `history.gd` alone.
3. No behaviour change.

What can fail:
- Every label reads as item 1 (`Check: viewport/tests/quick/properties.gd`, and the model history quick sections).
- Nothing is left named the old way except `history.gd` (`Check: tools/TEST_YOUR_CODE_FAST.sh` passes; say what you
  grepped for).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`.

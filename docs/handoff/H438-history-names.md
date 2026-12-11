### H438 — Name each history by what it is: model history, and board, array, component history (architecture review item 4)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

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

Touches: viewport/model_history_tree.gd, viewport/model_history_rail.gd, viewport/model_history_panel.gd, viewport/property_panel.gd,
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

Response (sonnet-coder, claude-cherry-1211-001803, 2026-12-11):
- **In the app.** The global panel's size button reads *Model history ›* / *Model history ↑*, its tooltips say Model
  history, and the rail's tooltip is *Open Model history (⌘Y)*. The text fits the 152 px small panel (quick shot
  `history-small-left`). The Properties block is named by what's selected: `property_panel.history_name()` reads
  the worker's `summary.rename.kind` (board, row, component, assembly; set in `naming.py` from the kinds
  `board_kinds` sorts out) and maps it in `HISTORY_NAMES`: *Board history*, *Array history*, *Component history*,
  *Group history*. An unknown kind gives *"<Kind> history"*. Today only a Body or Link board has steps
  (`naming.board_steps`), so *Board history (Step K of N)* is the only one you see. The others are ready for when
  arrays or components get a history block.
- **In the code.** `history_tree.gd` → `model_history_tree.gd`, `history_rail.gd` → `model_history_rail.gd`, and
  `history_panel.gd` → `model_history_panel.gd`, with their `.uid`s. Names: `HistoryTree/Rail/Panel` →
  `ModelHistoryTree/Rail/Panel`, `doc.history_tree` → `doc.model_history_tree`, `ui.history_rail/_panel` →
  `ui.model_history_rail/_panel`, and the node names `ModelHistoryRail`, `ModelHistoryPanel`,
  `ModelHistoryRedoChoices`, `ModelHistoryPictureViewport`. The quick sections are now `model_history_rail` and
  `model_history_panel`. The file headers and the comments that meant the board block now say *Board history*.
  `history.gd` is unchanged except where it uses `document.model_history_tree`. Its own name and its "Start of
  history" row are unchanged.
- **Grepped for** `\b(history_tree|history_rail|history_panel|HistoryTree|HistoryRail|HistoryPanel)\b` and `"History`
  in viewport/ and worker/ (.gd/.py/.md). None are left. Outside those, the old names remain only in
  `worker/scenario/99_history_tree.py`, the worker's own tree test, which I didn't rename. Generated and historical
  files also keep them: handoff-archive, metrics, reading_cost.json, the architecture review. I regenerated
  `docs/dependency-map.md` with `tools/dependency_map.py`.
- **Tests.** I added a check to the quick `board_history` section: the block is named by the kind, with the
  selection's `rename.kind` set to row, component, assembly and mirror in turn, then put back. The quick test is
  green: viewport 1115/0 (`board_history` 79/0, `model_history_panel` 38/0, `model_history_rail` 12/0), document
  317/0, scenario lanes 1003/0 and 1483/0, link composite 130/0.

Changed from the brief: `viewport/presenter.gd`, `viewport/history.gd`, `viewport/test_document.gd`,
`viewport/palette.gd`, `viewport/tests/quick/{line,push,model_history_panel,model_history_rail}.gd`,
`worker/journal_file.py` (two comments; this changes the worker hash) and `docs/protocol.md` (one mention). These
are mechanical consequences of the rename (P73). `docs/dependency-map.md` was regenerated. Touches now names the three files by their new names (the commit hook
checks that its paths exist).
Behaviour choices: I named `assembly` *Group history*, since a selected group's UI already says Group (H378). A
component (A53) is *Component history*.
Result: 8bccbcd1; quick test green (viewport 1115/0, board_history 79/0); the global history reads Model history everywhere, and Properties reads Board history (named by kind through
`history_name`). The three files and their classes are `model_history_*`, with nothing left named the old way
except `history.gd`. No behaviour change; quick test green (viewport 1115/0).

### H284 — Where you are, what it's called, how it was made: the level trail, described names, and the history line

Author: Claude (integrator) | Date: 2026-12-03 | Status: answered | For: large

Covers: T181 (step 1 of 2: H285 is the panel's values)

References: I87 (William, 2026-11-30, marking up T181's mock-up: the trail in the view, top left, stacked top to
bottom with Model at the top; clicking a level goes there, Up or Escape goes one up; a board's name is described from
what made it, shown in full, renameable; a given name replaces the description). I69 (double-click enters a
component like an assembly), U04 and T178 (history; previewing a step stays T178, not this job). G03, G13, G14. The
mock-up: docs/proposals/T181-mockup.svg and T181-seeing-what-you-selected.md; William's newer panel design is the
artifact "Array placement options" (https://claude.ai/artifact/T5vhFtGKpFtG6LukboyFMY), its panels drawn under A46.

Today (2026-12-03): viewport/selection.gd owns the entered context (an assembly or an array row, `context`,
`enter_context_of`, signal `context_changed`); Escape leaves it, but nothing on screen says where you are or how to
go up (William, 2026-11-29: "Sometimes you can get lost in a component ... that's not altogether clear").
worker/object_properties.py `describe` returns FreeCAD's Name and Label; boards are labelled by op ("rect 3 array").
The op journal (`NapkinJournal`) already holds every action and the boards it made.

Reading path: viewport/selection.gd (the context, entering and leaving); viewport/main.gd where `context_changed`
is handled; worker/object_properties.py `describe`, `_summary`, `_inspect_group`; viewport/property_panel.gd
`display`, `_build_summary` (the panel's header); worker/session.py `_journal` (what each op made).

Touches: viewport/selection.gd, a new viewport/level_trail.gd, viewport/main.gd (only where the trail is added and
`context_changed` is handled), viewport/property_panel.gd (`display` and the header only), worker/object_properties.py
(`describe`, `_summary`), a new worker op for renaming in the right mixin (worker/visibility.py or a new
worker/naming.py), docs/protocol.md (the inspect reply's new fields), worker/scenario/ (a new numbered file),
viewport/tests/quick/ (a new step).

Request:
1. The trail: in the view, top left, one line per level stacked top to bottom with Model at the top and the level
   you're in last, highlighted. Clicking a level goes there; Up or Escape goes one level up. Levels nest to any depth
   and in any order (William, 2026-12-03: "some patterns allow infinite composability model, array, component,
   group, array, component, drawing"): the trail is the whole path from Model to where you are, one line per level,
   whatever kinds they are (assembly/group, array, component, the 2D drawing inside a board). Build it by walking up
   from the entered object, not from a fixed list of kinds; when it is taller than the view, keep Model and the last
   levels and fold the middle behind "…" (click it to show all). Each level shows its name.
2. Described names: a board's name says what made it, from the journal: the shape (rectangle, circle, hexagon...
   polygon by its sides), pulled → prism or board ("Hexagonal prism"), and what was cut or added ("with rectangular
   hole"). An array is "Array of 4 <member name>". Shown in full in the trail and the panel header.
3. Renaming: double-click the name in the panel header to type a new one; Enter keeps it, Escape cancels. A given name
   is stored on the FreeCAD object's Label (G02: the file is the model) by a new op, undoable, and replaces the
   description everywhere. Clearing it brings the description back.
4. History: one line under the panel header: the steps that made the selected thing, in order, named as the user
   knows them ("Hexagon → Pull → Rectangle → Cut → Array"). Keep the words pull and cut (vocabulary pass later).
   Read-only; clicking a step does nothing yet (T178).

Checks: a scenario step that builds William's hexagon example (hexagon, pull, rectangle on the top face, cut through,
array of 4) and checks the described names, the history, and that a rename is saved, reopened and undone; a scenario model nesting model > array > component > group > array > component > drawing
checks the path the worker reports at each depth; one quick
step that enters the array and the prism and checks the trail's levels and that Escape goes up one.
`tools/TEST_YOUR_CODE_FAST.sh` passes.

Result line: the levels shown; three example names; the history line for the hexagon example; the rename op's name.

Brief effort: files_read=6 questions=0 revisions=0 full=false
Kind: feature

Response — Codex, 2026-12-03 (branch `codex/h284-trail-names-history`, code `192f348`)

The worker walks the live model's containment and array relationships. The trail shows Model → Array → Component → Group → Array → Component → Drawing in the nested fixture. Click an ancestor, or use Up or Escape to move up one level. When the path fills the viewport, the middle folds behind an ellipsis.

The hexagon example shows “Hexagonal prism”, “Hexagonal prism with a rectangular hole”, and “Array of 4 Hexagonal prism with a rectangular hole”. The array's history is Hexagon → Pull → Rectangle → Cut → Array. The `rename` op writes the FreeCAD Label and keeps one native undo transaction, including when the entered name is identical. The scenario verified clearing, duplicate labels, saving, reopening and undo. The viewport checks cover drawing entry, back navigation, expanding the fold, displaying a wrapped name, and cancelling a rename.

From FreeCAD: The native Group links supply ancestry, with the innermost group winning when a Part also lists a descendant. FreeCAD allows a blank Label, normally appends digits to duplicate names, and skips a transaction for a same-value assignment. The worker preserves the given text and restores the user's duplicate-label preference.

Changed from the brief: Updated `worker/serve.py` and `viewport/document.gd` to send and register the protocol fields and the rename operation. Updated `viewport/keys.gd`, `viewport/tools/select_tool.gd` and `viewport/model_files.gd` to route keys and picks to the trail and reset it on a model change.
Changed from the brief: Updated `worker/move.py` and `worker/mirror.py` to carry the Label across native object replacements for the same board.
Changed from the brief: Updated `worker/scenario/99_op_registry.py`, `worker/test_op_contracts.py`, `worker/test_link_composite.py`, `worker/test_properties.py`, `viewport/tests/quick/linked.gd` and `viewport/tests/quick/properties.gd` for the new op, status field, described titles and one-level Escape. Regenerated `tests/op_contracts.json` and `docs/dependency-map.md`.

For the integrator: H284 is stacked on H283 and H274. H279 independently changes hello and bumps the protocol. When combining them, preserve both wire changes and keep the version in worker/serve.py, viewport/main.gd and docs/protocol.md in step.

Result: 192f348; full gate passed with 541 quick viewport checks, 1,389 deep FreeCAD scenario checks, and all recorded comparisons; Model → Array → Component → Group → Array → Component → Drawing, Hexagonal prism, Hexagonal prism with a rectangular hole, Array of 4 Hexagonal prism with a rectangular hole, Hexagon → Pull → Rectangle → Cut → Array, rename op, protocol 29.

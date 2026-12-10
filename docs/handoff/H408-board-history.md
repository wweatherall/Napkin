### H408 — Board history scrubbing in Properties: step through a board's 3D features (T312)

Author: Gemini (integrator) | Date: 2026-12-09 | Status: open | For: large

Item: T312
Completes: T312
Kind: feature
Brief effort: files_read=5 questions=0 revisions=0 full=true

References: `docs/proposals/T312-board-history.md` (H405 design + probe `probes/H405-board-history.py`), William's 2026-12-09 answers on all 4 questions (recorded in `03_Past_Decisions/work/T312.md`). G01 (feel first), G02 (ordinary editable FreeCAD features), G07/G20 (colours: neutral grey/white ghost for later steps, avoiding amber/violet/red), G09 (never lose work, undo crosses sessions), G10 (rejected/broken downstream steps say why), G13 (show what an edit will change before it does).

Today:
- `viewport/property_panel.gd` (`piece_history` line 31, `history_scroll` line 114, updated at lines 194–197) renders a read-only breadcrumb string joined from `sum.get("history", [])`.
- `worker/naming.py` (`ModelNames._history` line 331) builds that flat label list from the journal, omitting `fillet`/`chamfer`/`loft`/`sweep`/`profile_*`.
- `worker/object_properties.py` (`PanelValues.board` line 457) builds the Properties payload for a board.
- `viewport/document.gd` (`add_op` line 463, `remove_op` line 493, `undo` line 522) stores one op per Undo step and does **not** currently group or coalesce undo entries.
- `worker/serve.py` line 32 is `PROTOCOL_VERSION = 56`.

Reading path:
`docs/proposals/T312-board-history.md` → `worker/object_properties.py` (`PanelValues.board`, `PanelValues.read`) → `worker/naming.py` (`_history`) → `worker/export.py` (`mesh_of`, `board_mesh_file`) → `worker/model.py` (`op_*`) → `worker/serve.py` (`PROTOCOL_VERSION`) → `viewport/document.gd` (`add_op`, `remove_op`, `undo`) → `viewport/property_panel.gd` (`piece_history`, `_build_summary`) → `viewport/presenter.gd` (`mat_ghost` / `selection_view.mat_ghost`).

Touches: worker/model.py, worker/object_properties.py, worker/naming.py, worker/export.py, worker/session.py, worker/serve.py (`PROTOCOL_VERSION`), worker/op_contracts.py, tests/op_creations.json, docs/protocol.md, viewport/document.gd, viewport/main.gd (`redo`), viewport/property_panel.gd, viewport/presenter.gd, worker/scenario/99_board_history.py (new), viewport/tests/quick/properties.gd

Request:
Implement `docs/proposals/T312-board-history.md` with William's four decisions:
1. **3D shape step list from FreeCAD (`worker/object_properties.py`, `worker/naming.py`)**:
   - Export the selected board's ordered 3D `PartDesign::Feature` chain (the features in `body.Group` that can be `body.Tip`, including base Pad, later Pads/Pockets, Fillets, Chamfers, Loft, Sweep, Edge profiles — **3D shape steps only**; non-shape ops `Paint`, `Move`, `Rotate`, `Turn Grain` stay in their existing Property sections).
   - Give each step a plain woodworking/Napkin label + short detail (as in `T312-board-history.md` §3: e.g. `Rectangle & Pull`, `Circle cut`, `Round edges`, `Chamfer edges`, `Edge profile`, `Loft`, `Sweep`), its stable feature name, whether it is active (`<= Tip`), whether it is the current `Tip`, and whether it is valid (or its error message if a downstream feature failed after an earlier edit).
2. **Rollback op & persisted `Body.Tip` (`worker/model.py`, `worker/op_contracts.py`, `tests/op_creations.json`, `worker/session.py`, `worker/serve.py`, `docs/protocol.md`)**:
   - Add a `set_board_tip` op (bump `PROTOCOL_VERSION` 56 → 57 and run `tools/protocol_map.py`) that sets `body.Tip` to the target feature (matched by feature name/index in the 3D chain; latest restores the last feature) and recomputes the body.
   - **Save while rolled back (William Q2):** Keep `body.Tip` as-is when saving `.FCStd` (FreeCAD natively persists `Body.Tip` while keeping all later features intact in `body.Group`). On reopen, the board opens at the saved `Tip` and can still be scrubbed forward to the latest step.
   - **Edits while rolled back (William Q1):** Editing a parameter or adding a new 3D feature (Push/Pull, Fillet, etc.) while rolled back operates at `body.Tip` (inserting before later features, matching FreeCAD's `Body.Tip`). When returning to latest, if a later feature fails to resolve (`isValid() == False`), flag that step in red with a clear message (G10) rather than silently failing or crashing.
3. **Ghost of later steps (`worker/export.py`, `viewport/presenter.gd`)**:
   - When `body.Tip` is earlier than the final 3D feature in `body.Group`, export the final feature's mesh (from `last_feature.Shape`, which remains intact in `body.Group`) alongside the board so the viewport draws a faint translucent neutral grey/white ghost of the finished silhouette (avoiding amber, violet, and red per G07/G20).
4. **Interactive History block in Properties (`viewport/property_panel.gd`)**:
   - Replace the static `piece_history` breadcrumb with the compact interactive **History** block from `T312-board-history.md` §3–4:
     - Scrub slider (`Step K of N`), Previous/Next (`◀` / `▶`) buttons, clickable step rows (active step highlighted, later steps dimmed/italicized), and a **`Latest`** / **`Return to latest`** pill button shown whenever rolled back (`active_step < total_steps`).
     - When rolled back (including after reopening a rolled-back file), show a clear notice: `"Viewing step K of N — new cuts will insert before <next step>"` (G13).
5. **Coalesced Undo on scrub (`viewport/document.gd`, `viewport/main.gd`) (William Q4)**:
   - `Document` does not group undo today. Implement coalescing for `set_board_tip` in `Document`:
     - Scrubbing records a `set_board_tip` op right away (remembering `prev_tip`, the step before this coalesced scrub began).
     - Consecutive scrubs on the **same board** (when `ops.back()` is already a `set_board_tip` for that board) replace that trailing op in place (preserving its original `prev_tip`) so dragging 5→4→3→2 is **1 Undo step**, not 4.
     - If the user scrubs back to `prev_tip` (e.g. 5→2 then back to 5), remove that trailing `set_board_tip` op so **0 Undo steps** remain and the document stays clean.
     - Pressing `Cmd+Z` immediately after scrubbing 5→2 jumps straight back to 5; scrubbing 5→2 then making a cut produces 2 Undo steps (undo cut → Step 2; undo again → Step 5).

What can fail (P42; touches saving, reloading, `Body.Tip`, and undo):
- Saving with `Body.Tip` rolled back must persist `Body.Tip` and keep all later features in `body.Group`; reopening must show the rolled-back solid + ghost and allow scrubbing forward to the latest step (`Check: worker/scenario/99_board_history.py`).
- Editing a dimension or inserting a new cut while rolled back must update the earlier step cleanly and recompute later steps when returning to latest; an invalid downstream feature must report its error cleanly instead of crashing (`Check: worker/scenario/99_board_history.py`).
- Coalesced undo must collapse 5→4→3→2 into 1 Undo step, drop a 5→2→5 no-op to 0 Undo steps, and keep 5→2 + cut as 2 distinct Undo steps (`Check: viewport/tests/quick/properties.gd`).
- Protocol bump must stay in sync with `docs/protocol.md` (`Check: python3 tools/protocol_map.py --check`).

Checks:
- `python3 tools/protocol_map.py --check`
- `tools/TEST_YOUR_CODE_FAST.sh`
- New scenario `worker/scenario/99_board_history.py` covering: step listing (3D steps only), rolling `Tip` back/forward, ghost export of later steps, saving & reopening while rolled back, editing/inserting at an earlier step + returning to latest, and broken-downstream-step reporting.
- Quick viewport checks in `viewport/tests/quick/properties.gd` covering: History slider / `◀` / `▶` / click row / `Latest` button, rolled-back banner, ghost visibility, and coalesced Undo (multi-step scrub = 1 Undo, round-trip scrub = 0 Undo, scrub + edit = 2 Undos).

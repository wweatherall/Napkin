### H442 — Properties: clicking out of a field applies the edit (fix)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

Kind: fix
Brief effort: files_read=2 questions=0 revisions=0 full=true

References: William's feedback bundle `2026-12-10 224850` (*"when you click out of the text box, it should try to
apply the edit"*); I36; G01.

Today: Properties' fields apply on Enter only (`viewport/property_panel.gd`: `text_submitted` at lines 677, 819, 825,
997); clicking elsewhere leaves the typed value in the box, unapplied. Rename cancels on focus-out (line 127).

Reading path: `viewport/property_panel.gd` (each field's `text_submitted`, `submit_value`) → `viewport/tests/quick/properties.gd`.

Touches: viewport/property_panel.gd, viewport/tests/quick/properties.gd

Request:
1. Leaving a field with a changed value (a click elsewhere, Tab) applies it exactly as Enter would. An unchanged
   value does nothing. Esc still puts the old value back.
2. A value that doesn't parse shows the reason as Enter does, and leaves the box as typed.
3. Rename: apply on focus-out too, for the same reason.

What can fail:
- Type a new length, click the 3D view: the board changes, one undo step (`Check: viewport/tests/quick/properties.gd`).
- Click in and out without changing anything: no op (`Check: viewport/tests/quick/properties.gd`).
- Esc after typing: the old value back, no op (`Check: viewport/tests/quick/properties.gd`).

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`.

Response (sonnet-coder, claude-larch-1211-005129, 2026-12-11; branch claude/h442-apply-on-focus-out, commit 629ed895):
- `property_panel.gd`: new `_apply_on_leave(input)` on every editable field (X / Y / Z sizes, inline Position,
  the value rows through `submit_value`, the native fields). It remembers the last applied text; on focus-out a
  changed value re-emits `text_submitted`, so it goes down exactly Enter's path (same op, same error message for a
  value that doesn't parse, box left as typed). Unchanged: nothing. Esc puts the last applied text back, takes
  the key (so it doesn't also clear the selection) and leaves the field.
- A field removed because a new snapshot arrived applies nothing: its closure keeps the snapshot it was built
  for and skips if `data` has moved on, so a stale value can't land on a different board.
- Godot only moves focus to another control that takes it, so clicking the 3D view left the box focused. The
  panel's `_input` releases focus on a mouse press outside the focused field (its own LineEdits only).
- Rename: focus-out renames when the text changed, else cancels as before; Esc still cancels.
- Verified: new `_leave_applies` in quick/properties.gd (click the view after typing 150: board 150 long, one op,
  undo back; in and out unchanged: no op and focus gone; Esc after typing 170: old text back, no op, selection
  kept; rename by clicking out: one rename op). Planted bugs: no Esc revert -> 2 fail; no rename on leave -> 1 fail;
  without the `_input` release -> 3 fail.
Behaviour choices: a click outside the field (3D view, labels) leaves it, as a Mac text field does; G03.
Behaviour choices: Esc reverts and leaves the field rather than staying in it; G03 (Mac fields end editing on Esc).
Result: 629ed895; quick 1129/0 (properties section 34/0); fields and rename apply on leaving the box, Esc reverts

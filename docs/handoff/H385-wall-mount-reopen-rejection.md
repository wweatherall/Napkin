### H385 — William's wall mount loses a board on reopen: new_board with a fit fails "type must be int, not float"

Author: Claude (integrator) | Date: 2026-12-08 | Status: open | For: large

Kind: bug (saving / reloading)
Brief effort: files_read=5 questions=0 revisions=0 full=false

References: William's feedback bundle `2026-12-08 204843` ("a thing that was here is gone now. There was a box with a
slant in it that is no longer here"); its session_notes.json rejection: `nb2_ad10adb8c2eb0780f8335baa6d38d99c:
TypeError: type must be int, not float (and 34 actions that built on it)`. The model is
`04_Napkin_Drawings/wall mount.FCStd` (committed in 5d02d684 and on main now: both still hold nb2 in Document.xml,
so nothing is lost from the file: the ops fail to build). G09, G10, G11.

Today: on reopen the worker log
(`~/Library/Application Support/Godot/app_userdata/Napkin/worker.log`, around line 4543) shows
`WORKER op failed: {"body":"b2_0337…","distance":27.325000763,"fit":{"face":{…},"fit_mode":0,"target_body":"b1_18c1…"},
"id":"nb2_ad10…","target":{"rect":"r2_bf1f…"},"type":"new_board"} -> TypeError: type must be int, not float`, then every
op on b2 fails (`unknown body`), and `uf1_… unfit -> unfit: axis must be an integer` (axis 2 arrives as a float). So an
integer field (fit_mode, axis, or one passed on to a FreeCAD integer/enum property) reaches Python as a float after a
save and reopen: JSON from Godot writes every number as a float, and something between the file's journal and the op
handlers no longer turns them back. The rejection then dropped the board from William's screen, which looks to him like
lost work.

Reading path: worker/op_contracts.py (the `integer` kind, line ~53) and worker/model.py (the contracts for fit_mode and
axis, lines ~38-65); worker/push.py ~467 (new_board's fit: `fit_mode=fit.get("fit_mode", 0)`); worker/plane_fit.py ~1093
and ~1384 (`MODES[spec.get("fit_mode", 0)]`); where the journal is read back on open (worker/session.py, the Meta
journal, A44); `git log -S fit_mode -- worker` for what changed recently (H370 rotate, H346, H343, H318).

Touches: worker/op_contracts.py, worker/model.py, worker/push.py, worker/plane_fit.py, worker/session.py,
worker/test_op_contracts.py, worker/scenario/ (one new numbered scenario file)

Request:
1. Reproduce first, from William's own file: open a copy of `04_Napkin_Drawings/wall mount.FCStd` (copy it into your
   `scratch/`, never edit his) the way the app does, and show the same rejection. Say in the response which field is
   the float and where it became one (the journal on disk, or a step after reading it).
2. Fix it at the narrowest place that makes every integer-kind contract field accept a whole-number float (2.0) as the
   integer it is, everywhere ops come in (sync and reopen alike), so a file saved by any earlier Napkin keeps opening
   (G09: never lose work). A non-whole number (2.5) for an integer field is still refused with the contract's message
   (G10), so bad ops don't build something odd.
3. Add a scenario that saves and reopens a model with a new_board fit and an unfit (fit_mode and axis written as floats
   in the journal, as Godot writes them) and checks both build. Name it in the response.
4. Check William's copy reopens with all 40+ ops built and b2 present; say how many ops built before and after.
5. Don't touch William's file in `04_Napkin_Drawings/`: once this merges, it will open correctly as it is.

What can fail (P42):
- The journal on disk has floats for integer fields written by every past version: the fix must accept them on reopen,
  not only on new syncs. Check: your new scenario.
- A field that must stay a float (distance, radius) must not be rounded: only fields whose contract kind is integer
  change. Check: the existing contract tests (`worker/test_op_contracts.py`) still pass.
- A real non-whole value for an integer field is still refused with a reason, leaving nothing behind (G10).

FreeCAD first: not a FreeCAD feature; note in the response which FreeCAD call raised "type must be int" if it was
FreeCAD's.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`; the new scenario; `worker/test_op_contracts.py`.

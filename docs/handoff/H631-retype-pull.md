### H631 — Typing a number right after a pull changes its distance (T402)

Author: opus-integrator | Date: 2026-12-18 | Status: answered | For: small
Kind: feature
Item: T402
Completes: T402
References: T402, T390, G03

Today (2026-12-18): H619 (merged 77f477ca) lets /N typed right after a finished pull redo it at that share
(push_tool.gd `accepts_idle`, `_amend_share`, `begin_amend`: same action, same history step). A plain number typed
then does nothing. In SketchUp, typing a number after a Push/Pull changes the distance of the one just made (G03).
Touches: viewport/tools/push_tool.gd, viewport/tests/quick/push.gd
(not viewport/test_tools.gd: cases go in tests/quick/push.gd)

Request:
- A number (with units, as the value box takes) typed right after a pull finishes redoes that pull at that distance,
  as the same action and history step, the way /N does. A linked pull becomes a plain one (the typed number is the
  tool's own number, P103's tape rule).
- Only until the next action or tool change, as /N.
- Tests in tests/quick/push.gd: retype after a plain pull, after a linked pull (link gone), after Undo (nothing to
  retype), and /N still working.

---

**Response (haiku-coder, claude/h631-retype-pull, 2026-12-18):** Done. A number typed right after a finished pull (plain, with units, or arithmetic) redoes that pull at that distance: same ID, same history step, same count of ops, as /N does. Implemented in `push_tool.gd`: `accepts_idle` takes digits, units and arithmetic while the pull is still the last action (`_retypable`: the op exists and `is_last`); `typed()` routes a plain length to `_amend_pull`, which goes through `begin_amend` like `_amend_share`. Tests in `tests/quick/push.gd` (`_retype_after_pull`, three sections: `retype_pull` 3/0, `retype_tape` 2/0, `retype_undo` 1/0). Quick test on 4f37f077: 1618 passed, 0 failed; `_share_after_pull` (/N) still passes.

Changed from the brief: a fitted whole-board end (a `fit` op) takes a typed distance as a plain pull, replacing the fit, mirroring `_amend_share`'s /N path; the brief didn't cover fits. Read "linked pull" as a tape-linked pull (H620's `tape`); a pulled end linked by a face snap (`to_face`) becomes a plain pull at the typed distance, as a typed distance already does (I40).

Behaviour choices: a typed distance replaces a face-snapped end's link and a fit (I40's measured-number rule, P103); a zero distance is refused with a note rather than dropping the pull.

Follow-up: none.

For the integrator: merge as normal; no docs changed besides this entry.

Result: 4f37f077; quick 1618/0 (retype sections 6 checks, /N share section unchanged and passing); push_tool.gd accepts_idle/typed/_amend_pull and the three retype sections in tests/quick/push.gd.

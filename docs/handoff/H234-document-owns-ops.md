### H234 — T184: the document is the only thing that adds to the op list

Author: Claude (integrator) | Date: 2026-11-29 | Status: answered | For: either

References: T184 (draft: docs/proposals/T184-document-owns-ops.md, read it first), A23, H200 (its feedback: a new op
prefix needs a counters entry in document.gd), docs/integrator.md "A job adding a tool or an op also lists the places
that pin them". William, 2026-11-29: "Ok that sounds good."

Today: five places outside `viewport/document.gd` write to the op list, each making its own ID and syncing its own
way: `viewport/selection.gd` (`_hide_op` line 273, make assembly 327, make unique / detach 344, `delete_selected` 353),
`viewport/tool_context.gd` `append()` line 240 (which also runs the push filter for push_pull, new_board and
resize_stock), and `viewport/main.gd` line 682 (property edit, fit, unfit, through main's `ops` property that
forwards to `doc.ops`). Briefs that add an op keep missing `document.gd`, `tool_context.gd` and `presenter.gd`
(H200, H212, H232).

Reading path: the draft; viewport/document.gd (`next_id`, the counters, `remove_op`, `take_redo`, the redo key);
viewport/tool_context.gd (`append`, `_push_filter`); viewport/selection.gd (the four actions); viewport/main.gd
(the `ops` property at line 31 and the property-change handler around line 675); tools/check_architecture.py.

Touches: viewport/document.gd, viewport/tool_context.gd, viewport/selection.gd, viewport/main.gd,
viewport/test_document.gd, viewport/test_tool_context.gd, tools/check_architecture.py, tools/test_check_architecture.py,
ARCHITECTURE.md.

Request: one function in `document.gd`, `add_op(type, fields, sync_now := true) -> Dictionary`, is the only way an op
is added outside undo/redo and worker replies. It makes the ID (with the type's prefix, so the counters entry lives
next to it), adds a copy, emits a signal (`op_added(op)`) and syncs unless told not to. The five places call it;
what each adds (type, fields, ID prefix) is unchanged, so nothing William sees changes. `tool_context.gd` keeps
running the push filter before it calls `add_op(..., false)` (tools draw first, then sync). `main.gd`'s `ops`
setter stays for tests and loading, but nothing outside `document.gd` appends to it. A check refuses a commit where a
non-test file other than `document.gd` writes to a document's ops (`.ops.append`, `.insert`, `.erase`, `.remove_at`,
`.clear`, `.append_array`, `ops = `); test files may.

Checks: each of the five former paths adds the same op as before (type, fields, prefix) and syncs as before; the push
filter still runs for push_pull, new_board and resize_stock and not for others; undo and redo after each are
unchanged; `op_added` fires once per op; the architecture check fails on a planted `doc.ops.append(...)` in a
non-test file and passes on one in a test file.

What can fail (P42: the worker link): an op added while a sync is in flight must queue as today (`dirty`), not send
twice; an op added with `sync_now = false` and never synced (a tool cancelled) must not leave the redo stack or
the counters out of step. Name the check for each.

Architecture: add a line for `add_op` and the rule that only `document.gd` writes the op list.

Response — Codex (codex-ash-1129-220517), 2026-11-29:

Architecture: Only `viewport/document.gd` writes the desired op list. `add_op` owns the op-type prefixes and the counters they seed. It reserves an ID, copies the fields, records the op, emits `op_added`, and can request a sync. The loader and test setter forward to `replace_ops`.
Architecture: `tool_context.gd` runs the push filter on the worker payload before `add_op`. The returned draft uses the same ID and the original tool fields. Tools draw and then call `sync`. Selection and Properties also request sync after their existing local updates.
Architecture: The architecture check examines changed non-test viewport scripts in the staged commit or PR head and refuses direct op-list writes. Worker op-contract validation remains authoritative.

Branch `codex/h234-document-owns-ops`, code commit `1c5859e`. The full merge gate passed with 525 viewport checks,
zero known failures and the recorded suite comparison. The 12 architecture tests passed, including a staged
`doc.ops.append(...)` refused by the commit hook's entry point and test scripts with direct writes accepted.
The selection and Properties tests verified the fields, ID prefixes, add signal, sync, undo and redo for
each action. The tool tests verified the three push-filter types and the untouched draft target.
`add_op during a sync marks dirty without a second send` and its reply checks cover queued work. The
`cancelling an unsynced add` checks cover the redo key and the retained ID reservation and serial.
Earlier parallel runs missed a Rectangle click, and the baseline viewport run on main missed Pocket Floor
checks. The single-window rerun and the full gate on the committed branch both passed all 525 viewport checks.

Changed from the brief: `viewport/tools/arc_tool.gd`, `circle_tool.gd`, `line_tool.gd`, `move_tool.gd`,
`polygon_tool.gd`, `push_tool.gd`, `rect_tool.gd`, and `viewport/appearance.gd` now get the op ID from
the document. Returning it from the adapter supplies the ID for the tools' drafts. Rectangle and Move pass
their reserved ID when recommitting a typed amendment.
Changed from the brief: `viewport/test_selection.gd` uses the real document with a stand-in client so its
fixture exercises the new selection call without reimplementing ID allocation.
Changed from the brief: `02_Habits/WHEN_WATCHED_CODE_IS_COMMITTED_CHECK_THE_MAP.py` propagates the guard's
exit status to the commit hook. The guard's reuse of the GDScript scanner regenerates `docs/dependency-map.md`.
Changed from the brief: `viewport/CLAUDE.md`, `viewport/tools/CLAUDE.md`, and
`docs/specs/T88-tool-interface.md` describe the new append return and ID ownership.
Changed from the brief: The draft sketches a viewport contract check. This job checks the action type
when choosing its prefix. Field validation and rejection use the worker's existing checks.

For the integrator: Update step 2 of “Lifecycle of an edit” in ARCHITECTURE.md to read “The tool records
the op through document.gd:add_op, then renders its draft through presenter.gd.” The module map line was generated.

Result: 1c5859e; full merge gate passed, 525 viewport checks and 12 architecture checks; document owns new op IDs and writes, with draft timing and undo/redo verified

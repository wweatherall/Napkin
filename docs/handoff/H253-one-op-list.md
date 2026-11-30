### H253 — T203: the model file keeps one op list

Author: Claude (integrator) | Date: 2026-11-30 | Status: open | For: either

References: T203; A45 (read it: `python3 tools/log.py show A45`); A44. William, 2026-11-30: "Yes. Stop writing
NapkinOps."

Why: `NapkinOps` (the successful ops, as compact JSON in the .FCStd's Meta) came first, ~2026-11-23, so a reload
could read exactly the ops a given save held while the journal was still a side file. Since A42 the journal lives
in the same Meta with the same list plus each op's result, so every save writes the list twice. Its one reader,
`Session._file_ops`, already falls back to `NapkinJournal` and gets the same answer for every file Napkin saved
since 2026-11-27. Nothing outside Napkin reads it (integrator, `git grep`).

Reading path: A45; worker/session.py `save`, `_file_ops`, `_open_existing` (the `raw_meta_ops` check);
worker/update_old_files.py (where it renames and upgrades `ShopSketchOps`/`NapkinOps`); the checks that name
NapkinOps: `git grep -n NapkinOps -- worker`.

Touches: worker/session.py, worker/update_old_files.py, worker/test_outside_save.py, worker/test_link_composite.py,
worker/test_properties.py, worker/test_op_contracts.py, worker/test_update_old_files.py, worker/CLAUDE.md,
docs/protocol.md, ARCHITECTURE.md.

protocol.md and ARCHITECTURE.md are shared: write `Architecture:` lines in your response instead of editing them.

Request:
- `Session.save` no longer writes `NapkinOps`; a file that has one keeps it until its next save, which drops it
  (say whether `meta.pop` is enough: FreeCAD keeps Meta items it isn't given).
- `_file_ops` reads the journal only; the `raw_meta_ops` check in `_open_existing` goes.
- The updater: a key nobody reads doesn't need upgrading; drop `NapkinOps` and `ShopSketchOps` when it rewrites a
  file, unless a file could have NapkinOps but no journal at all (neither in Meta nor beside it). Check the
  fixtures and say what you found.
- The checks that test NapkinOps fallbacks ("invalid NapkinOps JSON falls back...", "NapkinOps with a different
  revision...") become the same rules for the journal where one isn't already checked ("a journal whose revision
  isn't the file's falls back to no ops", "an unreadable journal falls back to the live revision"); delete the ones
  that only tested NapkinOps. Keep a check: "a save writes no NapkinOps, and a file that had one opens with the same
  ops".

Checks: the files above, the full feature suite with the deep scenario lane (it saves and reopens after each step).
Say how many bytes a save of the scenario fixture model shrinks by.

Result line: lines removed, bytes saved per save, checks changed.

### H590 — Keep Napkin’s safely after losing the original worker (T271)

Author: cedar | Date: 2026-12-15 | Status: answered | For: large, gemini
Kind: bug
Item: T271
Completes: T271
References: A36, G09, T271, P42, A35, P90
Brief effort: files_read=9 questions=0 revisions=0 full=true

Today (2026-12-15): Reproduced with disposable models. In worker/test_link_composite.py use fresh open, sync board_ops(300), flush, measure thickness(outdir,"b1") = 18. freecad_save(m, add=12), capture hash and wait_outside. Control stays connected. Crash case calls worker.kill(), w.drop(), worker=worker.restart(), w=Window(worker.port). Both ask keep_mine then sync board_ops(300)+second(200), flush. Both keep an exact aside and b2. Control b1 stays 18 mm. Replacement silently keeps 30 mm.
Reading path: viewport/document.gd on_link_up, send_keep_mine, on_keep_mine_reply, viewport/save_prompts.gd on_outside_keep_failed and outside_choice. worker/serve.py on_keep_mine -> session_for -> worker/session.py _open_existing, then keep_both and save_pending. See worker/test_link_composite.py mine and viewport/test_document.gd reconnect cases.
Touches: worker/serve.py, worker/session.py, worker/test_link_composite.py, worker/protocol_spec.py, docs/protocol.md, viewport/document.gd, viewport/save_prompts.gd, viewport/test_document.gd, viewport/tests/quick/outside_save.gd, viewport/worker_process.gd, tools/protocol_map.py

Request:
- First add the failing crash regression and control. Investigate whether the exact pre-conflict Napkin document can be recovered, including prior external geometry and undo floor. Implement safe recovery when provable. Never assume the same path, revision, or replayed action list proves ownership of the original base.
- When unprovable refuse before writing, keep the outside file intact and pending window actions recoverable, hold automatic writes, and present a usable recovery path without a retry loop. Say “Napkin couldn’t recover its original model. FreeCAD’s file is unchanged. Your pending edits are still in this window.” only when true. Handle uncertain completion accurately. Preserve the normal live Keep path with its exact aside, Use FreeCAD’s version and Plans branch behavior. Automatic reconstruction of Plans branches (H530) stays separate.
- If changing wire messages update protocol, version and pins. Report the recovery evidence, guarantees and limits, test failure before and result after. No user files.

What can fail:
- Worker replaced during wait or before first keep: fresh session opens the wrong base. Check: `worker/test_link_composite.py` verify geometry after reopening or explicit refusal with bytes unchanged, both versions accounted for and pending actions retained.
- Worker dies after keep before reply, repeated reconnect or late reply: retry must not overwrite a newer outside save, duplicate actions or falsely announce success. Check: `viewport/test_document.gd` and `worker/test_link_composite.py`.
- Copy/save fails, user retries or closes: no automatic write through the hold or unreported loss of pending edits. Check: `viewport/tests/quick/outside_save.gd`.

Checks: Cover all cases above including a successful same-worker control and a replacement with the path already opened. Run python3 tools/job.py test including save/undo coverage.

Origin: H063 brief — outside-save `keep_mine` handler in `worker/serve.py` (`4240411b`) called `session_for(path)` without checking whether the worker held the pre-conflict session.

Result: Guarded `keep_mine` on replacement/external sessions, added idempotent retry when a prior `keep_mine` save is proven on disk (`base_rev` + `NapkinContentSha256`), held automatic writes and stopped retry loops on unrecoverable refusal with the exact recovery prompt, and bumped `PROTOCOL_VERSION` to 74.

Response:
- **Recovery evidence, guarantees, and limits**:
  - When the original worker dies, its in-memory `Session` and `_autosaves` are lost and FreeCAD's save has overwritten `model.FCStd` on disk. Replaying actions on a fresh document cannot prove ownership of the original base and would lose prior external geometry (`undo_floor > 0`).
  - `worker/session.py` adds read-only `inspect_disk_state(path)` (validates `NapkinJournal`, `NapkinRev`, and `NapkinContentSha256` without opening FreeCAD).
  - `worker/serve.py` `on_keep_mine` checks:
    - If `path not in w.sessions`: if `inspect_disk_state(path)` proves `not external` and `rev > base_rev` (meaning a prior `keep_mine` already completed on disk before the worker died), it opens the saved Napkin file and returns `ok: True, aside: None, rev: s.rev` without creating a bogus aside or overwriting a newer outside save. Otherwise (FreeCAD's file on disk, missing `base_rev`, or `rev <= base_rev`), it refuses before writing with `ok: False, recoverable: False`. Missing or corrupt files raise and report the actual read error rather than claiming FreeCAD's file is unchanged.
    - If `path in w.sessions` with no new outside save (`path not in w.held` and `not w.outside(...)`): if `s.external` (e.g. replacement worker already opened FreeCAD's file) or `s.rev < base_rev`, it refuses with `recoverable: False`; if `not s.external` and `s.rev > base_rev`, it returns the completed `keep_mine` reply without a second aside.
  - `viewport/document.gd` sends `base_rev: saved_rev` in `keep_mine`, ignores stale `keep_mine` replies by `seq`, sets `outside["keep_unrecoverable"] = true` and `outside["hold_sync"] = true` on `recoverable: false`, and stops retrying `keep_mine` on `on_link_up()`.
  - `viewport/save_prompts.gd` displays `"Napkin couldn’t recover its original model. FreeCAD’s file is unchanged. Your pending edits are still in this window."` for `keep_unrecoverable`, removes the "Keep Napkin's" retry option (offering "Use FreeCAD's version" or "Keep edits in window"), and blocks `outside_choice("mine")` from looping.
- **Protocol**: Bumped `PROTOCOL_VERSION = 74` in `worker/serve.py`; added optional `base_rev?: number` to `keep_mine` request and `recoverable?: bool` to `failures["keep_mine"]` in `worker/protocol_spec.py`; regenerated and verified `docs/protocol.md` with `tools/protocol_map.py --check`.
- **Test failure before & result after**:
  - Before fix: `worker/test_link_composite.py` reproduced the bug (`FAIL H590 replacement worker refuses Keep Napkin's before writing and leaves FreeCAD's file intact`: returned `ok: True` and overwrote `keep_crash.FCStd` with a `.freecad-...` aside).
  - After fix: `python3 tools/job.py test` passed (`LINK COMPOSITE TESTS: 141 passed, 0 failed`, `DOCUMENT TESTS: 335 passed, 0 failed`, `viewport: QUICK 1395 passed, 0 failed`, all feature suites green).

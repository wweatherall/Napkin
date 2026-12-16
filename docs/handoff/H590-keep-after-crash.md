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

Result: gemini/h590-keep-after-crash; job.py test passed (LINK COMPOSITE 144/144, DOCUMENT 335/335, QUICK 1396/1396); guarded keep_mine with positive session_id and NapkinKeepToken identity, uncertain-retry reporting without claiming unchanged, and exact unrecoverable recovery prompt.

Response:
- **Recovery evidence, guarantees, and limits**:
  - When the original worker dies, its in-memory `Session` and `_autosaves` are lost and FreeCAD's save has overwritten `model.FCStd` on disk. Neither path, revision (`rev > base_rev` or `rev == base_rev`), nor replaying ops proves ownership of the pre-conflict base or preserves prior external geometry (`undo_floor > 0`).
  - **Positive identity**:
    - `worker/session.py` assigns every live `Session` a random `session_id`, writes `NapkinKeepToken` into `Document.xml` Meta (covered by `NapkinContentSha256`) on `keep_mine` saves (cleared on ordinary saves), and exposes read-only `inspect_disk_state(path)` returning `rev`, `external`, and `keep_token`.
    - `worker/serve.py` `open_reply` and `on_keep_mine` return `session_id`. `on_keep_mine` treats a session as live only when `session_id` matches `w.sessions[path].session_id` (or, for direct callers omitting `session_id`, `path` is already in `w.sessions` with an active outside change). Otherwise it inspects disk read-only: only a non-external file whose `NapkinKeepToken` equals this request's `keep_token` proves this exact Keep attempt already landed (returning `ok: True, aside: None, rev, session_id` with no overwrite and no second aside).
    - If unprovable: on a first attempt (`retry: false`) with a readable disk file, refuses before writing with `ok: False, recoverable: False, uncertain: False` and `"Napkin couldn’t recover its original model. FreeCAD’s file is unchanged. Your pending edits are still in this window."`. On a retry (`retry: true`) after a lost worker, refuses before writing with `ok: False, recoverable: False, uncertain: True` and `"Napkin lost the FreeCAD worker while saving your version and can’t confirm whether the file on disk was updated. Your pending edits are still in this window."` (never claiming unchanged when completion is uncertain). Missing/corrupt files raise and report the actual read error.
  - **Window hold & recovery prompt**:
    - `viewport/document.gd` stores `session_id` from `open`/`reload`/`keep_mine`, generates a unique `keep_token` per Keep attempt and reuses it with `retry: true` on `on_link_up()`, ignores stale `keep_mine` replies by `seq`, and on `recoverable: false` sets `outside["keep_unrecoverable"] = true`, `outside["keep_uncertain"] = bool(resp.get("uncertain", false))`, and `outside["hold_sync"] = true`, stopping further retries or automatic writes.
    - `viewport/save_prompts.gd` displays the exact unchanged or uncertain recovery message (never claiming unchanged on uncertain retries), removes the `"Keep Napkin's"` retry button, offers `"Use FreeCAD's version"` or `"Keep edits in window"`, and blocks `outside_choice("mine")` from looping.
- **Protocol**: Bumped `PROTOCOL_VERSION = 74` in `worker/serve.py`; added optional `session_id` to `OPEN` and `keep_mine` reply, `session_id?`/`keep_token?`/`retry?` to `keep_mine` request, and `recoverable?`/`uncertain?` to `failures["keep_mine"]` in `worker/protocol_spec.py`; regenerated and verified `docs/protocol.md` with `tools/protocol_map.py --check`.
- **Test failures before & results after**:
  - Initial crash regression before fix: `worker/test_link_composite.py` failed (`ok: True`, overwrote `keep_crash.FCStd` with FreeCAD's 30 mm board).
  - Return-note regressions before positive-identity fix: all 3 failed on `518082e8` (`keep_swap_hi` no session returned `ok: True, rev: 2`; `keep_swap_hi` after reopen returned `ok: True, rev: 2`; `keep_swap_same` after reopen returned `ok: True, rev: 2` and overwrote disk with a `.freecad-` aside).
  - After fix: `python3 tools/job.py test` passed (`LINK COMPOSITE TESTS: 144 passed, 0 failed` including real lost-reply, different valid Napkin docs with `rev > base_rev` and same-rev after reopen, and uncertain retries; `DOCUMENT TESTS: 335 passed, 0 failed`; `viewport: QUICK 1396 passed, 0 failed`; all feature suites green).

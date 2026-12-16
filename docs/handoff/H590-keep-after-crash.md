### H590 — Keep Napkin’s safely after losing the original worker (T271)

Author: cedar | Date: 2026-12-15 | Status: open | For: large, gemini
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

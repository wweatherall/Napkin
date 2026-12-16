# T375 — Preserve both histories after a worker restart

H530 follow-up. Review the session checks from H590 before assigning this job. H590 handles Keep Napkin’s. This case uses reload with branch=true.

## Reproduction on 3cee61dc

Using the helpers in worker/test_link_composite.py, create a disposable model, sync board_ops(300) and flush. Copy the file and use freecad_save(copy, add=12) to simulate FreeCAD editing the original board. In Napkin sync board_ops(300)+second(200) and flush. Replace the model with the edited copy. Wait for outside_save with freecad=true. The FreeCAD file now has one 30 mm board. The Napkin session has two 18 mm boards.

Ask for reload with branch=true and an outdir. In the crash case call worker.kill(), w.drop(), worker=worker.restart(), w=Window(worker.port) immediately before the request, then retry the same command with a fresh sequence after the error.

| Case | Reply | First thickness | Saved operations | FreeCAD branch parent |
| --- | --- | --- | --- | --- |
| Live worker | Success | 18 mm | r1 pp1 r2 pp2 | pp1 |
| Restart, first attempt | Refused, file unchanged | — | — | — |
| Restart, second attempt | Success | 30 mm | r1 pp1 | root |

Both successful replies report branched=true. Both files embed the exact outside snapshot. Only the control preserves the second board in the active history. The outside save already replaced the disk model before the crash. This test does not establish permanent loss of all recovery sources.

## Why retry changes the result

worker/serve.py on_reload computes resumed before calling session_for, which opens the external file and caches it before the first refusal. On retry that cached session passes the presence check. Session.record_freecad_save saves against the wrong history. viewport/document.gd on_reload_reply then accepts the returned actions, replacing those before the reload boundary. In the UI, on_outside_failed offers a retry through Use FreeCAD’s version. The reproduction exercised the worker protocol directly.

## Proposed behavior and checks

- Require evidence of the original Napkin base or an already committed matching result before recording the branch. Reuse H590 protections where applicable. Moving the refusal above session_for alone misses a replacement that already opened the path.
- Keep the main path, later edits, earlier FreeCAD edit floor and exact outside bytes. Recover automatically only with a verified base. Otherwise keep the window history available for recovery and explain what can safely be saved separately. An explicit decision to discard work must be distinguishable from retrying a failed recording.
- Test cold and already-open replacements, repeated retries, another outside save during recovery, and a crash after commit before reply. Verify reopening, active geometry, branch parent, exact snapshot bytes, no duplicate branch, and no writes through a hold on close or autosave.
- Check the viewport’s recovery choices and late replies with edits on both sides of the reload boundary. Preserve ordinary reload, Keep Napkin’s and successful drawing-only branch behavior.

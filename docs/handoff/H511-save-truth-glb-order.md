### H511 — Saving tells the truth, and the render can't stop a save

Author: comitatus-03 (integrator) | Date: 2026-12-12 | Status: open | For: small

Kind: bug
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: T340; G09; A44 (the journal lives in the .FCStd's Meta); A07 (model.glb is for renders).

Reading path: `viewport/save_prompts.gd` ask_close → `viewport/tests/quick/save_failure.gd` → `worker/session.py`
save() (line ~1257) and `_journal`.

Touches: viewport/save_prompts.gd, viewport/tests/quick/save_failure.gd, worker/session.py, worker/test_link_composite.py

Request:
1. The failed-save prompt (`save_prompts.gd:47`) says "Its actions are kept in its journal beside the file". The
   journal is inside the .FCStd now (A44), so if the save failed, nothing beside the file holds it. Say what is true:
   the changes since the last save are only in this window, and closing loses them. Keep the buttons as they are.
   What it is for: the prompt tells William whether closing loses work, so it must be right.
2. `save_failure.gd` checks the words shown, not only the reason and the buttons, so this can't go stale again.
3. `Session.save` writes model.glb before the .FCStd, so a `write_glb` failure stops the model saving. Save the .FCStd
   first, then the glb. If the glb fails, log it, leave `glb_dirty` set so the next save tries again, and report the
   save as a success.
4. A worker test: make `write_glb` raise; the .FCStd is still written and `glb_dirty` stays True.

What can fail:
- The prompt's words differ from what the test expects.
- A glb failure still fails the save, or clears `glb_dirty`.

Result line: the new prompt text, and the test that shows a glb failure doesn't stop the save.

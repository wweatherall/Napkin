# T340: Saving tells the truth and can't be blocked by the render (G09 (draft)

Saving tells the truth and can't be blocked by the render (G09; from an outside review, 2026-12-11). (1) The failed-save prompt in save_prompts.gd ask_close says 'Its actions are kept in its journal beside the file', but the journal now lives inside the .FCStd (session.py _journal into Meta): say what is actually true, and make save_failure.gd check the words shown, not only the reason and buttons. (2) Session.save writes model.glb before the .FCStd, so a write_glb failure stops the model saving: save the .FCStd first, then the glb, and a failed glb leaves glb_dirty set to retry on the next save without failing the save.

## What changes

## Examples

## Checks


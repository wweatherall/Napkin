# Simplification survey, 2026-12-21

The two FreeCAD-save to-dos from a survey William asked another Claude session (comitatus-55) for. He is still going through
the rest with that session. Kept as written; paths are at af17e7d1.
Read from the code only: nothing was run, so reproduce every bug first (P115).

## 1. A FreeCAD save should update the model (likely bug)

William, 2026-12-21: "if you haven't done anything in Napkin and you save in FreeCAD, it shouldn't notify you. It should just update the drawing, right? It should only notify you if there's actual conflicts."

**Likely bug.** H639 (T413, A70-A72) built this, but a normal FreeCAD save of an open model seems never to reach it:
- `viewport/document.gd:381` sends `branch: true` when the save is flagged `freecad` (`Session.is_freecad_save`, worker/session.py:1017).
- `worker/serve.py:517` then calls `record_freecad_save` (H530, I106), which keeps Napkin's version and makes FreeCAD's a branch.
- `reload_outside`, `_read_back` and `come_back.py` run only without that flag. `test_come_back.py:214` calls `reload_outside()` directly, so it doesn't cover the choice.

**Job:**
1. Reproduce through the real route (P115): a window with a model open, a length changed and saved in FreeCAD.
2. When Napkin has not changed since the version FreeCAD opened, take the save through `reload_outside` / `come_back`, and say briefly in the status line what came in.
3. When both changed, keep today's behaviour (FreeCAD's save as a branch) until to-do 2.
4. A save that changed only drawings still merges into Napkin's line (I106).
5. Test the route itself, from the window's message to the model.

Compare against the version FreeCAD opened, not only against unsaved actions: Napkin autosaves in under a second.

**Related open items:** T418 (follow-ups to H639/H640: some edits still fall back to the whole save) matters once this route is live. T375 repairs a retry of the older branch-recording route; decide after to-dos 1 and 2 how much of it is still needed, before briefing it.

## 2. Both sides changed: keep both, ask only on a conflict

After to-do 1. Needs a ruling and a mock-up for William first (C13).

William, 2026-12-21: when you get back to Napkin it should notify you, "and then you can either switch to that branch. Stay in your Napkin branch, or try to merge them", then: "It should only notify you if there's actual conflicts."

Proposed to him as a table; he agreed with the principle and has not commented on each row:

| Since FreeCAD opened the file | Napkin does |
|---|---|
| Only FreeCAD changed it | Updates the model, no question (to-do 1) |
| Both changed different things | Keeps both, no question |
| Both changed the same thing, or one deleted what the other edited | Asks: Merge, Switch or Stay |
| Both changed it, and FreeCAD's change has no Napkin action (e.g. Thickness) | Asks: Switch or Stay |

**Not confirmed by him:** in a merge FreeCAD's value wins, shown first ("Board 3's length: 600 here, 650 in FreeCAD"). The question is a small bar that doesn't block; ignoring it means Stay.

**Ruling:** replaces the part of A72 that moves Napkin's actions to a branch whenever both changed. A70 and A71 stand when only FreeCAD changed the file.

**Already there:** `come_back.translate` turns FreeCAD's edits into ops; `document.gd:690` `apply_branch` replays a branch onto the current model (H531); switching to a `freecad_save` branch works from Model history.

**Then simplify:** one route for a FreeCAD save instead of two. Check whether `keep_mine` and its recovery states (save_prompts.gd, serve.py) are still needed.

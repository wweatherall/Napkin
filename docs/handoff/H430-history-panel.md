### H430 — Global history, stage 2: the open panel in two more sizes, with pictures, branches and the Now pin (U01, U07)

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: queued (after H429) | For: large

Kind: feature
Brief effort: files_read=8 questions=0 revisions=0 full=true

Completes: T71 (with H429)

References: U07 (William's panel), U01, U06, H429 (the tree and the rail this builds on), the mock-ups
`docs/design/undo-tree/claude/` (H427) and `docs/design/undo-tree/gpt/` (H428) and William's comments on them (T323's
Work list row, in his words), `docs/specs/U01-history.md` ("Panel and commands"). G01, G09, G13, G20.

William, 2026-12-10 (U07, on H427): *"I like the left side and the ability to dock like you had. I think there should
at least be the option of a transparent edit history. And to have it of different sizes, like different size
classes. Like we have the ticks at the smallest one. Second one is like a small transparent snapshot of the part of
the model you were looking at when you applied the tool with the tool that you applied next to it. So tiny little
like grab of the model and the tool icon that was used on it. And both of them should have a transparent background
for sure, but also be a bit transparent themselves. Finally, you open up larger, you get a larger picture of the
model at that point, and you get text. And then maybe you can collapse down the pictures if you want. But I don't
think that should be necessary. You should be able to just scroll through pretty fast."*
What he liked, each in his words on T323: H427's Now row and pin (*"an elegant idea"*), its restoring (*"consistent
with our other behavior"*), rows that read as actions (*"I like that idea a lot"*), highlight-not-filter for a
selected board (*"compelling"*); H428's tree and Saved badge (*"pretty sweet ... it tells you if your pick is saved
... It seems pretty tidy ... it doesn't get in your way over the different branching"*).

Today (after H429): the tree is kept in memory and shown as the rail; restore, undo and redo work on it.

Reading path: `viewport/history_tree.gd`, `viewport/history_rail.gd` (H429) → both mock-ups' index.html →
`viewport/presenter.gd` and `viewport/camera_rig.gd` (the view, for snapshots) → `viewport/icons/` and
`viewport/tool_registry.gd` (each tool's icon) → `viewport/property_panel.gd` (the step buttons, for the highlight)
→ `viewport/ui.gd`.

Touches: viewport/history_panel.gd (new), viewport/history_rail.gd (new in H429), viewport/history_tree.gd (new in H429), viewport/ui.gd,
viewport/main.gd, viewport/property_panel.gd, viewport/presenter.gd, viewport/tests/quick/history_panel.gd (new)

Request:
1. **Three sizes** (U07), one control moving between them (a click on the rail, a key of your choice, and back):
   ticks (H429's rail); **small**: one row per action, a small picture of the part of the model in view when the
   action was made, with the icon of the tool used beside it; **large**: a larger picture of the model at that point
   and the row's text, with a way to collapse the pictures (not needed to scroll fast). The ticks and small sizes
   have a transparent background and the rows are a little transparent themselves; the large size may be opaque,
   with a setting for transparent. Docked **left** by default; it can be docked on the right (H427's control).
2. **Pictures.** Small: grab the region of the 3D view around what the action changed, when it is made. Large: grab
   the view when FreeCAD confirms the action (the model at that point). Keep them in memory with a cap (say what
   and why: count, pixels, bytes); a row whose picture was dropped or never taken shows the tool icon alone. Never
   slow a tool down to take one (G01): measure the cost per action and report it.
3. **The tree** (H428's tidiness): the path you're on reads as one solid line; paths you left are quieter and folded
   to one line ("Path you left · 3 steps") until opened; opening one doesn't restore anything; a click on a row does
   (amber, then green; refused shows its reason and can't be restored). Going into a branch makes it your path.
4. **Now** (H427): the current row is filled green; scrolled away, a green pin holds the edge with its label, and a
   click on it scrolls back without restoring.
5. **Saved** (H428): a separate badge on the row the saved file holds, not a colour; it moves when a save lands
   (`on_saved`).
6. **⇧⌘Z at a fork**: a small chooser beside the rail or panel, the way you came first and picked, so a second ⇧⌘Z
   carries on (H427's choice); never picks silently (U01).
7. **Selected board** (H427): rows that changed it get a blue edge (blue is selected, G20); hovering a step button
   in Properties outlines its row in the panel, and the other way round. No filter.
8. **Fast scrolling**: hundreds of rows scroll smoothly; build only the rows on screen if you need to. Measure it
   with 500 actions and report.

What can fail:
- Each size shows, and the control moves between them; ⌘Z/⇧⌘Z work in every size and with the panel closed
  (`Check: viewport/tests/quick/history_panel.gd`).
- A picture is taken per action, cap respected, the oldest dropped first; a tool's commit isn't slower than before
  by more than you report (`Check: viewport/tests/quick/history_panel.gd`).
- Branch rows fold and open without restoring; a click restores (`Check: ...history_panel.gd`).
- The Now pin appears when scrolled away and scrolls back on click, without restoring (`Check: ...history_panel.gd`).
- Saved badge follows a landed save, and not a newer unsaved row (`Check: ...history_panel.gd`).
- ⇧⌘Z at a fork opens the chooser, a second ⇧⌘Z takes the way you came (`Check: ...history_panel.gd`).
- Select a board: its rows get the blue edge; hover a step button: its row is outlined (`Check: ...history_panel.gd`).
- Screenshots of each size, left and right, light and dark, over a real model: looked at.

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`
- The new quick section and H429's.

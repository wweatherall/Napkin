### H428 — Undo tree side panel: a design mock-up by GPT (Codex), for William

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: answered | For: medium, codex

Messages: 21:44 comitatus-03: [from integrator comitatus-03] William added to the brief (main ea6852e5): this is the GLOBAL undo tree, and he wants it "mostly out of the way, but like there for the person to see it if they need it." New Request item 1: its resting state takes almost no room (a thin edge, a tab or a small marker: your call). It still hints where you are and that branches exist, and it opens on demand (a click or a key) and closes as easily. Show the resting state, the open panel, and how you get between them. Ordinary undo/redo must never need it. Your old items 1-3 are now 2-4. Merge main or read the brief there.

Kind: design
Brief effort: files_read=5 questions=0 revisions=0 full=true

References: U01 (undo keeps the paths you leave; a history panel restores any step; spec
`docs/specs/U01-history.md`, its "Panel and commands" section), U03 (merging, explicit, with a preview), U06 (board
history and ⌘Z), T323 and `docs/proposals/T323-undo-tree.md` section 7 (a board's own history: the step buttons in
Properties, built in H424-H426), G09 (never lose work), G13 (say what's happening), G20 (one meaning per colour: blue
selected, teal linked, graphite 2D, violet cuts, amber new/working, red rejected, green the step a board's History
shows).

William, 2026-12-10: *"Can you commission a design mockup from both a Claude and a GPT for the undo tree living on
either the right or left side of the screen? Things like branching active point etc."*

Request:
0. Two models draw this independently: this one is **GPT (Codex)**'s. Work only in `docs/design/undo-tree/gpt/`; don't
   open `docs/design/undo-tree/claude/`. William will compare the two.
1. **Out of the way until wanted.** This is the global undo tree: the whole model's history, not one board's.
   William, 2026-12-10: *"I want it mostly out of the way, but like there for the person to see it if they need
   it."* So its resting state takes almost no room (a thin edge, a tab, a small marker: your call), still hints where
   you are and that branches exist, and opens on demand (a click, a key) and closes as easily. Show the resting
   state, the open panel, and how you get between them. Most people will never open it in a session; nothing in it
   should be needed for ordinary undo/redo.
2. **The open panel.** The whole model's history as a tree, docked at the side of Napkin's window. Show it
   docked **right and left** (two mock-ups, or a toggle), and say which you'd pick and why. It must show:
   - **The active point**: where the model is now, unmistakable even when scrolled away from it.
   - **Branching**: undo back two steps and make a new edit, and the old path stays as a branch (U01). Show a model
     with at least two forks, one of them nested, and how the path you're on reads against the paths you left.
   - **Restoring**: clicking any row restores that state (not hover or scroll). How a branch you're not on is opened
     without being restored.
   - **Redo at a fork**: what ⇧⌘Z does when there are two futures (U01's spec recommends a chooser).
   - **Row states**: done, waiting for FreeCAD, refused (with its reason), and saved as a separate badge, not by colour
     alone (U01 spec).
   - **Rows** read like actions, not internals: "Cut joint into Brace", "Move Leg · 120 mm", "Board 1: History →
     step 2" (a board-history visit, one action by U06).
   - **A selected board**: how the panel relates to Properties' step buttons for that board (filter, highlight, or
     nothing: your call, say why).
   - **Merging** (U03, later work): one sketch of where "merge this branch into the path I'm on" would start from.
3. **The page.** `index.html` (inline everything, no network): the resting state and the panel in place beside a sketch of Napkin's window
   (toolbar, 3D view, Properties), light and dark, at the panel's starting size (about 20 rows). A static mock-up is
   fine; a little click-through is welcome. Use G20's colours only for their meanings.
4. Change nothing in the app. The integrator publishes the page for William; a later job builds the chosen design.

Before drawing, read: `docs/specs/U01-history.md` (Outcome, Panel and commands), `docs/proposals/T323-undo-tree.md`
section 7, `viewport/property_panel.gd`'s History block (the step buttons), and `viewport/palette.gd`. The look of
Napkin's panels: `viewport/ui.gd` and `viewport/property_panel.gd`.

Touches: docs/design/undo-tree/gpt/ (new). Put any follow-ups in your response, not the follow-ups file (two of
these run at once).

Checks: `index.html` opens from disk with no network requests and no console errors; light and dark both shown; every
item in Request 1 and 2 is on the page; screenshots looked at.

Result line: the model you ran as, left or right and why, and the hardest thing to make clear.

Response — Codex, 2026-12-10:

`codex/h428-undo-tree-mockup-gpt` · `87190901` · [Open the self-contained mock-up](../design/undo-tree/gpt/index.html).

I followed the integrator’s update in `ea6852e5`. The page starts with a 34 px History tab that shows the current action and fork count. Click it or use ⌥H to open the roughly 20-row view. The same shortcut or × collapses it. Undo and Redo work while History is collapsed. Use **Try branching** to return to the older two-step future, undo twice, then choose a future with ⇧⌘Z or make a new cut. Use **Show waiting state** to see the requested action, the previous confirmation and its independent Saved badge together.

Checked Chrome from disk with only the initial `file:` request and zero console errors. Exercised both docks and themes, scroll and Locate, branch disclosure, row restoration, undo and redo, editing at a fork, the waiting and refused states, a Properties visit with local undo and one global step, and the future merge preview. Inspected screenshots of the resting and open layouts, chooser, merge preview and narrow layout. FreeCAD responses and geometry are simulated in the page.

Behaviour choices: Default to a right-hand dock so the history and Properties are together and the drawing area stays contiguous. Start collapsed with the current action and fork count visible (U01, G13 and William’s update).
Behaviour choices: Use a pinned current action and a matching ring in the tree. Use solid and dotted connectors for current and other paths. Branch chevrons browse and row buttons restore (U01, G20).
Behaviour choices: Ask which future to redo only at a fork with no recorded choice. Use a chooser beside the toolbar with the dock in either state (U01).
Behaviour choices: Mark the selected board’s actions with blue squares across the tree so nearby edits and forks remain visible. Keep the shown board step green in Properties. Commit a board visit as one action when it ends (G20, U06).
Behaviour choices: Give parked branches a menu entry for a future merge preview. The sketch names the source and destination and says both paths would be kept (U03).
For the integrator: Publish `docs/design/undo-tree/gpt/index.html` for William alongside H427.

Result: 87190901; docs-scope quick test 463 passed and offline Chrome checks passed; GPT-6 (Codex) picked right because it keeps History beside Properties. The hardest part was keeping the model’s current position clear while browsing a different branch or waiting for FreeCAD.

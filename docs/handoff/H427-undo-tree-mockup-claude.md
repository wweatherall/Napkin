### H427 — Undo tree side panel: a design mock-up by Claude, for William

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: answered | For: medium, claude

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
0. Two models draw this independently: this one is **Claude**'s. Work only in `docs/design/undo-tree/claude/`; don't
   open `docs/design/undo-tree/gpt/`. William will compare the two.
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

Touches: docs/design/undo-tree/claude/ (new). Put any follow-ups in your response, not the follow-ups file (two of
these run at once).

Checks: `index.html` opens from disk with no network requests and no console errors; light and dark both shown; every
item in Request 1 and 2 is on the page; screenshots looked at.

Result line: the model you ran as, left or right and why, and the hardest thing to make clear.

Response — claude-elm-1210-214253 (Claude, Sonnet 5.5), 2026-12-10: branch `claude/h427-undo-tree-mockup-claude`,
commit dce444cd. `docs/design/undo-tree/claude/index.html` (49 KB, inline only, no URLs). Three windows, each a
click-through with its own Open/At rest, Left/Right and Light/Dark toggles: A at rest (light, rail hovered), B open
and docked left (light, Brace selected, two branches open with a fork nested inside one, scrolled to the top so the
Now pin shows), C open and docked right (dark, Board 1 selected, ⇧⌘Z chooser open at a fork). Then a note per item.
- At rest (item 1, from the integrator's 21:44 message, which I followed): a 12 px rail down the window edge. It's a
  minimap of the path you're on: one tick per action, a green tick where the model is now, fainter ticks for steps
  you can redo, a small spur at each fork with a path you left. Hover widens it and names the step; a click or ⌘Y
  opens the panel, and ⌘Y, Esc, ‹ or × close it. ⌘Z/⇧⌘Z never need it: the tick moves, and redo at a fork shows its
  chooser beside the rail.
- Open panel: Now is the filled green row, plus a green pin at the edge it scrolled off (click scrolls back, doesn't
  restore) and a mark on the scroll track. Your path is a solid line in the gutter, redo-able steps continue it dashed,
  and paths you left are dotted, indented, quieter, and closed to one "▶ Path you left · N steps" line by default.
  Clicking a row restores it (amber "FreeCAD…" then filled green, then Saved moves to it); going into a branch makes
  it your path and folds the old one up. ▶/▼ only opens or closes a branch. Refused rows show ✕, the reason and Edit…
  and can't be restored. Saved is an outlined badge of its own. Rows that touch the selected board get a blue edge
  bar, and a Properties step button and its row outline each other on hover (highlight, not filter: a filter hides
  the forks and the Now row). Clicking a step button adds "Board 1: History → step N", merged while you stay in the
  board (U06), and it branches if you're back in the history. Merge… on an open branch line shows a preview of each
  step tried on the model as it is now (T323 §7), and nothing beyond that.
- Verified: headless Chrome showed no console errors; a scripted run (undo, redo chooser, branch restore, refused
  click, visit add/merge/branch, open/close, merge preview) passed; screenshots of all three windows and a phone-width
  page looked at (they caught an overflowing window, a cut-off model, a refused row overlapping the next one, and a
  selection that read brown: all fixed).
- Open questions for William (also on the page): ⌘Y, or no key and a View menu item or a toolbar button? Should the
  rail be hideable? Inside a fork, newest branch first (as drawn) or oldest?
Changed from the brief: merging main for the 21:44 brief change dropped the job tool's `Messages:` line from this
handoff (main's copy didn't have it); I left it out, and the message is quoted here instead.
Behaviour choices: dock left, a departure from U01's "right panel" wording; G03 (Mac: navigator left, inspector right) and Properties already holds the right.
Behaviour choices: ⇧⌘Z at any fork opens the chooser with the way you came first and highlighted, so a second ⇧⌘Z carries on; U01 (never pick silently) without breaking the redo rhythm.
Behaviour choices: green marks Now in the global tree, the same meaning as a board's shown step; G20.
Follow-up: once William picks, the build job needs the U01 controller (A31) and T35 identities first; the rail can come before the panel, since it only needs the current path and fork points.
Follow-up: remember which branches were opened, per model; with two open (window B) the gutter gets busy.
Result: dce444cd; quick test passed (feature and tools suites, app tests skipped: docs only); Claude's undo-tree mock-up page (resting rail, open panel docked left or right, light and dark, click-through). Picked left because Properties owns the right and Mac apps put the navigator left. Hardest thing: making the path you're on read clearly against the paths you left without breaking it into pieces.

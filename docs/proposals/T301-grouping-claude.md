# T301 — Grouping boards from the toolbar (H364, Claude's entry)

For William, 2026-12-07. Mock-up: `T301-grouping-claude.svg`. Mark up as you like.

**Pitch:** one **Group** button with a down arrow (same pattern as Solid and the tool variants) makes either an **Assembly** (boards that travel together, each still cut on its own) or a **Component** (boards that are one piece of work, cut together); and the word "Component" means only that.

## Words, one meaning each

| Word | What it is today | Behaviour |
|---|---|---|
| **Assembly** | `make_assembly`: App::DocumentObjectGroup | Moves together; a cut stays on one board (I99). |
| **Component** | (b) App::Part of several Bodies (A53, I100) | One piece: a cut goes through all its boards (A58); an Option-pull or a Union of separate boards makes one. |
| **Linked** | (a) `make_component`: shared definition + instances | Copies follow edits (G04). Not a grouping, so no Group button entry; its menu item is **Edit > Make linked** (teal, I85). Move > Copy already makes linked copies, so most woodworkers never need it. |

So (b) is "Component" (matches the rulings and what Union/Option-pull already say); (a) is renamed **Linked** in menus and hints. Protocol op names stay (`make_component` is internal), only labels change. *Question 1 below.*

## The button

`[ Group ▾ ]` after Solid on the toolbar. Click = last picked kind (starts as Component, William), icon follows (H355 pattern). Arrow menu:

| Item | Key | Greyed when |
|---|---|---|
| Assembly | ⌘G | fewer than 2 boards selected, or one is already in an assembly |
| Component | ⌥⌘G | fewer than 2 boards, or any is already in a component |
| — | | |
| Ungroup | ⇧⌘G | selection has no group (works on either kind; boards stay as they are) |
| Explode | | same as Ungroup, but for nested groups, to the loose boards |
| Make unique (U) | U | selection isn't a Linked copy |

Greyed items show why in the tooltip (G10): "Select two or more boards". A rejected click says so and leaves nothing behind. The same items sit under Edit; Edit's "Make assembly" becomes "Assembly". Ungroup/Explode differ only for nesting: Ungroup removes the top group, Explode removes all levels.

## What you see

Selecting a group outlines the whole group in blue (I85, selected), not each board. Kind is shown by outline **style**, not a new colour (G07): an **assembly** has a *dashed* bounding outline round its members; a **component** has a *solid* outline with a small corner tag. Members inside get a fainter blue. Linked copies keep teal.

Entering a group (double-click, as today) dims everything else; a breadcrumb chip row shows `Model › Component 1 ›  [↑ Up (esc)]`, the same chips as the array editor, with a small icon for the kind. Double-click on a board inside an entered group selects that board; double-click empty space goes up one level.

Names: Assembly 1, Component 1; rename by double-clicking the chip.

## Mock-up
![[T301-grouping-claude.svg]]

## Questions for William
1. Rename today's shared-definition "component" to **Linked** (menu label only)? *Recommend yes: one meaning per word.*
2. Should the plain click default to **Assembly** or **Component**? *Recommend Assembly: it is the safe one (a cut never spreads), and a woodworker who wants a cut to go through makes a Component on purpose.*
3. Distinguish the kinds by dashed vs solid outline plus a tag (no new colour)? *Recommend yes; alternative is a violet-like new colour, which G07 forbids.*

## William's answers (2026-12-07)
1. "Component" stays the name of both for now; Claude recommends to the integrator renaming shared-definition (a) to **Linked** later.
2. The plain click defaults to **Component** (so the toolbar icon starts as Component; Assembly ⌘G, Component ⌥⌘G unchanged in the menu).
3. Dashed (assembly) vs solid + tag (component) outline: yes.

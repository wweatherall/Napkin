# T301 — Grouping Boards from the Toolbar (Gemini)

For William, 2026-12-07. Mark up as you like: `~~remove~~`, `==add==`, `{comment}`.

**One-line pitch:** One **Group ▾** button beside **Solid ▾** with **Assembly** (`⌘G`, loose group) and **Component** (`⌥⌘G`, linked/cut-together part), distinguished in the view by dashed vs solid blue bounds and teal siblings.

---

## 1. Two words, one meaning each

Today "Component" means two things in Napkin:
- **(a)** `make_component` (`worker/move.py`): one board turned into a shared definition + linked instance so copies follow edits (SketchUp's Component).
- **(b)** `App::Part` of several boards acting as one piece (A53 Option-pull; I100 disjoint Union; A58 cuts go through all its boards).

And **Assembly** (`make_assembly`, `App::DocumentObjectGroup`, `⌘G`) is a loose bundle of boards that move together while cuts stay on the board you draw on (I99).

To give every word **one** meaning:

| Word | What it is in FreeCAD | Moves together | Cuts (Push/Pull) | Copies |
|---|---|---|---|---|
| **Assembly** | `App::DocumentObjectGroup` | Yes | Stays on the board you draw on (I99) | Independent unless copied as a row/mirror |
| **Component** | Linked definition / `App::Part` | Yes | Goes through every board in the component it reaches (A58) | Linked: editing one updates all teal siblings |

- **1 board selected → Make Component** runs `(a)` (`op_make_component`): wraps that board as a reusable definition + linked instance.
- **2+ boards selected → Make Component** runs `(b)` (creates an `App::Part` component like I100/A53): its boards cut together as one piece (A58) and stay linked if copied.

---

## 2. Toolbar button, menu, keys & greying

![[T301-grouping-gemini.svg]]

- **One button with a down arrow**, placed right beside **Solid ▾** (before Undo/Redo), matching I97/H355 to keep the toolbar short.
- **Button face:** repeats the last-picked creation action (**Make Assembly** by default, or **Make Component**), just like **Solid ▾** repeats the last solid tool.
- **Down-arrow menu** (and mirrored in the **Edit** menu bar):

| Item | Key | What it does | Greyed when… |
|---|---|---|---|
| **Make Assembly** | `⌘G` | Bundles selected boards into an `App::DocumentObjectGroup` | Nothing selected (or only 2D drawings selected) |
| **Make Component** | `⌥⌘G` | 1 board → linked definition; 2+ boards → `App::Part` component | Nothing selected (or only 2D drawings selected) |
| *(separator)* | | | |
| **Ungroup** | `⇧⌘G` | Dissolves selected assembly (or removes selected boards from an entered assembly) | No assembly/member selected, or selection is a mirror group |
| **Explode** | — | Dissolves a multi-board Component back into loose boards (or un-links a solo component) | No component selected |
| **Make unique** | `U` | Gives a linked component copy its own independent definition | Selected board/component has no linked siblings |

*(Note: `⇧⌘G` stays **Ungroup**, matching Mac conventions and `keys.gd` today; **Make Component** takes `⌥⌘G`.)*

---

## 3. How you see what you're in (G07, I85)

No new colours (G07): **Blue** stays selected (`Palette.SELECTED`), **Teal** stays linked (`Palette.LINKED`).

1. **Selection outline:**
   - **Assembly selected:** **Blue dashed** bounding-box outline around the group.
   - **Component selected:** **Blue solid** bounding-box outline around the component. If it has linked copies elsewhere in the model, those copies glow **Teal** (`Palette.LINKED`) so you see at a glance what will update together.
2. **Double-click:**
   - **Double-click an Assembly or Component:** enters it (`assembly:<id>` or `component:<id>`). Everything outside ghosts out (`mat_ghost`), a subtle bounding frame marks the container you're inside, and inside a Component any linked copies stay **Teal**.
   - **Double-click empty space** (outside the container's bounds): steps **out** one level (same as `Esc`, matching SketchUp, G03).
3. **Breadcrumb (`level_trail.gd`):**
   - Sits in the top-left under the toolbar (already cleared by `_place_toolbar_hint`).
   - Each pill shows a small **type icon** + name (`Model  ›  [Assembly] Drawer Box  ›  [Component] Side`), so you always know both *where* you are and *what kind* of container you're editing. Clicking any earlier pill jumps back to that level.

---

## 4. Questions for William (max 3)

1. **Naming:** Unify both `(a)` single-board linked definition and `(b)` multi-board cut-together `App::Part` under **Component**, with **Assembly** as the loose group (`⌘G`)? *(Recommended — two clear concepts instead of three.)*
2. **Main button behaviour:** Should the **Group** button repeat the last-picked action (**Make Assembly** or **Make Component**) like **Solid ▾** does, or always run **Make Assembly**? *(Recommended: repeat last picked, defaulting to **Make Assembly**.)*
3. **Visual distinction:** Distinguish Assembly vs Component using **dashed vs solid blue** bounding boxes (no new colours, G07) plus **teal** on linked siblings when a Component is selected? *(Recommended: yes.)*

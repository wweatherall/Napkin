# Is splitting Push/Pull easy now? (H820)

**Since H892** Connect, Sweep and To a point are files of their own (`viewport/tools/push_way.gd` and the three that
extend it), still one tool with one button: points 2 and 4 below are done, point 1 and the tool group are not. The rest of
this page is as it was written.

**Short answer:** it's easier than it was, but still a medium job. H820 cleared what stood in the way outside the tool.
What's left is inside `push_tool.gd`, plus one new toolbar idea: several tools behind one arrow.

## What H820 changed
Before H820, a new tool cut out of Push/Pull had to be added by name in four places outside its own file:
- the measurements box's lists of who takes lengths, shares and pairs;
- `keys.gd`'s list of who gets Tab and Option before the GUI;
- `feedback.gd`'s `match` on the tool's name, which also read Push/Pull's private fields;
- the five ways of retyping a finished action.

Now each tool answers for itself:
- `takes()`: what typed text means right now;
- `keys_now()`: what Tab, Option and T do (Tab and Option reach every tool first);
- `mode_now()`: what a bug report records about a click;
- `last_action` / `amend_last`: what a value typed after finishing redoes.

A Connect, Sweep or To a point tool would answer these in its own file. The box, keys, overlay and bug reports would
not change.

## What still ties the four together
1. **One button, one arrow.** The four are one tool's `VARIANTS` (`push_tool.gd:25`), so they share one toolbar
   button with one arrow. `tool_registry.gd` and `ui.gd` build that arrow from a single tool's variants. William should
   see no change, so four tools need a way to share one button: something like `"group": "push"` in each `TOOL`.
   The registry would gather them, the arrow would list them, and picking one would switch tool instead of calling
   `set_variant`. `ui._make_solid_group` already does this for commands (Union, Subtract…), but not for tools.
2. **The first hover.** Before the first click, Connect, Sweep and To a point all hover the way a pull does
   (`_sweep_hover`, `_to_point_hover` and `_connect_hover` all fall back to `_push_hover`). That's `_push_hover`
   (about 45 lines) plus the face, profile and region picking it calls, with its cache. It needs to move to one place the four can share: a
   small helper owned by the context, or a shared base script between `tool.gd` and the four tools.
3. **Committing a new piece is written four times.** `commit_push`, `commit_connect`, `commit_sweep` and
   `commit_to_point` each end with the same piece, wave, append and clear. That's tools.md finding 9:
   `commit_piece(op, mesh, style, body, origin)` comes first and is small.
4. **The mode checks inside.** `connect_mode`, `sweep_mode` and `to_point_mode` appear 46 times in `push_tool.gd`,
   mostly as "if this isn't a plain pull, return". Each one goes away when its mode becomes its own file. That's
   where the reading gets easier.
5. **Places outside that mean the pull itself, and would stay with Pull:** measuring mid-pull with T (`keys.gd:180`,
   `main.gd` `begin_pull_tape`), the left-hand key overlay's Measure label, main's tip "adds to this board only", and
   `drafts.gd:152`, which borrows the pull's `coplanar_region`. None of them is about Connect, Sweep or To a point.

## What it would take, in order
1. `commit_piece` shared by the four commits (small; the drafts and waves stay the same; Connect, Sweep and To a
   point's quick sections check it).
2. Move the first hover out of `push_tool.gd` into something the four can share (small to medium; Push/Pull's hover
   sections check it).
3. A tool group in the registry and toolbar: one button and arrow over several tools, with each tool's icon on the
   button while it's active. Add it to `test_tools.gd` and `tests/quick/registry.gd`, which pin what William sees
   (medium).
4. Connect and Sweep become `connect_tool.gd` and `sweep_tool.gd`: collect, preview, finish, as Fillet does
   (medium). To a point becomes `to_point_tool.gd`. Its aim is Move's "where does this point go" ladder (tools.md
   finding 7), so it's best done with or after that.
5. Pull keeps one face, one distance and "this end follows that face" (I117's two questions stay named apart).

About two medium jobs. Steps 1–2 can go first and need no toolbar change. The order isn't risky, since each step can
be checked on its own: the drafts against FreeCAD (P21) and the toolbar against the registry lists.

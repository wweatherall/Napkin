### H376 — One kind of group: cuts reach the group you're in, or the boards you selected (I103)

Author: Claude (integrator) | Date: 2026-12-08 | Status: open | For: large

Item: T301

References: I103 (William, 2026-12-08: one kind of group, his six scenario answers and the notes after them), A52,
A58, I100, I99 (superseded by I103), docs/proposals/T301-grouping-*.md (the three designs he read first), G02, G04, G10.

Today: a group is an `App::DocumentObjectGroup` with `SSRole = assembly` (worker/assembly.py `op_make_assembly`;
its header says why not App::Part). A Push/Pull cut spreads to other boards only inside a group marked
`SSKind = "component"` or a pulled-piece group (`worker/push.py` `_cut_component_boards`, `_component_cut_members`,
~line 1024: the sweep reaches the members it intersects); in a plain assembly it stays on one board (I99, now
superseded). The window knows which group you're inside (`m.context`, `viewport/selection.gd`, entered by double-click,
I82) and what's selected.

Reading path: worker/push.py `_cut_component_boards` and `_component_cut_members` and their callers (~lines 881,
1122); worker/assembly.py `op_make_assembly`, `assembly_members`, `is_pulled_component`, `op_ungroup`;
viewport/tools/push_tool.gd's commit of a cut; viewport/selection.gd (context and selection).

Touches: worker/push.py, worker/assembly.py, worker/protocol_spec.py, docs/protocol.md, worker/serve.py and
viewport/main.gd (PROTOCOL_VERSION), worker/test_op_contracts.py, worker/test_link_composite.py,
viewport/tools/push_tool.gd, viewport/selection.gd, worker/scenario/99_groups.py (new), viewport/tests/quick/groups.gd (new),
viewport/tests/quick_runner.gd, worker/CLAUDE.md.

Request:
1. `push_pull` takes `reach?: string[]`, the boards a cut may reach (still only those its depth actually meets, A58's
   sweep test). The window sends: the selected boards when any are selected before the drawing is pushed (I103 a);
   else every board of the group you're working in, nested groups included: the outermost group under your current
   context that holds the board drawn on (I103 1, 2). No `reach` (old files, a board in no group): today's behaviour.
2. Every group cuts as one (drop the assembly/component split in `_cut_component_boards`): old files' assemblies and
   components both read as groups; nothing in the file needs converting.
3. Check, and make true where it isn't, with a scenario case each: an Option pull of a separate piece is grouped
   with its board (I103 6, tentative); Ungroup keeps linked copies linked (I103 4); drawing on a loose linked copy
   (in no group) changes its definition, so every copy gets it (I103 3: no outside without a group); from outside a
   group or array the work lands on that one instance (A52, unchanged).
Checks: scenario 99_groups (three stacked boards in a group: a 40 mm cut reaches all three; inside the group it
reaches one; a nested group is reached from outside; two selected boards in different groups are both cut and a third
it meets isn't; a loose linked leg's mortise reaches its copy; ungroup keeps links; undo; reopen); quick steps for the
group cut and the selected-boards cut.

What can fail:
- A cut reaching a board through a linked copy changes every copy of it: say in the response what happens and whether
  it follows A52 (an outside cut lands on that instance only).
- Reopen: `reach` is in the journal, so replay cuts the same boards.
- An old file whose assembly held a cut that stayed on one board: replay must give the same shape (old ops have no
  `reach`, so they keep today's scope). Check: a scenario case replaying an old op list.

Result line: the `reach` field and what each case cut.

Kind: feature
Brief effort: files_read=5 questions=7 revisions=1 full=false

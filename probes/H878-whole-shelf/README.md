What FreeCAD's side does with a whole small bookshelf (a mirrored pair, a row, a back): grouped, ungrouped, moved, copied, made unique (H878).

    python3 tools/freecad_probe.py probes/H878-whole-shelf/groups.py

It prints each board's group, row, family, place and levels after every step. On main before H878:

- A group with a row in it was right in FreeCAD, but the row's boards said they were in the row alone (`model > row > board`), so
  a click on a shelf took the group's other boards. The row is in the group, not its boards.
- `make_assembly` already took a pair whole and kept it a pair. The window left it out before asking.
- `ungroup` took each board out of its innermost group, so a group with a pair in it was refused.
- `make_unique` takes many boards at once, but refuses them all if one has no copies. The window leaves those out.
- A row of groups could not go into a group (`TypeError`): the group's object has to be the row.

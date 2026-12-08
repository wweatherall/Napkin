### H378 — The Group button and the words: Group, Ungroup, Make unique

Author: Claude (integrator) | Date: 2026-12-08 | Status: queued (after H376) | For: medium

Item: T301
Completes: T301

References: I103 (one kind of group), docs/proposals/T301-grouping-claude.md, -gemini.md, -chatgpt.md (the shared
parts William saw: one button after Solid with an arrow, dashed blue outline, breadcrumbs), I97 (buttons with arrows),
I85 and G07 (colours: no new one), G03, G10.

Today: Edit has "Make assembly" (⌘G, `menus.gd` `assemble` → `selection.gd` `make_assembly`), "Ungroup" (⇧⌘G) and
"Make unique" (`unique`). There is no toolbar button for grouping. "Component" and "assembly" both still appear in
menus, hints and the Properties panel. A breadcrumb of the levels you're inside exists (`viewport/level_trail.gd`).
After H376 every group cuts as one.

Reading path: viewport/menus.gd (Edit and `run`); viewport/selection.gd `make_assembly`, `ungroup`, `linked_op`;
viewport/ui.gd (the Solid button with its arrow, H355: the pattern to follow); viewport/level_trail.gd;
viewport/selection_view.gd (selection outlines).

Touches: viewport/menus.gd, viewport/selection.gd, viewport/ui.gd, viewport/selection_view.gd, viewport/level_trail.gd,
viewport/property_panel.gd (wording only), viewport/icons/ (group.svg, group_dark.svg), viewport/icons/build_icons.py,
viewport/tests/quick/registry.gd, viewport/tests/quick/groups.gd (new, from H376), viewport/CLAUDE.md.

Request: one word, Group, everywhere the window says assembly or component (menus, hints, panel, breadcrumb); the
op names stay. A Group button after Solid: a click groups the selection (⌘G); its arrow lists Group, Ungroup (⇧⌘G)
and Make unique (U), each greyed with its reason in the tooltip when it can't apply (G10). A selected group shows a
dashed blue outline round its members (I85's blue, no new colour). The breadcrumb names each level "Group N" (or the
group's name) with a small group icon. Run tools/check_icon_contrast.py.
Checks: quick steps: group two boards from the button and with ⌘G, ungroup, Make unique greyed on a board with no
copies, the dashed outline on a selected group; registry.gd's new button; screenshots light and dark.

Result line: screenshots.

Kind: feature
Brief effort: files_read=5 questions=0 revisions=0 full=false

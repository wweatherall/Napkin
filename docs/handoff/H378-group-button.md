### H378 — The Group button and the words: Group, Ungroup, Make unique

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: medium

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

Response: Gemini (session `gemini-juniper-1208-110117`, branch `gemini/h378-group-button`, commit `4e4d846b`):

- **Icons (`viewport/icons/build_icons.py`, `group.svg`, `group_dark.svg`):** Added the `group` icon (two wood blocks inside a dashed frame) and regenerated all 70 SVGs. `python3 tools/check_icon_contrast.py` passed (`group.svg` 4.52:1 light, `group_dark.svg` 3.13:1 dark; limit 3.0:1).
- **Group wording & G10 reasons (`viewport/selection.gd`, `viewport/menus.gd`):** Replaced "Make assembly" with "Group" in Edit menu, `"Assembly %d"` with `"Group %d"` in `make_assembly()`, and "assembly" with "group" in `make_assembly()` / `ungroup()` status messages. Added `group_block_reason()`, `ungroup_block_reason()`, and `make_unique_block_reason()` (with `_unique_target()` falling back to a single selected board when `hover_body` is empty) so both `Edit` menu items and the Group toolbar menu disable with their G10 reason.
- **Group toolbar button (`viewport/ui.gd`, `viewport/menus.gd`):** Added `group_button` (`Group (⌘G)`) and `group_arrow` (`Group actions`) right after Solid, with `open_group_menu()` listing Group (⌘G), Ungroup (⇧⌘G), and Make unique (U), each greyed with its reason tooltip when it cannot apply. Connected `selection_changed`, `context_changed`, and `links_changed` in `menus.bind_solids` to sync `group_button`.
- **Dashed blue outline (`viewport/selection_view.gd`):** Added `_group_outline` in `show_selection()` using `Palette.SELECTED` (I85's blue, no new colour) and `_append_dashed_edge` (shared with `show_empty_slots()`) to draw a 0.5 mm-padded dashed bounding box round each selected group's visible members.
- **Breadcrumb (`viewport/level_trail.gd`):** Normalized `"Assembly"` / `"Assembly N"` labels to `"Group"` / `"Group N"` (preserving custom group names) and added a 16 px group icon (`TextureRect` added after `Label` so `get_child(0)` remains the `Label`) on group rows.
- **Tests & docs (`viewport/tests/quick/registry.gd`, `viewport/tests/quick/groups.gd`, `viewport/CLAUDE.md`):** Updated `registry.gd` for the new `Group (⌘G)` / `Group actions` buttons, added Group button / ⌘G / Ungroup / Make unique greyed / dashed outline / breadcrumb checks to `groups.gd`, and documented the Group button in `viewport/CLAUDE.md`.
- **Changed from the brief:** Updated `viewport/test_tool_context.gd` line 676 (`"Assembly 1"` → `"Group 1"`) as a mechanical consequence of changing `make_assembly()`'s default name (P73).
- **Follow-up:** `viewport/tools/select_tool.gd` line 21 (`hint()`) is outside Touches and still mentions `assembly` and `linked component`.
- **Checks:** `CHECK_THE_SCRIPTS_PARSE.sh` passed; `check_icon_contrast.py` passed; `TEST_YOUR_CODE_FAST.sh` passed all 37 feature suites (`TOOL CONTEXT TESTS: 207 passed, 0 failed`, `SELECTION TESTS: 67 passed, 0 failed`, etc.). Viewport window lanes and screenshots were skipped by `quicktest.sh` because `.git/napkin-no-windows` holds a later time (`until 17:00`).

Result: screenshots not captured (viewport skipped: `.git/napkin-no-windows` active until 17:00); parsecheck, `check_icon_contrast.py` (4.52:1 / 3.13:1), and all 37 feature suites passed.

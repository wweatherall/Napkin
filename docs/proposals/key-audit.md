# H538 — Napkin Key Audit & Snap-Cycling Key

For William, 2026-12-13.

As it was on 2026-12-13; keys have changed since, and the keys in use are read from `viewport/commands.gd` and `viewport/keys.gd`. The script that made it is gone (H824; `git show 710f5ed7:tools/key_audit.py`). Generated from the codebase by `tools/key_audit.py` (**115** bindings across `keys.gd`, `menus.gd`, `live_preferences.gd`, `main.gd`, `model_history_panel.gd`, `camera_rig.gd`, `property_panel.gd`, `properties_controller.gd`, `profile_editor.gd`, `tilt_plane.gd`, `measure_box.gd`, and `viewport/tools/*_tool.gd`).

**Recommendation for H534 snap cycling:** **`Tab`** (with `Shift+Tab` to reverse). It is completely free in Move, Copy, and Mirror mid-gesture, never collides with Measurements box typing, matches SolidWorks SmartMates and AutoCAD, and follows **G05** (*"One key per idea, meaning the same thing in every tool"*), since `Tab` is already Napkin's cycle/flip key in Push/Pull, Chamfer/Profile, Rotate, and Tilt plane.

---

## 1. Complete Key Binding Table (`tools/key_audit.py`)

> Note: `menus.gd` also displays single-key hints in item labels such as `Delete (⌫)`, `Make unique (U)`, `Hide (H)`, `Unhide all (Shift+H)`, `Grid snap (G)`, `New board on faces (B)`, and `Drawing and cut list    D` (`EXPORT_ITEMS`), which are dispatched by `keys.gd` rather than `NativeMenu` accelerators. `feedback.gd` also handles `Esc`, `Cmd+Enter`, and `Cmd+Z` when the feedback modal is open.

| Key | Modifiers | Where handled | Tool | State | Action |
|---|---|---|---|---|---|
| F | Cmd+Shift / Ctrl+Shift | keys.gd: before_gui | All | any (even open menu) | Open Send feedback |
| Shift | tap | keys.gd: before_gui -> move_tool.observe_shift | move | idle, mid-gesture (VCB empty) | Toggle Mirror mode |
| Tab, Option/Alt | none | keys.gd: before_gui | push, fillet, rotate | idle, mid-gesture | Bypass GUI focus and dispatch to active tool key(e) |
| Tab | none | keys.gd: before_gui | rect, circle, polygon, line | idle, mid-gesture | Bypass GUI focus and dispatch to active tool key(e) |
| Z | Cmd+Shift / Ctrl+Shift | keys.gd: press | All | idle, mid-gesture, typing | Redo |
| Z | Cmd / Ctrl | keys.gd: press | All | idle, mid-gesture, typing | Undo |
| N | Cmd+Shift / Ctrl+Shift | keys.gd: press | All | idle, mid-gesture, typing | New Window |
| N | Cmd / Ctrl | keys.gd: press | All | idle, mid-gesture, typing | New model |
| G | Cmd+Shift / Ctrl+Shift | keys.gd: press | All | idle, mid-gesture, typing | Ungroup selection |
| G | Cmd / Ctrl | keys.gd: press | All | idle, mid-gesture, typing | Group selection |
| O | Cmd / Ctrl | keys.gd: press | All | idle, mid-gesture, typing | Open model |
| Esc | none | keys.gd: press | All | mid-gesture, typing, idle | Cancel gesture/VCB -> clear edge/face selection -> leave context -> clear selection -> Select tool |
| Up | none | keys.gd: press | All | idle (in group/component, VCB empty) | Leave current group/component context |
| Enter / KP Enter | none | keys.gd: press | All | typing, mid-gesture | Apply measurements box value (or confirm tool) |
| Delete / Backspace | none | keys.gd: press | All | typing | Delete last character in measurements box |
| Delete / Backspace | none | keys.gd: press | move | mid-gesture (VCB empty) | Delete the grabbed board(s) |
| Delete / Backspace | none | keys.gd: press | All | idle (VCB empty) | Delete selected boards/guides |
| T | Shift | keys.gd: press | All | idle | Turn wood grain on hovered board |
| G | none | keys.gd: press | All | idle | Toggle Grid snap |
| B | none | keys.gd: press | All | idle | Toggle New board on faces |
| D | none | keys.gd: press | All | idle | Export drawing and cut list |
| U | none | keys.gd: press | All | idle | Make selected board unique |
| H | none | keys.gd: press | All | idle | Hide selection |
| H | Shift | keys.gd: press | All | idle | Unhide all |
| , | Cmd | menus.gd / live_preferences.gd | All | any | NativeMenu accelerator: Preferences… |
| N | Cmd+Shift | menus.gd: make_menus | All | any | NativeMenu accelerator: New Window |
| N | Cmd | menus.gd: make_menus | All | any | NativeMenu accelerator: New… |
| O | Cmd | menus.gd: make_menus | All | any | NativeMenu accelerator: Open… |
| Z | Cmd | menus.gd: make_menus | All | any | NativeMenu accelerator: Undo |
| Z | Cmd+Shift | menus.gd: make_menus | All | any | NativeMenu accelerator: Redo |
| G | Cmd | menus.gd: make_menus | All | any | NativeMenu accelerator: Group |
| G | Cmd+Shift | menus.gd: make_menus | All | any | NativeMenu accelerator: Ungroup |
| F | Cmd+Shift | menus.gd: make_menus | All | any | NativeMenu accelerator: Send feedback… |
| Y | Cmd / Ctrl | main.gd: _unhandled_input | All | any | Cycle Model History panel size |
| Esc | none | model_history_panel.gd: choose_key | All | history branch chooser open | Close branch chooser |
| Up / Down | none | model_history_panel.gd: choose_key | All | history branch chooser open | Move branch selection |
| Enter / KP Enter | none | model_history_panel.gd: choose_key | All | history branch chooser open | Redo selected branch |
| Shift | hold + middle/right drag or trackpad pan | camera_rig.gd: handle_input | All | any | Pan camera instead of orbiting |
| Esc | none | property_panel.gd: gui_input | All | typing in Property Panel input/rename | Cancel edit / hide rename box |
| Esc | none | properties_controller.gd: handle_reference_input | All | picking reference face/axis | Cancel reference pick |
| Z | Cmd / Ctrl | profile_editor.gd: handle_key | Profile Editor | editor open (not in LineEdit) | Undo last profile stroke |
| L | none | profile_editor.gd: handle_key | Profile Editor | editor open (not in LineEdit) | Select Line tool in profile editor |
| A | none | profile_editor.gd: handle_key | Profile Editor | editor open (not in LineEdit) | Select Arc tool in profile editor |
| C | none | profile_editor.gd: handle_key | Profile Editor | editor open (not in LineEdit) | Select Curve tool in profile editor |
| M | none | profile_editor.gd: handle_key | Profile Editor | editor open (not in LineEdit) | Toggle Mirror in profile editor |
| Enter / KP Enter | none | profile_editor.gd: handle_key | Profile Editor | editor open (not in LineEdit) | Finish profile |
| Esc | none | profile_editor.gd: handle_key | Profile Editor | editor open (not in LineEdit) | Cancel pending stroke or close profile editor |
| 0123456789.,-+*/()^ | none | tool.gd: accepts -> measure_box.gd | All busy tools | mid-gesture / post-commit | Type numeric/expression character into Measurements box |
| a-z, Space, ', " | none / Shift | tool.gd: accepts -> measure_box.gd | All busy tools | typing (after a number) | Type unit or dimension suffix into Measurements box |
| A | none | tools/arc_tool.gd: TOOL.key -> keys.gd | arc | idle (or any non-typing tool) | Activate arc tool |
| A | per label | tools/arc_tool.gd: VARIANTS (two_point) | arc | idle / mid-gesture | Variant hint/shortcut: 2-Point Arc |
| A, A | per label | tools/arc_tool.gd: VARIANTS (centre) | arc | idle / mid-gesture | Variant hint/shortcut: Centre Arc |
| A | none | tools/arc_tool.gd: key | arc | idle, mid-gesture (VCB empty) | Toggle arc variant |
| C | none | tools/circle_tool.gd: TOOL.key -> keys.gd | circle | idle (or any non-typing tool) | Activate circle tool |
| Tab | none | tools/circle_tool.gd: key -> tilt_plane.gd | circle | idle / tilting | Start tilt-plane hinge pick or reset tilt plane |
| Shift | hold | tools/circle_tool.gd: tilt_plane.gd | circle | mid-gesture (tilting angle) | Free tilt angle (bypass 15° snap) |
| ° | Option+Shift+8 | tools/circle_tool.gd: accepts -> measure_box.gd | circle | typing (angle / chamfer / tilt) | Degree symbol for angle input |
| F | none | tools/fillet_tool.gd: TOOL.key -> keys.gd | fillet | idle (or any non-typing tool) | Activate fillet tool |
| F | per label | tools/fillet_tool.gd: VARIANTS (fillet) | fillet | idle / mid-gesture | Variant hint/shortcut: Fillet |
| F, F | per label | tools/fillet_tool.gd: VARIANTS (chamfer) | fillet | idle / mid-gesture | Variant hint/shortcut: Chamfer |
| F | none | tools/fillet_tool.gd: key | fillet | idle, mid-gesture (VCB empty) | Toggle fillet variant |
| Tab | none | tools/fillet_tool.gd: key | fillet (chamfer / profile) | idle, mid-gesture (VCB empty) | Flip reference face (upper / lower) |
| ° | Option+Shift+8 | tools/fillet_tool.gd: accepts -> measure_box.gd | fillet | typing (angle / chamfer / tilt) | Degree symbol for angle input |
| T | none | tools/guide_tool.gd: TOOL.key -> keys.gd | guide | idle (or any non-typing tool) | Activate guide tool |
| Right | none | tools/guide_tool.gd: key -> tool.gd: axis_lock_key | guide | mid-gesture | Cycle Red (X) axis lock -> plane lock -> free |
| Left | none | tools/guide_tool.gd: key -> tool.gd: axis_lock_key | guide | mid-gesture | Cycle Green (Y) axis lock -> plane lock -> free |
| Up | none | tools/guide_tool.gd: key -> tool.gd: axis_lock_key | guide | mid-gesture | Cycle Blue (Z) axis lock -> plane lock -> free |
| x / X | none | tools/guide_tool.gd: accepts -> measure_box.gd | guide | mid-gesture / post-commit | Array copy count (e.g. 5x, x5) |
| 0-9, ., -, +, *, /, (, ), ^ | none | tools/hole_tool.gd: accepts_idle -> measure_box.gd | hole | idle | Type hole diameter / diameter,depth before click |
| L | none | tools/line_tool.gd: TOOL.key -> keys.gd | line | idle (or any non-typing tool) | Activate line tool |
| L | per label | tools/line_tool.gd: VARIANTS (line) | line | idle / mid-gesture | Variant hint/shortcut: Line |
| L, L | per label | tools/line_tool.gd: VARIANTS (curve) | line | idle / mid-gesture | Variant hint/shortcut: Curve |
| Tab | none | tools/line_tool.gd: key -> tilt_plane.gd | line | idle / tilting | Start tilt-plane hinge pick or reset tilt plane |
| Shift | hold | tools/line_tool.gd: tilt_plane.gd | line | mid-gesture (tilting angle) | Free tilt angle (bypass 15° snap) |
| L | none | tools/line_tool.gd: key | line | idle, mid-gesture (VCB empty) | Toggle line variant |
| ° | Option+Shift+8 | tools/line_tool.gd: accepts -> measure_box.gd | line | typing (angle / chamfer / tilt) | Degree symbol for angle input |
| M | none | tools/move_tool.gd: TOOL.key -> keys.gd | move | idle (or any non-typing tool) | Activate move tool |
| M | per label | tools/move_tool.gd: VARIANTS (move) | move | idle / mid-gesture | Variant hint/shortcut: Move |
| ⌥ tap | per label | tools/move_tool.gd: VARIANTS (copy) | move | idle / mid-gesture | Variant hint/shortcut: Copy |
| ⇧ tap | per label | tools/move_tool.gd: VARIANTS (mirror) | move | idle / mid-gesture | Variant hint/shortcut: Mirror |
| ⌥ + ⇧ | per label | tools/move_tool.gd: VARIANTS (mirror_copy) | move | idle / mid-gesture | Variant hint/shortcut: Mirror copy |
| Right | none | tools/move_tool.gd: key -> tool.gd: axis_lock_key | move | mid-gesture | Cycle Red (X) axis lock -> plane lock -> free |
| Left | none | tools/move_tool.gd: key -> tool.gd: axis_lock_key | move | mid-gesture | Cycle Green (Y) axis lock -> plane lock -> free |
| Up | none | tools/move_tool.gd: key -> tool.gd: axis_lock_key | move | mid-gesture | Cycle Blue (Z) axis lock -> plane lock -> free |
| Ctrl / Option/Alt | tap | tools/move_tool.gd: key | move | idle, mid-gesture | Toggle Copy mode |
| x / X | none | tools/move_tool.gd: accepts -> measure_box.gd | move | mid-gesture / post-commit | Array copy count (e.g. 5x, x5) |
| Tab | none | tools/polygon_tool.gd: key -> tilt_plane.gd | polygon | idle / tilting | Start tilt-plane hinge pick or reset tilt plane |
| Shift | hold | tools/polygon_tool.gd: tilt_plane.gd | polygon | mid-gesture (tilting angle) | Free tilt angle (bypass 15° snap) |
| ° | Option+Shift+8 | tools/polygon_tool.gd: accepts -> measure_box.gd | polygon | typing (angle / chamfer / tilt) | Degree symbol for angle input |
| 0-9, s | none | tools/polygon_tool.gd: accepts_idle -> measure_box.gd | polygon | idle | Type polygon side count before click (e.g. 8s) |
| P | none | tools/push_tool.gd: TOOL.key -> keys.gd | push | idle (or any non-typing tool) | Activate push tool |
| P | per label | tools/push_tool.gd: VARIANTS (separate) | push | idle / mid-gesture | Variant hint/shortcut: Separate piece |
| ⌥ on a pull off a face | per label | tools/push_tool.gd: VARIANTS (join) | push | idle / mid-gesture | Variant hint/shortcut: Join into one solid |
| Tab smooth / ruled | per label | tools/push_tool.gd: VARIANTS (connect) | push | idle / mid-gesture | Variant hint/shortcut: Connect |
| Right | none | tools/push_tool.gd: key -> tool.gd: axis_lock_key | push | mid-gesture | Cycle Red (X) axis lock -> plane lock -> free |
| Left | none | tools/push_tool.gd: key -> tool.gd: axis_lock_key | push | mid-gesture | Cycle Green (Y) axis lock -> plane lock -> free |
| Up | none | tools/push_tool.gd: key -> tool.gd: axis_lock_key | push | mid-gesture | Cycle Blue (Z) axis lock -> plane lock -> free |
| Tab | none | tools/push_tool.gd: key | push (Connect) | idle, mid-gesture | Toggle Smooth / Ruled loft |
| Tab | none | tools/push_tool.gd: key | push | mid-gesture (pushing into face) | Cycle reachable target faces |
| Option/Alt | tap | tools/push_tool.gd: key | push | mid-gesture (pulling off face) | Toggle Join vs Separate piece for this pull |
| Option/Alt | tap | tools/push_tool.gd: key | push | mid-gesture (pushing into face) | Cycle end condition (Butt / Slice / Fully reach) |
| R | none | tools/rect_tool.gd: TOOL.key -> keys.gd | rect | idle (or any non-typing tool) | Activate rect tool |
| R | per label | tools/rect_tool.gd: VARIANTS (rect) | rect | idle / mid-gesture | Variant hint/shortcut: Rectangle |
| R, R | per label | tools/rect_tool.gd: VARIANTS (rotated) | rect | idle / mid-gesture | Variant hint/shortcut: Rotated Rectangle |
| Tab | none | tools/rect_tool.gd: key -> tilt_plane.gd | rect | idle / tilting | Start tilt-plane hinge pick or reset tilt plane |
| Shift | hold | tools/rect_tool.gd: tilt_plane.gd | rect | mid-gesture (tilting angle) | Free tilt angle (bypass 15° snap) |
| R | none | tools/rect_tool.gd: key | rect | idle, mid-gesture (VCB empty) | Toggle rect variant |
| ° | Option+Shift+8 | tools/rect_tool.gd: accepts -> measure_box.gd | rect | typing (angle / chamfer / tilt) | Degree symbol for angle input |
| Q | none | tools/rotate_tool.gd: TOOL.key -> keys.gd | rotate | idle (or any non-typing tool) | Activate rotate tool |
| Ctrl / Option/Alt | tap | tools/rotate_tool.gd: key | rotate | idle, mid-gesture | Toggle Copy mode |
| Tab | none | tools/rotate_tool.gd: key | rotate | idle (Stage.CENTRE) | Cycle protractor axis lock (auto -> X -> Y -> Z) |
| Shift | hold | tools/rotate_tool.gd: _turn_drag | rotate | mid-gesture (Stage.TURN) | Free angle (bypass 15° snap) |
| ° | Option+Shift+8 | tools/rotate_tool.gd: accepts -> measure_box.gd | rotate | typing (angle / chamfer / tilt) | Degree symbol for angle input |
| Space | none | tools/select_tool.gd: TOOL.key -> keys.gd | select | idle (or any non-typing tool) | Activate select tool |
| Shift / Cmd | hold + click/drag | tools/select_tool.gd: _click | select | idle, mid-gesture | Additive / toggle selection |

---

## 2. Key × Tool Grid (Mid-Gesture Marked)

Legend: `idle` = idle only · **`mid`** = mid-gesture only · **`both`** = idle and mid-gesture · `typing` = VCB typing only · `·` = unused in that tool (falls through to global `keys.gd` when idle/non-typing).

| Key | Global / All | select | paint | rect | circle | polygon | line | arc | push | fillet | hole | guide | move | rotate | Profile Ed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **Tab** | · | · | · | `both` (tilt) | `both` (tilt) | `both` (tilt) | `both` (tilt) | · | **`both`** (Connect / **face**) | `both` (flip) | · | · | · | `idle` (axis) | · |
| **Option / Alt** | · | · | · | · | · | · | · | · | **`mid`** (join / fit) | · | · | · | **`both`** (Copy) | **`both`** (Copy) | · |
| **Ctrl** | · | · | · | · | · | · | · | · | · | · | · | · | **`both`** (Copy) | **`both`** (Copy) | · |
| **Shift** | camera Pan | `both` (add) | · | **`mid`** (tilt free) | **`mid`** (tilt free) | **`mid`** (tilt free) | **`mid`** (tilt free) | · | · | · | · | · | **`both`** (Mirror) | **`mid`** (free °) | · |
| **Right** | · | · | · | · | · | · | · | · | **`mid`** (To pt X) | · | · | **`mid`** (X) | **`mid`** (X) | · | · |
| **Left** | · | · | · | · | · | · | · | · | **`mid`** (To pt Y) | · | · | **`mid`** (Y) | **`mid`** (Y) | · | · |
| **Up** | `idle` (leave ctx) | · | · | · | · | · | · | · | **`mid`** (To pt Z) | · | · | **`mid`** (Z) | **`mid`** (Z) | · | · |
| **Down** | `idle` (chooser) | · | · | · | · | · | · | · | · | · | · | · | · | · | · |
| **Esc** | `both` + `typing` | · | · | · | · | · | · | · | · | · | · | · | · | · | `both` |
| **Enter** | **`mid`** + `typing` | · | · | · | · | · | · | · | · | · | · | · | · | · | `both` |
| **Del / Bksp** | `idle` + `typing` | · | · | · | · | · | · | · | · | · | · | · | **`mid`** (del) | · | · |
| **Space** | `typing` (unit) | `idle` (pick) | · | · | · | · | · | · | · | · | · | · | · | · | · |
| **R** | · | · | · | **`both`** (var) | · | · | · | · | · | · | · | · | · | · | · |
| **C** | · | · | · | · | `idle` (pick) | · | · | · | · | · | · | · | · | · | `idle` (Curve) |
| **L** | · | · | · | · | · | · | **`both`** (var) | · | · | · | · | · | · | · | `idle` (Line) |
| **A** | · | · | · | · | · | · | · | **`both`** (var) | · | · | · | · | · | · | `idle` (Arc) |
| **P** | · | · | · | · | · | · | · | · | `idle` (pick) | · | · | · | · | · | · |
| **F** | `Cmd+Shift` (fb) | · | · | · | · | · | · | · | · | **`both`** (var) | · | · | · | · | · |
| **T** | `Shift+T` (grain) | · | · | · | · | · | · | · | · | · | · | `idle` (pick) | · | · | · |
| **M** | · | · | · | · | · | · | · | · | · | · | · | · | `idle` (pick) | · | `idle` (Mirror) |
| **Q** | · | · | · | · | · | · | · | · | · | · | · | · | · | `idle` (pick) | · |
| **G / B / D / U / H** | `idle` (toggles) | · | · | · | · | · | · | · | · | · | · | · | · | · | · |
| **0-9, ., -, +, *, /, (, ), ^** | `typing` / **`mid`** | · | · | **`mid`** | **`mid`** | `idle`+`mid` | **`mid`** | **`mid`** | **`mid`** | **`mid`** | `idle` | **`mid`** | **`mid`** | **`mid`** | · |
| **x / X** | `typing` (unit) | · | · | · | · | · | · | · | · | · | · | **`mid`** (arr) | **`mid`** (arr) | · | · |
| **s / S** | `typing` (unit) | · | · | · | · | `idle` (`8s`) | · | · | · | · | · | · | · | · | · |
| **°** (`Opt+Shift+8`) | · | · | · | `typing` | `typing` | `typing` | `typing` | · | · | `typing` | · | · | · | `typing` | · |

*(Global `Cmd` shortcuts — `Cmd+Z`, `Shift+Cmd+Z`, `Cmd+N`, `Shift+Cmd+N`, `Cmd+O`, `Cmd+G`, `Shift+Cmd+G`, `Shift+Cmd+F`, `Cmd+Y`, `Cmd+,` — apply across all tools and states.)*

---

## 3. Overloaded Keys (Different Meanings in Different Tools / States)

1. **`Tab`** — **4 distinct meanings across 7 tools** (all share the broad idea *"cycle or flip mode/orientation"*):
   - **Push/Pull (pushing into face, mid-gesture):** cycles reachable target faces (`_choose_face`).
   - **Push/Pull (Connect variant, idle/mid):** toggles Smooth / Ruled loft.
   - **Fillet (Chamfer / Profile variants, idle/mid):** flips reference face (upper ↔ lower).
   - **Rotate (Stage.CENTRE, idle):** cycles protractor axis lock (`auto → X → Y → Z`).
   - **Rect, Circle, Polygon, Line (idle / tilting):** starts or resets Tilt plane (`tilt_plane.gd`).
   - **Move, Select, Paint, Arc, Hole, Guide:** unused.

2. **`Option / Alt` (and `Ctrl`)** — **3 distinct meanings**:
   - **Move & Rotate (idle / mid-gesture):** toggles Copy mode.
   - **Push/Pull (pulling off a face, mid-gesture):** toggles Join into one solid vs Separate piece for this pull.
   - **Push/Pull (pushing into a face, mid-gesture):** cycles end condition (*Butt to plane* → *Slice at plane* → *Fully reach plane*).

3. **`Shift`** — **6 distinct meanings**:
   - **Camera (any tool):** hold + middle/right drag or two-finger trackpad drag = Pan instead of Orbit.
   - **Select (idle / mid):** hold + click/drag = additive / toggle selection.
   - **Move (idle / mid, VCB empty):** tap = toggle Mirror mode.
   - **Rotate (`Stage.TURN`, mid):** hold = free angle (bypass 15° snap).
   - **Tilt plane (Rect/Circle/Polygon/Line, mid):** hold = free tilt angle (bypass 15° snap).
   - **Global idle chords:** `Shift+T` (turn grain), `Shift+H` (unhide all), `Shift`+symbol while typing in VCB.

4. **`Up` arrow** — **3 meanings**:
   - **Move, Guide, Push/Pull (To a point) mid-gesture:** lock Blue (Z) axis → Red/Green plane → free.
   - **Global idle (inside group/component, VCB empty):** leave current group/component context.
   - **Model History branch chooser open:** move selection up.

5. **`Delete / Backspace`** — **3 meanings**:
   - **Typing in VCB:** delete last character.
   - **Move mid-gesture (VCB empty):** delete the grabbed board(s).
   - **Global idle (VCB empty):** delete selected boards/guides.

6. **Tool keys reused as variant toggles (`R`, `L`, `A`, `F`)**:
   - Pressing `R` from another tool activates Rectangle; pressing `R` again inside Rectangle (VCB empty) toggles Rotated Rectangle. Same pattern for `L` (Line / Curve), `A` (2-Point Arc / Centre Arc), and `F` (Fillet / Chamfer).

7. **Profile Editor (`L`, `A`, `C`, `M`, `Z`)**:
   - While Profile Editor is open, `L`, `A`, `C`, `M` switch Profile Editor tools/mirror instead of 3D tools.

---

## 4. SketchUp Key Comparison (G03)

| Napkin Action | Napkin Key | SketchUp Key | Match / Departure |
|---|---|---|---|
| Select | `Space` | `Space` | Match |
| Move | `M` | `M` | Match |
| Copy (Move / Rotate) | `Option` / `Ctrl` tap | `Option` (Mac) / `Ctrl` (Win) tap | Match |
| Rotate | `Q` | `Q` | Match |
| Push/Pull | `P` | `P` | Match |
| Rectangle | `R` | `R` | Match |
| Circle | `C` | `C` | Match |
| Line | `L` | `L` | Match |
| Arc | `A` | `A` | Match |
| Guide (Tape Measure) | `T` | `T` | Match |
| Axis locks (Red / Green / Blue) | `Right` / `Left` / `Up` | `Right` / `Left` / `Up` (`Down` = parallel/perp) | Match (R/L/U); `Down` free in Napkin |
| Array / Divide | `5x`, `*5`, `/5` | `5x`, `*5`, `/5` | Match |
| Polygon sides | `8s` | `8s` | Match |
| Group / Ungroup | `Cmd+G` / `Shift+Cmd+G` | `Cmd+G` / `Shift+Cmd+G` | Match |
| Undo / Redo | `Cmd+Z` / `Shift+Cmd+Z` | `Cmd+Z` / `Shift+Cmd+Z` | Match |
| Camera Orbit / Pan | Middle drag / `Shift`+drag | Middle drag / `Shift`+drag (`O`, `H`) | Match on mouse/`Shift` |
| Paint | *(no key)* | `B` (Paint Bucket) | Departure: `B` = New board on faces in Napkin |
| Fillet / Chamfer | `F` | `F` = Offset | Departure: Napkin uses `F` for Fillet/Chamfer |
| Hide / Unhide All | `H` / `Shift+H` | `H` = Pan (no default single key for Hide) | Departure: `H` = Hide in Napkin |

---

## 5. Candidate Keys for H534 Snap Cycling (Move, Copy, Mirror Mid-Gesture)

In **Move, Copy, and Mirror mid-gesture**, the following keys are **already taken**:
- `Right`, `Left`, `Up` (axis/plane lock)
- `Option/Alt`, `Ctrl` (toggle Copy)
- `Shift` tap (toggle Mirror, when VCB empty)
- `0–9`, `.`, `,`, `-`, `+`, `*`, `/`, `(`, `)`, `^`, `x`/`X` (Measurements box / array count)
- `Enter`, `Esc`, `Delete/Backspace`, `Cmd+...` shortcuts

Any other non-typing key (and any letter key intercepted by `move_tool.key(e)` before `m.tool_keys` / `accepts`) is technically free mid-gesture. The realistic candidates are:

| Candidate | Free in Move / Copy / Mirror mid-gesture? | What it already means elsewhere in Napkin | SketchUp | AutoCAD | SolidWorks | Blender |
|---|---|---|---|---|---|---|
| **`Tab`** (`Shift+Tab` reverse) | **Yes** (just add `"move"` to `keys.gd` `before_gui`) | Cycle/flip key in **Push/Pull**, **Fillet/Chamfer**, **Rotate**, and **Tilt plane** | Unused | **`Tab`** cycles overlapping snaps | **`Tab`** flips SmartMate Aligned / Anti-Aligned mid-drag | Edit/Object toggle (`B` picks base point in Move) |
| **`Down`** arrow | **Yes** | Only used when History branch chooser popup is open | Locks Parallel / Perpendicular inference | Unused for snap cycling | Unused for snap cycling | Unused for snap cycling |
| **`` ` ``** (Backtick) | **Yes** | Unused anywhere | Unused | Unused | Unused | *(FreeCAD 1.1+ Draft Snap uses `` ` `` to cycle snaps)* |
| **`V`** | **Yes** (if intercepted in `move.key`) | Unused anywhere | Unused | Unused | Unused | CAD Transform: vertex snap *(Plasticity: `V` relocates Move pivot)* |
| **`S`** | **Yes** (if intercepted in `move.key`, before `8s` / unit typing) | Polygon `8s` (idle); unit suffix when typing | Scale (`S`) | Stretch | Shortcut bar | Scale (`S`) |

### Recommendation: **`Tab`** (and `Shift+Tab` to reverse)

1. **Zero conflict in Move, Copy, and Mirror:** `Tab` is completely unused in `move_tool.gd` today. Wiring it requires only adding `"move"` to `keys.gd`'s `before_gui` list so Godot's GUI focus doesn't consume `Tab`.
2. **Follows G05 (*One key per idea, meaning the same thing in every tool*):** `Tab` is already Napkin's established *"cycle / flip alignment or option"* key across Push/Pull, Chamfer/Profile, Rotate, and Tilt plane. Using `Tab` in Move/Copy/Mirror means users don't have to learn a brand-new key, whereas `` ` `` or `V` would introduce an unrelated key and `Down` sits with the arrow axis locks (and Mirror has no axis lock).
3. **Strong CAD precedent:** Matches **SolidWorks SmartMates** (`Tab` flips aligned/anti-aligned mid-drag) and **AutoCAD** (`Tab` cycles snap candidates).
4. **No typing collision:** Unlike letter keys (`V`, `S`, `A`), `Tab` never collides with Measurements box unit typing or tool-switching keys.

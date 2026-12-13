# H534 — Research: Cycling Through Alignment Snaps (Outside / Inside / Middle)

For William, 2026-12-13.

**Recommendation:** Keep `inference.gd` as a single-target snap engine and let **`Tab`** inside Move, Copy, and Mirror cycle which plane of the moving board/selection meets the target snap (**Grab point → Inside face → Middle plane → Outside face**), borrowing `Tab`-cycling from **AutoCAD** and **SolidWorks SmartMates** and on-the-fly base-point switching from **Blender 4.0**.

---

## 1. Survey of CAD, Drafting &amp; Blender Tools

For each tool below: how you pick the **source** (moving) feature and **target** feature, whether alternatives are **cycled** or **shown at once**, **what is drawn**, and how it handles **inside / outside / middle of boxes** (flush-outside, flush-inside/abutting, centred).

### 1.1 SketchUp
- **Source &amp; target:** Click-grab-drop with Move (`M`). Your first click on the moving object sets the **grab point** (corner, edge midpoint, face); your second click on any visible geometry sets the destination ([Moving Entities Around](https://help.sketchup.com/en/sketchup/moving-entities-around)).
- **Cycling / locking:** **Arrow keys** tap-lock cardinal axes (`Right` = Red, `Left` = Green, `Up` = Blue, `Down` = Parallel/Perpendicular); holding **`Shift`** locks the currently active inference line ([Using Inferences](https://help.sketchup.com/en/layout/using-inferences)). There is **no** key to cycle through alternative snaps at one spot or switch which face of the moving box is the anchor—if you grabbed the wrong corner, you cancel (`Esc`) or orbit/X-ray (`View &gt; Face Style &gt; X-Ray`) to grab another point.
- **What is drawn:** Coloured dotted inference lines (Red/Green/Blue/Magenta), coloured snap dots, and tooltip labels (`Endpoint`, `Midpoint`, `On Face`).
- **Boxes (inside / outside / middle):** Handled by *which* corner or midpoint you grab first. Outside-to-outside flush requires grabbing an outer corner and snapping to the target's outer corner (or locking an axis and hovering the target face). Middle-to-middle requires grabbing an edge midpoint (no built-in face-centre snap on boxes).

### 1.2 Fusion 360 (`Align`, `Joint`, `Joint Origin`)
- **Source &amp; target:**
  - **`Modify &gt; Align`:** Pick a source face/edge/point ("From"), then a target ("To"). Faces snap with normals opposed (flush-inside/abutting) by default ([Fusion Align discussion](https://forums.autodesk.com/t5/fusion-support-forum/align-tool-changing-quot-angle-quot-sometimes-quot-flips-quot/td-p/10970234)).
  - **`Assemble &gt; Joint` / `Joint Origin`:** Hovering a face dynamically shows all snap points on that face at once (square = face centre, triangle = edge midpoint, cross = circle centre, dot = vertex); holding **`Ctrl`** (Windows) / **`Cmd`** (Mac) locks snaps to the hovered face ([About Joints](https://www.autodesk.com/learn/ondemand/tutorial/about-the-types-of-joints-in-fusion), [Joint Origin](https://help.autodesk.com/view/fusion360/ENU/?contextId=ASM-JOINT-ORIGIN)).
- **Cycling / flipping:** Not cycled by key at the cursor; **Flip** is a checkbox/button in the Align or Joint dialog that reverses the Z-axis / normal by 180°, plus an **Angle** field (90° steps) to spin around it.
- **What is drawn:** Blue snap-point glyphs on the hovered face and a triad (XY disc + Z arrow) showing the Joint Origin orientation.
- **Boxes (inside / outside / middle):** Face-to-face snaps centre-to-centre with normals opposed (inside-to-inside/abutting); clicking **Flip** makes normals same-direction (outside faces flush). `Joint Origin` also has a *Between Two Faces* mode to place an explicit mid-plane snap between the left and right faces of a board.

### 1.3 Onshape (`Mate Connectors`, `Flip`, `Reorient`)
- **Source &amp; target:** Select or implicitly hover a **Mate Connector** on the moving part, then one on the target part ([Mates](https://cad.onshape.com/help/Content/Assembly/mates.htm)). Holding **`Shift`** locks mate inference to the hovered face so you can reach its corners/midpoints/centre without slipping onto adjacent faces ([Mate Connector](https://cad.onshape.com/help/Content/PartStudio/mate_connector.htm)).
- **Cycling / flipping:** Keyboard shortcuts **`A`** flips the primary Z-axis 180° (inside vs. outside face orientation), and **`Q`** reorients (rotates) the secondary X/Y axes in 90° increments (also available as Flip / Reorient buttons in the Mate dialog).
- **What is drawn:** A tri-axis Mate Connector disc (blue Z-axis arrow, red X, green Y) and live preview of the mated part.
- **Boxes (inside / outside / middle):** Hovering a face centre snaps middle-to-middle; pressing **`A`** toggles opposing faces (abutting) vs. coplanar flush faces.

### 1.4 SolidWorks (`SmartMates`, `Tab` to flip)
- **Source &amp; target:** Hold **`Alt`** and drag a face/edge/vertex of the moving component onto a target face/edge/vertex ([Creating SmartMates](https://help.solidworks.com/2014/english/solidworks/Sldworks/t_Creatiing_SmartMates_SWassy.htm)).
- **Cycling / flipping:** While still holding `Alt` and hovering the target before dropping, pressing **`Tab`** toggles alignment between **Aligned** (normals same direction → flush outside) and **Anti-Aligned** (normals opposite → abutting inside). After dropping, right-click or `Q` breadcrumbs offer **Flip Mate Alignment**.
- **What is drawn:** A SmartMate cursor badge (coincident/concentric icon) and a live ghost/moved preview of the component flipping immediately on each `Tab` press.
- **Boxes (inside / outside / middle):** `Tab` directly solves flush-outside vs. abutting-inside for face mates; centering a board uses a *Width* mate (two outer faces to two target faces, unverified shortcut) or mid-plane mate.

### 1.5 Rhino 8 (`Osnap`, `SmartTrack`, `Gumball`, `DragStrength`, `Orient`)
- **Source &amp; target:**
  - **`Move` / `Orient` (`Orient`, `Orient3Pt`, `OrientOnSrf`):** Pick base point(s) on the moving object, then target point(s) using **Osnap** (`End`, `Mid`, `Cen`, `Int`, `Perp`, etc.) ([Rhino Window / Osnap](https://docs.mcneel.com/rhino/8/help/en-us/user_interface/rhino_window.htm)).
  - **`SmartTrack`:** Hovering Osnap points without clicking "acquires" temporary tracking points and projects dynamic alignment lines/intersections in 3D space.
  - **`Gumball`:** An on-object triad widget (World / CPlane / Object aligned) for direct axis/plane drags; **`DragStrength`** scales mouse sensitivity (e.g. `10%`) for fine nudging, not snap cycling ([Gumball](https://docs.mcneel.com/rhino/mac/help/en-us/commands/gumball.htm)).
- **Cycling:** No single-key cycle through inside/outside/middle presets. Users relocate the Gumball origin (`Cmd/Ctrl`-drag or Relocate Gumball) or pick explicit Osnaps.
- **What is drawn:** Osnap text tag at cursor, SmartTrack white/coloured tracking lines with small square acquisition markers, and the RGB Gumball arrows/arcs.
- **Boxes (inside / outside / middle):** Done by picking corner/midpoint Osnaps or SmartTrack midpoints between two edges (`Between` one-shot Osnap, unverified exact menu path in Rhino 8 Mac).

### 1.6 AutoCAD (`Object Snap Tracking`, `Tab` to cycle)
- **Source &amp; target:** In `MOVE` or `ALIGN`, pick a base point on the moving object, then a destination point ([Object Snap in AutoCAD](https://www.autodesk.com/learn/ondemand/tutorial/object-snap-in-autocad)).
- **Cycling:** When multiple snap candidates overlap or sit near the crosshairs, pressing **`Tab`** cycles through every snap point (`Endpoint`, `Midpoint`, `Intersection`, `Center`, etc.) and highlights the owning entity ([Object Snap Tracking](https://help.autodesk.com/view/ACD/2024/ENU/?guid=GUID-6FB309A8-2696-4383-8277-950E9E2756A8)).
- **What is drawn:** AutoSnap coloured glyph (square = endpoint, triangle = midpoint, etc.), tooltip name, and dashed **OTRACK** (`F11`) alignment vectors from hovered `+` points.
- **Boxes (inside / outside / middle):** `Tab` cycles overlapping *target* snaps under the cursor, not *source* faces of the moving box; middle-to-middle uses `Midpoint` or `Mid Between 2 Points` (`M2P`).

### 1.7 Shapr3D (`Align`, `Translate`, 3D Guidepoints)
- **Source &amp; target:** In **`Transform &gt; Align`**, tap a source face/edge/snap point on the moving body, then tap the target face/edge/point ([Introducing 3D Alignment](https://www.shapr3d.com/content-library/introducing-3d-alignment)). Hovering reveals 3D guidepoints (vertices, edge midpoints, face centres) ([Snapping Options](https://support.shapr3d.com/hc/en-us/articles/7873946289564-Snapping-Options)).
- **Cycling / flipping:** Not cycled by keyboard; floating on-screen **Flip** and **90° rotation** badges appear near the aligned body so you can invert face-to-face direction before confirming.
- **What is drawn:** Highlighted source/target faces, glowing 3D guidepoint dots, and floating Flip/Rotate gizmo icons.
- **Boxes (inside / outside / middle):** Selecting two faces snaps them **centre-to-centre** with normals opposed (abutting inside); tapping the Flip badge makes the faces coplanar/flush.

### 1.8 Plasticity (`Move` + `Freestyle`, `V` pivot, `Match Face`)
- **Source &amp; target:** Press **`G`** (or `M`) for Move, then **`F`** for **Freestyle** mode: click a base point/face on the moving body, then click the target point/face; holding **`Ctrl`** forces object snapping ([Plasticity community reference](https://www.reddit.com/r/Plasticity3D/) — *note: official `doc.plasticity.xyz` is a dynamic SPA without static anchor URLs, so exact key behavior is verified from community/tutorial references*). **`V`** relocates the move pivot to a vertex/midpoint/face centre before dragging. **`Match Face`** (from `S` command search) extends/matches a face to a target plane.
- **Cycling:** No single-key cycle of inside/outside/middle; you re-pick the pivot (`V`) or use Freestyle (`F`) from-to points.
- **What is drawn:** Gizmo axes, snap point dots (vertex/midpoint/face centre) when `Ctrl` is held, and live moved solid.
- **Boxes (inside / outside / middle):** Solved by `G` → `F` (click near face, far face, or face centre as the "from" point) or `V` to move the pivot to the face you want flush.

### 1.9 FreeCAD (`Draft Snap`, `Assembly` Joints, `Std Alignment`, `Manipulator`)
- **Draft Snap:** Explicit snap toolbar toggles (Endpoint, Midpoint, Center, Extension, Parallel, etc.); in v1.1+, **`Q`** sets a tracking hold point and **`` ` `` (backtick)** cycles overlapping snap candidates under the cursor ([Draft Snap](https://wiki.freecad.org/Draft_Snap)).
- **Assembly Workbench (1.0+):** Select faces/edges/LCS on two parts and create a Fixed/Slider/Revolute joint; the task panel has a **Reverse direction** button to flip Z-axis alignment ([Assembly Fixed Joint](https://wiki.freecad.org/Assembly_CreateJointFixed)).
- **`Std Alignment` (`Edit &gt; Align To...`):** Split-view dialog where you click 1–3 point pairs on the moving shape and fixed shape to compute a rigid transform ([Std Alignment](https://wiki.freecad.org/Std_Alignment)).
- **`Manipulator` Workbench (add-on):** *Aligner* tool aligns selected faces/edges/points with buttons to flip normal direction ([Manipulator Workbench](https://wiki.freecad.org/Manipulator_Workbench)).
- **Boxes (inside / outside / middle):** `Draft` move uses point-to-point snaps; `Assembly` and `Manipulator` align faces and flip normals via dialog buttons.

### 1.10 Blender 4.0+ &amp; Add-ons
- **Built-in Blender 4.0+ (`G` + `B`, Snap Base / Target):**
  - Snap Base modes (**Closest**, **Center**, **Median**, **Active**) choose *which* part of the moving selection snaps; Snap Target modes (**Vertex**, **Edge**, **Edge Center**, **Face**, **Increment**) choose what it hits.
  - Pressing **`B`** during `G` (Move) lets you click any vertex/edge/face point on the moving object on the fly as the **Snap Base** ("from" point), then click the target ("to" point) — *verified in Blender 4.0+ release behavior; `docs.blender.org` exact page URL unverified*.
- **Blender Add-ons (which ones exist and what they do):**
  - **CAD Transform** (`slcad_transform`, [GitHub](https://github.com/s-leger/blender_cad_transforms)): Full CAD from/to workflow (`G`/`R`/`S`), snap filters (`V` vertex, `E` edge, `F` face, `Shift+E` edge centre, `Shift+F` face centre), and **`A`** to average multiple points for midpoints.
  - **Snap Utilities Line** ([GitHub](https://github.com/Mano-Wii/Addon-Snap-Utilities-Line/blob/master/mesh_snap_utilities_line.py)): CAD-style line drawing and intersection/midpoint/extension snapping in Edit Mode (not an object-to-object box aligner).
  - **MACHIN3tools — Align / Align Pie** ([MACHIN3tools Align docs](https://machin3.io/MACHIN3tools/docs/align/)): Pie menu aligning objects/components by **View** or **Axis** (world, cursor, active object, floor, or centred between two objects).
  - **Mesh Align Plus** ([GitHub](https://github.com/egtwobits/mesh_mesh_align_plus)): AutoCAD-style *Align Planes / Align Lines / Align Points* by picking 3-point or face pairs.
  - **Simple Align** (Chipp Walters): 2D-layout-style panel for aligning/distributing bounding boxes (min/center/max along X/Y/Z) to active object.
  - **GrabDoc** ([Superhive](https://superhivemarket.com/products/grabdoc)) &amp; **ND** ([ND docs](https://docs.nd.hugemenace.co/)): **Not alignment helpers** — GrabDoc is a trim-sheet/normal-map baking camera setup, and ND is a non-destructive bevel/boolean modifier toolkit.

---

## 2. Comparison Table

| Tool | Source feature pick | Target feature pick | Cycle / Flip key | Drawn while choosing | Box flush / abut / centre |
|---|---|---|---|---|---|
| **SketchUp** | 1st click (grab point) | 2nd click (inference) | Arrows (axis), `Shift` (lock) — no snap cycle | Dotted RGB lines, snap dots, tooltip | Re-grab corner or midpoint |
| **Fusion 360** | Click face / snap glyph | Click face / snap glyph | Dialog **Flip** + Angle; `Cmd` face lock | All face snap glyphs + RGB triad | Face = abut; Flip = flush; *Between Two Faces* = mid |
| **Onshape** | Implicit Mate Connector | Implicit Mate Connector | **`A`** flip Z, **`Q`** rotate 90°, `Shift` lock | Tri-axis MC disc + live ghost | Face centre = mid-to-mid; `A` flips abut/flush |
| **SolidWorks** | `Alt`-drag entity | Hover target entity | **`Tab`** toggles Aligned / Anti-Aligned | SmartMate icon + live flipped preview | `Tab` flips flush vs. abut |
| **Rhino 8** | Base pt (`Orient`) / Gumball | Osnap + SmartTrack | None (re-pick or relocate Gumball) | Osnap tag, SmartTrack lines, Gumball | Pick corner/mid Osnaps or `Between` |
| **AutoCAD** | Base point | Hover target | **`Tab`** cycles overlapping target snaps | AutoSnap glyph + OTRACK vectors | Cycles target snaps; `M2P` for middle |
| **Shapr3D** | Tap face / edge / point | Tap face / edge / point | On-screen **Flip** &amp; Rotate badges | Glowing 3D guidepoints + Flip badge | Centre-to-centre abut; Flip = flush |
| **Plasticity** | `G`+`F` click or `V` pivot | Click target (`Ctrl` snap) | None (re-pick with `V` or `F`) | Gizmo + snap dots | Re-pick near/mid/far face with `F`/`V` |
| **FreeCAD** | Draft pt / Assembly LCS | Draft pt / Assembly LCS | `` ` `` (backtick) Draft cycle; **Reverse** btn | Draft snap icon / Joint LCS triad | Point snap or Joint Reverse button |
| **Blender 4.0+** | Closest/Center/Median/Active or **`B`** | Snap Target (Vert/Edge/Face) | **`B`** re-picks base point mid-move | Snap circle/crosshair + base-point reticle | `B` picks corner/centre; add-ons (Simple Align / MACHIN3) align bounds |

---

## 3. Candidate Designs for Napkin

Napkin's constraints:
- **One snapping engine (`viewport/inference.gd`):** returns one target snap per cursor position (`endpoint &gt; midpoint &gt; centre &gt; guide crossing &gt; on edge &gt; on guide`), plus soft axis inference (`I18`, 8° stick / 12° release).
- **Existing keys in Move (`viewport/tools/move_tool.gd`):**
  - **Arrows:** cycle axis lock → plane lock → free (`tool.gd`).
  - **`Option` / `Ctrl`:** toggle Copy.
  - **`Shift` tap:** toggle Mirror.
  - **`1–9`, units:** typed distance in Measurements box.
  - **`Tab`:** already Napkin's "flip/cycle option" key in Push/Pull (Connect Smooth/Ruled), Chamfer/Profile (flip face), Rotate (cycle axis), and Tilt plane — and **currently unused in Move**.

### Candidate A: `Tab` Cycles Moving-Object Anchor (`Grab → Inside → Middle → Outside`) — **Recommended**
- **How it works:** Grab anywhere on the moving board (or start Mirror) and move to any target snap (`inference.gd` + `I18` work unchanged). Tap **`Tab`** (and `Shift+Tab` to reverse) to cycle *which plane of the moving selection* meets the target snap along the active move axis (or target face normal / mirror normal):
  1. **Grab point** (default — identical to today's SketchUp behaviour, G03).
  2. **Inside face** (near face of moving board meets target → **abutting / flush-inside**).
  3. **Middle plane** (centre of moving board meets target → **centred / middle-to-middle**).
  4. **Outside face** (far face of moving board meets target → **flush-outside**).
  - In **Mirror (`Shift`)**: `Tab` cycles the mirror plane placement between **Target face / midpoint** (default) and the mirrored board's **Near / Middle / Far** alignment against that target.
- **What the screen shows:** A dashed highlight on the active plane of the moving board (blue for inside/outside face, teal for middle plane, matching G20), the amber/ghost draft jumping immediately to the new alignment (G01), and a crisp tooltip line (`Align: Inside → Face`, `Align: Middle → Centre`, `Align: Outside → Face`).
- **Fits `inference.gd` &amp; `I18`:** `inference.gd` stays single-target. `move_tool.gd` simply computes the 1D offset between the grab point and the moving selection's `min / mid / max` along the move axis (or target normal) using a small helper on `tool_geometry.gd`.
- **Cost to build:** **Low–Medium (1–2 jobs).** Viewport-only (`move_tool.gd`, `tool_geometry.gd`, `view` plane highlight). Zero worker or `.FCStd` protocol changes.

### Candidate B: Two-Step Base-Point Re-Pick (`B`) + Flip
- **How it works:** Mid-move, press **`B`** (like Blender 4.0) to freeze the moving board and pick a new base point on it (`endpoint`, `midpoint`, `centre`), then resume moving to the target; add a flip key for face normals.
- **What the screen shows:** Moving board freezes; `inference.gd` snaps on the moving board itself to pick a new handle.
- **Fits `inference.gd` &amp; `I18`:** Requires toggling raycast visibility on the moving board during the sub-step, and forces users to orbit to hit occluded back faces just to make an outside face flush.
- **Cost to build:** **Medium (2–3 jobs).** New suspended sub-state in `move_tool.gd` and raycast-mask handling.

### Candidate C: On-Screen Alignment Matrix / HUD Strip
- **How it works:** Hovering a target board pops up a 3×3 or 3-pill strip (`Inside | Middle | Outside`) clickable or keyed `1–3`.
- **What the screen shows:** Floating pill strip near cursor or top-right.
- **Fits `inference.gd` &amp; `I18`:** Breaks keyboard-first SketchUp flow (G03) and collides with `1–9` number entry in the Measurements box.
- **Cost to build:** **Medium–High (3 jobs).** New HUD widget + input routing conflicts.

### Why Candidate A Wins
1. **Zero key conflicts:** `Tab` is free in Move and already means "flip/cycle" across Napkin's other tools (G05); numbers stay 100% free for the Measurements box.
2. **Works on occluded faces:** You can make a board's far/back face flush with a cabinet side without orbiting behind it.
3. **Preserves SketchUp feel by default:** Until you tap `Tab`, Move behaves identically to today (G03).
4. **Unifies Move, Copy, and Mirror** with one mental model and minimal code.

![Proposed Tab-cycling alignment anchors in Move and Mirror](snap-alignment-research.svg)

---

## 4. Questions for William (P103)

1. **Key choice:** Should **`Tab`** cycle the moving anchor (`Grab → Inside → Middle → Outside`) in Move/Copy/Mirror, matching Push/Pull, Chamfer, and Rotate?
2. **Reset between moves:** Should the anchor mode reset to **Grab point** after each click/commit (so every new Move starts SketchUp-style), or stay sticky while Move is active?
3. **Target side when hovering a board face:** When you hover a target board's face, is cycling just the *moving* board's **Inside / Middle / Outside** against that hovered face enough, or do you also want a step that jumps the target from the hovered face to the target board's **Middle** without moving the cursor?
4. **Mirror behaviour:** When mirroring with `Shift`, should `Tab` cycle the mirror plane across **Target face / Board middle / Far face**, or only flip which side of the mirror plane the copy lands on?

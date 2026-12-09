# T312: Board History in Properties — Design Proposal

**Work item:** T312 (H405)  
**Probe:** [probes/H405-board-history.py](../../probes/H405-board-history.py)  
**Related:** `viewport/property_panel.gd`, `worker/naming.py`, T323 (per-object undo tree, future)

---

## 1. Where We Are Today

Today, selecting a board shows a single read-only breadcrumb line in **Properties** (`viewport/property_panel.gd`):

```
Rectangle → Pull → Circle → Cut → Paint → Move
```

This comes from `ModelNames._history` in `worker/naming.py`, which reads the Napkin journal (`applied` ops). You can read the steps, but you cannot click one, scrub back to see how the board looked before a cut or fillet, or insert an earlier change.

---

## 2. What FreeCAD Supports (Probe Findings)

We probed FreeCAD 1.1.4 with [probes/H405-board-history.py](../../probes/H405-board-history.py) on a 7-op board (`rect` → `new_board` → `circle` → `push_pull` → `fillet` → `set_material` → `move`):

1. **Ordered feature chain (`body.Group` + `BaseFeature`):**
   - `body.Group` holds sketches (`Sketcher::SketchObject`) and solid features (`PartDesign::Pad`, `PartDesign::Pocket`, `PartDesign::Fillet`, etc.) in chronological order.
   - Each `PartDesign::Feature` points to the previous solid feature via `BaseFeature` (`Pad` → `Pocket` → `Fillet`), and `body.Tip` points to the active end of the chain.
2. **Moving `body.Tip` back and forward:**
   - Setting `body.Tip = earlier_feature` followed by `doc.recompute()` immediately updates `body.Shape` to that step:
     - `Tip = Pad`: `120,000.0 mm³` (6 faces, 12 edges)
     - `Tip = Pocket`: `115,476.1 mm³` (8 faces, 15 edges)
     - `Tip = Fillet`: `115,390.3 mm³` (9 faces, 18 edges)
     - `Tip = None`: `NULL`
   - Moving `body.Tip` without `doc.recompute()` leaves `body.Shape` stale.
   - **Later features keep their `.Shape`:** When `Tip` is moved back to `Pad`, `Pocket.Shape` and `Fillet.Shape` remain intact in `body.Group` (in the Body's local coordinates). Napkin can use the final feature's shape directly to render a **ghost** of later steps without extra recomputation.
3. **Saving with `Tip` moved back:**
   - Saving (`.FCStd`) with `body.Tip = Pocket` persists `body.Tip = Pocket` in the file. Reopening in FreeCAD or Napkin's `Session` opens with `body.Shape` at `Pocket`, while `Fillet` remains in `body.Group` and can be restored immediately by moving `Tip` forward to `Fillet` + `recompute()`.
4. **Editing or inserting at an earlier step:**
   - **Parameter edit** (e.g. changing `Pad.Length` from 20 mm to 30 mm while `Tip = Pad`): updates `Pad` (`180,000.0 mm³`), and moving `Tip` forward to `Fillet` recomputes `Pocket` and `Fillet` cleanly (`175,390.3 mm³`, `fillet.isValid() == True`).
   - **Inserting a new feature** while `Tip = Pad`: FreeCAD inserts the new `Sketch` + `Pocket` right after `Pad` in `body.Group` and automatically rewires `Pocket.BaseFeature` from `Pad` to `EarlyPocket`.
5. **How Napkin's journal maps to features:**
   - **1-to-1 `PartDesign::Feature` ops:** `new_board` (`Pad`), `push_pull` (`Pad`/`Pocket`), `fillet` (`Fillet`), `chamfer` (`Chamfer`), `loft`, `sweep`, `profile_cut`, `profile_add`. Each stores `SSOp` / `SSOps`.
   - **Sketch ops:** `rect`, `circle`, `polygon`, `line`, `arc`, `curve` create `Sketcher::SketchObject`s paired with the `Pad`/`Pocket` that extrudes them.
   - **Board-level / non-PartDesign ops:** `set_material` (`Paint`), `turn_grain`, `move`, `rotate`, `rename`, `resize_stock` (edits existing `Pad`/`Sketch`), `fit`, `mirror`, `make_component`, `make_assembly`. These do not create a `PartDesign::Feature` and have no `Tip` position.
   - *(Note: `ModelNames._history` currently omits `fillet`, `chamfer`, `loft`, `sweep`, and `profile_*` because it only checks `STEPS` and `Pad`/`Pocket` — we should include them when building the history list.)*

---

## 3. Proposed Design

### Where the History Shows
Inside **Properties** (`viewport/property_panel.gd`), right under the board title where the static breadcrumb currently lives. It becomes a compact, interactive **History** block for the selected board (or shared component definition).

### What Each Step Is Called
Every step uses **William's plain woodworking / Napkin terms**, never FreeCAD's internal names:

| FreeCAD feature | Napkin step label | Example detail |
|---|---|---|
| Base `Sketch` + `PartDesign::Pad` | **Rectangle & Pull** (or **Hexagon & Pull**, etc.) | `100 × 60 × 20 mm` |
| Later `Sketch` + `PartDesign::Pad` | **Pull** (or **Circle pull**) | `+10 mm` |
| `Sketch` + `PartDesign::Pocket` | **Circle cut** / **Rectangle cut** | `depth 10 mm` |
| `PartDesign::Fillet` | **Round edges** | `radius 2 mm` |
| `PartDesign::Chamfer` | **Chamfer edges** | `2 mm` |
| `profile_cut` / `profile_add` | **Edge profile** | `Ogee` |
| `loft` / `sweep` | **Loft** / **Sweep** | — |

Non-shape operations (`Paint`, `Move`, `Rotate`, `Turn Grain`) don't correspond to a `Body.Tip` position, so they stay in their existing Property sections (**Material**, **Position**) rather than pretending to roll back when `Tip` moves.

### How You Roll Through It
Three ways that stay in sync:
1. **Scrub slider** at the top of the History block (`Step 2 of 3`).
2. **Previous / Next (`◀` / `▶`) step buttons** for single-step inspection.
3. **Click any step row** in the list to jump straight to that step.

When rolled back (`active_step < total_steps`), a subtle pill button **`Return to latest`** appears right next to the slider so you can jump back to the finished board in one click.

### What You See
- **In the 3D viewport:**
  - The selected board renders its solid geometry **at the chosen step** (`body.Shape` with `body.Tip` at that feature).
  - **Later steps are ghosted:** Using the final feature's `Shape` (still intact in `body.Group`), the finished silhouette beyond the current step is drawn as a faint translucent/dashed ghost (neutral grey/white tint — avoiding amber, violet, and red per G07) so you can see where later cuts and fillets will land.
  - Other boards in the model stay visible as normal (or slightly dimmed if desired) so you can check clearances in context.
- **In Properties:**
  - The active step is highlighted; later steps are dimmed/italicized.
  - The step's own parameters (e.g. `Radius: 12 mm`, `Depth: 10 mm`) remain editable right below, just as they are today.

### What Happens If You Edit at an Earlier Step (and How This Leads to T323)
1. **Editing an existing dimension** (e.g., changing `Rectangle` width or `Pull` thickness while rolled back):
   - Updates that feature immediately in the rolled-back view.
   - Rolling forward (or clicking `Return to latest`) recomputes later steps on top of the updated geometry. If a later step can no longer find its edges or faces (e.g., a fillet on a removed corner), Napkin flags that step in red with a clear message (G10) instead of silently failing.
2. **Adding a new cut or fillet while rolled back:**
   - Because FreeCAD's `Body.Tip` is linear, adding a new feature while `Tip` is at step 2 **inserts it between step 2 and step 3** and rewires step 3's `BaseFeature` to the new feature.
   - To prevent surprises (G13), while rolled back we show a clear notice: *"Viewing step 2 of 3 — new cuts will insert before Round edges"*.
3. **Why this leads to T323 (per-object undo tree):**
   - FreeCAD's `Body.Tip` gives us a **single linear timeline** of 3D solid features. It cannot keep two competing versions of step 3 (a branch) if you want to roll back and try a different cut without losing the old one, nor can it roll back non-solid ops (`Move`, `Paint`, `Array`).
   - **T323** will build a branching per-object undo tree in Napkin's own model/journal layer on top of what T312 establishes here.

### What Is Saved
- **Recommended:** Saving the file (`Cmd+S` / autosave) always restores `Body.Tip` to the **latest** feature on disk (while keeping the UI's scrub position in the current session if still open). That way, reopening the `.FCStd` file in FreeCAD or exporting/printing never accidentally produces a half-rolled-back board.
- *(Alternative: save `Body.Tip` as-is, since FreeCAD persists it natively, and show a prominent "Rolled back to step 2 of 3" banner on reopen.)*

---

## 4. Mock-up

```
┌─ Properties ───────────────────────┐   ┌─ 3D Viewport ──────────────────────────┐
│ Rectangular board with a circular  │   │                                        │
│ recess                             │   │       ┌──────────────────────┐         │
│                                    │   │      / · · · · · · · · · · ·/│  <─ ghost│
│ History (Step 2 of 3)              │   │     /──────( O )───────────/ │   (step 3│
│ [◀] ━━━━●────── [▶]  [Latest]      │   │    ┌──────────────────────┐  │   fillet)│
│                                    │   │    │  Solid at Step 2     │  │         │
│   1. Rectangle & Pull  100×60×20   │   │    │  (Circle cut)        │ /          │
│ ● 2. Circle cut        r=12, d=10  │   │    └──────────────────────┘/           │
│   3. Round edges       r=2 mm  (dim)│   │                                        │
├────────────────────────────────────┤   └────────────────────────────────────────┘
│ Circle and cut (on the top face)   │
│   Radius:      [ 12 mm ]           │
│   Depth:       [ 10 mm ]           │
└────────────────────────────────────┘
```

---

## 5. Questions for William

1. **Adding new tools while rolled back:** When you're rolled back to an earlier step and use Push/Pull or Fillet, should Napkin **insert the new step right there before the later steps** (Recommended, matching FreeCAD's `Body.Tip` and showing a small banner), or **lock new 3D edits** until you click `Latest`?
2. **Saving while rolled back:** Should saving always write the **finished board** (`Tip` at the latest step) to the `.FCStd` file so exports and reopens are always complete (Recommended), or **remember the rolled-back step** in the saved file?
3. **Non-shape steps (`Paint`, `Move`, `Rotate`):** Should the History scrubber show **only 3D shape steps** (Recommended, since those are what `Body.Tip` can actually roll back, while Material and Position stay in their own sections below), or list `Paint` / `Move` as non-scrubbable markers?
4. **Undo (`Cmd+Z`) behaviour:** Should rolling the History slider be **inspection-only** (Recommended, so scrubbing through steps doesn't clutter `Cmd+Z`), or an undoable action?

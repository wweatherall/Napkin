# H314 · Native FreeCAD structures for Napkin

Use **structure B, with a PartDesign Body for each board and a Draft Link Array for a row**. Keep A’s native Part booleans for operations on a whole row or across independent definitions. The trial found no blocker to starting the PartDesign build. A and B both bring this model from 58 objects to 15. B puts the profile and its Pad or Pocket together in the Body’s feature history, and models A53’s default face pull as a second Pad in the same piece of wood. The separate-piece form uses 33 objects and retains both editable Bodies in one shared component.

## Reproduce

From the worktree root, run the two commands in order. The GUI command opens a separate FreeCAD process with isolated preferences, edits disposable copies, and closes that process when it finishes. Open the [A sample](a.FCStd), [B sample](b.FCStd), or [two-Body sample](b-separate.FCStd) to inspect the native files directly.

```sh
docs/spikes/t254/run.sh
docs/spikes/t254/run.sh --gui
```

The scripts use FreeCAD 1.1.4 and write under `scratch/t254/`. The first command produces the saved FCStd fixtures, STEP files, four TechDraw SVGs per row and `tables.md`. The second produces native GUI saves, edited copies, tree screenshots and `gui-results.md`. It performs property and feature edits through native FreeCAD Python objects in the GUI, then saves and reopens each edited file. The screenshots combine the native tree capture with FreeCAD’s image of the same OpenGL view. FreeCAD emitted a view-restore warning when opening Today’s old GUI records. Its geometry and tree were available. The GUI-authored candidate saves reopened with the native Draft view provider.

## Exact rebuild and native trees

The [Napkin source](../../../04_Napkin_Drawings/morror%20array%20holes.FCStd) has seven stations in its journal (source plus six copies). [William’s FreeCAD source](../../../04_Napkin_Drawings/array%20example%20from%20free%20cadi.FCStd) has six pattern occurrences and uses different dimensions. The eight- and forty-station versions are separate timing fixtures. The five journal guides are viewport-only at this revision. A, B and B separate preserve the seven stations, three line segments and solid occupancy. The headless build compares the occupied volume in both directions against the saved Napkin geometry. It checks the SHA-256 digests of both source files before and after the run. A and B separate preserve all fourteen individual solids. B joins the matching pair at each station as A53 specifies.

| Model | Saved objects | Solids | STEP solids | TechDraw edges F/T/R/I |
| --- | --- | --- | --- | --- |
| William | 14 | 6 | 6 (direct) | 42/12/10/90 |
| Today | 58 | 14 | 14 (direct) | 7/14/70/105 |
| A | 15 | 14 | 14 (world fallback) | 7/14/70/105 |
| B | 15 | 7 | 7 (world fallback) | 7/14/70/105 |
| B separate | 33 | 14 | 14 (world fallback) | 7/14/70/105 |

A puts both extrusions directly inside the shared `App::Part`, whose shape holds both solids. B uses a Body with two sketches and two Pads. The small sketch is explicitly placed in the Body’s frame, with its height driven by the first feature’s length. B separate puts two Bodies in one `App::Part` and arrays that component. Both drafts keep one planar sketch for the three loose lines. The filled outline in the old file becomes a closed sketch wire. A future push can use that wire as the profile. The Ortho array stays collapsed for the baseline tree and object count. H229 found that enabling Expand Array persists an additional link element per station and that moving a generated Ortho link element directly fails to update the evaluated row.

| Tree | What FreeCAD shows |
| --- | --- |
| [William](william-tree.png) | Body → Sketch and Pad, Sketch001 and Pad001, then LinearPattern |
| [Today](today-tree.png) | Two hidden definitions, one placement holder, seven pairs of links and seven assembly groups |
| [A](a-tree.png) | Board 1 row → Board 1 (Part) → two sketch/extrusion features |
| [B](b-tree.png) | Board 1 row → Board 1 (Body) → two sketch/Pad features |
| [B separate](b-separate-tree.png) | Board 1 row → Board 1 component → two independent Bodies |

The two source files kept these digests.

- Today source SHA-256 `a9899fc68288c23da03e2aef3c3c1054306118c1ec7177e359dd5296a4d1a6a4`
- William source SHA-256 `6ffb6a37a2b79bff3b5e304982a3a0f1bee9d3a9182f1f4724c3a246795dcc65`

William’s `LinearPattern` produces six separate solids with `Body.AllowCompound = true`. FreeCAD 1.1.4 can store multiple disjoint occurrences in one Body. The pattern exposes individual occurrences only as geometry, so a Link Array remains the better fit for movable station identities and components made from multiple Bodies.

## Editing and exporting in FreeCAD

| Model | FreeCAD parameter edits | Move one member | Inside / outside cuts |
| --- | --- | --- | --- |
| William | Radius 38.51 → 43.51 mm. Height +9 mm. 6 → 5 solids | LinearPattern exposes count and spacing with no per-occurrence Placement | One outside cut. Inside cut reached 6 stations. Both survived reopen. |
| Today | Radius 370.00 → 375.00 mm. Height +9 mm. 14 → 14 solids | One station moved +60, +20, +9 mm with the worker's detach | One outside cut. Inside cut reached 7 stations. Both survived reopen. |
| A | Radius 370.00 → 375.00 mm. Height +9 mm. 14 → 12 solids | One station moved +60, +20, +9 mm via Point Array | One outside cut. Inside cut reached 7 stations. Both survived reopen. |
| B | Radius 370.00 → 375.00 mm. Height +9 mm. 7 → 6 solids | One station moved +60, +20, +9 mm via Point Array | One outside cut. Inside cut reached 7 stations. Both survived reopen. |

For the radius, edit the first sketch’s Radius or Diameter constraint. William’s original sketch accepted a new Radius constraint. Count is `Number X` in Draft and `Occurrences` in William’s pattern. Today’s `Count` lives on the placement holder. The worker creates or deletes the individual links when Napkin edits the count. In the FreeCAD property editor the same field leaves the link count at seven. Change `Length` on B’s and William’s small Pad or `Length Fwd` on A’s and Today’s extrusion.

For a stock Ortho array, FreeCAD offers array spacing and count, and no direct editable per-station placement that controls the evaluated row. To make one placement independent, build a Point Link Array over station points and edit that station’s X/Y/Z. The trial performs the conversion from the actual Ortho placements and checks world-space geometry after reopening. An equivalent manual workflow uses native points, a Part Compound and Draft Point Array. For the older Napkin file the worker’s detach clears motion expressions and retains its linked definition before the pair moves. William’s LinearPattern has no per-occurrence Placement.

For an outside hole, use a cylinder or sketch extrusion as the tool of a Part Cut on the row. Today needs a compound of its separate links first. For an inside hole, edit the definition’s Part Cut in A or add a placed sketch and a Pocket in B. The outer Part Cut reevaluates when the shared feature changes. On A and B, the tested outer cutter follows translation of the row and keeps its own position when the definition below changes. William’s Body supports a Pocket through one station and a second LinearPattern for that Pocket, with count and pitch driven by the stock pattern. A Part Cut on the patterned Body gives a separate, outside cut. The cut fixture was checked against before-and-after volumes and occupied positions after reopening.

All five baseline rows produced four nonempty TechDraw projections and round-tripped the expected solid counts through STEP. FreeCAD’s standard assembly STEP export dropped the nonzero world translation of the compact Draft row. An outer App Part carrying that placement still dropped it in both trials. The evaluated-world STEP fallback preserves the individual solid bounds and total volume. The export issue applies equally to A and B. A world-shape export distributes geometry for exchange. The editable parametric definition stays in the FCStd.

| Model | Assembly STEP with a placed App::Part around an origin-local array |
| --- | --- |
| A | Lost world-space placement |
| B | Lost world-space placement |

## PartDesign capabilities

| Capability | Observed after save and reopen |
| --- | --- |
| Cross-board, ShapeBinder | 56,657.52 → 55,752.74 mm³ on both boards |
| Cross-board, SubShapeBinder | 56,657.52 → 55,752.74 mm³ on both boards |
| Cross-board, Copy | 56,657.52 → 55,752.74 mm³ on both boards |
| Whole-board mirror | Whole Body mirrored about X=20. Source Pad edit followed. |
| Parallel fit and tied cut | After target move and resize, Pad 30 → 39 mm and Pocket 30 → 21 mm |
| Angled fit | 45° placed datum. Average fitted thickness followed 45 → 51 mm. |
| A, Union | Editable source Pads and recomputed shape |
| A, Subtract | Editable source Pads and recomputed shape |
| A, Intersect | Editable source Pads and recomputed shape |
| A, disjoint Union | Editable source Pads and recomputed shape |
| B, Union | Editable source Pads and recomputed shape |
| B, Subtract | Editable source Pads and recomputed shape |
| B, Intersect | Editable source Pads and recomputed shape |
| B, disjoint Union | Invalid with single-solid policy |

- **Component and row.** One Body for each piece of wood, and one App Part when there are multiple pieces. The baseline uses the same array mechanism for a Body or a multi-Body component. Keep individual Body IDs and a stable component-local path through the row adapter.
- **Cross-board cut.** A master sketch plus one whole-profile binder and Pocket per Body kept both cuts editable and live after the master radius changed. ShapeBinder with Trace Support and SubShapeBinder both passed with Bodies at two different Z placements. A copied sketch with a radius expression also passed. Prefer a whole-profile SubShapeBinder because it shares the outline and avoids per-dimension wiring. The copy trial shares only its radius through an expression. FreeCAD shows the upstream sketch and each Body’s binder and Pocket. Napkin still owns the transaction across every affected Body.
- **Attachments and plane fits.** The new sketches use local Placement. For resize_stock, drive the two profile dimensions in the sketch and the extrusion axis with Pad Length. A Pad Length expression can follow a parallel target plane, and a Pad can grow to an independent, angled datum with Up to Face. For a parallel blind cut a Pocket Length expression can follow the same kind of target plane. Build the general target frame from Napkin’s geometric reference and write it to a datum or placement. The trial covers a moved and resized parallel target, and a moved angled datum. General plane fits still need the existing geometric resolver, dependency ordering, cycle handling, oblique profile and reverse fit checks. Only William’s source uses generated-face attachment. The candidate files keep A03’s geometric reference contract.
- **Mirrors.** Part Mirroring of the entire placed Body follows a Pad edit. Keep the external Part feature for whole-board mirroring. PartDesign Mirrored can repeat additive or subtractive features inside a Body. Mirroring a linked instance or group still needs a world-placed input, as in the existing compound wrapper (A26).
- **Solid tools.** PartDesign Boolean and Part Fuse/Cut/Common both retain editable input Bodies and recompute after an input Pad changes. Prefer PartDesign Boolean when the edit has one destination Body and the result stays one solid. A Part result can represent a disjoint union as separate pieces within a component, following I95. Use Part booleans for assembly or row-level edits and to retain independent tool pieces for Trim. The candidate Bodies explicitly set Allow Compound to false, and the disjoint PartDesign Union failed under that setting. Trim’s retention and visibility rules belong in H311.

## Recompute cost

| Model | Stations | Objects | Forced recompute, ms |
| --- | --- | --- | --- |
| William | 8 | 14 | 27.09 |
| Today | 8 | 62 | 14.98 |
| A | 8 | 15 | 6.13 |
| B | 8 | 15 | 12.64 |
| B separate | 8 | 33 | 9.35 |
| William | 40 | 14 | 85.61 |
| Today | 40 | 190 | 47.54 |
| A | 40 | 15 | 12.31 |
| B | 40 | 15 | 18.98 |
| B separate | 40 | 33 | 13.27 |

| Fixture | Model | Objects | Forced recompute, ms |
| --- | --- | --- | --- |
| 48-hole run | Today | 109 | 413.60 |
| 48-hole run | B | 13 | 523.59 |
| 20 alternating edits | Today | 81 | 17678.32 |
| 20 alternating edits | B | 51 | 2278.50 |

Numbers are medians of seven warm runs after one warm-up, in milliseconds on this Mac with FreeCAD 1.1.4. Every sample marks shape features dirty, then recomputes. Row tests keep the pitch fixed and leave the array compact. William’s model uses his own pitch and dimensions, so compare its scaling separately from the matched Napkin geometry. The 48-hole tests use a 1200 × 600 × 18 mm panel and 48 evenly spaced Ø24 mm holes. Today uses the worker’s one Part Cut and compound of native sketch extrusions. B uses one Pocket and 48 circles in one sketch. The 20-edit panel alternates ten adds and ten cuts to keep twenty feature steps in both representations. The figures include feature rebuilds and exclude viewport delivery, mesh export and saving. A rebuilt the row faster than B in all completed comparisons. Both keep the row at a fixed object count. The 48-hole winner changed between runs. Earlier full runs measured 653–915 ms for Today and 583–606 ms for B. The latest run measured 414 and 524 ms. B used 13 objects for the hole run, down from 109. The alternating chain rebuilt in 1.4–2.3 s for B and 3.5–17.7 s for Today across the completed runs. The spread makes the latest speed ratio unsuitable as a product latency estimate.

## Napkin changes and order

- **A or B.** `move.py` needs native row creation, count and pitch edits, conversion to points on the first irregular move, and stable member identities through detach, make unique, visibility, deletion and original promotion. `model.py` and `export.py` need one inventory for editing frames, picking paths, paint, world geometry, TechDraw, STEP and cut-list quantities. Port `assembly.py` to shared definitions for pieces which travel together.
- **A.** Most stock, cut and fit operations can keep their existing Part features. `push.py` must add the feature inside the shared component and avoid the per-station assembly fan-out. A52’s outside stage can use native Part features wrapping the row. A53’s default still needs a union which yields one solid where the pull joins.
- **B.** `model.py` and `push.py` need profile-to-Pad/Pocket creation, a Body Tip adapter, profile ownership, same-material joining and the two-Body component form for Option. `plane_fit.py` must work with Pads and Pockets and derive the native datum or length from geometric face references. `mirror.py` can retain Part Mirroring and must resolve instances to their placed Body or component result. Update `object_properties.py` for native length/constraints, `paint.py` for material placement, and existing selection and deletion helpers for the Body’s internal ownership. Verify physical grain, faces and volumes on both standalone and repeated geometry.
- **H308 / A52.** Place a native Part feature above the row for a one-off cut or joined pull, with its profile and tool in the row frame. Keep a separate pulled piece in that frame for Option. Inside, edit the shared definition before the row and maintain stable station IDs. Wrap work in a transaction so the row and its dependent outside feature update and undo together. Preserve the exterior feature’s fixed coordinates in the row frame if the definition changes beneath it.
- **Old files.** Keep the old reader during transition and preserve journal action semantics, record IDs, reserve removed IDs and keep undo granularity. A historic `group`/`share_piece` pull replays as a separate Body in a component and still repeats at every station. Use only new operations for the A53 default and A52 outside semantics. Replay into a sibling temporary file, compare solid occupancy and identity, verify save/reopen and replace atomically only after the checks pass. Files with no journal, an external-edit floor, or edited FreeCAD geometry need adoption or a conversion of that native snapshot. Journal-only replay would lose those edits. Keep the source and its floor until the converter verifies that case.

Keep the legacy reader and handlers available during the transition so the staged jobs can land before conversion is enabled.

Build order

1. **Native Body and save compatibility.** Add placed sketches, Pads/Pockets, A53’s two pull modes, Body Tip/identity, property editing and the legacy-reader/conversion path.
2. **Native components and arrays.** Build the shared station adapter, Ortho and Point creation and editing, Body and component links, undo, picking, make unique and deletion. Gate native GUI restore, material, TechDraw and world-correct STEP round-trip.
3. **H308, array stacking.** Apply A52 over that representation and preserve historical shared pulls when reopening.
4. **Native linked cuts, fits and mirrors.** Wire whole-profile binders, datum and depth updates and world-placed mirrors into the existing geometric-reference and undo checks. Enable those paths with the old-file compatibility tests.
5. **H311, solid tools.** Implement single-Body and component-level booleans on the now-stable ownership model. H309/H310 can use the Body Tip and geometric references for selection and Fillet.

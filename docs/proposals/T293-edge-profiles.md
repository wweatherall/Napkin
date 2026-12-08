# T293 — Router-style edge profiles (H357)

For William, 2026-12-07. Mark up as you like: `~~remove~~`, `==add==`, `{comment}`.

Implements I98 (building on I94 Fillet, I97 Tool variants, H356 Chamfer). Probe scripts and measurements live in [probes/H357-profiles/](../../probes/H357-profiles/README.md).

![Mock-up of Fillet variants, 3D reference-face cues, and 2D graph-paper profile editor](T293-edge-profiles.svg)

---

## 1. What FreeCAD 1.1.4 proved (probe summary)

Every case in the brief was run on Napkin-style `PartDesign::Body` boards (placed sketches, `MapMode = "Deactivated"`, never attached to `FaceN`/`EdgeN`, A03):

| Case | Feature | Result | Time | Key finding |
|---|---|---|---:|---|
| (a) Single straight edge (cove, ogee) | `SubtractivePipe` | Valid (1 solid) | 9–12 ms | Clean cut with `cl = 0` or `cl = 1 mm` |
| (b) Rect top whole outline (`Right corner`) | `SubtractivePipe` | Valid (1 solid) | 27–43 ms | Crisp router-style mitred corners; even unordered spine edges sort cleanly |
| (c1) Curved top (straight + semicircle) | `SubtractivePipe` | Valid (1 solid) | 26–38 ms | `Mode = "Binormal"` with `Binormal = n_ref` keeps the profile strictly upright to the flat reference face |
| (c2) Angled sides (60° acute, 120° obtuse) | `SubtractivePipe` | Valid (1 solid) | 28–44 ms | **Gotcha caught:** on a 120° obtuse bevel, an exact-corner cutter (`cl = 0`) leaves a 3,695 mm³ overhang wedge; extending the cutter's air box outward (`cl >= d × cot(60°) + 1`) clears it cleanly like a real router bit, and still works cleanly on 270° reflex L-corners |
| (d) Asymmetric profile flipped (`12×6`, top vs front) | `SubtractivePipe` | Valid (1 solid) | 10 ms | Swapping the reference face swaps the 12 mm and 6 mm legs cleanly |
| (e) Inside corner (straight, L-corner, circular boss) | `AdditivePipe` | Valid (1 solid) | 11–28 ms | Fuses cleanly into 1 solid; L-corner mitres with `Right corner` |
| All 5 I98 presets (cove, ogee, Roman ogee, bead, roundover) | `SubtractivePipe` | Valid (1 solid) | 34–43 ms | Every preset sweeps a full outline cleanly |
| Editability (change cove 6 → 10 mm in sketch) | `SubtractivePipe` | Valid (1 solid) | 32 ms | Solid updates on recompute; remains a native FreeCAD feature (G02) |

**Two worker rules uncovered by the probe:**
1. **Check `pipe.Shape.isValid()`, not just `pipe.isValid()`:** on a tight corner arc (`R = 6 mm` with an `8 mm` wide profile, `R < w`), `pipe.isValid()` returned `True` with `1` solid, while `pipe.Shape.isValid()` caught the self-intersecting B-Rep as `False`. The worker will check both and refuse with a clear G10 message.
2. **Probe `into` at `origin`, never at edge midpoint:** on a closed circular edge, the midpoint is on the opposite side of the circle from `origin`, which flips the inward normal. Probing `origin + into * 0.5` against `ref_face` works for straight, open-arc, and closed-circle edges alike.

---

## 2. Fillet tool variants & profile picker

Under the Fillet toolbar button's down arrow (and `Tools → Fillet`), four variants:

| Variant | Key | FreeCAD feature | Purpose |
|---|---|---|---|
| **Fillet** | `F` | `PartDesign::Fillet` | Round edges (existing) |
| **Chamfer** | `F, F` | `PartDesign::Chamfer` | Bevel edges (H356) |
| **Profile cut** | menu / `F` | `PartDesign::SubtractivePipe` | Router-style cut along outer edges |
| **Profile add** | menu / `F` | `PartDesign::AdditivePipe` | Additive moulding along inside corners |

- When **Profile cut** or **Profile add** is active, a compact **Profile strip** appears beside the toolbar (same quiet slot as Wood in Paint):
  - **5 built-in presets** with miniature cross-section icons: **Cove**, **Ogee**, **Roman ogee**, **Bead**, **Roundover** (Profile cut defaults to **Ogee** or last used; Profile add defaults to **Cove**).
  - Any **custom profiles** from the user library sit right beside the presets.
  - **`+ New profile…`** (and an edit/duplicate/delete button on custom profiles) opens the 2D graph-paper editor.

---

## 3. The 2D graph-paper profile editor

- **Layout:** a docked panel on the right beside the 3D viewport (non-modal, so you still see your board and preview).
- **The square:** 2D graph paper representing the unit profile box (`1 mm` minor grid, `5 mm` major grid; adapts to model units when in inches/fractions).
  - Top border is marked **Reference face (router base)**; left border is marked **Side face** (for Profile add: **Reference face** and **Wall face**); corner `(0, 0)` is marked **Edge**.
  - Inside shading follows G07: neutral wood tint for the board, **violet** for cut-away area (Profile cut), **amber** for added moulding (Profile add).
- **Drawing feel:** uses the same **Line (`L`)** and **2-Point Arc (`A`)** interaction as the 3D tools (G05).
  - You draw only the **open profile curve** from the Reference face to the Side face; Napkin automatically closes the cutter/moulding polygon around `(0, 0)` and adds the outside-air clearance for angled side faces.
  - **Snaps:** grid intersections, the square's edges and corner, tangent continuation from the previous segment, and the **45° symmetry diagonal** (`X = Y`).
  - **Mirror 45° toggle:** when on, draw one half from the Reference face to any point on the 45° line and the other half mirrors live to the Side face. Turning it off allows any asymmetric profile; the header automatically badges **Symmetric ✓** (fits either way) or **Asymmetric — rides Reference face**.
- **Where profiles are kept:** **both**
  1. **User library** (`~/Library/Application Support/Napkin/profiles.json`) — custom profiles persist across all models.
  2. **Embedded in the `.FCStd` op** — each `profile_cut` / `profile_add` op stores a self-contained copy of its normalized segments (`lines` and `arcs` in `[0,1]×[0,1]`) and builds a native FreeCAD `Sketcher::SketchObject` + pipe feature. Opening the file on another Mac or after deleting a library entry never breaks the model.

---

## 4. Eligible edges & cursor cues (I98, G13)

- **Which edges accept a profile:**
  - **Profile cut:** any outer (convex) edge — straight or curved — bordering at least one **flat (planar) reference face**, regardless of the meeting side face's angle (60°, 90°, 120°, etc.). Clicking a **flat face** adds its whole outer outline with that face as the reference face (like a bearing-guided router).
  - **Profile add:** any inside (concave) edge — straight or curved — between a flat reference face and an adjacent wall face (single edge or connected chain along that flat face).
  - Edges with no flat reference face, or wrong concavity for the active variant, are refused with a clear G10 message.
- **How the cursor shows reference face and direction:**
  - Hovering an edge highlights the **edge in blue**, tints a narrow band on the **reference face** with a directional arrow ("router base rides here"), and draws a tiny **cross-section glyph** right on the edge showing which leg is on the reference face and which cuts into the board (violet for cut, amber for add).
  - Moving the pointer slightly toward one flat face or the other picks that face as the reference face; **`Tab`** flips an asymmetric profile to the other flat face (matching Chamfer H356). Symmetric profiles need no flip.
- **Feel first (G01):** on Return, the viewport sweeps a draft mesh of the profile along the picked edges (mitred at corners, violet/amber tint) immediately, then FreeCAD's exact `SubtractivePipe`/`AdditivePipe` replaces it with the wave (~10–45 ms).

---

## 5. Sizing: typed values & drag (G06)

- **Same pick-list rhythm as Fillet & Chamfer:** pick edges/faces into the top hopper (or start with a selection), then type the size and press Return:
  - **One number** (e.g. `8` or `3/8"`): scales the profile **uniformly** to that depth/width, preserving exact circular arcs.
  - **Two numbers** (`width,depth`, e.g. `12,8`): scales **width along the reference face** and **depth into the board** independently (for stretched or custom proportions).
- **Drag-to-size:** kept out of the first build so Profile cut/add matches Fillet and Chamfer's exact hopper + typed-value workflow; can be added as a small follow-up once the sweep and editor feel right.

---

## 6. Decisions (approved by William, 2026-12-07)

Queue answer: `1. Yes 2. Yes. 3. Yes 4. Yes`

1. **Sizing:** One number scales uniformly (keeping exact circular arcs) and optional `width,depth` (`12,8`) scales independently. — **Approved.**
2. **Profile storage:** User library (`~/Library/Application Support/Napkin/profiles.json`) **plus** embedded copy in each `.FCStd` op so models are always self-contained. — **Approved.**
3. **2D graph-paper editor:** Right-hand docked panel beside the 3D view, drawing only the open curve from Reference face to Side face (Napkin closes the cutter box automatically) with `Mirror 45°` snap. — **Approved.**
4. **First-build interaction:** Match Fillet and Chamfer's click-to-hopper + type-size rhythm first, deferring drag-to-size to a follow-up. — **Approved.**

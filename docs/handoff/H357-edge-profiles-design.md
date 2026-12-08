### H357 — Edge profiles, router style: probe and design first

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: large

Completes: T293

References: I98 (William's ruling, read it whole), I97, I94/H310 (Fillet), G01, G02, G03, G18 (design first), A03.

Today: no profile feature. FreeCAD 1.1.4 has PartDesign::SubtractivePipe and AdditivePipe (checked 2026-12-07):
`Profile` (a sketch), `Spine` (edges), `Mode` Standard/Fixed/Frenet/Auxiliary/Binormal, `Transition` Transformed/
Right corner/Round corner, `Transformation` Constant/Multisection/Linear/S-shape/Interpolation. No profile library.
After H356 the Fillet tool has variants (Fillet, Chamfer).

Reading path: I98; worker/fillet.py (edge finding by geometry); fillet_tool.gd; FreeCAD's PartDesign pipe docs.

Touches: probes/H357-profiles/ (new), docs/proposals/T293-edge-profiles.md (new),
docs/proposals/T293-edge-profiles.svg (new), docs/handoff/H357-edge-profiles-design.md.

Request (no app code in this job):
1. Probe, FreeCAD only (scripts and results in probes/H357-profiles/): on a PartDesign board, a cove and an ogee
   profile swept with SubtractivePipe (a) along one straight edge, (b) around a rectangular top's whole outline
   (Right corner: mitred corners like a router), (c) around a top with a curved or angled side (faces meeting the
   reference face at 60 and 120 degrees), (d) an asymmetric profile flipped to the other reference face, and
   (e) AdditivePipe along an inside corner (a cove moulding). For each: valid solid, time, what failed and why;
   how the profile sketch is placed and kept square to the edge and the reference face (A03: from geometry, never
   face numbers); whether it stays editable (change the profile, the edge moves).
2. Design, written in docs/proposals/T293-edge-profiles.md with a mock-up .svg:
   - the Fillet tool's variants after this (Fillet, Chamfer, Profile cut, Profile add) and how a profile is picked
     (presets: cove, ogee, Roman ogee, bead, roundover; then custom);
   - the profile editor William described: a square of 2D graph paper beside the model, drawn with the line and arc
     tools' feel, snaps to the grid, the square's corner and edges, and the 45 degree symmetry line (draw one half,
     mirror it); it marks the reference face(s); where profiles are kept (in the model file, a user library, both);
   - which edges accept a profile (I98: any edge riding a flat reference face; whole outlines of a flat face) and how
     the cursor shows the reference face and direction;
   - what a drag or typed size does (scale the profile? its depth and width?).
3. Stop and ask William with the proposal (job.py wait "<question>" naming the proposal file), then write the
   follow-on build jobs' outline in the response. Do not build.

Checks: the probe scripts rerun with tools/freecad_probe.py; the proposal and svg exist.

Result line: what the probe found for (a)-(e), and the proposal's path.

Kind: research


---

#### Response (Gemini, 2026-12-07)

**1. FreeCAD 1.1.4 pipe probe (`probes/H357-profiles/`)**

Scripts (`probe.py`, `probe_limits.py`) and measured results (`results.md`, `README.md`) are committed in `probes/H357-profiles/` and verified with `tools/freecad_probe.py`:
- **(a) Single straight edge** (cove & ogee, `SubtractivePipe`): valid 1-solid result in `8.9–12.3 ms` (`cl=0` and `cl=1` identical).
- **(b) Rectangular top whole outline** (`Transition="Right corner"`, cove & ogee): valid 1-solid mitred router corners in `27.2–42.9 ms`; sketch at corner or edge midpoint both work; scrambled spine edge order `[e0,e2,e1,e3]` also sorts cleanly (`34.8 ms`).
- **(c) Curved & angled sides**:
  - Curved top (straight + semicircle): valid 1-solid in `26.2–37.8 ms` for both `Standard` and `Binormal` (`Binormal = n_ref`); `Mode = "Binormal"` locks the profile strictly upright to the flat reference face.
  - 60° acute overhang side: valid 1-solid in `31.0–43.8 ms`, `cl=0/2/16` identical.
  - 120° obtuse bevel side: valid 1-solid in `28.2–40.0 ms`, **key catch:** `cl=0` leaves a `3,695 mm³` residual overhang wedge (`overhang_wedge_remains=True`); extending the cutter's outer air box (`cl >= d * cot(60°) + 1`) clears it cleanly (`overhang_wedge_remains=False`), and `Right corner` still mitres cleanly on an L-shaped top with a 270° reflex corner (`cl=0.5..16.0`, `43–50 ms`).
- **(d) Asymmetric profile flipped** (`12×6` stepped ogee, top vs front reference face): valid 1-solid in `9.9–10.2 ms`; swapping the reference face swaps the 12 mm and 6 mm cuts cleanly.
- **(e) Inside corner `AdditivePipe`** (cove moulding on straight edge, 90° L-corner, and circular boss): valid 1-solid in `10.7–27.9 ms` (`cl=0.0` and `cl=0.05..0.1` both fuse cleanly; L-corner mitres with `Right corner`).
- **All 5 I98 presets** (`cove`, `ogee`, `roman_ogee`, `bead`, `roundover`): all sweep a full rectangular outline cleanly in `34.0–43.1 ms` (1 valid solid each).
- **Editability**: resizing the cove sketch `6 → 10 mm` and recomputing updates the solid cleanly in `32.2 ms` (`dVol -17,519.6 → -47,598.8 mm³`).
- **Geometry-only placement (A03)**: `MapMode = "Deactivated"` placed from `(first_edge, ref_face)` with `origin = edge.valueAt(u)`, `into = n_ref × t` oriented by probing `origin + into * 0.5` **at `origin`** (not at edge midpoint, which wraps to the opposite side on closed circles), `local_x = into`, `local_y = -n_ref` (cut) or `+n_ref` (add), `local_z = local_x × local_y`.
- **Failure mode caught**: on a tight corner arc (`R = 6 mm`, profile `w = 8 mm`, `R < w`), `pipe.isValid()` returns `True` with `1` solid while `pipe.Shape.isValid()` is `False` (self-intersecting B-Rep). The worker must validate `pipe.Shape.isValid()`.

**2. Design proposal & William's approval**

- Proposal: `docs/proposals/T293-edge-profiles.md`
- Mock-up: `docs/proposals/T293-edge-profiles.svg`
- Queue answer from William (`job.py wait`): `answer from William: 1. Yes 2. Yes. 3. Yes 4. Yes`
  1. Uniform scaling on one typed number (preserving exact circular arcs), optional `width,depth` (`12,8`) for independent scaling.
  2. Custom profiles kept in both user library (`~/Library/Application Support/Napkin/profiles.json`) and embedded in each `.FCStd` op so models stay self-contained and editable in FreeCAD (G02).
  3. Right-hand docked 2D graph-paper editor beside the 3D view; user draws only the open profile curve from Reference face to Side face (Napkin closes the cutter box and adds obtuse-side air clearance automatically) with Line (`L`), 2-Point Arc (`A`), grid/edge/corner/tangent/45° snaps, and `Mirror 45°` toggle.
  4. First build matches Fillet and Chamfer's click-to-hopper + typed-size rhythm; drag-to-size deferred to a follow-up.

**3. Follow-on build jobs outline (do not build here)**

1. **Worker: `profile_cut` & `profile_add` ops + presets** (protocol bump) — `worker/profile.py` (or `worker/fillet.py` + `worker/profiles.py`), `docs/protocol.md`, `tests/features/99_profiles.py`. Five presets (`cove`, `ogee`, `roman_ogee`, `bead`, `roundover`), normalized custom segment schema (`lines`/`arcs`), geometry-only sketch placement (`MapMode="Deactivated"`, `Mode="Binormal"`, `Transition="Right corner"`), automatic obtuse-side air clearance, `pipe.Shape.isValid()` + `len(Solids)==1` validation with G10 refusals, full (a)–(e) + editability + undo/reopen tests.
2. **Viewport: Fillet tool `Profile cut` & `Profile add` variants, preset strip, cues & draft sweep** — `viewport/tools/fillet_tool.gd`, `tools/build_icons.py`, `viewport/ui.gd`, `viewport/tests/quick/profiles.gd`. Toolbar down-arrow variants, top preset/custom strip, eligible-edge filtering (flat reference face, convex vs concave, flat-face whole outline), hover cues (blue edge, reference-face tint + arrow, cross-section glyph, `Tab` flip for asymmetric profiles), typed `size` / `W,D`, G01 violet/amber draft sweep mesh, user library JSON load/save.
3. **Viewport: 2D Graph-Paper Profile Editor panel** — `viewport/profile_editor.gd` + UI dock hookup + quick tests. Right-hand 2D graph paper with Line (`L`) & 2-Point Arc (`A`), grid/corner/edge/tangent/45° snaps, `Mirror 45°` live mirroring, auto Symmetric/Asymmetric badge, wood/violet/amber shading, Save/Edit/Duplicate/Delete/Use now.
4. *(Deferred follow-up per William's #4)* **Drag-to-size** for `Profile cut` and `Profile add`.

**Checks run:**
- `python3 tools/freecad_probe.py probes/H357-profiles/probe.py` — exit 0, all cases (a)–(e) + editability OK.
- `python3 tools/freecad_probe.py probes/H357-profiles/probe_limits.py` — exit 0, all 5 presets + L-top + curved inside boss OK, tight-curve `R < w` failure and 120° overhang wedge reproduced cleanly.
- `docs/proposals/T293-edge-profiles.md` and `docs/proposals/T293-edge-profiles.svg` exist (SVG XML validated).

Result: FreeCAD 1.1.4 probe (`probes/H357-profiles/`) passed (a) straight edge 9–12 ms, (b) rect outline Right corner 27–43 ms, (c) curved & 60°/120° angled sides 26–44 ms (caught 120° cl=0 overhang wedge cleared by extending cutter air box, and tight-curve R<w where Shape.isValid() is False while pipe.isValid() is True), (d) flipped asymmetric profile 10 ms, (e) inside-corner AdditivePipe (straight/L/boss) 11–28 ms, all 5 presets 34–43 ms, and sketch editability 32 ms, all via geometry-only MapMode=Deactivated placement; proposal approved by William at `docs/proposals/T293-edge-profiles.md` (with `docs/proposals/T293-edge-profiles.svg`).

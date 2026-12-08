# H357 — FreeCAD Pipe Probe Results (FreeCAD 1.1.4)

Measured on macOS with `python3 tools/freecad_probe.py probes/H357-profiles/probe.py` and `probe_limits.py`.

## Summary of cases (a)–(e)

| Case | Profile | Feature | Valid solid | Time (ms) | Volume delta (mm³) | Notes |
|---|---|---|---:|---:|---:|---|
| (a) Single straight edge | Cove (8×8) | SubtractivePipe | Yes (1 solid) | 8.9–9.7 | -10,053.1 | `cl=0` and `cl=1` identical |
| (a) Single straight edge | Ogee (8×8) | SubtractivePipe | Yes (1 solid) | 11.1–12.3 | -6,400.0 | `cl=0` and `cl=1` identical |
| (b) Rect top whole outline (`Right corner`) | Cove (8×8) | SubtractivePipe | Yes (1 solid) | 27.2–38.8 | -30,804.6 | Crisp mitred corners; sketch at corner or edge midpoint both work |
| (b) Rect top whole outline (`Right corner`) | Ogee (8×8) | SubtractivePipe | Yes (1 solid) | 40.8–42.9 | -19,626.7 | Crisp mitred corners; scrambled edge order `[e0,e2,e1,e3]` also works (34.8 ms) |
| (c1) Curved top (straight + semicircle) | Cove / Ogee | SubtractivePipe | Yes (1 solid) | 26.2–37.8 | -28,362.2 / -18,070.1 | `Standard` and `Binormal` (`Binormal = n_ref`) match; `Right corner` and `Round corner` both valid |
| (c2) Angled side 60° (acute overhang) | Cove / Ogee | SubtractivePipe | Yes (1 solid) | 31.0–43.8 | -27,446.5 / -18,042.9 | Profile enters air early; `cl=0, 2, 16` all identical |
| (c2) Angled side 120° (obtuse bevel) | Cove / Ogee | SubtractivePipe | Yes (1 solid) | 28.2–40.0 | -30,804.6 (`cl=0`) vs -34,499.6 (`cl=6,16`) | **`cl=0` leaves a 3,695 mm³ overhang wedge** (`overhang_wedge_remains=True`); extending the cutter's air box (`cl >= d * cot(60°) + 1`) clears it cleanly (`overhang_wedge_remains=False`) |
| (d) Asymmetric profile (`12×6`, top vs front) | Asym ogee | SubtractivePipe | Yes (1 solid) | 9.9–10.2 | -5,819.1 | Top ref cuts 12 mm along Y, 6 mm along Z; flipped front ref cuts 12 mm along Z, 6 mm along Y |
| (e) Inside corner (straight / L-corner / circular boss) | Cove moulding | AdditivePipe | Yes (1 solid) | 10.7–27.9 | +4,292 / +5,741 / +2,743 | Both `cl=0.0` and `cl=0.05..0.1` fuse cleanly into 1 valid solid; L-corner mitres cleanly with `Right corner` |
| Editability (resize cove 6→10 mm in sketch) | Cove | SubtractivePipe | Yes (1 solid) | 32.2 | -17,519.6 → -47,598.8 | Editing sketch geometry and recomputing updates the solid cleanly |

## Presets & edge cases (`probe_limits.py`)

- **All 5 I98 presets** (`cove`, `ogee`, `roman_ogee`, `bead`, `roundover`) sweep around a rectangular top with `Right corner` in `34–43 ms`, 1 valid solid each.
- **L-shaped flat top** (both 90° convex corners and a 270° reflex corner): `Right corner` succeeds with `cl = 0.0, 0.5, 5.0, 16.0` (43–50 ms, identical `-34,825.8 mm³`) — extending the air clearance box does not corrupt reflex corners.
- **Oversized depth/width**: `d >= H` (cuts through bottom) and `w >= W/2` (opposite sides meet) still produce a valid solid (cutting the board cleanly), though the tool should warn/refuse if the board vanishes (`Solids == 0` or `Volume < TOL`).
- **Real failure found — tight curve (`R < w`)**: on a rounded corner of radius `R = 6 mm` with profile width `w = 8 mm`, **`pipe.isValid()` returns `True` and `len(Solids) == 1`, but `pipe.Shape.isValid()` is `False`** (self-intersecting B-Rep)! `R = 8 mm` (`R == w`) and `R = 10 mm` pass cleanly.
  - **Worker rule**: always validate `pipe.isValid() and not pipe.Shape.isNull() and pipe.Shape.isValid() and len(pipe.Shape.Solids) == 1`, never `pipe.isValid()` alone.

## Geometry-only placement (A03)

No `FaceN`/`EdgeN` attachment (`sk.MapMode = "Deactivated"`). From `first_edge` and flat `ref_face` (found by normal + point):

1. Pick `origin = first_edge.valueAt(u)` (`u` at midpoint for straight edges, `FirstParameter` for closed circles) and `t = first_edge.tangentAt(u).normalize()`.
2. `into = n_ref.cross(t).normalize()`. Probe `origin + into * 0.5` **at `origin`** (not at `mid`, which wraps to the opposite side on a closed circle!) against `ref_face`; if distance > 0.05 mm, negate `into`.
3. `local_x = into`, `local_y = -n_ref` (cut) or `+n_ref` (add), `local_z = local_x.cross(local_y).normalize()`.
4. `sk.Placement = App.Placement(origin, App.Rotation(Matrix(local_x, local_y, local_z)))`.
5. Set `pipe.Mode = "Binormal"`, `pipe.Binormal = n_ref`, `pipe.Transition = "Right corner"`.
6. For `SubtractivePipe`, extend the cutter's outer air corner to `(-c, -c)` where `c = max(1.0, d * max_outward_cot + 1.0)` (computed from the dihedral angle of the meeting side faces) so obtuse (>90°) side faces never leave a residual overhang lip.

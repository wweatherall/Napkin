### H440 — Negative axes: dashes at round lengths that resolve into smaller dashes as you zoom in, like the grid (T327)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: medium

Kind: feature
Brief effort: files_read=5 questions=0 revisions=0 full=true

Completes: T327

References: T327; H398/T316 (today's dashes); the grid's unit ladder (`Units.grid_levels`), which William likes
(*"the way the grid lines work now in metric, which is pretty tidy"*); G07.

William, 2026-12-11: *"what I'm envisioning is that you know how things from far away merge together, doing
similarly with the lines ... say you have like 1 meter lines. Each of those 1 meter lines is broken up such that when
you get close enough, you see that they're actually 10 centimeter lines with a 1 centimeter space or a 5 centimeter
space or something between them. And then you zoom in a bit further and you realize those 10 centimeter lines are
actually 1 centimeter lines. Now those numbers don't exactly work. It would be nice to have them so they are perfect
numbers for when we zoom in."* Earlier (bundle 223648): a definite size and place along the axis, joined until you
get closer, with a constant line thickness.

Also bundle `2026-12-10 223925`: *"the dashes sort of zip past the screen in a non-physical way as I scroll in."*

Today: the negative axes' dashes (H398, T316) are fractal but measured in screen pixels from the origin
(`presenter._dash_zoom`, `line.gdshader`), so they slide and change size as you zoom.

One way to get "perfect numbers" (the integrator's suggestion; better ones welcome): put the **gaps**, not the
dashes, on the round marks. At each level of the model's unit ladder (1 m, 10 cm, 1 cm, 1 mm; in imperial, feet,
inches, eighths), the line has a small gap centred on every multiple of that step, its width a fixed fraction of
the step. A level's gaps show only once they are wider than about a pixel, and fade in over the grid's fade range.
Far away you see a solid line; closer, gaps every metre; closer still, gaps every 10 cm between them; and every gap
sits exactly on a round number, so a dash always runs from one round mark to the next.

Reading path: `viewport/presenter.gd` (`update_zoom`, `_dash_zoom`, the axis lines) → `viewport/line.gdshader`,
`viewport/line.gdshaderinc` → `viewport/units.gd` (`grid_ladder`, `grid_levels`) → `viewport/tests/quick/axes.gd`.

Touches: viewport/line.gdshader, viewport/line.gdshaderinc, viewport/presenter.gd, viewport/tests/quick/axes.gd

Request:
1. Dashes measured along the axis in model units, from the unit ladder of the model's units, nested as above (or a
   way you find better: say why). They stay put along the axis as you zoom; the line's thickness stays constant on
   screen.
2. The ladder and fade come from the grid's (`grid_levels`), so axes and grid change level together.
3. Only the negative axes are dashed, as today.

What can fail:
- Zoom in on a negative axis: the gap at -1 m stays at -1 m on screen through the zoom (`Check:
  viewport/tests/quick/axes.gd`, reading pixels). Plant the fault first: with today's screen-measured dashes, this
  check must fail.
- Far away the negative axis reads as one solid line; at 10 cm per 30 px, gaps every 10 cm show
  (`Check: viewport/tests/quick/axes.gd`).
- An imperial model's gaps fall on feet and inches (`Check: viewport/tests/quick/axes.gd`).
- Screenshots in light and dark, at three zooms, looked at.

Checks:
- `tools/TEST_YOUR_CODE_FAST.sh`.

**Response** (2026-12-11, sonnet-coder / claude-walnut-1211-003307; branch claude/h440-nested-axis-dashes, 0b1e5418)

Did it the integrator's way: the gaps, not the dashes, sit on the round marks. Each negative axis has its own
material (`presenter._axis_gap_mat`, `gap_frac` = `AXIS_GAP_FRAC` 0.1). The shader measures model mm along the line
from the origin (`line_model_dist_mm`, perspective-correct, with the same near-plane clip as `line_position`). At
every ladder step from the grid's minor up (`gap_steps_mm`, from `Units.grid_ladder`, steps shorter than the axis),
it cuts a gap 0.1 x step wide, centred on each multiple past the first. The minor step's gaps fade with the grid's
`minor_fade`, and coarser steps are always on. So a metre gap is 10 cm wide and a 10 cm gap is 1 cm, and they nest
like the grid. Because the coarser steps are always on, nothing pops when the grid changes level: the old major
becomes the new minor at full fade. The line's width stays in screen pixels, as before.

Verified (`viewport/tests/quick/axes.gd`, reading pixels):
- Zooming in at 20, 6 and 1.5 mm/px, the gap stays at -1 m and the dash beside it stays drawn.
- At 60 mm/px the axis is unbroken from -150 to -850 mm.
- At 10 cm per 30 px there are gaps at -300, -400, -500 and -600 mm, with dashes between.
- In ft-in there are gaps at -1 ft and at -10, -11 and -14 in, with dashes on the half inches.
- In mm and in, at three zooms, the gap steps start at the grid's minor step, and the gap fade matches the grid's
  `minor_fade`.

Planted fault: with main's presenter and shaders (screen-measured dashes), all four pixel checks fail.
Screenshots: light and dark at the close, default and far zooms, plus the gap views, looked at. Dark appearance
changes only the UI chrome; the viewport is the same as on main.

Changed from the brief: none to Touches. `DASH_PT` / `GAP_PT` and `fractal_dash_coverage` stay, for construction
guides and dashed previews (they were never meant to move with the axes). The comment no longer says "negative axes".
Changed from the brief: the old check "fractal dash_zoom increases as camera zooms out" is replaced by the
gap-steps-follow-the-grid check, since the axes no longer use `dash_zoom`.
Behaviour choices: no gap at the origin (every level coincides there and would cut the axis's start); no gap level
for steps as long as the axis (10 m: it would only bite the end); gap = 10% of the step (William's "10 cm lines with
a 1 cm space") (G01, G14 simple).
Follow-up: "Far away" is relative. At the camera's 50 m limit, 1 m gaps (10 cm) still show faintly, so the axis is
never fully solid within the zoom range. A smaller `AXIS_GAP_FRAC` makes it quieter. Worth William feeling it.
Follow-up: the `+5 m` snap check in axes.gd fails when the section runs alone (`--section axes`), because the grid
snap is not pinned there. It passes in the lanes. This was already so on main (H432 log).
Result: 0b1e5418; quick 1130/0 (job.py test), axes pixel checks (planted screen dashes: 4 fail); the negative axes' gaps sit on round lengths of the model's unit ladder, nested and fading with the grid.

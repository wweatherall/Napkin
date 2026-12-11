### H440 — Negative axes: dashes at round lengths that resolve into smaller dashes as you zoom in, like the grid (T327)

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: medium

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

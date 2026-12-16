# Axis disappearing at close range (T326, H602)

Measures axis and shared-line-shader coverage, stroke width, and dash gaps when a segment's origin lies behind the camera or near the near plane. Findings are recorded in H602's Result.

Run from Napkin on a graphical desktop. The final argument is an existing output folder.

```sh
/Applications/Godot.app/Contents/MacOS/Godot --path viewport --script ../probes/T326-axis/check.gd -- "$PWD/scratch"
```

What it checks:
- Positive Y axis at 0.35 m (pitch -26°, origin behind camera), 0.70 m (crossing origin), 1.0 m (recorded pitch -30° hair-line case), and 2.0 m.
- Positive X axis at 0.35 m with the origin behind the camera, and an oblique camera pose on +Y.
- Negative Y axis model-space round-length dashes (`gap_frac > 0`) with the origin behind the camera (continuous dashes, clean gaps without grey grid fill).
- Shared `line.gdshader` controls near the near plane: oblique board edges, model-dashed guide line (`gap_use_fades`), and screen-space dashed line (`dash_px > 0`).

Root cause & fix:
- `line.gdshader` previously passed `varying float side = UV.y` perspective-correctly. When one end of a long strip was clipped to `LINE_NEAR` (0.006 m) while the far end sat 10 m away, the ~1667× `w` ratio skewed `side` toward ±1 across the strip, driving `line_coverage()` to 0 except for specks.
- Setting `side_w = UV.y * POSITION.w` in `vertex()` and evaluating `line_coverage(side_w * FRAGCOORD.w, half_px, width_px)` in `fragment()` restores screen-linear width across the strip while keeping `along_mm` perspective-correct for model-space gaps.

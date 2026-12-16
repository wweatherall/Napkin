# Axis disappearing at close range

Run from Napkin on a graphical desktop. The final argument is an existing output folder.

```sh
/Applications/Godot.app/Contents/MacOS/Godot --path viewport --script ../probes/T326-axis/check.gd -- "$PWD/scratch"
```

At 0.35 m the origin lies behind the camera. The positive Y axis crosses pixel (382,488) in the 1280 × 800 image. It became a few green specks in the stock shader at 49c7a4bd. On this Mac a scratch comparison giving the strip's side coordinate screen-linear interpolation restored a continuous green line. Use the same homogeneous correction as dash distance. Set side to UV.y * POSITION.w in the vertex stage and pass side * FRAGCOORD.w to line_coverage in the fragment stage. Keep the model-space gap distance perspective-correct. Before shipping, check oblique board edges, negative-axis dashes and guides around the near plane.

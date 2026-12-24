Before (left) and after (right) of Astra's looks: carved light, quiet axes, the Properties panel that fits (H808, T577). `light/` and `dark/`; findings below and in H808's Response.

- Same camera in every pair: the raised-panel door lying, close, standing (front and back), with a panel selected, with
  a wave and a refused wave stopped part way; then a chamfered board, the same painted white oak, a row of three and two
  flush boards; then Properties empty and full.
- The standing door is the lying one with its node turned, so its axes and grid don't turn with it.
- Shading: Plain with Axes: Bright against main: 0.007% of pixels differ in every view picture (the "round trip" figure
  in the status bar). Only the Properties panel differs; it has no switch.
- Orbiting the door, vsync off, 2509 x 1387, four alternating runs of 3 x 200 frames: 4.73 to 4.86 ms before, 4.66 to
  4.88 after. Wall time; the renderer gives no GPU time here.
- Astra's red and green on screen are about 7 apart (Lab distance, simulated) to someone red-green colour-blind; today's
  12 (deutan) and 54 (protan); the quiet ones chosen 21 and 28.

Rerun, each under a minute, outside the sandbox (it opens a window):

    probes/H808-looks/looks.sh <checkout> <folder> [light|dark] [plain|carved] [time]
    Godot --headless --script $PWD/probes/H808-looks/pair.gd -- <before> <after> <out> [names]   # joins them, counts changed pixels

Two runs at once need two checkouts: each copies `looks.gd` into its own `viewport/tests/suites/` and removes it after.

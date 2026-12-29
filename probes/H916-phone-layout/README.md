Before/after pretend-phone screenshots (390x844 upright and 844x390 sideways @ 3x, touch) of `/napkin/` and `/napkin/tutorial/` for H916 (T665). Findings are in H916's handoff Response.

## How to rerun
```bash
bash tools/BUILD_THE_WEB_PAGE.sh /path/to/web/freecad
node probes/H916-phone-layout/shoot.mjs dist/web probes/H916-phone-layout/after
```

## Pictures
- `before-napkin-portrait.png`, `before-napkin-landscape.png`: main (`2950171d`) on `/napkin/` — upright phone clips tools past Push/Pull off the right edge and wraps the status line into 7 short lines (~115 px tall) with a vertically stretched measurements box.
- `before-tutorial-portrait.png`, `before-tutorial-landscape.png`: main (`2950171d`) on `/napkin/tutorial/` — upright phone wraps the toolbar via `touch.gd` (never un-wrapping on landscape), clips the Push/Pull toolbar note off the right edge, and wraps the status line into 6 short lines (~115 px tall).
- `after-napkin-portrait.png`, `after-napkin-landscape.png`: with H916's shared toolbar flow (`ui.gd`) and narrow-screen 2-row status bar — all 16 tools and 6 variant arrows fit inside 390 px, status bar is 2 lines (49 px) with full 150x22 px measurements box, and landscape restores the 2-row toolbar (88 px) and 1-row status bar (30 px).
- `after-tutorial-portrait.png`, `after-tutorial-landscape.png`: same shared layout on `/napkin/tutorial/`, with the Push/Pull note wrapped cleanly below `Model` and `Keys` anchored above the compact status bar.

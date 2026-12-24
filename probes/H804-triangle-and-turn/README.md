H804 before/after reproduction of Shift+A/D turn direction, slow-frame delta cap, and the triangle drawing left behind in William's bundle 2026-12-24 005056. Findings in H804's Response.

Before (branch base `2a435822`, same as main):
- `step_fly`: `Shift+D(0.5s) = -45.00 deg`, `Shift+A(0.5s) = +45.00 deg`, `Shift+D(4.3s) = -387.00 deg`.
- Viewport (bundle `005056` ops 0..25): `r5`, `r6`, `r7` stayed in `loose_lines` and `drafts` (`before-triangle.png`); rebuilding drawings / reopening refilled the triangle via `line:loops` (`before-triangle-reopen.png`).
- FreeCAD (`repro_worker.py`): `Line` (`r5`), `Line001` (`r6`), `Line002` (`r7`) stayed in `Lines` (`Visibility=True`) and `Face` (`r7 outline`, `line-profile`) stayed in `Rectangles` (`Visibility=True`).

After (H804):
- `step_fly`: `Shift+D(0.5s) = +9.00 deg`, `Shift+A(0.5s) = -9.00 deg`, `Shift+D(4.3s) = +9.00 deg` (capped at `FLY_MAX_DELTA = 0.1 s`).
- Viewport: `loose_lines = []`, `drafts = ["r2", "r3"]` both live (`after-triangle.png`) and after rebuild/reopen (`after-triangle-reopen.png`).
- FreeCAD: `Lines = []`, `r7` (`Board 3 sketch`, `Visibility=False`) lives inside `Board002`/`Pad002`, matching `r1` (Circle) and `r4` (Rect).

Rerun by Claude (H804, 2026-12-24) on main fb0dbe1a and on the branch after merging it: the same numbers, and the pictures here are from that rerun.

Rerun (`BUNDLE="$HOME/Documents/Napkin/Feedback/2026-12-24 005056"`):

    ROOT="$PWD" H804_BUNDLE="$BUNDLE" python3 tools/freecad_probe.py probes/H804-triangle-and-turn/repro_worker.py
    cp probes/H804-triangle-and-turn/repro.gd viewport/tests/quick/h804_probe.gd
    H804_BUNDLE="$BUNDLE" H804_TAG=after tools/quicktest.sh --section h804_probe --shots="$PWD/probes/H804-triangle-and-turn"
    rm -f viewport/tests/quick/h804_probe.gd viewport/tests/quick/h804_probe.gd.uid

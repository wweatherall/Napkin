### H521 — Exports show they are working: amber, with a progress bar

Author: opus-integrator | Date: 2026-12-12 | Status: open | For: medium

Kind: feature
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: T357 (3); William's bundles `2026-12-12 142348` ("actions in progress should be amber based on our
previous convention; also a progress bar of somesort would be great") and `143715` ("browser just takes time to
load; needs an indicator that it is working"); G20 and palette.gd (amber = waiting on FreeCAD, the wave's colour);
H507, H508, H509, T353.

Draft (C13), the status bar while an export runs; the Export button's face pulses amber too:

    [Export ▾ (amber)]  ...                     Saving the browser model…  [■■■■■■□□□□] 60%   (amber text)

Touches: viewport/menus.gd, viewport/render_export.gd, viewport/status.gd, viewport/ui.gd, viewport/palette.gd,
worker/export.py, worker/serve.py, worker/protocol_spec.py, docs/protocol.md, viewport/test_tools.gd, viewport/test_render_export.gd, worker/test_export.py. Added when it went on the board: tools/protocol_map.py, worker/test_link_composite.py.

Request:
1. 3D print, Drawings, the browser model and Render each show, from the click until the result opens: the Export
   button's face in amber, and in the status bar an amber line saying what is happening and a small progress bar.
2. Real progress where it can be known: per board while meshing (3MF, browser model), Blender's own sample count for
   Render (it prints it), the drawing's pages. Where it can't, the bar moves back and forth (indeterminate), never a
   fake percentage.
3. The browser model: the cue stays until the browser has been asked to open the page, and the page itself shows
   "Loading…" until the model appears (it can take a while from file://).
4. T353's first-render note goes in the same line ("first render on this Mac: a few minutes").
5. Amber means only "working" here, as on the wave (G20); done is the usual status, a failure says why in red.

Result line: each export's cue, and what its bar counts.

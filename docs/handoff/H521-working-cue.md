### H521 — Exports show they are working: amber, with a progress bar

Author: opus-integrator | Date: 2026-12-12 | Status: answered | For: medium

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

## Response

Done. While an export runs the status line is amber with a bar (Status.export_working), and the Export button's face pulses amber (ui.show_export_working, driven by Status.working_changed); sync confirmations wait until it ends, errors still show. Done is the green status (export_done), a failure red with its reason (export_failed). New worker event `export_progress` (protocol 70): boards meshed so far.

Changed from the brief: render_export.gd's first-render marker is a file `user://rendered_before` (so the T353 note shows once per Mac); `Worker.export_progress` is a method because protocol_map.py only finds events sent from Worker methods or handlers. ui.make_ui takes the bar as an argument, and main connects `working_changed`, instead of reaching through `m.status`.

Result: each export's cue and what its bar counts:
- 3D print: "Making the 3MF: board n of N…", bar counts boards meshed.
- Browser model: "Making the browser model: board n of N…", bar counts boards meshed; the page shows "Loading…" until the model appears; the cue ends after the browser is asked to open it.
- Render: "Getting the model ready for Blender: board n of N…" (boards), then "Rendering in Blender: sample n of N…" read from Blender's log (the bar slides until Blender prints a count; Blender may buffer its log to a file, so it may slide for the whole render), with the first-render note on the first render on this Mac.
- Drawings: "Making the drawing…", bar slides (no page count is known).
Unseen in the real app: I didn't run the window by eye. Quick green (1286); test_export, test_render_export and test_tools cover the counts, the cue and the Loading… page.

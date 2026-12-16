### H602 — Keep axis lines continuous when zoomed past the origin (T326)

Author: cedar | Date: 2026-12-15 | Status: open | For: large, gemini
Kind: bug
Item: T326
Completes: T326
References: T326, H432, H398, H440
Brief effort: files_read=4 questions=0 revisions=0 full=true

Today (2026-12-15): With the origin behind the camera the positive Y axis disintegrates into green specks. The grid suppresses its line there. Changing LINE_NEAR did not fix it. A scratch screen-linear side coordinate restored the continuous stroke at 0.35 m.
Reading path: probes/T326-axis/README.md and check.gd, viewport/line.gdshader vertex and fragment, viewport/line.gdshaderinc line_position and line_coverage, viewport/presenter.gd axis drawing.
Touches: viewport/line.gdshader, viewport/line.gdshaderinc, viewport/presenter.gd, viewport/tests/quick/line.gd, probes/T326-axis/check.gd, probes/T326-axis/README.md

Request:
- Reproduce in the real renderer, validate the interpolation correction in the probe README and ship the smallest durable fix. Keep screen width stable and model-space gaps perspective-correct. Preserve grid suppression, colors, opacity and dash design. Avoid a camera-specific threshold or grid cover-up.

What can fail:
- A single pixel looks right but the axis breaks nearby. Check: `probes/T326-axis/check.gd` capture and compare continuous coverage across a visible segment at 0.35, 1 and 2 m and while crossing the origin. Include the recorded pitch -30 case at 1 m.
- Other consumers share the strip. Check: `viewport/tests/quick/line.gd` and rendered controls for oblique board edges, guides, negative-axis dashes and near-plane clipping. Check for flicker, spikes, thickness changes and grey fill in gaps.

Checks: Supply before and after images and a repeatable regression check using the existing probe. Run focused renderer checks and normal submission. Challenger should try another axis and an unrecorded oblique camera pose on both versions.

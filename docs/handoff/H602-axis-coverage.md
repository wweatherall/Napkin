### H602 — Keep axis lines continuous when zoomed past the origin (T326)

Author: cedar | Date: 2026-12-15 | Status: answered | For: large, gemini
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

**Response (gemini-teak-1216-001716, 2026-12-16):**
Origin: older — commit `6d2729c6` (pre-H200, T11/W12) introduced `viewport/line.gdshader` with perspective-interpolated `varying float side = UV.y`, causing long or near-clipped strips to perspective-skew their centerline toward `±1`.

Fix:
- `viewport/line.gdshader`: replaced `varying float side = UV.y` with `varying float side_w = UV.y * POSITION.w` in `vertex()` and passed `side_w * FRAGCOORD.w` to `line_coverage()` in `fragment()`, giving screen-linear strip width while keeping `along_mm` perspective-correct for model-space gaps and leaving grid suppression, colors, opacity, and dash logic untouched.
- `viewport/line.gdshaderinc`: documented the screen-linear `side` contract above `line_coverage()`.
- `probes/T326-axis/check.gd` & `probes/T326-axis/README.md`: upgraded the probe into a repeatable pass/fail regression check measuring continuous coverage, max gap, stroke width, and gap background luminance across +Y (0.35 m, 0.70 m crossing origin, 1.0 m pitch -30°, 2.0 m), +X (0.35 m behind camera), an oblique +Y pose, negative-Y model-space dashes, oblique near-clipped board edges, a model-dashed guide, and a screen-space dashed line.
- `viewport/tests/quick/line.gd`: added `line_near_axis` verifying continuous +Y axis rendering in the live Napkin window at 0.35 m (origin behind camera) and 1.0 m (pitch -30°).

Before vs after (`probes/T326-axis/check.gd`, Compatibility/Metal on M1; before/after PNGs captured at `/Users/Will/.gemini/antigravity-cli/brain/8b74b182-27e9-4817-9224-f8506535018b/scratch/{before,after}/`):
- `axis-0.35` (behind=true): cov `0.043` (10/231, avg_w 1.00) -> `1.000` (231/231, avg_w 2.73)
- `axis-0.7` (behind=true, crossing): cov `0.111` (33/297, avg_w 1.33) -> `1.000` (297/297, avg_w 2.68)
- `axis-1.0` (pitch -30° hair-line): cov `0.784` (247/315, avg_w 1.29) -> `1.000` (315/315, avg_w 2.70)
- `axis-2.0`: cov `0.990` (298/301, avg_w 2.13) -> `0.997` (300/301, avg_w 2.68)
- `axis-x-0.35` (+X red, behind=true): cov `0.048` (11/231) -> `1.000` (231/231, avg_w 2.75)
- `axis-oblique` (behind=true): cov `0.090` (20/222) -> `1.000` (222/222, avg_w 2.63)
- `neg-axis-0.35` (behind=true): cov `0.039` (13/331) -> `0.752` (249/331, avg_w 2.58, gap_lum_med 0.298 = background, no grey fill)
- `ctrl-edge` (oblique near-clipped): cov `0.030` (5/168) -> `1.000` (168/168, avg_w 2.11)
- `ctrl-guide` (model-dashed): hits `0/1355` -> `20/1355` (avg_w 1.70, max_w 3.0)
- `ctrl-screen-dash` (screen-dashed): cov `0.040` (13/327) -> `0.330` (108/327, avg_w 2.58)
- Before exit: FAIL (9/10 failed). After exit: PASS (10/10 passed).

Tests:
- `probes/T326-axis/check.gd`: PASS (10/10)
- `--linetest`: passed cleanly, visual inspection confirmed crisp board edges and axes/dashes.
- `tools/TEST_YOUR_CODE_FAST.sh`: full scope passed (viewport QUICK 1394 passed, 0 failed; all feature tests 0 failed).

Result: Fixed T326 in `viewport/line.gdshader` using screen-linear `side_w = UV.y * POSITION.w` / `side_w * FRAGCOORD.w` (keeping model-space gaps perspective-correct and grid suppression intact), upgraded `probes/T326-axis/` into a repeatable 10-case regression check (9/10 fail before -> 10/10 pass after), and added live-window coverage in `viewport/tests/quick/line.gd`; full `TEST_YOUR_CODE_FAST.sh` green (QUICK 1394/0).

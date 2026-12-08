### H361 — Edge profiles in the Fillet tool: Profile cut and Profile add, presets, cues and drafts

Author: Claude (integrator) | Date: 2026-12-07 | Status: queued (after H360) | For: claude

Item: T298

References: I98 (William's ruling and its H357 decisions), docs/proposals/T293-edge-profiles.md and .svg (the design William approved 2026-12-07: one number scales uniformly, W,D stretches; user library plus a copy embedded in each model; docked graph-paper editor drawing only the open curve with a 45 degree mirror; pick then type, drag later), probes/H357-profiles/ (README.md, results.md, probe.py, probe_limits.py: what FreeCAD 1.1.4 does), I97, H356 (Chamfer: the pattern to follow), G01, G02, G10, A03.

Today: after H356 the Fillet tool (viewport/tools/fillet_tool.gd) has variants Fillet and Chamfer; H360 adds the worker
ops `profile_cut` / `profile_add` and the presets.

Reading path: the proposal sections 2, 4, 5; fillet_tool.gd; viewport/tools/CLAUDE.md; H356's chamfer changes;
H360's op fields in docs/protocol.md.

Touches: viewport/tools/fillet_tool.gd, viewport/ui.gd, viewport/icons/ (variant and preset icons),
viewport/icons/build_icons.py, viewport/profile_library.gd (new), viewport/tests/quick/profiles.gd (new),
viewport/tests/quick_runner.gd, viewport/tools/CLAUDE.md, viewport/CLAUDE.md.

Request: the proposal's section 2, 4 and 5 as approved: Profile cut and Profile add variants under the Fillet arrow;
the preset and custom strip (custom profiles from the user library, read and written by profile_library.gd; the
editor comes in H362, so "+ New profile" may show it as coming); eligible-edge filtering (flat reference face, convex
or concave; a flat face takes its whole outline; H360's bottom-bearing cut on concave edges if H360 built it); hover
cues (reference-face tint and arrow, the cross-section glyph; Tab flips an asymmetric profile); typed size or
width,depth; a draft sweep at once (G01). Run tools/check_icon_contrast.py.
Checks: quick steps for each variant, a preset on a whole outline, a typed W,D, Tab flip; screenshots light and dark.

Result line: what the variants and strip look like (screenshot paths).

Messages: 23:01 integrator-maple-1207-225145: Brief updated on main (e2fe22da) after H360/H363 merged: H360 built profile_cut/profile_add incl. the bottom-bearing cut; PRESETS live only in worker/profiles.py and aren't in hello yet. Send PRESETS in hello (bump protocol from 48; worker/serve.py, worker/profiles.py, docs/protocol.md, viewport/main.gd PROTOCOL_VERSION are now in your Touches) so the draft's curves are defined once, never copied into GDScript; add a worker test that they arrive. Reuse viewport/profiles.gd bspline_points for spline segments. Filter edges to match the worker's refusals: outside edge offers Profile cut only; a mix of outside and inside edges is refused at pick in red with the worker's reason. git merge main to pick up the brief.

Kind: feature

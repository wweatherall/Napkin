### H361 — Edge profiles in the Fillet tool: Profile cut and Profile add, presets, cues and drafts

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: claude

Item: T298

References: I98 (William's ruling and its H357 decisions), docs/proposals/T293-edge-profiles.md and .svg (the design William approved 2026-12-07: one number scales uniformly, W,D stretches; user library plus a copy embedded in each model; docked graph-paper editor drawing only the open curve with a 45 degree mirror; pick then type, drag later), probes/H357-profiles/ (README.md, results.md, probe.py, probe_limits.py: what FreeCAD 1.1.4 does), I97, H356 (Chamfer: the pattern to follow), G01, G02, G10, A03.

Today (rechecked 2026-12-07 after H360 and H363 merged): the Fillet tool (viewport/tools/fillet_tool.gd) has
variants Fillet and Chamfer (H356). H360 built the worker ops `profile_cut` / `profile_add` (protocol 47,
worker/profiles.py `ProfileActions`; fields in docs/protocol.md's op table), including the bottom-bearing cut on
concave edges; `viewport/document.gd` already allocates `pc` / `pa` IDs. The worker refuses, naming the edge: an edge
off the face, a mix of outside and inside edges, `profile_add` on an outside edge, a depth through the board, a curve
tighter than the profile is wide. The five presets live only in worker/profiles.py `PRESETS` and are not yet sent in
`hello`. H363 added a cubic B-spline sampler, `viewport/profiles.gd` `bspline_points`, which the draft can reuse for
`spline` segments (protocol is 48 after H363).

Reading path: the proposal sections 2, 4, 5; fillet_tool.gd; viewport/tools/CLAUDE.md; H356's chamfer changes;
H360's op fields in docs/protocol.md.

Touches: worker/serve.py (`hello`), worker/profiles.py (`PRESETS`), docs/protocol.md, viewport/main.gd (`PROTOCOL_VERSION`),
viewport/tools/fillet_tool.gd, viewport/ui.gd, viewport/icons/ (variant and preset icons),
viewport/icons/build_icons.py, viewport/profile_library.gd (new), viewport/tests/quick/profiles.gd (new),
viewport/tests/quick_runner.gd, viewport/tools/CLAUDE.md, viewport/CLAUDE.md.

Request: the proposal's section 2, 4 and 5 as approved: Profile cut and Profile add variants under the Fillet arrow;
the preset and custom strip (custom profiles from the user library, read and written by profile_library.gd; the
editor comes in H362, so "+ New profile" may show it as coming); eligible-edge filtering (flat reference face, convex
or concave; a flat face takes its whole outline; H360's bottom-bearing cut on concave edges if H360 built it); hover
cues (reference-face tint and arrow, the cross-section glyph; Tab flips an asymmetric profile); typed size or
width,depth; a draft sweep at once (G01). The draft's preset curves come from the worker: send `PRESETS` in
`hello` (bump the protocol) so the curves are defined once, in worker/profiles.py, and never copied into GDScript (C06);
the window offers the presets it was told about. Filter edges so the window never sends what the worker refuses (G10):
an outside edge offers Profile cut only; a selection mixing outside and inside edges is refused at pick, in red, with
the worker's reason. Run tools/check_icon_contrast.py.
Checks: quick steps for each variant, the presets arriving in hello (a worker test), a preset on a whole outline, a typed W,D, Tab flip; screenshots light and dark.

Response: branch claude/h361-profile-tool-variants, commit 10969f7e plus the handoff; quick test passes.

Result: Profile cut and Profile add are Fillet's third and fourth variants (arrow or Tools menu, icons profile_cut / profile_add; F still swaps Fillet and Chamfer). The strip sits top right: five preset thumbnails (violet for cut, amber for add) then "+ New profile" (says the editor is coming), the user library (profile_library.gd) after the presets. Presets come only from hello's `profiles` (protocol 49, worker test in test_protocol_spec.py); the op embeds its segments. Typed `8` or `12,8`, Tab rides the other face, one op per reference face; an outside edge for Profile add, or a mix, is refused at pick in red with the worker's words. The draft sweeps the curve along straight right-angle edges (cut: strip removed, add: moulding); hover tints the face it rides with an arrow and draws the cross-section. Screenshots (dark theme): scratch/napkin-quick.PLoDKN/vp1/shots/profiles_1_strip.png, profiles_2_draft.png, profiles_3_freecad.png, profiles_4_cue.png. Quick 17 steps in tests/quick/profiles.gd pass; TEST_YOUR_CODE_FAST passes.

Changed from the brief: viewport/tests/quick/variants.gd (expects four Fillet variants), viewport/test_tool_context.gd and tool_context.gd/main.gd (a `profile_strip` ui capability), worker/protocol_spec.py (hello's `profiles`). Return fixes: quick section `profiles pocket` (10 steps) on a 600 x 300 x 18 board with a 200 x 200 x 10 pocket: Profile add cove 6 on a floor edge (draft at once; FreeCAD adds 36(1-pi/4)*200 mm3 within 1%), Profile cut cove 6 on the same edge (the bottom-bearing cut gets its own draft now: floor box removed, curve face, wall carried down; FreeCAD removes pi/4*36*200 mm3 within 1%), and a pocket edge picked with an outside edge refused in red with the worker's words (the mixed-kind rule is now per board, not per reference face, so two reference faces can't slip past it). Light-theme shots: scratch/napkin-quick.rBWmrI/vp1/shots/profiles_*.png (`--section profiles --appearance=light`); dark: scratch/napkin-quick.uTKhns/vp1/shots/. Not done: drafts for angled (non-right-angle) edges (FreeCAD's answer covers them).

Messages: 23:01 integrator-maple-1207-225145: Brief updated on main (e2fe22da) after H360/H363 merged: H360 built profile_cut/profile_add incl. the bottom-bearing cut; PRESETS live only in worker/profiles.py and aren't in hello yet. Send PRESETS in hello (bump protocol from 48; worker/serve.py, worker/profiles.py, docs/protocol.md, viewport/main.gd PROTOCOL_VERSION are now in your Touches) so the draft's curves are defined once, never copied into GDScript; add a worker test that they arrive. Reuse viewport/profiles.gd bspline_points for spline segments. Filter edges to match the worker's refusals: outside edge offers Profile cut only; a mix of outside and inside edges is refused at pick in red with the worker's reason. git merge main to pick up the brief.

Kind: feature

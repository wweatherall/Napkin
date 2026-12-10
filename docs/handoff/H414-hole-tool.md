### H414 — Hole tool: one click places a FreeCAD PartDesign Hole, with wood-screw presets (T311)

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: open | For: large

Item: T311
Completes: T311
Kind: feature
Brief effort: files_read=9 questions=0 revisions=0 full=true

References: `docs/proposals/T311-screw-hole.md` (H399's pilot study, Option C, and its probe `probes/H399-hole.py`);
William's answers in `03_Past_Decisions/work/T311.md` (2026-12-09: a dedicated Hole tool, one click at the strip's
settings with no drag, wood-screw presets #6/#8/#10/#12 with 82°/90° countersinks, `ModelThread = False` by default
with an opt-in in Properties; 2026-12-10: no hotkey for now). G01 (feel first), G02 and G14 (ordinary FreeCAD
features: FreeCAD has this one, use it), G06 (typed values), G08 (refer to the face by geometry), G20 (colours).

Today:
- Nothing makes a hole except Circle + Push/Pull through (a `PartDesign::Pocket`), with Chamfer for a countersink.
- `PartDesign::Hole` (FreeCAD 1.1.4) takes a placed sketch holding a non-construction `Part.Point` (it ignores a
  circle's radius) and drills along minus the sketch normal; `DepthType` `ThroughAll` follows a thicker board. A
  cosmetic thread is 3.6 ms; a modelled one is 0.6 to 1.6 s (the proposal's table, section 1).
- Tools are one file each: `viewport/tools/<id>_tool.gd` with a `TOOL` constant, found by `tool_registry.gd`
  (`viewport/tools/CLAUDE.md`, "Adding a tool"). Fillet's top-right strip is `ctx.ui.profile_strip(...)`
  (`viewport/tool_context.gd` line 557, used by `fillet_tool.gd` `_show_strip`, line 257).
- A new kind of action is a new `worker/<name>.py` with a class `<Name>Actions` (`worker/CLAUDE.md`, Modules).
- `worker/serve.py` line 32: `PROTOCOL_VERSION = 57`. `viewport/document.gd` line 48 maps op types to id prefixes.
- `Document` keeps one op per Undo step; a hole is one op, so one Undo, with no grouping needed.

Reading path: `docs/proposals/T311-screw-hole.md` → `probes/H399-hole.py` → `viewport/tools/CLAUDE.md` →
`viewport/tools/fillet_tool.gd` (`TOOL`, `_show_strip`, its click and draft) → `viewport/tool_context.gd`
(`profile_strip`) → `viewport/document.gd` (the prefix table, `add_op`) → `worker/fillet.py` (an Actions mixin
working in a board's own frame, `op_fillet`) → `worker/push.py` (how a Pocket goes into the board's Body and
through `edit_frame` for links and mirrors) → `worker/op_contracts.py` → `worker/object_properties.py`.

Touches: viewport/tools/hole_tool.gd (new), viewport/icons/hole.svg (new), viewport/icons/hole_dark.svg (new),
viewport/icons/build_icons.py, worker/hole.py (new), worker/scenario/87_hole_tool.py (new),
viewport/tests/quick/hole_tool.gd (new), viewport/tests/quick/registry.gd, viewport/test_tools.gd,
viewport/tool_context.gd, viewport/test_tool_context.gd, viewport/document.gd, viewport/measure_box.gd,
worker/op_contracts.py, tests/op_creations.json, worker/test_op_contracts.py, worker/scenario/99_op_registry.py,
worker/object_properties.py, worker/naming.py (`step_of`), worker/serve.py (`PROTOCOL_VERSION`),
worker/test_link_composite.py, worker/protocol_spec.py, docs/protocol.md, viewport/main.gd (`redo`), worker/scenario/context.py (`named_boards`), worker/session.py (`creations`)

Request:
1. **The worker op `hole` (`worker/hole.py`, class `HoleActions`).** Fields: `id`, the face as `{body, normal,
   point}` (G08), `center` (model mm, on that face), `diameter`, `depth_type` (`through` | `blind`), `depth`,
   `cut_type` (`plain` | `countersink` | `counterbore`), `cut_diameter`, `cut_depth`, `cut_angle`, `preset` (the
   strip's name for it, or empty). It adds, in the board's Body, a placed sketch on that face (`MapMode =
   Deactivated`, like every Napkin sketch) holding one `Part.Point`, and a `PartDesign::Hole` with
   `HoleCutCustomValues = True` and the given values, `ThreadType = None`, `ModelThread = False`. Labels read like a
   person made them (G14): `Screw hole #8` for a preset, else `Hole 6 mm`; the sketch `... sketch`. A Link or
   mirrored board goes through the same path Push/Pull's cuts use, so copies follow (G04). A face that isn't a
   board's, or a hole that misses the solid, is refused, saying why (G10).
   Why the custom values: FreeCAD has no wood-screw table; a plain diameter plus a cut covers metric and wood alike.
   Machine standards (ISO, UNC) and threads are a later job.
2. **The presets**, in one table in `worker/hole.py` sent to the window in `hello` (so they're defined once, C06):
   #6, #8, #10 and #12 flat-head wood screws, each with a clearance diameter, head diameter and an 82° countersink
   (the US standard for these), plus a 90° choice (the metric screw angle). Starting values, inches → mm, to check
   against a published table and cite in the code: #6 clearance 3.6, head 6.6; #8 4.4, 8.1; #10 4.8, 9.5; #12 5.6,
   10.8. And `Custom` (plain hole, the typed diameter).
3. **The tool (`viewport/tools/hole_tool.gd`).** `TOOL = {"id": "hole", "label": "Hole", "tip": "Hole", "key":
   KEY_NONE, ...}` (no hotkey, William 2026-12-10), placed after Fillet in the toolbar order. It shows a top-right
   strip in Fillet's pattern (C13's draft):
   ```
   ┌ Hole ─────────────────────────────────────────────┐
   │ [#6] [#8•] [#10] [#12] [Custom]   Head: [82°•][90°] │
   │ Cut: [Countersink•] [Counterbore] [Plain]          │
   │ Depth: [Through•] [Blind 20 mm]                     │
   └────────────────────────────────────────────────────┘
   ```
   Hovering a board face shows the hole's draft at once (G01): the drilled cylinder and its cone or step, drawn as
   a cut is drawn today (find the colour the existing cut drafts use; don't add a meaning, G20), snapping to the
   points Circle snaps to. One click places it with the strip's settings; the strip keeps its picks between uses,
   like Fillet's. Typed values (G06): `6` sets the diameter (and picks Custom), `6,15` the diameter and a blind
   depth, in the model's units for a bare number; they apply to the next click. Esc leaves the tool as other
   tools do.
4. **Properties** (`worker/object_properties.py`): a selected board's Hole shows its native properties as other
   features do today, including `ModelThread` with its note that it is slow (0.6 to 1.6 s each). Check whether the
   existing feature listing covers `PartDesign::Hole` already; add only what's missing.
5. **History step name** (`worker/naming.py` `step_of`): the History block (H408) names a Hole step `Screw hole`
   with its preset or diameter as the detail.
6. Bump `PROTOCOL_VERSION` 57 → 58, update `docs/protocol.md` and run `python3 tools/protocol_map.py`. Add the
   icon through `build_icons.py` and run `python3 tools/check_icon_contrast.py`.

What can fail (P42; a new op saved in the journal and replayed):
- A hole saved, reopened and rebuilt from the journal must be the same hole: same volume, same native properties
  (`Check: worker/scenario/87_hole_tool.py` under `--deep`).
- A through hole must stay through when the board gets thicker, and a Link's copy must show the hole
  (`Check: worker/scenario/87_hole_tool.py`).
- A hole on a slanted face (`TiltPlane`) must drill along that face's normal (`Check: worker/scenario/87_hole_tool.py`).
- Undo of a hole leaves no sketch or feature behind (`Check: worker/scenario/87_hole_tool.py`, the scenario's own
  undo-to-fixture step).
- A miss or a non-board face is refused with a reason and changes nothing (`Check: worker/scenario/87_hole_tool.py`).
- The draft and FreeCAD's result agree on where the hole is and how big (P21): mark the prediction
  `# P21 prediction: hole` and compare it in `viewport/tests/quick/hole_tool.gd`.

Checks:
- `python3 tools/protocol_map.py --check`, `python3 tools/check_icon_contrast.py`
- `tools/TEST_YOUR_CODE_FAST.sh`
- `worker/scenario/87_hole_tool.py`: each preset and Custom, the three cuts, through and blind, slanted face, link copy,
  thicker board, save + reopen (deep), undo, refusals.
- `viewport/tests/quick/hole_tool.gd`: the strip's picks, hover draft, one click = one op = one Undo, typed `6` and
  `6,15`, and the P21 comparison. Look at its screenshots.

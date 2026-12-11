extends Node
## Geometry presentation (A33b, T41), `m.pres`: what the model looks like on screen.
## It owns each board's triangles, corners, edges and cuts (what picking and snapping read), the drafts, the
## confirmed board nodes built from FreeCAD's mesh files, the remembered confirmed states (undo shows at once), and
## holds `profiles` (profiles.gd, drawn rectangles, circles, polygons, lines and arcs), `waves` (waves.gd,
## confirmation waves) and `selection_view` (selection_view.gd, selection/context/sibling highlights drawn from what
## selection.gd says). main.gd routes the document's signals here. The presenter builds the
## meshes, line strips and pick collisions, using the window's materials.
##
## Also owns DEFAULT_BASE/SNAP_COLORS/AXIS_COLORS, unit_tris, selection_box / clear_selection_box,
## tri_mesh/line_mesh/lines/add_collision/show_marker, face_highlight, draw_guides/clear_guides, mirror_preview,
## present_draft, draft_tests (DraftTestRecorder, test mode only), stock_frames, and `ghosts` (T312: a stepped-back board's finished
## shape, `show_ghosts`). Reuses board nodes by mesh
## filename + material/grain key and caches up to 40 confirmed states (eviction must never become history deletion).
## `_build_board` reads meshes/<board>-<key>.bin (change together with worker/export.py:board_mesh_file).
## Entry points: show_answer, show_state, reconcile, forget_op, register_rect, lines_on,
## drawn_region, circle_geometry, present_draft, tri_mesh, line_mesh, lines, add_collision, face_highlight, begin_wave,
## step_waves, apply_context, show_selection, show_siblings, forget_siblings, reset.

const Palette := preload("res://palette.gd")
const Geo := preload("res://tool_geometry.gd")
const Units := preload("res://units.gd")
const MismatchLog := preload("res://mismatch_log.gd")
const Profiles := preload("res://profiles.gd")
const Waves := preload("res://waves.gd")
const Rejections := preload("res://rejections.gd")
const Status := preload("res://status.gd")
const Appearance := preload("res://appearance.gd")
const Document := preload("res://document.gd")
const SelectionView := preload("res://selection_view.gd")
const Ties := preload("res://ties.gd")
static var _Inference = load("res://inference.gd")   # load, not preload: inference.gd preloads this file
const LINE_SHADER := preload("res://line.gdshader")
const LINE_PX := 1.5
const CIRCLE_SEGMENTS := Profiles.CIRCLE_SEGMENTS
const WOOD := preload("res://wood.gdshader")
# Rendering constants (T88: moved from main.gd, which keeps the old names)
const DEFAULT_BASE := Color(0.82, 0.80, 0.76)   # a board's colour before FreeCAD says (tools start waves with it)
const GUIDE_COLOR := Color(0.4, 0.4, 0.4)
const GUIDE_EXTENT := 10000.0  # each side of the saved point, in model mm
const SNAP_MARKER_PX := 10.0
const SNAP_MARKER_BASE_SIZE := 0.012
const SNAP_COLORS := {"endpoint": Color(0.1, 0.65, 0.1), "midpoint": Color(0.1, 0.7, 0.8), "on edge": Color(0.85, 0.15, 0.15),
	"on guide": GUIDE_COLOR, "guide crossing": Color(0.1, 0.65, 0.1), "centre": Color(0.1, 0.7, 0.8),
					  "on face": Color(0.2, 0.35, 0.95), "back face": Color(0.2, 0.35, 0.95), "face behind": Color(0.2, 0.35, 0.95)}
const AXIS_COLORS := [Color(0.85, 0.15, 0.15, 0.16), Color(0.15, 0.65, 0.2, 0.16), Color(0.2, 0.35, 0.95, 0.16)]
const GRID_LINE_PX := 1.0
const GRID_MIN_PX := 8.0        # minimum on-screen spacing between grid lines before stepping up the unit ladder
const GRID_FADE_RANGE := 2.5    # ratio over which the next finer grid level fades in (min_px .. min_px * fade_range)
const GRID_EXTENT_M := 250.0    # half-size of the ground quad in metres (past max fade_end)
const GRID_COLOR := Color(0.62, 0.66, 0.7)
const AXIS_LINE_PX := 1.75
const DASH_PT := 8.0     # dashed lines (construction guides, dashed previews): dash and gap measured on
const GAP_PT := 12.0     # screen, so they read as dashed at any zoom (William, 2026-12-06)
const AXIS_GAP_FRAC := 0.1   # negative axes (H440): a gap this fraction of each ladder step wide on every round mark
static var axis_gap_frac := AXIS_GAP_FRAC   # the live value: preferences.json AXIS_GAP_FRAC (H450); 0 = solid axes
static var _gap_mat_refs: Array[WeakRef] = []   # every presenter's negative-axis materials, so a preference edit reaches them
const GRID_EXTENT := 2000.0   # mm: legacy ground extent kept for reference
const AXIS_EXTENT := 10000.0  # mm: axes run 10 m each way so they don't visibly end at normal zoom
const AXIS_LINE_COLORS := [Color(0.85, 0.1, 0.1), Color(0.1, 0.65, 0.1), Color(0.1, 0.25, 0.9)]
const GRID_SHADER_CODE := """
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_mix, shadows_disabled;

uniform vec4 color : source_color = vec4(0.62, 0.66, 0.7, 1.0);
uniform float width_px = 1.0;
uniform float minor_mm = 100.0;
uniform float major_mm = 1000.0;
uniform float minor_fade = 1.0;
uniform float minor_alpha = 0.45;
uniform float major_alpha = 0.95;
uniform float fade_start = 0.0;
uniform float fade_end = 0.0;
uniform float axis_extent_mm = 10000.0;   // the axes' length: past it the grid draws its own line along them

varying vec3 world_pos;
varying float view_dist;

void vertex() {
	vec4 wp = MODEL_MATRIX * vec4(VERTEX, 1.0);
	world_pos = wp.xyz;
	view_dist = -(VIEW_MATRIX * wp).z;
}

float grid_line_coverage(vec2 pos_mm, vec2 fw_mm, float spacing_mm, float line_w_px, vec2 axis_mask) {
	vec2 coord = pos_mm / spacing_mm;
	vec2 df = max(fw_mm / spacing_mm, vec2(1e-6));
	vec2 dist_px = abs(fract(coord - 0.5) - 0.5) / df;
	dist_px.x = mix(1e6, dist_px.x, axis_mask.x);
	dist_px.y = mix(1e6, dist_px.y, axis_mask.y);
	float d = min(dist_px.x, dist_px.y);
	float cov = clamp(line_w_px * 0.5 + 0.5 - d, 0.0, 1.0);
	float nyquist = 1.0 - smoothstep(spacing_mm * 0.18, spacing_mm * 0.48, max(fw_mm.x, fw_mm.y));
	return cov * nyquist;
}

void fragment() {
	vec2 pos_mm = vec2(world_pos.x, -world_pos.z) * 1000.0;
	vec2 fw_mm = max(fwidth(pos_mm), vec2(1e-5));
	vec2 axis_px = abs(pos_mm) / fw_mm;
	vec2 beyond = step(vec2(axis_extent_mm), abs(pos_mm.yx));   // past the axis's end along it
	vec2 axis_mask = max(vec2(
		step(width_px * 0.5 + 1.0, axis_px.x),
		step(width_px * 0.5 + 1.0, axis_px.y)
	), beyond);
	float minor_cov = grid_line_coverage(pos_mm, fw_mm, minor_mm, width_px, axis_mask);
	float major_cov = grid_line_coverage(pos_mm, fw_mm, major_mm, width_px * 1.15, axis_mask);
	float maj_a = mix(minor_alpha, major_alpha, minor_fade) * major_cov;
	float min_a = minor_alpha * minor_fade * minor_cov;
	float a = color.a * max(maj_a, min_a);
	if (fade_end > fade_start) {
		a *= 1.0 - smoothstep(fade_start, fade_end, view_dist);
	}
	ALBEDO = color.rgb;
	ALPHA = a;
}
"""

var grid_min_px := GRID_MIN_PX
var grid_fade_range := GRID_FADE_RANGE
var _grid_mat: ShaderMaterial
var _dash_zoom := 0.0
var _axis_gap_mats: Array[ShaderMaterial] = []   # the negative axes' own materials (gaps at round lengths, H440)
var _axis_gap_levels := {}                         # the grid levels they last took
var _last_grid_dist := 2.0
var _last_grid_vp_h := 720.0
var _last_grid_fov := 45.0
var _last_grid_units := ""

var m                               # main.gd
var sel                             # selection.gd: what to highlight, ghost and hide
var appearance: Appearance
var document: Document
var bodies_root: Node3D
var drafts_root: Node3D
var profile_material: Material
var mismatch_log: MismatchLog       # supplied by Main for a live document

var body_tris := {}                 # body id -> PackedVector3Array (model mm, 3 per tri)
var body_verts := {}                # body id -> PackedVector3Array (unique corners)
var body_edges := {}                # body id -> feature edge segments (model mm)
var body_cuts := {}                 # body id -> [{op, kind, lo, hi}] from FreeCAD: holes and added pieces
var body_fillets := {}              # body id -> [{feature, kind, radius|size, a, b, faces?}] from FreeCAD (H393)
var drafts := {}                    # op id -> Node3D
var _draft_bodies := {}             # op id -> {body id -> {tris, verts, edges, replace}}, oldest draft first (reconcile)
var _shown_files := {}              # board id -> mesh key of the confirmed boards on screen
var stock_frames := {}              # body id -> confirmed rectangular stock frame (plane fits, I40)


var _selection_box: Panel
var _face: MeshInstance3D
var draft_tests := DraftTestRecorder.new()


class DraftTestRecorder:
	var reject_next := false
	var bounds := {}

	func filter(op: Dictionary) -> void:
		if reject_next and op.target.has("rect"):
			op.target = {"rect": "r_missing"}
			reject_next = false

	func record(id: String, tris: PackedVector3Array) -> void:
		var lo := Vector3(INF, INF, INF)
		var hi := -lo
		for point in tris:
			lo = lo.min(point)
			hi = hi.max(point)
		bounds[id] = [Geo.arr3(lo), Geo.arr3(hi)]


var guides: MeshInstance3D
var dashed_lines: MeshInstance3D
var saved_guide_lines: MeshInstance3D
var saved_guides: Array[Dictionary] = []   # newest first, up to the last Delete Guides action
var marker_snap := ""


func draw_guides(ref: Vector3, axis: int, plane_axis: int) -> void:
	if guides == null:
		guides = MeshInstance3D.new(); add_child(guides)
	guides.mesh = null
	var segs := PackedVector3Array()
	var col := Color(0.4, 0.4, 0.4)
	if axis >= 0:
		var v := Geo.axis_vector(axis)
		var k := -3000.0
		while k < 3000.0:                                # dotted line along the axis through the grab point
			segs.append_array([ref + v * k, ref + v * (k + 14.0)])
			k += 30.0
		col = [Color(0.85, 0.1, 0.1), Color(0.1, 0.6, 0.1), Color(0.1, 0.25, 0.9)][axis]
	if plane_axis >= 0:
		var u := Geo.axis_vector((plane_axis + 1) % 3) * 600.0
		var w := Geo.axis_vector((plane_axis + 2) % 3) * 600.0
		for k in range(-6, 7):
			segs.append_array([ref + u * (k / 6.0) - w, ref + u * (k / 6.0) + w, ref + w * (k / 6.0) - u, ref + w * (k / 6.0) + u])
		col = [Color(0.85, 0.1, 0.1, 0.5), Color(0.1, 0.6, 0.1, 0.5), Color(0.1, 0.25, 0.9, 0.5)][plane_axis]
	if not segs.is_empty():
		guides.mesh = line_mesh(segs, col)


func clear_guides() -> void:
	if guides: guides.mesh = null


func draw_dashed(segments: PackedVector3Array, color: Color) -> void:
	_set_dashed_preview(segments, color)


func _set_dashed_preview(segments: PackedVector3Array, color: Color) -> void:
	if dashed_lines == null:
		dashed_lines = MeshInstance3D.new()
		dashed_lines.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(dashed_lines)
	dashed_lines.mesh = null if segments.is_empty() else line_mesh(segments, color, LINE_PX, -1.0, true)


static func _guide_dashes(point: Vector3, direction: Vector3) -> PackedVector3Array:
	# Two halves from the guide point outward, so the dash pattern starts at the point both ways.
	var extent := direction * GUIDE_EXTENT
	return PackedVector3Array([point, point + extent, point, point - extent])


func preview_guide(start: Vector3, point: Vector3, direction: Vector3) -> void:
	var segments := PackedVector3Array([start, point])
	if direction != Vector3.ZERO:
		segments.append_array(_guide_dashes(point, direction))
	_set_dashed_preview(segments, GUIDE_COLOR)


func clear_dashed() -> void:
	if dashed_lines: dashed_lines.mesh = null


static func _journal_guide(op: Dictionary) -> Dictionary:
	var point: Array = op.point
	var direction: Array = op.get("direction", [0, 0, 0])
	return {"id": op.id, "point": Vector3(point[0], point[1], point[2]),
		"direction": Vector3(direction[0], direction[1], direction[2]).normalized()}


func rebuild_guides(ops: Array, from_journal := false) -> void:
	var drawn := {}
	if not from_journal:
		for guide in saved_guides: drawn[guide.id] = guide
	var next: Array[Dictionary] = []
	for i in range(ops.size() - 1, -1, -1):
		var op: Dictionary = ops[i]
		if op.type == "delete_guides": break
		if op.type != "guide": continue
		if drawn.has(op.id):
			next.append(drawn[op.id])
		else:
			next.append(_journal_guide(op))
	if next == saved_guides: return
	saved_guides = next
	_draw_guides()


func _draw_guides() -> void:
	var segments := PackedVector3Array()      # guide lines, dashed
	var crosses := PackedVector3Array()       # guide points, solid
	for guide in saved_guides:
		var point: Vector3 = guide.point
		if guide.direction == Vector3.ZERO:
			for axis in [Vector3.RIGHT, Vector3.UP, Vector3.BACK]:
				crosses.append(point - axis * 3.0)
				crosses.append(point + axis * 3.0)
		else:
			segments.append_array(_guide_dashes(point, guide.direction))
	if saved_guide_lines == null:
		saved_guide_lines = MeshInstance3D.new()
		saved_guide_lines.name = "ConstructionGuides"
		saved_guide_lines.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(saved_guide_lines)
	var mesh: ArrayMesh = null
	for part_segs in [segments, crosses]:
		if part_segs.is_empty(): continue
		var part := line_mesh(part_segs, GUIDE_COLOR, LINE_PX, -1.0, part_segs == segments)
		if mesh == null:
			mesh = part
			continue
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, part.surface_get_arrays(0), [], {},
			Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)
		mesh.surface_set_material(mesh.get_surface_count() - 1, part.surface_get_material(0))
	saved_guide_lines.mesh = mesh


func mirror_preview(tris: PackedVector3Array, corners: PackedVector3Array, axis := -1) -> void:
	var plane := m.mat_plane.duplicate() as StandardMaterial3D
	var edge_color := Color(0.6, 0.2, 0.45)
	plane.albedo_color = Color(0.85, 0.35, 0.6, 0.3)
	if axis >= 0:
		plane.albedo_color = AXIS_COLORS[axis]
		edge_color = AXIS_COLORS[axis]
		edge_color.a = 1.0
		edge_color = edge_color.darkened(0.2)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in [0, 1, 2, 0, 2, 3]: st.add_vertex(Geo.m2g(corners[i]))
	var mesh := tri_mesh(tris, m.mat_draft)
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, st.commit_to_arrays())
	mesh.surface_set_material(1, plane)
	m.overlay.mesh = mesh
	var segments := Geo.feature_edges(tris)
	for i in 4:
		segments.append(corners[i])
		segments.append(corners[(i + 1) % 4])
	m.overlay_lines.mesh = line_mesh(segments, edge_color)


func face_highlight(tris: PackedVector3Array) -> void:
	if not is_instance_valid(_face):
		_face = MeshInstance3D.new()
		add_child(_face)
	_face.mesh = null if tris.is_empty() else tri_mesh(tris, m.mat_hover)


func clear_face_highlight() -> void:
	if is_instance_valid(_face): _face.mesh = null


func draw_prediction(op: Dictionary, prediction: Dictionary) -> void:
	var drawing_transforms := {}
	_draw_prediction(op, prediction, drawing_transforms)
	_draw_predicted_transforms(drawing_transforms)


func _draw_prediction(op: Dictionary, prediction: Dictionary, drawing_transforms: Dictionary, skip_pieces := false) -> void:
	if prediction.has("stroke"):
		profiles.draw_stroke(op, prediction)
		return
	if prediction.has("guide"):
		saved_guides.push_front(prediction.guide.merged({"id": op.id}))
		_draw_guides()
		return
	if prediction.has("profile"):
		profiles.draw_profile(op, prediction.profile)
	if prediction.has("pieces") and not skip_pieces:
		var visual_op: Dictionary = prediction.get("visual_op", op)
		if visual_op != op: visual_op = visual_op.merged({"id": op.id}, true)
		present_draft(visual_op, prediction.pieces, prediction.wave)
	if prediction.has("drawing_transform"):
		drawing_transforms[op.id] = prediction.drawing_transform


func restore_predictions(steps: Array, state_key: String, prefix_key: String) -> void:
	var remembered := show_state(state_key)
	if not remembered: show_state(prefix_key)
	var drawing_transforms := {}
	for step in steps:
		# A remembered FreeCAD export contains boards. Drawing and guide drafts still need their predictions.
		_draw_prediction(step.op, step.prediction, drawing_transforms, remembered)
	_draw_predicted_transforms(drawing_transforms)


func _draw_predicted_transforms(transforms: Dictionary) -> void:
	if transforms.is_empty(): return
	profiles.apply_drawing_edits(document.ops, document.consumed_rects(), false, {}, transforms)


func present_draft(op: Dictionary, pieces: Array, wave: Dictionary) -> void:
	var root := Node3D.new()
	m.drafts_root.add_child(root)
	drafts[op.id] = root
	for piece in pieces:
		if piece.has("outline"):
			root.add_child(lines(piece.outline, piece.line_color))
			continue
		if piece.get("remove", false):
			if not _draft_bodies.has(op.id): _draft_bodies[op.id] = {}
			_draft_bodies[op.id][piece.body_id] = {"remove": true, "replace": true}
			continue
		var tris: PackedVector3Array = piece.tris
		var surface := MeshInstance3D.new()
		surface.mesh = tri_mesh(tris, m.mat_cut if piece.style == "cut" else m.mat_draft, wave.get("oriented", false))
		var segments := Geo.feature_edges(tris)
		surface.add_child(lines(segments, piece.line_color))
		root.add_child(surface)
		var id: String = piece.body_id
		if id.is_empty(): continue
		add_collision(surface, "body_id", id)
		body_tris[id] = tris
		body_verts[id] = Geo.unique_verts(tris)
		body_edges[id] = segments
		if not _draft_bodies.has(op.id): _draft_bodies[op.id] = {}
		var draft := {"tris": tris, "verts": body_verts[id], "edges": segments, "replace": piece.replace}
		if not tris.is_empty() and mismatch_log != null and mismatch_log.enabled(m.test_mode):
			var prediction := {"bounds_mm": MismatchLog.model_bounds(surface.mesh.get_aabb())}
			if piece.has("volume_mm3"): prediction["volume_mm3"] = piece.volume_mm3
			draft["prediction"] = prediction
		_draft_bodies[op.id][id] = draft
		if m.test_mode: draft_tests.record(id, tris)
		if piece.replace:
			for old in m.bodies_root.find_children(id, "MeshInstance3D", true, false):
				old.visible = false

	if op.type == "solid": reconcile()
	if op.type in ["push_pull", "new_board"] and not op.target.has("region"): profiles.drop_draft(op.target.get("rect", ""))
	var bodies: Array = wave.bodies
	waves.begin_wave(op.id, wave.origin, wave.tris, wave.is_new, bodies[0] if op.type in ["push_pull", "new_board", "resize_stock"] or op.has("cut") else bodies)
	if wave.attach == "drafts":
		for surface in root.get_children():
			waves.attach_wave(op.id, surface, surface.get_child(0), DEFAULT_BASE)
	else:
		for id in wave.bodies:
			for surface in m.bodies_root.find_children(id, "MeshInstance3D", true, false):
				waves.attach_wave(op.id, surface, surface.get_meta("edges"), base_of(surface))
	_present_draft_tie(op, wave)


func _present_draft_tie(op: Dictionary, wave: Dictionary) -> void:
	var oid := String(op.get("id", ""))
	if oid.is_empty():
		return
	var otype := String(op.get("type", ""))
	if otype == "fit":
		var board := String(op.get("body", ""))
		var target_board := String(op.get("target_body", ""))
		var axis := int(op.get("axis", -1))
		var rev := 1 if op.get("reverse", false) else 0
		var face: Dictionary = op.get("face", {}) if typeof(op.get("face")) == TYPE_DICTIONARY else {}
		var normal = face.get("normal", [0.0, 0.0, 1.0])
		var sf: Dictionary = stock_frames.get(board, {})
		if sf.has("axes") and axis >= 0 and axis < sf.axes.size():
			var ax = sf.axes[axis]
			var s := -1.0 if rev == 1 else 1.0
			normal = [float(ax[0]) * s, float(ax[1]) * s, float(ax[2]) * s]
		ties.add_draft_tie(oid, {
			"id": "fit:%s:%d:%d" % [board, axis, rev],
			"kind": "fit",
			"board": board,
			"target_board": target_board,
			"point": Geo.arr3(wave.get("origin", Vector3.ZERO)),
			"normal": normal,
			"target_face": face,
		})
	elif otype == "new_board" and typeof(op.get("fit")) == TYPE_DICTIONARY and not (op["fit"] as Dictionary).is_empty():
		var board := String(op.get("body", ""))
		var fit_dict: Dictionary = op["fit"]
		var target_board := String(fit_dict.get("target_body", ""))
		var face: Dictionary = fit_dict.get("face", {}) if typeof(fit_dict.get("face")) == TYPE_DICTIONARY else {}
		ties.add_draft_tie(oid, {
			"id": "draft:" + oid,
			"kind": "fit",
			"board": board,
			"target_board": target_board,
			"point": Geo.arr3(wave.get("origin", Vector3.ZERO)),
			"normal": face.get("normal", [0.0, 0.0, 1.0]),
			"target_face": face,
		})
	elif otype == "push_pull" and typeof(op.get("to_face")) == TYPE_DICTIONARY:
		var wb: Array = wave.get("bodies", [])
		var board := String(wb[0]) if not wb.is_empty() else ""
		var to_face: Dictionary = op["to_face"]
		ties.add_draft_tie(oid, {
			"id": "pocket:%s:%s" % [board, oid],
			"kind": "pocket_floor",
			"board": board,
			"target_board": board,
			"point": to_face.get("point", Geo.arr3(wave.get("origin", Vector3.ZERO))),
		})


var _line_mats := {}          # [color, width, bias] -> ShaderMaterial, shared


func _line_mat(color: Color, width_pt: float, bias: float, dashed := false) -> ShaderMaterial:
	var key := [color, width_pt, bias, dashed]
	if not _line_mats.has(key):
		var material := ShaderMaterial.new()
		material.shader = LINE_SHADER
		material.set_shader_parameter("color", color)
		material.set_shader_parameter("width_px", width_pt * m.line_scale)
		material.set_shader_parameter("bias", bias)
		if dashed:
			material.set_shader_parameter("dash_px", DASH_PT * m.line_scale)
			material.set_shader_parameter("gap_px", GAP_PT * m.line_scale)
			material.set_shader_parameter("dash_zoom", _dash_zoom)
		_line_mats[key] = material
	return _line_mats[key]


## A negative axis's material (H440): gaps measured along the axis in model units, on the round marks of the grid's
## unit ladder from its minor step up, so they stay put as you zoom and nest like the grid's lines.
func _axis_gap_mat(color: Color) -> ShaderMaterial:
	var material := ShaderMaterial.new()
	material.shader = LINE_SHADER
	material.set_shader_parameter("color", color)
	material.set_shader_parameter("width_px", AXIS_LINE_PX * m.line_scale)
	material.set_shader_parameter("bias", m.overlay_bias)
	material.set_shader_parameter("gap_frac", axis_gap_frac)
	_axis_gap_mats.append(material)
	_gap_mat_refs.append(weakref(material))
	_set_axis_gaps(material)
	return material


## Set the negative axes' gap width (H450, preferences.json AXIS_GAP_FRAC): every live axis takes it at once.
static func set_axis_gap_frac(frac: float) -> void:
	axis_gap_frac = frac
	var live: Array[WeakRef] = []
	for ref in _gap_mat_refs:
		var mat: ShaderMaterial = ref.get_ref()
		if mat == null: continue
		mat.set_shader_parameter("gap_frac", frac)
		live.append(ref)
	_gap_mat_refs = live


func _set_axis_gaps(material: ShaderMaterial) -> void:
	var levels := _axis_gap_levels
	if levels.is_empty():
		levels = Units.grid_levels(Units.DEFAULT_SPEC, 2.0, grid_min_px, grid_fade_range).merged(
			{"ladder": Units.grid_ladder(Units.DEFAULT_SPEC)})
	var steps := PackedFloat32Array()
	steps.resize(8)
	var i := 0
	for step in levels["ladder"]:
		# from the grid's minor step up; a step as long as the axis would only bite its end
		if float(step) >= float(levels["minor_mm"]) * 0.999 and float(step) < AXIS_EXTENT and i < 8:
			steps[i] = float(step)
			i += 1
	material.set_shader_parameter("gap_steps_mm", steps)
	material.set_shader_parameter("gap_minor_fade", levels["minor_fade"])


## Line segments (pairs of model-space points) as anti-aliased strips a fixed width on screen (line.gdshader).
func lines(segs_m: PackedVector3Array, color: Color, width_pt := LINE_PX, bias := -1.0, dashed := false) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	if segs_m.size() < 2:
		return mi
	mi.mesh = line_mesh(segs_m, color, width_pt, bias, dashed)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.extra_cull_margin = 0.05      # the strip is a little wider than its segment on screen
	return mi

func line_mesh(segs_m: PackedVector3Array, color: Color, width_pt := LINE_PX, bias := -1.0, dashed := false) -> ArrayMesh:
	var n := segs_m.size() / 2
	var verts := PackedVector3Array(); verts.resize(n * 4)
	var other := PackedFloat32Array(); other.resize(n * 16)
	var uvs := PackedVector2Array(); uvs.resize(n * 4)
	var idx := PackedInt32Array(); idx.resize(n * 6)
	for i in n:
		var a := Geo.m2g(segs_m[2 * i]); var b := Geo.m2g(segs_m[2 * i + 1])
		var v := 4 * i
		verts[v] = a; verts[v + 1] = a; verts[v + 2] = b; verts[v + 3] = b
		for k in 4:
			var o: Vector3 = b if k < 2 else a
			other[(v + k) * 4] = o.x; other[(v + k) * 4 + 1] = o.y; other[(v + k) * 4 + 2] = o.z; other[(v + k) * 4 + 3] = 0.0
		uvs[v] = Vector2(0, -1); uvs[v + 1] = Vector2(0, 1); uvs[v + 2] = Vector2(1, -1); uvs[v + 3] = Vector2(1, 1)
		var t := 6 * i
		idx[t] = v; idx[t + 1] = v + 1; idx[t + 2] = v + 2; idx[t + 3] = v + 1; idx[t + 4] = v + 3; idx[t + 5] = v + 2
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = verts
	arr[Mesh.ARRAY_CUSTOM0] = other
	arr[Mesh.ARRAY_TEX_UV] = uvs
	arr[Mesh.ARRAY_INDEX] = idx
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr, [], {},
		Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)
	mesh.surface_set_material(0, _line_mat(color, width_pt, m.overlay_bias if bias < 0.0 else bias, dashed))
	return mesh


## Build the ground grid (zoom- and unit-aware shader quad) and model axes (solid positive; negative with gaps at round lengths) under `parent`.
func build_grid_and_axes(parent: Node3D) -> ShaderMaterial:
	var grid := MeshInstance3D.new()
	grid.name = "Grid"
	grid.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var plane := PlaneMesh.new()
	plane.size = Vector2(GRID_EXTENT_M * 2.0, GRID_EXTENT_M * 2.0)
	var shader := Shader.new()
	shader.code = GRID_SHADER_CODE
	var grid_mat := ShaderMaterial.new()
	grid_mat.shader = shader
	grid_mat.set_shader_parameter("color", GRID_COLOR)
	grid_mat.set_shader_parameter("width_px", GRID_LINE_PX * m.line_scale)
	grid_mat.set_shader_parameter("axis_extent_mm", AXIS_EXTENT)
	grid_mat.render_priority = -10  # drawn first, so axes and edges are never painted over where grid lines cross
	plane.material = grid_mat
	grid.mesh = plane
	parent.add_child(grid)
	_grid_mat = grid_mat
	var axis_names := ["X", "Y", "Z"]
	for ax in 3:
		var dir := Geo.axis_vector(ax)
		var color: Color = AXIS_LINE_COLORS[ax]
		var pos := lines(PackedVector3Array([Vector3.ZERO, dir * AXIS_EXTENT]), color, AXIS_LINE_PX)
		pos.name = "AxisPos" + axis_names[ax]
		parent.add_child(pos)
		var neg := lines(PackedVector3Array([Vector3.ZERO, -dir * AXIS_EXTENT]), color, AXIS_LINE_PX)
		neg.name = "AxisNeg" + axis_names[ax]
		neg.mesh.surface_set_material(0, _axis_gap_mat(color))
		parent.add_child(neg)
	return grid_mat


## Update the grid's unit ladder spacing/fade and dashed lines' fractal zoom phase from camera distance and viewport height.
func update_zoom(dist: float, vp_h: float, fov_deg: float, unit_spec: String = "") -> void:
	_last_grid_dist = dist
	_last_grid_vp_h = maxf(240.0, vp_h)
	_last_grid_fov = fov_deg
	var spec: String = unit_spec if unit_spec != "" else (str(m.current_units()) if is_instance_valid(m) and m.has_method("current_units") else Units.DEFAULT_SPEC)
	_last_grid_units = spec
	var mm_per_px := (2.0 * dist * tan(deg_to_rad(fov_deg * 0.5)) / _last_grid_vp_h) * 1000.0
	var levels := Units.grid_levels(spec, mm_per_px, grid_min_px, grid_fade_range)
	if _grid_mat != null:
		_grid_mat.set_shader_parameter("minor_mm", levels["minor_mm"])
		_grid_mat.set_shader_parameter("major_mm", levels["major_mm"])
		_grid_mat.set_shader_parameter("minor_fade", levels["minor_fade"])
	_Inference.show_grid_step(levels["snap_mm"])   # grid snap follows the lines you can see (H439)
	_axis_gap_levels = levels.merged({"ladder": Units.grid_ladder(spec)})
	for mat in _axis_gap_mats: _set_axis_gaps(mat)
	_dash_zoom = log(maxf(dist, 0.01)) / log(4.0)
	for key in _line_mats:
		var mat: ShaderMaterial = _line_mats[key]
		var dp: Variant = mat.get_shader_parameter("dash_px")
		if dp != null and float(dp) > 0.0:
			mat.set_shader_parameter("dash_zoom", _dash_zoom)


func tri_mesh(tris_m: PackedVector3Array, mat: Material, oriented := false) -> ArrayMesh:
	var n_verts := tris_m.size()
	var n_tris := n_verts / 3
	if n_tris == 0:
		return ArrayMesh.new()
	var gc := Vector3.ZERO
	if not oriented:
		var c := Vector3.ZERO
		for p in tris_m:
			c += p
		c /= float(n_verts)
		gc = Vector3(c.x, c.z, -c.y) * 0.001
	var verts := PackedVector3Array(); verts.resize(n_tris * 3)
	var norms := PackedVector3Array(); norms.resize(n_tris * 3)
	for i in n_tris:
		var k := i * 3
		var pa := tris_m[k]; var pb := tris_m[k + 1]; var pd := tris_m[k + 2]
		var a := Vector3(pa.x, pa.z, -pa.y) * 0.001
		var b := Vector3(pb.x, pb.z, -pb.y) * 0.001
		var d := Vector3(pd.x, pd.z, -pd.y) * 0.001
		var cross := (b - a).cross(d - a)
		var n := cross.normalized()
		if oriented or n.dot((a + b + d) * (1.0 / 3.0) - gc) < 0.0: n = -n
		if cross.dot(n) > 0.0:   # Godot front faces are clockwise
			var t := b; b = d; d = t
		verts[k] = a; verts[k + 1] = b; verts[k + 2] = d
		norms[k] = n; norms[k + 1] = n; norms[k + 2] = n
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = verts
	arr[Mesh.ARRAY_NORMAL] = norms
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	mesh.surface_set_material(0, mat)
	return mesh


func add_collision(mi: MeshInstance3D, meta_key: String, meta_val: String) -> void:
	mi.create_trimesh_collision()
	for c in mi.get_children():
		if c is StaticBody3D:
			c.set_meta(meta_key, meta_val)
			c.collision_layer = 2 if meta_key == "rect_id" else 1
			for s in c.get_children():
				if s is CollisionShape3D and s.shape is ConcavePolygonShape3D:
					s.shape.backface_collision = true


func show_marker(p: Dictionary) -> void:
	marker_snap = p.get("snap", "")
	m.marker.visible = p.get("hit", false)
	if m.marker.visible:
		m.marker.position = Geo.m2g(p["point"])
		if marker_snap == "centre":
			if not (m.marker.mesh is BoxMesh):
				var bm := BoxMesh.new(); bm.size = Vector3(0.012, 0.012, 0.012)
				bm.material = m.marker.mesh.material
				m.marker.mesh = bm
		elif not (m.marker.mesh is SphereMesh):
			var sm := SphereMesh.new(); sm.radius = 0.006; sm.height = 0.012
			sm.material = m.marker.mesh.material
			m.marker.mesh = sm
		var col: Color = SNAP_COLORS.get(marker_snap, Color(0.35, 0.35, 0.4))
		(m.marker.mesh.material as StandardMaterial3D).albedo_color = col
		_update_marker_scale()


func _process(_delta: float) -> void:
	if is_instance_valid(m):
		var marker: Variant = m.get("marker")
		if is_instance_valid(marker) and marker.visible:
			_update_marker_scale()
		if _grid_mat != null and m.has_method("current_units"):
			var vp: Viewport = get_viewport()
			var vp_h := maxf(240.0, float(vp.get_visible_rect().size.y)) if vp != null else _last_grid_vp_h
			var u: String = m.current_units()
			if u != _last_grid_units or not is_equal_approx(vp_h, _last_grid_vp_h):
				update_zoom(_last_grid_dist, vp_h, _last_grid_fov, u)


func _update_marker_scale() -> void:
	var vp: Viewport = get_viewport()
	var cam: Camera3D = vp.get_camera_3d() if vp != null else null
	if not is_instance_valid(cam):
		m.marker.scale = Vector3.ONE
		return
	var dist := maxf(0.001, cam.global_position.distance_to(m.marker.position))
	var vp_h := maxf(240.0, float(vp.get_visible_rect().size.y))
	var world_h := 2.0 * dist * tan(deg_to_rad(cam.fov * 0.5))
	var world_size := world_h * (SNAP_MARKER_PX / vp_h)
	m.marker.scale = Vector3.ONE * (world_size / SNAP_MARKER_BASE_SIZE)


func unit_tris(unit: Dictionary) -> PackedVector3Array:
	var t := PackedVector3Array()
	for b in unit.get("bodies", []): t.append_array(body_tris.get(b, PackedVector3Array()))
	return t


func selection_box(start: Vector2, finish: Vector2) -> void:
	if not is_instance_valid(_selection_box):
		_selection_box = Panel.new()
		_selection_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(_selection_box)
	var style := StyleBoxFlat.new()
	var color := Palette.SELECTION_BOX if finish.x >= start.x else Color(0.1, 0.65, 0.4)
	style.bg_color = Color(color, 0.12)
	style.border_color = color
	style.set_border_width_all(1)
	_selection_box.add_theme_stylebox_override("panel", style)
	var rect := Rect2(start, finish - start).abs()
	_selection_box.position = rect.position; _selection_box.size = rect.size


func clear_selection_box() -> void:
	if is_instance_valid(_selection_box): _selection_box.queue_free()
	_selection_box = null


func reset() -> void:
	"""Another model: nothing of the old one stays on screen or in the caches."""
	clear_face_highlight()
	_history_pictures.clear()
	_history_order.clear()
	_picture_queue.clear()
	_uncaptured_confirmations.clear()
	ties.reset()
	for oid in waves.op_waves.keys(): waves.end_wave(oid)
	for k in drafts: drafts[k].queue_free()
	drafts.clear(); rects.clear(); loose_lines.clear()
	profiles.reset_drawing_edits()
	rebuild_guides([])
	for c in m.bodies_root.get_children(): m.bodies_root.remove_child(c)
	for f in _boards: _boards[f]["node"].queue_free()
	_boards.clear(); _states.clear(); _state_lru.clear(); shown_key = ""
	_draft_bodies.clear(); _shown_files.clear()
	body_tris = {}; body_verts = {}; body_edges = {}; body_cuts = {}; body_fillets = {}; stock_frames = {}
	for name in ghosts: ghosts[name].queue_free()
	ghosts.clear()


# ---------------- confirmed boards (T3) ----------------
# Each board FreeCAD confirmed is a node built from its own file (worker: meshes/<board>-<key>.bin: triangles,
# normals, and FreeCAD's exact edges and corners). A reply builds only the files it hasn't seen; every other
# board stays on screen untouched. Nodes are shared by the remembered states below.
const M2G_BASIS := Basis(Vector3(1, 0, 0), Vector3(0, 0, -1), Vector3(0, 1, 0))     # model Z-up -> Godot Y-up
var _boards := {}             # mesh file -> {"node", "bid", "tris", "verts", "edges"}


func check_confirmed_drafts(statuses: Array, data: Array) -> void:
	for st in statuses:
		if typeof(st) == TYPE_DICTIONARY and String(st.get("status", "")) != "ok":
			ties.forget_draft(String(st.get("id", "")))
	if mismatch_log != null and mismatch_log.enabled(m.test_mode):
		mismatch_log.compare_boards(m.doc.model_path, _draft_bodies, statuses, data)


func apply_sync(result: Dictionary, rejections: Rejections, status: Status) -> String:
	"""Set up waves, show the accepted export, then settle the remaining drafts."""
	var answer := document.last_answer
	var drop_now := []
	var ok_note := ""
	for op_status in result.ops:
		if op_status.status == "ok":
			waves.accept(op_status.id)
			var message := status.new_action_note(op_status.id, str(op_status.get("message", "")))
			if not message.is_empty(): ok_note = message
		else:
			rejections.on_rejected(op_status, drop_now)
	check_confirmed_drafts(result.ops, answer.boards)
	show_answer(answer)
	settle_sync_drafts(document.ops, document.consumed_rects(), result)
	if not drop_now.is_empty(): document.remove_ops(drop_now)   # H264: one resync for every rejection without a wave
	reconcile()                                                # restore boards hidden by the dropped drafts
	return ok_note


func apply_reload(resp: Dictionary) -> void:
	"""Show the outside save and keep the drafts drawn while it was loading."""
	var answer := document.last_answer
	_prepare_reload(answer.boards, resp.get("changed", []))
	check_confirmed_drafts(resp.ops, answer.boards)
	show_answer(answer)
	rebuild_guides(document.ops, true)
	rebuild_history_drawings()
	apply_context()


func _prepare_reload(data: Array, changed: Array) -> void:
	"""A FreeCAD save invalidates remembered states. Stage the waves before attaching the changed nodes."""
	_states.clear()
	_state_lru.clear()
	for b in data:
		var bid: String = b.id
		if not changed.has(bid): continue
		var bb: Array = b.world_bbox
		var lo := Vector3(bb[0], bb[1], bb[2])
		var hi := Vector3(bb[3], bb[4], bb[5])
		var oid := "reload:" + bid
		begin_wave(oid, (lo + hi) * 0.5, PackedVector3Array([lo, hi]), false, bid)
		waves.accept(oid)


func show_answer(answer: Dictionary) -> void:
	"""Show FreeCAD's accepted export, unless a remembered state already shows it."""
	var key: String = answer.ops_key
	if key == shown_key and _states.has(key): return
	var dir: String = answer.outdir
	var data: Array = answer.boards
	_prepare_boards(data, dir)
	var files := {}
	stock_frames = {}
	for b in data:
		if b.get("stock_frame") is Dictionary: stock_frames[b["id"]] = b["stock_frame"]
		var vkey := "%s|%s|%s|%s" % [b["mesh"], b.get("material", ""), b.get("grain", []), b.get("across", [])]
		files[b["id"]] = vkey                        # a repaint or a turned grain is a new look for the same mesh
		if not _boards.has(vkey):
			_boards[vkey] = _build_board(dir, b)
	_load_cuts(data)
	_show_boards(files)
	show_ghosts(dir, data)
	ties.apply_confirmed(data, true)
	_remember_state(key, files, data, dir)


func _build_board(dir: String, b: Dictionary) -> Dictionary:
	var bid: String = b["id"]
	var bytes := FileAccess.get_file_as_bytes(dir.path_join("meshes").path_join(b["mesh"]))
	var parts := []
	var off := 0
	for i in 4:                                      # tris, normals, edges, corners: Godot's own array format
		var size := 8 + int(bytes.decode_u32(off + 4)) * 12
		parts.append(bytes_to_var(bytes.slice(off, off + size)))
		off += size
	var tris: PackedVector3Array = parts[0]
	var mi := MeshInstance3D.new()
	mi.name = bid
	if not tris.is_empty():
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = Transform3D(M2G_BASIS * 0.001, Vector3.ZERO) * tris
		arr[Mesh.ARRAY_NORMAL] = Transform3D(M2G_BASIS, Vector3.ZERO) * (parts[1] as PackedVector3Array)
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		var base := Color(b["color"][0], b["color"][1], b["color"][2]).linear_to_srgb()   # as glTF import did
		var wood: ShaderMaterial = appearance.wood_material(bid, b, base)
		if wood != null:
			mesh.surface_set_material(0, wood)
		else:
			var mat := StandardMaterial3D.new()
			mat.albedo_color = base
			mat.roughness = 0.85
			mesh.surface_set_material(0, mat)
		mi.mesh = mesh
		add_collision(mi, "body_id", bid)
	var edges: MeshInstance3D = lines(parts[2], Color(0.08, 0.08, 0.08))
	mi.add_child(edges)
	mi.set_meta("body_mesh", true); mi.set_meta("edges", edges)
	return {"node": mi, "bid": bid, "tris": tris, "verts": parts[3], "edges": parts[2]}


# ---------------- ghosts of later steps (T312) ----------------
# A board stepped back in its history (Properties' Board history) still has its later steps in FreeCAD; the worker sends
# their finished shape as `ghost`. It shows as a faint neutral grey-white shell with dashed edges (G20: not amber,
# violet or red, which mean other things), and nothing picks or snaps to it.
const GHOST_FILL := Color(0.93, 0.93, 0.95, 0.16)
const GHOST_LINE := Color(0.6, 0.6, 0.64, 0.7)
var ghosts := {}                  # ghost file -> MeshInstance3D on screen
var _ghost_root: Node3D
var _mat_later: StandardMaterial3D


func show_ghosts(dir: String, data: Array) -> void:
	"""Show exactly the ghosts these boards carry; a file the worker has since replaced is simply left out."""
	if _ghost_root == null:
		_ghost_root = Node3D.new(); _ghost_root.name = "Ghosts"; add_child(_ghost_root)
		_mat_later = StandardMaterial3D.new()
		_mat_later.albedo_color = GHOST_FILL
		_mat_later.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		_mat_later.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_mat_later.cull_mode = BaseMaterial3D.CULL_DISABLED
		_mat_later.no_depth_test = false
	var want := {}
	for b in data:
		var name: String = b.get("ghost", "")
		if name == "" or sel.body_deleted.has(b["id"]) or (sel.body_hidden.has(b["id"]) and not sel.show_hidden): continue
		want[name] = b["id"]
	for name in ghosts.keys():
		if not want.has(name):
			ghosts[name].queue_free(); ghosts.erase(name)
	for name in want:
		if ghosts.has(name): continue
		var node := _build_ghost(dir.path_join("meshes").path_join(name))
		if node == null: continue
		node.name = "%s_ghost" % want[name]
		_ghost_root.add_child(node)
		ghosts[name] = node


func _build_ghost(path: String) -> MeshInstance3D:
	var bytes := FileAccess.get_file_as_bytes(path)
	if bytes.size() < 8: return null
	var parts := []
	var off := 0
	for i in 3:                                      # tris, normals, edges (a ghost has no corners: nothing snaps)
		var size := 8 + int(bytes.decode_u32(off + 4)) * 12
		parts.append(bytes_to_var(bytes.slice(off, off + size)))
		off += size
	var mi := MeshInstance3D.new()
	var tris: PackedVector3Array = parts[0]
	if not tris.is_empty():
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = Transform3D(M2G_BASIS * 0.001, Vector3.ZERO) * tris
		arr[Mesh.ARRAY_NORMAL] = Transform3D(M2G_BASIS, Vector3.ZERO) * (parts[1] as PackedVector3Array)
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		mesh.surface_set_material(0, _mat_later)
		mi.mesh = mesh
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.add_child(lines(parts[2], GHOST_LINE, LINE_PX, -1.0, true))
	return mi


func _show_boards(files: Dictionary) -> void:
	"""Put exactly these boards (board id -> mesh file) on screen, keeping the ones already there."""
	var want := {}
	for bid in files: want[_boards[files[bid]]["node"]] = files[bid]
	for c in bodies_root.get_children():
		if not want.has(c): bodies_root.remove_child(c)
	_shown_files = files.duplicate()
	for node in want:
		var bid: String = _boards[want[node]]["bid"]
		if node.get_parent() == bodies_root: continue
		bodies_root.add_child(node)
		node.material_override = null                # a wave that ran on it earlier is over
		var edges: MeshInstance3D = node.get_meta("edges")
		edges.material_override = null
		for oid in waves.op_waves:                    # a wave running for this board carries onto it
			if bid in waves.op_waves[oid]["bodies"]:
				waves.attach_wave(oid, node, edges, base_of(node))
	reconcile()
	selection_view.show_selection()                  # the selected board may have a new shape
	var t = m.tools.get(m.tool)
	if t != null and not t.busy():                   # an idle tool's hover highlight is of the old shape
		m.overlay.mesh = null; m.overlay_lines.mesh = null


func reconcile() -> void:
	"""Square the screen with the confirmed boards plus the live drafts (H264, T215). A board a live draft replaces
	(a Move, a Flip) is hidden, every other one shown; picking data comes from the newest live draft of a board, else
	from the board itself. Then Hide and Delete win (apply_context). Called after ops are removed (undo, rejection),
	when confirmed boards are shown, and at the end of applying FreeCAD's answer."""
	for oid in _draft_bodies.keys():
		if not drafts.has(oid): _draft_bodies.erase(oid)
	body_tris = {}; body_verts = {}; body_edges = {}
	for bid in _shown_files:
		var e: Dictionary = _boards.get(_shown_files[bid], {})
		if e.is_empty(): continue
		body_tris[bid] = e["tris"]; body_verts[bid] = e["verts"]; body_edges[bid] = e["edges"]
	var replaced := {}
	for oid in _draft_bodies:                        # oldest first: the newest draft of a board wins
		for bid in _draft_bodies[oid]:
			var piece: Dictionary = _draft_bodies[oid][bid]
			if piece["replace"]: replaced[bid] = true
			if piece.get("remove", false):
				body_tris.erase(bid); body_verts.erase(bid); body_edges.erase(bid)
			else:
				body_tris[bid] = piece["tris"]; body_verts[bid] = piece["verts"]; body_edges[bid] = piece["edges"]
	for node in bodies_root.get_children():
		if not node.has_meta("body_mesh"): continue
		node.visible = not replaced.has(String(node.name))
		node.set_meta("ss_hidden", false)            # apply_context decides Hide and Delete afresh
	apply_context()


# ---------------- confirmed states (T10) ----------------
# The last few model states FreeCAD confirmed (which board files they had). Undo shows the previous one at once,
# so you can keep undoing while FreeCAD catches up, even when it has to rebuild the whole model (its
# command-line program keeps only 20 undo steps). FreeCAD's answer then matches what's on screen: no reload.
const STATE_CACHE_MAX := 40
var _states := {}             # ops key -> mesh keys, cuts, stock frames, board list and output folder
var _state_lru: Array = []    # keys, oldest first
var shown_key := ""           # the confirmed state on screen
var predicted_undo := false   # the model on screen is a remembered state; FreeCAD is still catching up


func on_op_removed(op: Dictionary) -> void:
	forget_op(op, document.ops, document.consumed_rects())


func on_removed() -> void:
	var key := Document.ops_key(document.ops)
	if key != shown_key and show_state(key):
		predicted_undo = true
	reconcile()  # a board an undone or rejected Move hid comes back


func on_history_selected(redone: bool) -> void:
	rebuild_history_drawings()
	if redone:
		show_state(Document.ops_key(document.ops))
		apply_context()


func rebuild_history_drawings() -> void:
	rebuild_rect_drafts(document.ops, document.consumed_rects())


func _remember_state(key: String, files: Dictionary, data: Array, dir: String) -> void:
	_states[key] = {"files": files, "cuts": body_cuts.duplicate(), "fillets": body_fillets.duplicate(), "stock_frames": stock_frames.duplicate(), "boards": data.duplicate(true), "dir": dir}
	_state_lru.erase(key); _state_lru.append(key)
	shown_key = key
	var evicted := false
	while _state_lru.size() > STATE_CACHE_MAX:
		var old: String = _state_lru.pop_front()
		if old != shown_key: _states.erase(old); evicted = true
	if evicted: _free_unused_boards()


func _free_unused_boards() -> void:
	var used := {}
	for k in _states:
		for bid in _states[k]["files"]: used[_states[k]["files"][bid]] = true
	for f in _boards.keys():
		if not used.has(f) and _boards[f]["node"].get_parent() != m.bodies_root:
			_boards[f]["node"].queue_free()
			_boards.erase(f)


func show_state(key: String) -> bool:
	"""Put a remembered confirmed state back on screen (undo). False if it isn't remembered."""
	if not _states.has(key): return false
	if key == shown_key: return true
	var st: Dictionary = _states[key]
	_prepare_boards(st["boards"], st["dir"])
	body_cuts = st["cuts"].duplicate()
	body_fillets = st.get("fillets", {}).duplicate()
	stock_frames = st["stock_frames"].duplicate()
	_show_boards(st["files"])
	show_ghosts(st["dir"], st["boards"])
	ties.apply_confirmed(st["boards"], false)
	shown_key = key
	_state_lru.erase(key); _state_lru.append(key)
	return true


func _prepare_boards(data: Array, dir: String) -> void:
	# Both an accepted export and a remembered state need these before the meshes and context are shown.
	sel.set_boards(data)
	appearance.prepare_boards(data, dir)
	forget_siblings()


# ---------------- cuts: holes and added pieces, as FreeCAD reports them ----------------

func _load_cuts(data: Array) -> void:
	body_cuts = {}
	body_fillets = {}
	for b in data:
		var lst := []
		for c in b.get("cuts", []):
			lst.append({"op": c["op"], "kind": c["kind"],
				"lo": Vector3(c["lo"][0], c["lo"][1], c["lo"][2]), "hi": Vector3(c["hi"][0], c["hi"][1], c["hi"][2])})
		body_cuts[b["id"]] = lst
		body_fillets[b["id"]] = b.get("fillets", [])


func cut_at(bid: String, pt: Vector3) -> Dictionary:
	"""The hole (or added piece) of a board under this point: its walls, floor or top."""
	var best := {}
	var best_vol := INF
	for c in body_cuts.get(bid, []):
		var lo: Vector3 = c["lo"] - Vector3.ONE * 0.3
		var hi: Vector3 = c["hi"] + Vector3.ONE * 0.3
		if pt.x >= lo.x and pt.y >= lo.y and pt.z >= lo.z and pt.x <= hi.x and pt.y <= hi.y and pt.z <= hi.z:
			var sz: Vector3 = c["hi"] - c["lo"]
			if sz.x * sz.y * sz.z < best_vol:                # the smallest one wins (a pin hole inside a dado)
				best = c
				best_vol = sz.x * sz.y * sz.z
	return best


static func _box_tris(lo: Vector3, hi: Vector3) -> PackedVector3Array:
	var c := [Vector3(lo.x, lo.y, lo.z), Vector3(hi.x, lo.y, lo.z), Vector3(hi.x, hi.y, lo.z), Vector3(lo.x, hi.y, lo.z),
		Vector3(lo.x, lo.y, hi.z), Vector3(hi.x, lo.y, hi.z), Vector3(hi.x, hi.y, hi.z), Vector3(lo.x, hi.y, hi.z)]
	var out := PackedVector3Array()
	for f in [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]:
		out.append_array([c[f[0]], c[f[1]], c[f[2]], c[f[0]], c[f[2]], c[f[3]]])
	return out


func cut_tris(bid: String, op_id: String) -> PackedVector3Array:
	var out := PackedVector3Array()
	for c in body_cuts.get(bid, []):
		if c["op"] == op_id: out.append_array(_box_tris(c["lo"], c["hi"]))
	return out


func base_of(mi: MeshInstance3D) -> Color:
	var mat = mi.mesh.surface_get_material(0)
	if mat is ShaderMaterial and mat.shader == WOOD: return mat.get_shader_parameter("base_color")
	return mat.albedo_color if mat is StandardMaterial3D else DEFAULT_BASE


# ---------------- drawn profiles (profiles.gd), operation wave (waves.gd) & selection/context (selection_view.gd) ----------------
var profiles: Profiles = Profiles.new(self)
var rects: Dictionary:
	get: return profiles.rects
var loose_lines: Dictionary:
	get: return profiles.loose_lines


static func arc_points(a: Vector3, mid: Vector3, b: Vector3) -> PackedVector3Array:
	return Profiles.arc_points(a, mid, b)


static func polyline_segments(points: PackedVector3Array) -> PackedVector3Array:
	return Profiles.polyline_segments(points)


func lines_on(body: String, normal: Vector3, point: Vector3) -> Array:
	return profiles.lines_on(body, normal, point)


func drawn_region(source: PackedVector3Array, body: String, normal: Vector3, point: Vector3) -> Dictionary:
	return profiles.drawn_region(source, body, normal, point)


func register_rect(op: Dictionary) -> void:
	profiles.register_rect(op)


func circle_geometry(center: Vector3, normal: Vector3, radius: float) -> Dictionary:
	return Profiles.circle_geometry(center, normal, radius)


func polygon_geometry(center: Vector3, normal: Vector3, radius: float, sides: int, toward := Vector3.ZERO) -> Dictionary:
	return Profiles.polygon_geometry(center, normal, radius, sides, toward)


func rebuild_rect_drafts(ops: Array, used: Dictionary) -> void:
	profiles.rebuild_rect_drafts(ops, used)


func forget_op(op: Dictionary, ops: Array, used: Dictionary) -> void:
	if op.type == "guide":
		for i in saved_guides.size():
			if saved_guides[i].id != op.id: continue
			saved_guides.remove_at(i)
			_draw_guides()
			break
	ties.forget_draft(String(op.get("id", "")))
	profiles.forget_op(op, ops, used)


func settle_sync_drafts(ops: Array, used: Dictionary, result: Dictionary) -> void:
	if result.has("drawing_owners"):
		profiles.apply_drawing_edits(ops, used, false, result.drawing_owners)
	profiles.drop_confirmed_drafts(used)   # a rejected draft stays until its red wave is done


var waves: Waves = Waves.new(self)
var op_waves: Dictionary:
	get: return waves.op_waves
var trace_wave: String:
	get: return waves.trace_wave
	set(v): waves.trace_wave = v
var trace_rows: Array[String]:
	get: return waves.trace_rows


func begin_wave(oid: String, origin_m: Vector3, tris: PackedVector3Array, is_new: bool, body) -> void:
	waves.begin_wave(oid, origin_m, tris, is_new, body)


func step_waves(delta: float) -> void:
	waves.step_waves(delta)
	ties.step(delta)


var ties: Ties = Ties.new(self)


var selection_view: SelectionView = SelectionView.new(self)
var plane_node: MeshInstance3D:
	get: return selection_view.plane_node
var _sel_overlay: MeshInstance3D:
	get: return selection_view._sel_overlay
var mat_ghost: StandardMaterial3D:
	get: return selection_view.mat_ghost
var mat_hidden_ghost: StandardMaterial3D:
	get: return selection_view.mat_hidden_ghost


func apply_context() -> void:
	selection_view.apply_context()
	for oid in _draft_bodies:
		for bid in _draft_bodies[oid]:
			if not _draft_bodies[oid][bid].get("remove", false): continue
			for old in m.bodies_root.find_children(bid, "MeshInstance3D", true, false):
				for child in old.get_children():
					if child is StaticBody3D: child.collision_layer = 0


func show_selection() -> void:
	selection_view.show_selection()
	ties.refresh_visibility()


func show_siblings(sib: Array) -> void:
	selection_view.show_siblings(sib)
	ties.refresh_visibility()


func forget_siblings() -> void:
	selection_view.forget_siblings()


# Model history pictures use their own small transparent viewport. Only a camera pose and a deferred request
# cross the tool's commit path. The renderer copies existing meshes, omitting the bench UI and live tools.
signal history_picture_changed(id: String, large: bool)
const HISTORY_PICTURE_LIMIT := 48
const HISTORY_PICTURE_QUEUE := 8
const HISTORY_MESH_LIMIT := 160
const HISTORY_SMALL := Vector2i(96, 56)
const HISTORY_LARGE := Vector2i(256, 144)

var history_source_camera: Camera3D
var history_document
var history_affected: Callable
var history_capture_enabled := true
var history_picture_times := {"enqueue_usec": 0, "requests": 0, "frames": 0, "frame_usec": 0, "max_frame_usec": 0}
var _history_pictures := {}
var _uncaptured_confirmations := {}
var _history_order: Array[String] = []
var _picture_queue := []
var _picture_epoch := -1
var _picture_view: SubViewport
var _picture_camera: Camera3D
var _picture_meshes: Node3D
var _picture_running := false


func capture_history_action(op: Dictionary) -> void:
	if not history_capture_enabled: return
	var tree = history_document.model_history_tree
	_uncaptured_confirmations[tree.current] = tree.nodes[tree.current].op
	if _uncaptured_confirmations.size() > HISTORY_PICTURE_LIMIT:
		_uncaptured_confirmations.erase(_uncaptured_confirmations.keys()[0])
	_request_history_picture(tree.current, op, false)


func capture_history_confirmation(_resp: Dictionary) -> void:
	if _uncaptured_confirmations.is_empty(): return
	var tree = history_document.model_history_tree
	var id: String = tree.current
	var first = _uncaptured_confirmations.get(id)
	for step in tree.path_to(id): _uncaptured_confirmations.erase(step)
	if id == "" or history_document.history_confirmed != id or not is_same(first, tree.nodes[id].op): return
	_request_history_picture(id, tree.nodes[id].op, true)


func history_picture(id: String, large: bool) -> Texture2D:
	if _picture_epoch != history_document.model_history_tree.epoch: return null
	return _history_pictures.get(id, {}).get(large)


func _request_history_picture(id: String, op: Dictionary, large: bool) -> void:
	if not history_capture_enabled: return
	var before := Time.get_ticks_usec()
	var epoch: int = history_document.model_history_tree.epoch
	var action: Dictionary = history_document.model_history_tree.nodes[id].op
	if large and history_picture(id, true) != null: return
	_stage_history_picture.call_deferred({
		"id": id, "op": op, "action": action, "epoch": epoch, "large": large,
		"transform": history_source_camera.global_transform, "fov": history_source_camera.fov,
		"near": history_source_camera.near, "far": history_source_camera.far,
		"view": history_source_camera.get_viewport().get_visible_rect().size,
	})
	history_picture_times.enqueue_usec += Time.get_ticks_usec() - before
	history_picture_times.requests += 1


func _stage_history_picture(job: Dictionary) -> void:
	var tree = history_document.model_history_tree
	if job.epoch != tree.epoch: return
	if _picture_epoch != job.epoch:
		_history_pictures.clear()
		_history_order.clear()
		_picture_queue.clear()
		_picture_epoch = job.epoch
	if not _matches_picture(job): return
	if not job.large and _history_pictures.has(job.id):
		# A typed amendment of this action needs new pictures of the amended geometry.
		_history_pictures.erase(job.id)
		_history_order.erase(job.id)
		history_picture_changed.emit(job.id, true)
	if job.id != tree.current or job.large and job.id != history_document.history_confirmed: return
	if job.large and history_picture(job.id, true) != null: return
	var draft: Node3D = drafts.get(job.op.id, drafts.get("line:" + job.op.id))
	var affected: Array = [] if job.large else history_affected.call(job.op)
	var guide := str(job.op.type) == "guide"
	if not job.large and affected.is_empty() and not is_instance_valid(draft) and not guide: return
	var pieces := []
	for board in bodies_root.get_children():
		if pieces.size() >= HISTORY_MESH_LIMIT: break
		if board is MeshInstance3D and board.visible:
			_history_mesh_parts(board, String(board.name) in affected, pieces, not job.large)
	if job.large:
		for draw_id in drafts:
			if pieces.size() >= HISTORY_MESH_LIMIT: break
			var drawing_id := String(draw_id).trim_prefix("line:")
			if history_document.confirmed_ids.has(drawing_id) and profiles.drawing_owner(drawing_id) != null:
				_history_mesh_parts(drafts[draw_id], false, pieces, true)
	elif is_instance_valid(draft) and pieces.size() < HISTORY_MESH_LIMIT:
		_history_mesh_parts(draft, true, pieces)
	if is_instance_valid(saved_guide_lines) and (guide or job.large):
		_history_mesh_parts(saved_guide_lines, false, pieces)
	if guide and job.op.get("point", []).size() == 3:
		var point: Array = job.op.point
		job["focus"] = Geo.m2g(Vector3(point[0], point[1], point[2]))
	if pieces.is_empty() or pieces.size() >= HISTORY_MESH_LIMIT: return
	job.pieces = pieces
	if _picture_queue.size() >= HISTORY_PICTURE_QUEUE: _picture_queue.pop_front()
	_picture_queue.append(job)
	if not _picture_running: _render_history_pictures()


func _matches_picture(job: Dictionary) -> bool:
	var tree = history_document.model_history_tree
	return job.epoch == tree.epoch and tree.nodes.has(job.id) \
		and is_same(tree.nodes[job.id].op, job.action) and not tree.nodes[job.id].get("failed", false)


func _history_mesh_parts(node: Node3D, focus: bool, pieces: Array, use_override := false) -> void:
	if node is MeshInstance3D and node.mesh != null:
		pieces.append({"mesh": node.mesh, "transform": node.global_transform,
			"material": node.material_override if use_override else null, "focus": focus})
	for child in node.get_children():
		if pieces.size() >= HISTORY_MESH_LIMIT: break
		if (child is MeshInstance3D or child is Node3D and child.get_class() == "Node3D") and child.visible:
			_history_mesh_parts(child, focus, pieces, use_override)


func _make_picture_view() -> void:
	_picture_view = SubViewport.new()
	_picture_view.name = "ModelHistoryPictureViewport"
	_picture_view.own_world_3d = true
	_picture_view.transparent_bg = true
	_picture_view.gui_disable_input = true
	_picture_view.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(_picture_view)
	_picture_camera = Camera3D.new()
	var environment := Environment.new()
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color.WHITE
	environment.ambient_light_energy = 0.55
	_picture_camera.environment = environment
	_picture_view.add_child(_picture_camera)
	var light := DirectionalLight3D.new()
	light.rotation_degrees = Vector3(-55, -35, 0)
	light.light_energy = 0.7
	_picture_view.add_child(light)
	_picture_meshes = Node3D.new()
	_picture_view.add_child(_picture_meshes)


func _render_history_pictures() -> void:
	_picture_running = true
	if _picture_view == null: _make_picture_view()
	while not _picture_queue.is_empty():
		var job: Dictionary = _picture_queue.pop_front()
		if not _matches_picture(job): continue
		var before := Time.get_ticks_usec()
		var scale_to_fit := minf(HISTORY_LARGE.x / job.view.x, HISTORY_LARGE.y / job.view.y)
		var dimensions := Vector2i(Vector2(job.view * scale_to_fit).round()).max(Vector2i(2, 2))
		_picture_view.size = dimensions
		_picture_camera.global_transform = job.transform
		_picture_camera.set_perspective(job.fov, job.near, job.far)
		var crop := Rect2i(Vector2i.ZERO, dimensions)
		if not job.large:
			crop = _history_crop(job, dimensions)
			if crop.size.x < 2 or crop.size.y < 2: continue
		for part in job.pieces:
			var copy := MeshInstance3D.new()
			copy.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			copy.mesh = part.mesh
			copy.material_override = part.material
			_picture_meshes.add_child(copy)
			copy.global_transform = part.transform
		_picture_view.render_target_update_mode = SubViewport.UPDATE_ONCE
		var setup := Time.get_ticks_usec() - before
		await RenderingServer.frame_post_draw
		before = Time.get_ticks_usec()
		if _matches_picture(job):
			var raw := _picture_view.get_texture().get_image()
			if raw != null and not raw.is_empty():
				var region := raw.get_used_rect() if job.large else crop
				if job.large and region.has_area():
					region = region.grow(6).intersection(crop)
				if region.has_area():
					var image := raw.get_region(region)
					if not job.large: _fit_history_image(image)
					_store_history_picture(job.id, job.large, ImageTexture.create_from_image(image))
		for child in _picture_meshes.get_children(): child.free()
		var elapsed := setup + Time.get_ticks_usec() - before
		history_picture_times.frames += 1
		history_picture_times.frame_usec += elapsed
		history_picture_times.max_frame_usec = maxi(history_picture_times.max_frame_usec, elapsed)
		if not _picture_queue.is_empty(): await get_tree().process_frame
	_picture_running = false


func _history_crop(job: Dictionary, dimensions: Vector2i) -> Rect2i:
	var lo := Vector2(INF, INF)
	var hi := Vector2(-INF, -INF)
	if job.has("focus") and not _picture_camera.is_position_behind(job.focus):
		lo = _picture_camera.unproject_position(job.focus)
		hi = lo
	for part in job.pieces:
		if not part.focus: continue
		var bounds: AABB = part.mesh.get_aabb()
		for i in 8:
			var point: Vector3 = part.transform * bounds.get_endpoint(i)
			if _picture_camera.is_position_behind(point): continue
			var screen := _picture_camera.unproject_position(point)
			lo = lo.min(screen)
			hi = hi.max(screen)
	if not lo.is_finite(): return Rect2i()
	var view := Rect2(Vector2.ZERO, Vector2(dimensions))
	var focus := Rect2(lo, hi - lo)
	if not view.grow(1.0).intersects(focus.grow(1.0)): return Rect2i()
	var span := (focus.size * 1.34).max(Vector2(dimensions) * 0.25)
	var aspect := float(HISTORY_SMALL.x) / HISTORY_SMALL.y
	span = Vector2(maxf(span.x, span.y * aspect), maxf(span.y, span.x / aspect)).min(Vector2(dimensions))
	var origin := (focus.get_center() - span * 0.5).clamp(Vector2.ZERO, Vector2(dimensions) - span)
	return Rect2i(Vector2i(origin), Vector2i(span))


func _fit_history_image(image: Image) -> void:
	var scale_to_fit := minf(float(HISTORY_SMALL.x) / image.get_width(), float(HISTORY_SMALL.y) / image.get_height())
	var size := Vector2i((Vector2(image.get_size()) * scale_to_fit).round()).max(Vector2i.ONE)
	image.resize(size.x, size.y, Image.INTERPOLATE_BILINEAR)


func _store_history_picture(id: String, large: bool, texture: Texture2D) -> void:
	if not _history_pictures.has(id):
		_history_pictures[id] = {}
		_history_order.append(id)
	_history_pictures[id][large] = texture
	while _history_order.size() > HISTORY_PICTURE_LIMIT:
		var evicted: String = _history_order.pop_front()
		_history_pictures.erase(evicted)
		history_picture_changed.emit(evicted, true)
	history_picture_changed.emit(id, large)

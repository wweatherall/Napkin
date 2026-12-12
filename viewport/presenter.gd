extends Node
## Geometry presentation (A33b, T41), `m.pres`: what the model looks like on screen.
## It owns each board's triangles, corners, edges and cuts (what picking and snapping read), the drafts, and
## holds `board_view` (board_view.gd: the confirmed boards, the remembered states, and applying FreeCAD's answer), `profiles` (profiles.gd, drawn rectangles, circles, polygons, lines and arcs), `waves` (waves.gd,
## confirmation waves) and `selection_view` (selection_view.gd, selection/context/sibling highlights drawn from what
## selection.gd says). main.gd routes the document's signals here. The presenter builds the
## meshes, line strips and pick collisions, using the window's materials.
##
## Also owns DEFAULT_BASE/SNAP_COLORS/AXIS_COLORS, unit_tris, selection_box / clear_selection_box,
## tri_mesh/line_mesh/lines/add_collision/show_marker, face_highlight, draw_guides/clear_guides, mirror_preview,
## present_draft, draft_tests (DraftTestRecorder, test mode only), stock_frames, and `ghosts` (T312: a stepped-back board's finished
## shape, `show_ghosts`).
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
const HistoryPictures := preload("res://history_pictures.gd")
const Guides := preload("res://guides.gd")
const Ties := preload("res://ties.gd")
const Grid := preload("res://grid.gd")
const Cuts := preload("res://cuts.gd")
const Ghosts := preload("res://ghosts.gd")
const Drafts := preload("res://drafts.gd")
const BoardView := preload("res://board_view.gd")
static var _Inference = load("res://inference.gd")   # load, not preload: inference.gd preloads this file
const LINE_SHADER := preload("res://line.gdshader")
const LINE_PX := 1.5
const CIRCLE_SEGMENTS := Profiles.CIRCLE_SEGMENTS
const WOOD := preload("res://wood.gdshader")
# Rendering constants (T88: moved from main.gd, which keeps the old names)
const DEFAULT_BASE := Color(0.82, 0.80, 0.76)   # a board's colour before FreeCAD says (tools start waves with it)
const GUIDE_COLOR := Color(0.4, 0.4, 0.4)
const SNAP_MARKER_PX := 10.0
const SNAP_MARKER_BASE_SIZE := 0.012
const SNAP_COLORS := {"endpoint": Color(0.1, 0.65, 0.1), "midpoint": Color(0.1, 0.7, 0.8), "on edge": Color(0.85, 0.15, 0.15),
	"on guide": GUIDE_COLOR, "guide crossing": Color(0.1, 0.65, 0.1), "centre": Color(0.1, 0.7, 0.8),
					  "on face": Color(0.2, 0.35, 0.95), "back face": Color(0.2, 0.35, 0.95), "face behind": Color(0.2, 0.35, 0.95)}
const AXIS_COLORS := [Color(0.85, 0.15, 0.15, 0.16), Color(0.15, 0.65, 0.2, 0.16), Color(0.2, 0.35, 0.95, 0.16)]
const DASH_PT := 8.0     # dashed lines (construction guides, dashed previews): dash and gap measured on
const GAP_PT := 12.0     # screen, so they read as dashed at any zoom (William, 2026-12-06)
const AXIS_EXTENT := Grid.AXIS_EXTENT   # H487: the grid and axes live in grid.gd; these names stay for readers
const AXIS_LINE_COLORS := Grid.AXIS_LINE_COLORS
const AXIS_LINE_PX := Grid.AXIS_LINE_PX
const GRID_MIN_PX := Grid.GRID_MIN_PX
const GRID_FADE_RANGE := Grid.GRID_FADE_RANGE

var _dash_zoom := 0.0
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
var cuts := Cuts.new()              # H488: cuts.gd holds body_cuts and body_fillets (below, forwarded)
var ghost_layer := Ghosts.new(self) # H488: ghosts.gd holds the later-step ghosts (below, forwarded)
var body_cuts: Dictionary:
	get: return cuts.body_cuts
	set(v): cuts.body_cuts = v
var body_fillets: Dictionary:
	get: return cuts.body_fillets
	set(v): cuts.body_fillets = v
var ghosts: Dictionary:
	get: return ghost_layer.ghosts
var draft_layer := Drafts.new(self) # H489: drafts.gd holds the drafts and their bodies (below, forwarded)
var drafts: Dictionary:
	get: return draft_layer.drafts
var draft_tests:
	get: return draft_layer.draft_tests
var _draft_bodies: Dictionary:   # tests/quick/rotate.gd reads it
	get: return draft_layer.bodies
var stock_frames := {}              # body id -> confirmed rectangular stock frame (plane fits, I40)


var _selection_box: Panel
var _face: MeshInstance3D


var marker_snap := ""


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


# ---------------- drafts live in drafts.gd (H489); these forward to it (P7 retires them) ----------------

func draw_prediction(op: Dictionary, prediction: Dictionary) -> void: draft_layer.draw_prediction(op, prediction)
func restore_predictions(steps: Array, state_key: String, prefix_key: String) -> void: draft_layer.restore_predictions(steps, state_key, prefix_key)
func present_draft(op: Dictionary, pieces: Array, wave: Dictionary) -> void: draft_layer.present_draft(op, pieces, wave)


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


## The grid snap follows the lines you can see (H439); presenter.gd keeps the inference.gd load (an unused static
## here makes Godot report leaked resources when the script is checked alone).
func show_grid_step(step: float) -> void: _Inference.show_grid_step(step)


## The dashed lines' fractal zoom phase (grid.gd's update_zoom calls this with the camera distance).
func set_dash_zoom(dist: float) -> void:
	_dash_zoom = log(maxf(dist, 0.01)) / log(4.0)
	for key in _line_mats:
		var mat: ShaderMaterial = _line_mats[key]
		var dp: Variant = mat.get_shader_parameter("dash_px")
		if dp != null and float(dp) > 0.0:
			mat.set_shader_parameter("dash_zoom", _dash_zoom)


func _process(_delta: float) -> void:
	if is_instance_valid(m):
		var marker: Variant = m.get("marker")
		if is_instance_valid(marker) and marker.visible:
			_update_marker_scale()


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
	history_pictures.reset()
	ties.reset()
	for oid in waves.op_waves.keys(): waves.end_wave(oid)
	for k in drafts: drafts[k].queue_free()
	drafts.clear(); rects.clear(); loose_lines.clear()
	profiles.reset_drawing_edits()
	rebuild_guides([])
	for c in m.bodies_root.get_children(): m.bodies_root.remove_child(c)
	board_view.reset()
	draft_layer.bodies.clear()
	body_tris = {}; body_verts = {}; body_edges = {}; body_cuts = {}; body_fillets = {}; stock_frames = {}
	for name in ghosts: ghosts[name].queue_free()
	ghosts.clear()


# ---------------- confirmed boards and remembered states live in board_view.gd (H490); these forward to it (P7 retires them) ----------------

const M2G_BASIS := BoardView.M2G_BASIS
const STATE_CACHE_MAX := BoardView.STATE_CACHE_MAX
var board_view := BoardView.new(self)
var _states: Dictionary:         # the quick tests clear these two
	get: return board_view._states
var _state_lru: Array:
	get: return board_view._state_lru
var shown_key: String:
	get: return board_view.shown_key
var predicted_undo: bool:
	get: return board_view.predicted_undo
	set(v): board_view.predicted_undo = v

func apply_sync(result: Dictionary, rejections: Rejections, status: Status) -> String: return board_view.apply_sync(result, rejections, status)
func apply_reload(resp: Dictionary) -> void: board_view.apply_reload(resp)
func check_confirmed_drafts(statuses: Array, data: Array) -> void: board_view.check_confirmed_drafts(statuses, data)
func show_answer(answer: Dictionary) -> void: board_view.show_answer(answer)
func show_state(key: String) -> bool: return board_view.show_state(key)
func reconcile() -> void: board_view.reconcile()
func on_op_removed(op: Dictionary) -> void: board_view.on_op_removed(op)
func on_removed() -> void: board_view.on_removed()
func on_history_selected(redone: bool) -> void: board_view.on_history_selected(redone)
func rebuild_history_drawings() -> void: board_view.rebuild_history_drawings()


# ---------------- cuts and ghosts live in cuts.gd and ghosts.gd (H488); these forward to them (P7 retires them) ----------------

func cut_at(bid: String, pt: Vector3) -> Dictionary: return cuts.cut_at(bid, pt)
static func _box_tris(lo: Vector3, hi: Vector3) -> PackedVector3Array: return Cuts.box_tris(lo, hi)
func cut_tris(bid: String, op_id: String) -> PackedVector3Array: return cuts.cut_tris(bid, op_id)
func show_ghosts(dir: String, data: Array) -> void: ghost_layer.show_ghosts(dir, data)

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
	if op.type == "guide": guide_layer.forget_saved(op.id)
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
var guide_layer := Guides.new()   # H486: drag guide, dashed preview, saved guides, a child node
var grid := Grid.new()   # H487: the grid, axes, zoom and axis gaps, a child node
var history_pictures := HistoryPictures.new()   # H485: the Model history pictures, a child node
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
	for oid in draft_layer.bodies:
		for bid in draft_layer.bodies[oid]:
			if not draft_layer.bodies[oid][bid].get("remove", false): continue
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


func _init() -> void:
	history_pictures.name = "HistoryPictures"
	history_pictures.pres = self
	add_child(history_pictures)
	grid.name = "GridLayer"
	grid.pres = self
	add_child(grid)
	guide_layer.name = "Guides"
	guide_layer.pres = self
	add_child(guide_layer)


# Model history pictures live in history_pictures.gd (H485); these forward to it (P7 retires them).
func capture_history_action(op: Dictionary) -> void: history_pictures.capture_history_action(op)
func capture_history_confirmation(resp: Dictionary) -> void: history_pictures.capture_history_confirmation(resp)
func history_picture(id: String, large: bool) -> Texture2D: return history_pictures.history_picture(id, large)


# Guides live in guides.gd (H486); these forward to it (P7 retires them).
var guides: MeshInstance3D:
	get: return guide_layer.guides
var dashed_lines: MeshInstance3D:
	get: return guide_layer.dashed_lines
var saved_guide_lines: MeshInstance3D:
	get: return guide_layer.saved_guide_lines
var saved_guides: Array[Dictionary]:
	get: return guide_layer.saved_guides
func draw_guides(ref: Vector3, axis: int, plane_axis: int) -> void: guide_layer.draw_guides(ref, axis, plane_axis)
func clear_guides() -> void: guide_layer.clear_guides()
func draw_dashed(segments: PackedVector3Array, color: Color) -> void: guide_layer.draw_dashed(segments, color)
func preview_guide(start: Vector3, point: Vector3, direction: Vector3) -> void: guide_layer.preview_guide(start, point, direction)
func clear_dashed() -> void: guide_layer.clear_dashed()
func rebuild_guides(ops: Array, from_journal := false) -> void: guide_layer.rebuild_guides(ops, from_journal)


# The grid and axes live in grid.gd (H487); these forward to it (P7 retires them).
var grid_min_px: float:
	get: return grid.grid_min_px
	set(v): grid.grid_min_px = v
var grid_fade_range: float:
	get: return grid.grid_fade_range
	set(v): grid.grid_fade_range = v
func build_grid_and_axes(parent: Node3D) -> ShaderMaterial: return grid.build_grid_and_axes(parent)
func update_zoom(dist: float, vp_h: float, fov_deg: float, unit_spec: String = "") -> void: grid.update_zoom(dist, vp_h, fov_deg, unit_spec)

extends Node
## Composes the viewport's drawing owners (A33b, T41) and coordinates work shared between them.
## Provides the render and picking helpers, and draws the face and mirror previews, snap marker and selection box.

const Palette := preload("res://palette.gd")
const Geo := preload("res://tool_geometry.gd")
const MismatchLog := preload("res://mismatch_log.gd")
const Profiles := preload("res://profiles.gd")
const Waves := preload("res://waves.gd")
const Appearance := preload("res://appearance.gd")
const Document := preload("res://document.gd")
const SelectionView := preload("res://selection_view.gd")
const HistoryPictures := preload("res://history_pictures.gd")
const Guides := preload("res://guides.gd")
const Ties := preload("res://ties.gd")
const Grid := preload("res://grid.gd")
const Cuts := preload("res://cuts.gd")
const CentreLines := preload("res://centre_lines.gd")
const InWood := preload("res://in_wood.gd")
const Ghosts := preload("res://ghosts.gd")
const Drafts := preload("res://drafts.gd")
const BoardView := preload("res://board_view.gd")
const Light := preload("res://light.gd")
# Keep the runtime load so Godot releases the drawing scripts after standalone parse checks.
static var _Inference = load("res://inference.gd")
const LINE_SHADER := preload("res://line.gdshader")
const Outline := preload("res://outline.gd")
# What a surface `line_mesh` made (without rims) is stored as: adding it to another mesh takes the same (H879).
const LINE_FORMAT := Mesh.ARRAY_CUSTOM_RGB_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT
const LINE_PX := 1.5  # tunable: Width of board edges, outlines and previews, in points (doubled on a Retina screen). (W12)
# Board edges thin with distance (H623): (floor, near m, far m). Full width within near m of the camera, floor times it
# beyond far m. Floor 1 turns it off. Grid and axes don't taper (they don't pass it).
const EDGE_TAPER := Vector3(0.5, 1.0, 6.0)  # tunable: Board edges' width at far distance, as a fraction of full width; near and far in metres from the camera (T395)
const WOOD := preload("res://wood.gdshader")
const BOARD := preload("res://board.gdshader")
# Rendering constants (T88: moved from main.gd, which keeps the old names)
const DEFAULT_BASE := Color(0.82, 0.80, 0.76)   # a board's colour before FreeCAD says (tools start waves with it)
const SNAP_MARKER_PX := 10.0  # tunable: Screen-pixel diameter of the snap marker dot/box at all zoom levels (G03,I85)
const SNAP_MARKER_BASE_SIZE := 0.012
const GUIDE_STEP_MM := 4.0    # H525: the finest guide dash period; each level doubles it
const GUIDE_MIN_PX := 8.0     # a level's gaps show once its period is this wide on screen, fully by 2.5 times it (William 2026-12-13 221459)
const GUIDE_GAP_FRAC := 0.4   # gap width as a fraction of the level's period
const DASH_PT := 8.0     # dashed lines (construction guides, dashed previews): dash and gap measured on
const GAP_PT := 12.0     # screen, so they read as dashed at any zoom (William, 2026-12-06)

var _dash_zoom := 0.0
var _guide_steps := PackedFloat32Array()   # H525: the guide dashes' levels (model mm) and how far each has faded in
var _guide_fades := PackedFloat32Array()
var m                               # main.gd
var sel                             # selection.gd: what to highlight, grey out and hide
var frames               # frame_meter.gd: what the surface grid costs a frame (H803)
var appearance: Appearance
var document: Document
var bodies_root: Node3D
var drafts_root: Node3D
var profile_material: Material
var face_material: Material          # the face a gesture offers or is locked to (face_highlight)
var mismatch_log: MismatchLog       # supplied by Main for a live document

var cuts := Cuts.new()
var centre_lines := CentreLines.new()
var in_wood := InWood.new(self)
var ghost_layer := Ghosts.new(self)
var draft_layer := Drafts.new(self)
var board_view := BoardView.new(self)
var profiles: Profiles = Profiles.new(self)
var waves: Waves = Waves.new(self)
var light := Light.new()
var ties: Ties = Ties.new(self)
var selection_view: SelectionView = SelectionView.new(self)
var guide_layer := Guides.new()
var grid := Grid.new()
var history_pictures := HistoryPictures.new()

var body_tris := {}                 # body id -> PackedVector3Array (model mm, 3 per tri)
var body_verts := {}                # body id -> PackedVector3Array (unique corners)
var body_edges := {}                # body id -> feature edge segments (model mm)
var body_runs := {}                 # body id -> {tris, edges, faces, edge_runs}: FreeCAD's faces and edges (T282)
var scale_facts := {}               # body id -> how a board that isn't a plain rectangle scales (H858)
var stock_frames := {}              # body id -> confirmed rectangular stock frame (plane fits, I40)


var _selection_box: Panel
var _face: MeshInstance3D


var marker_snap := ""

# T378: boards a gesture has faded to show what lies behind them. Display state only: no op, no undo step.
const REVEAL_ALPHA := 0.22  # tunable: how much of a board stays seen while a gesture shows what's behind it (T378)
const FADED_LAYER := 8      # a faded board's physics layer: picks (layers 1 and 2) pass through it, reveal still finds it
const REVEAL_HITS := 8      # at most this many surfaces along one line or in front of one point
var _revealed := {}         # mesh instance id -> {"node", "faded" (its material), "bodies": {a drawing's StaticBody3D: layer}}
var _faint_body := ""        # the board whose drawing is open, shown faintly (set_faint)
var _faint_copies: Array = []
var _faint: StandardMaterial3D
var _reveal_args := []      # [points, lines, keep, facing] of the live reveal, run again when the camera moves
var _reveal_camera := Transform3D()



func mesh_runs(bid: String) -> Array:
	"""[face runs, edge runs] of the board's confirmed mesh (T282): how many triangles each FreeCAD face has, and how
	many segments each FreeCAD edge has, in the order of body_tris and body_edges. Empty arrays while a draft (or an
	older worker's file) is what's on screen: the shapes then come from the mesh alone."""
	var runs: Dictionary = body_runs.get(bid, {})
	if runs.is_empty() or runs.tris != body_tris.get(bid) or runs.edges != body_edges.get(bid):
		return [PackedInt32Array(), PackedInt32Array()]
	return [runs.faces, runs.edge_runs]


var region_builds := 0              # how many FaceRegions were made, for the tests
var _regions := {}                  # mesh file, whose name is a hash of its contents -> FaceRegions
var _draft_regions := {}            # body id -> {tris, edges, regions}: what a live draft shows, which has no file


func face_regions(bid: String) -> SelectionView.FaceRegions:
	"""The one place a board's faces are kept (H810). A confirmed board's stay as long as board_view keeps its mesh, so
	a repaint, an undo or coming back to it builds nothing; a draft's until its triangles change or it goes."""
	var tris: PackedVector3Array = body_tris.get(bid, PackedVector3Array())
	var edges: PackedVector3Array = body_edges.get(bid, PackedVector3Array())
	var board: Dictionary = body_runs.get(bid, {})
	if board.get("mesh", "") != "" and board.tris == tris and board.edges == edges:
		if not _regions.has(board.mesh):
			_regions[board.mesh] = SelectionView.FaceRegions.new(tris, edges, board.faces, board.edge_runs)
			region_builds += 1
		return _regions[board.mesh]
	var kept: Dictionary = _draft_regions.get(bid, {})
	if kept.is_empty() or kept.tris != tris or kept.edges != edges:
		kept = {"tris": tris, "edges": edges, "regions": SelectionView.FaceRegions.new(tris, edges)}
		_draft_regions[bid] = kept
		region_builds += 1
	return kept.regions


func free_regions(meshes: Dictionary) -> void:
	"""Keep only the faces of these mesh files."""
	for mesh in _regions.keys():
		if not meshes.has(mesh): _regions.erase(mesh)


func free_draft_regions(drafted: Dictionary) -> void:
	"""Keep only the faces of these boards' drafts."""
	for bid in _draft_regions.keys():
		if not drafted.has(bid): _draft_regions.erase(bid)


static func snap_color(kind: String) -> Color:
	match kind:
		"endpoint", "guide crossing", "intersection": return Palette.SNAP_ENDPOINT
		"midpoint", "centre", "top", "bottom": return Palette.SNAP_MIDPOINT
		"on edge": return Palette.SNAP_EDGE
		"on guide": return Palette.GUIDE
		"on face", "back face", "face behind": return Palette.SNAP_FACE
	return Palette.SNAP_FALLBACK


static func axis_plane_color(axis: int) -> Color:
	match axis:
		0: return Palette.AXIS_PLANE_X
		1: return Palette.AXIS_PLANE_Y
		2: return Palette.AXIS_PLANE_Z
	return Palette.MIRROR_PLANE_CUSTOM


func apply_palette() -> void:
	"""Refresh live palette colours on cached overlays, grid, guides, ties, drafts, ghosts and profiles (H728)."""
	if grid != null and grid.has_method("apply_palette"):
		grid.apply_palette()
	if selection_view != null and selection_view.has_method("apply_palette"):
		selection_view.apply_palette()
	if board_view != null and board_view.has_method("apply_palette"):
		board_view.apply_palette()
	if guide_layer != null and guide_layer.has_method("apply_palette"):
		guide_layer.apply_palette()
	if ties != null and ties.has_method("apply_palette"):
		ties.apply_palette()
	if draft_layer != null and draft_layer.has_method("apply_palette"):
		draft_layer.apply_palette()
	if ghost_layer != null and ghost_layer.has_method("apply_palette"):
		ghost_layer.apply_palette()
	if profiles != null and profiles.has_method("apply_palette"):
		profiles.apply_palette()


func mirror_preview(tris: PackedVector3Array, corners: PackedVector3Array, axis := -1) -> void:
	var edge_color := Palette.MIRROR_EDGE_CUSTOM
	if axis >= 0:
		edge_color = axis_plane_color(axis)
		edge_color.a = 1.0
		edge_color = edge_color.darkened(0.2)
	var mesh := tri_mesh(tris, m.mat_draft)
	if corners.size() >= 4:
		var plane := m.mat_plane.duplicate() as StandardMaterial3D
		plane.albedo_color = axis_plane_color(axis) if axis >= 0 else Palette.MIRROR_PLANE_CUSTOM
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		for i in [0, 1, 2, 0, 2, 3]: st.add_vertex(Geo.m2g(corners[i]))
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, st.commit_to_arrays())
		mesh.surface_set_material(1, plane)
	m.overlay.mesh = mesh
	var segments := Geo.feature_edges(tris)
	if corners.size() >= 4:
		for i in 4:
			segments.append(corners[i])
			segments.append(corners[(i + 1) % 4])
	m.overlay_lines.mesh = line_mesh(segments, edge_color)


func face_highlight(tris: PackedVector3Array) -> void:
	if not is_instance_valid(_face):
		_face = MeshInstance3D.new()
		add_child(_face)
	_face.mesh = null if tris.is_empty() else tri_mesh(tris, face_material)


func clear_face_highlight() -> void:
	if is_instance_valid(_face): _face.mesh = null


var _line_mats := {}          # [color, width, bias, dashed, model_dashed, taper] -> ShaderMaterial, shared


func _line_mat(color: Color, width_pt: float, bias: float, dashed := false, model_dashed := false, taper := false) -> ShaderMaterial:
	var key := [color, width_pt, bias, dashed, model_dashed, taper]
	if not _line_mats.has(key):
		var material := ShaderMaterial.new()
		material.shader = LINE_SHADER
		material.set_shader_parameter("color", color)
		material.set_shader_parameter("width_px", width_pt * m.line_scale)
		material.set_shader_parameter("bias", bias)
		if taper:
			material.set_shader_parameter("taper", EDGE_TAPER)
		if dashed:
			material.set_shader_parameter("dash_px", DASH_PT * m.line_scale)
			material.set_shader_parameter("gap_px", GAP_PT * m.line_scale)
			material.set_shader_parameter("dash_zoom", _dash_zoom)
		if model_dashed:
			material.set_shader_parameter("gap_frac", GUIDE_GAP_FRAC)
			material.set_shader_parameter("gap_use_fades", true)
			_set_guide_gaps(material)
		_line_mats[key] = material
	return _line_mats[key]


## Line segments (pairs of model-space points) as anti-aliased strips a fixed width on screen (line.gdshader).
func lines(segs_m: PackedVector3Array, color: Color, width_pt := LINE_PX, bias := -1.0, dashed := false, taper := false) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.extra_cull_margin = 0.05      # the strip is a little wider than its segment on screen
	if segs_m.size() >= 2: mi.mesh = line_mesh(segs_m, color, width_pt, bias, dashed, false, taper)
	return mi


const OUTLINE_NOW := 500         # triangles: a mesh this small has its rim edges found at once (2 ms)

func board_lines(segs_m: PackedVector3Array, color: Color, taper: bool, surface: Array, face_runs := PackedInt32Array()) -> MeshInstance3D:
	"""A board's edges, and its outline where it is round (outline.gd). `surface`: its mesh arrays. A ball's 8,000
	triangles take 30 ms to look through, so a big mesh's outline is found off the main thread and joins its edges a
	moment later (G01); a board gone by then is left alone."""
	var mi := lines(segs_m, color, LINE_PX, -1.0, false, taper)
	if surface.is_empty(): return mi
	var verts: PackedVector3Array = surface[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = surface[Mesh.ARRAY_NORMAL]
	if verts.size() / 3 <= OUTLINE_NOW:
		_join_outline(mi, segs_m, color, taper, Outline.rims(verts, normals, face_runs, segs_m))
		return mi
	var found := []                 # the task leaves its answer here
	var task := WorkerThreadPool.add_task(func() -> void: found.append(Outline.rims(verts, normals, face_runs, segs_m)))
	_outline_tasks.append({"task": task, "found": found, "node": mi.get_instance_id(), "segs": segs_m, "color": color, "taper": taper})
	return mi

var _outline_tasks: Array[Dictionary] = []

func _join_outline(edges: MeshInstance3D, segs_m: PackedVector3Array, color: Color, taper: bool, rims: Dictionary) -> void:
	if not rims.is_empty(): edges.mesh = line_mesh(segs_m, color, LINE_PX, -1.0, false, false, taper, rims)

func _join_outlines() -> void:
	for t in _outline_tasks.duplicate():
		if not WorkerThreadPool.is_task_completed(t.task): continue
		WorkerThreadPool.wait_for_task_completion(t.task)
		_outline_tasks.erase(t)
		var edges := instance_from_id(t.node) as MeshInstance3D
		if edges != null: _join_outline(edges, t.segs, t.color, t.taper, t.found[0])

func _exit_tree() -> void:
	# The pool keeps a task until it's collected, and one left when the scripts are gone crashes the app as it quits.
	for t in _outline_tasks: WorkerThreadPool.wait_for_task_completion(t.task)
	_outline_tasks.clear()


## `rims`: a round board's edges that show only where its surface turns away from you.
func line_mesh(segs_m: PackedVector3Array, color: Color, width_pt := LINE_PX, bias := -1.0, dashed := false,
		model_dashed := false, taper := false, rims := {}) -> ArrayMesh:
	var a := PackedVector3Array(); var b := PackedVector3Array()
	var drawn := segs_m.size() / 2
	a.resize(drawn); b.resize(drawn)
	for i in drawn:
		a[i] = Geo.m2g(segs_m[2 * i]); b[i] = Geo.m2g(segs_m[2 * i + 1])
	if not rims.is_empty(): a.append_array(rims.a); b.append_array(rims.b)
	# Each segment's four corners sit n apart (end A's two sides, then end B's), so whole arrays are joined at once.
	var n := a.size()
	var idx := PackedInt32Array(); idx.resize(n * 6)
	for i in n:
		var t := 6 * i
		idx[t] = i; idx[t + 1] = i + n; idx[t + 2] = i + 2 * n; idx[t + 3] = i + n; idx[t + 4] = i + 3 * n; idx[t + 5] = i + 2 * n
	var uvs := PackedVector2Array()
	for corner in [Vector2(0, -1), Vector2(0, 1), Vector2(1, -1), Vector2(1, 1)]:
		var side := PackedVector2Array(); side.resize(n); side.fill(corner)
		uvs.append_array(side)
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = a + a + b + b
	arr[Mesh.ARRAY_CUSTOM0] = (b + b + a + a).to_byte_array().to_float32_array()
	arr[Mesh.ARRAY_TEX_UV] = uvs
	arr[Mesh.ARRAY_INDEX] = idx
	var format := LINE_FORMAT
	if not rims.is_empty():
		var always := PackedVector3Array(); always.resize(drawn)       # no facets: an edge of its own, always drawn
		var na: PackedVector3Array = always + rims.na; var nb: PackedVector3Array = always + rims.nb
		arr[Mesh.ARRAY_CUSTOM1] = (na + na + na + na).to_byte_array().to_float32_array()
		arr[Mesh.ARRAY_CUSTOM2] = (nb + nb + nb + nb).to_byte_array().to_float32_array()
		format |= Mesh.ARRAY_CUSTOM_RGB_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT | Mesh.ARRAY_CUSTOM_RGB_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM2_SHIFT
	# From afar the engine draws this shorter list instead, without the rims of faces too small to see (outline.gd).
	var lods := {}
	if not rims.is_empty() and drawn + int(rims.far) < n: lods[float(rims.small)] = idx.slice(0, maxi(1, drawn + int(rims.far)) * 6)
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr, [], lods, format)
	mesh.surface_set_material(0, _line_mat(color, width_pt, m.overlay_bias if bias < 0.0 else bias, dashed, model_dashed, taper))
	return mesh


static var _xray: Shader


static func through(mesh: ArrayMesh) -> ArrayMesh:
	"""A line mesh drawn over whatever is in front of it: the line shader with its depth test off."""
	var drawn: ShaderMaterial = mesh.surface_get_material(0)
	if _xray == null:
		_xray = Shader.new()
		_xray.code = drawn.shader.code.replace("depth_draw_never,", "depth_draw_never, depth_test_disabled,")
	var xray := ShaderMaterial.new()
	xray.shader = _xray
	for name in ["color", "width_px", "bias"]: xray.set_shader_parameter(name, drawn.get_shader_parameter(name))
	xray.render_priority = Material.RENDER_PRIORITY_MAX
	mesh.surface_set_material(0, xray)
	return mesh


func tri_mesh(tris_m: PackedVector3Array, mat: Material, oriented := false, lit := 0, marks := PackedVector2Array()) -> ArrayMesh:
	"""Triangles as a mesh. For overlay.gdshader's light (T578): the first `lit` corners are lit already (black), and
	`marks` gives each corner of a pull its height and strength (Geo.prism_marks)."""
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
	var marked := not marks.is_empty()
	if marked: marks = marks.duplicate()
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
			if marked:
				var u := marks[k + 1]; marks[k + 1] = marks[k + 2]; marks[k + 2] = u
		verts[k] = a; verts[k + 1] = b; verts[k + 2] = d
		norms[k] = n; norms[k + 1] = n; norms[k + 2] = n
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = verts
	arr[Mesh.ARRAY_NORMAL] = norms
	if marked: arr[Mesh.ARRAY_TEX_UV] = marks
	if lit > 0:
		var cols := PackedColorArray(); cols.resize(lit); cols.fill(Color.BLACK)
		var rest := PackedColorArray(); rest.resize(n_tris * 3 - lit); rest.fill(Color.WHITE)
		cols.append_array(rest)
		arr[Mesh.ARRAY_COLOR] = cols
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	mesh.surface_set_material(0, mat)
	return mesh


const SHAPE_SCALE := 1024.0   # a power of two rounds nothing: at 1000 a pick right on an edge named the other face (H865)


func add_collision(mi: MeshInstance3D, meta_key: String, meta_val: String) -> void:
	"""What the pointer picks `mi` by. Its corners are the mesh's own: create_trimesh_collision() rounds them to 0.1 mm,
	so a pick landed off the face of any board not on a tenth, and FreeCAD found no face there (H788). The shape is made
	SHAPE_SCALE times bigger and scaled back: Godot takes a small enough triangle for one edge-on to the ray, a fixed limit
	that let rays through small balls and, from close by, through bigger ones and round legs (H865)."""
	var faces := PackedVector3Array()
	for i in mi.mesh.get_surface_count():
		if mi.mesh.surface_get_primitive_type(i) != Mesh.PRIMITIVE_TRIANGLES: continue
		var arrays: Array = mi.mesh.surface_get_arrays(i)
		var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		if arrays[Mesh.ARRAY_INDEX] == null:
			faces.append_array(verts)
		else:
			for k in arrays[Mesh.ARRAY_INDEX]: faces.append(verts[k])
	if faces.is_empty(): return
	var shape := ConcavePolygonShape3D.new()
	shape.set_faces(Transform3D.IDENTITY.scaled(Vector3.ONE * SHAPE_SCALE) * faces)
	shape.backface_collision = true
	var holder := CollisionShape3D.new()
	holder.shape = shape
	holder.scale = Vector3.ONE / SHAPE_SCALE
	var body := StaticBody3D.new()
	body.set_meta(meta_key, meta_val)
	body.set_meta("faces", faces)
	body.collision_layer = 2 if meta_key == "rect_id" else 1
	body.add_child(holder)
	mi.add_child(body)


var _token_lights: Node3D
var _face_grids: Array[Dictionary] = []   # H627: the worker's grid frames of curved faces, for the document state `_face_grid_seq`
var _face_grid_misses: Array[Dictionary] = []   # {body, point}: curved places with no ruled frame (cone, sphere): not asked again nearby
var _face_grid_seq := -1
var _touch_plane: MeshInstance3D = null
var drawing_touch: Callable        # -> the {point, normal} where the drawing being made touches a curved face, or {}
var _curved_grid: MeshInstance3D


func light_tokens(lights: Array) -> void:
	"""H626: while a formula cell is edited, each reference's tape ends show in the model as a cross in the colour of
	its token; [] turns them off. Points are model mm."""
	if _token_lights != null:
		_token_lights.queue_free()
		_token_lights = null
	if lights.is_empty(): return
	_token_lights = Node3D.new()
	_token_lights.name = "TokenLights"
	add_child(_token_lights)
	for light in lights:
		var p := Vector3(light.point[0], light.point[1], light.point[2])
		var reach := 12.0     # mm each way
		if light.has("normal"):      # H628: a face reference: the picked face outlined, a square in its plane
			var n := Vector3(light.normal[0], light.normal[1], light.normal[2]).normalized()
			var u := n.cross(Vector3.UP if absf(n.z) > 0.9 else Vector3(0, 0, 1)).normalized() * 40.0
			var v := n.cross(u).normalized() * 40.0
			var square := lines(PackedVector3Array([p - u - v, p + u - v, p + u - v, p + u + v, p + u + v, p - u + v,
				p - u + v, p - u - v]), light.colour, 3.0)
			square.name = "TokenLight"
			square.set_meta("colour", light.colour)
			_token_lights.add_child(square)
			continue
		var segs := PackedVector3Array([p - Vector3(reach, 0, 0), p + Vector3(reach, 0, 0), p - Vector3(0, reach, 0),
			p + Vector3(0, reach, 0), p - Vector3(0, 0, reach), p + Vector3(0, 0, reach)])
		var cross := lines(segs, light.colour, 3.0)
		cross.name = "TokenLight"
		cross.set_meta("colour", light.colour)
		_token_lights.add_child(cross)


const FACE_GRID_MISS_MM := 20.0         # a place with no frame stays unasked within this
const CURVED_GRID_STEPS := 6            # the grid shown round the cursor on a curved face: this many steps each way


func face_grid_for(body: String, point: Vector3, normal: Vector3) -> Dictionary:
	"""The worker's grid frame of the curved face of `body` at `point` (H627, T400), or {} while it isn't known: the first
	hover on a face asks the worker (one ask at a time, never while edits are on their way) and the frame is there for
	the next move; a face that isn't ruled by a straight direction stays {} and keeps today's flat grid."""
	if _face_grid_seq != document.seq:
		_face_grids.clear()
		_face_grid_misses.clear()
		_face_grid_seq = document.seq
	for frame in _face_grids:
		if frame.body != body: continue
		var st: Vector3 = _Inference.curved_st(frame, point)
		if st.z <= _Inference.CURVED_TOL and st.y >= -_Inference.CURVED_TOL and st.y <= frame.length_t + _Inference.CURVED_TOL \
				and st.x >= -_Inference.CURVED_TOL and st.x <= frame.length_s + _Inference.CURVED_TOL:
			return frame
	for miss in _face_grid_misses:
		if miss.body == body and miss.point.distance_to(point) < FACE_GRID_MISS_MM: return {}
	if document.opened and not document.busy() and not document.requests.waiting("face_grid"):
		document.requests.ask("face_grid", {"body": body, "normal": Geo.arr3(normal), "point": Geo.arr3(point)},
			_on_face_grid.bind({"body": body, "point": point}))
	return {}


func draw_refusal(body: String, point: Vector3) -> String:
	"""Why nothing flat can be drawn on the curved face of `body` at `point` (H806), or "" when it can or the worker
	hasn't said yet."""
	if _face_grid_seq != document.seq: return ""
	for miss in _face_grid_misses:
		if miss.body == body and miss.point.distance_to(point) < FACE_GRID_MISS_MM: return miss.get("refused", "")
	for frame in _face_grids:
		if frame.body == body and _Inference.curved_st(frame, point).z <= _Inference.CURVED_TOL: return frame.refused
	return ""


func show_touch_plane(at: Dictionary, reach: float) -> void:
	"""The plane touching a curved face where a drawing on it starts (H806): a square round the point `at`
	{point, normal}, or nothing for {}."""
	if is_instance_valid(_touch_plane): _touch_plane.queue_free()
	_touch_plane = null
	if at.is_empty(): return
	var b := Geo.plane_basis(at["normal"])
	var c: Vector3 = at["point"]
	var corners := [c - b[0] * reach - b[1] * reach, c + b[0] * reach - b[1] * reach,
		c + b[0] * reach + b[1] * reach, c - b[0] * reach + b[1] * reach]
	var segs := PackedVector3Array()
	for i in 4: segs.append_array([corners[i], corners[(i + 1) % 4]])
	_touch_plane = lines(segs, Palette.SURFACE_GRID, 1.5)
	_touch_plane.name = "TouchPlane"
	add_child(_touch_plane)


func touch_plane_shown() -> bool:
	return is_instance_valid(_touch_plane)


func _on_face_grid(resp: Dictionary, counts: bool, asked: Dictionary) -> void:
	if not counts or _face_grid_seq != document.seq: return
	var raw = resp.get("frame") if resp.get("ok", false) else null
	var refused: String = str(resp.get("draw_refused", ""))
	if raw == null:
		asked["refused"] = refused
		_face_grid_misses.append(asked)
		if refused != "": _hover_again()
		return
	var profile := PackedVector3Array()
	for q in raw.profile: profile.append(Vector3(q[0], q[1], q[2]))
	_face_grids.append({"body": asked.body, "profile": profile, "cum": PackedFloat64Array(raw.cum),
		"t_dir": Vector3(raw.t_dir[0], raw.t_dir[1], raw.t_dir[2]), "length_s": float(raw.length_s), "length_t": float(raw.length_t),
		"closed": raw.closed, "round": raw.round, "refused": refused})
	_hover_again()                                       # the frame is here: snap by it now, cursor still or not


func _hover_again() -> void:
	if is_instance_valid(m) and m.tool != "": m.tool_move(m._cursor_pos())


func show_curved_grid(p: Dictionary) -> void:
	"""The grid on a curved face, drawn on hover in the grid's slate and following the curve (G13, G20): the lines the
	snap uses (`p.grid_rule`) within CURVED_GRID_STEPS of the snapped point, on the face."""
	var frame: Dictionary = p["frame"]
	var st: Vector3 = _Inference.curved_st(frame, p["point"])
	var step: float = p["grid_step"]
	var rule: Dictionary = p["grid_rule"]
	var around: float = rule.step
	var s_lo: float = st.x - CURVED_GRID_STEPS * around
	var s_hi: float = st.x + CURVED_GRID_STEPS * around
	if not frame.closed:
		s_lo = maxf(0.0, s_lo)
		s_hi = minf(frame.length_s, s_hi)
	elif s_hi - s_lo >= frame.length_s:               # the whole way round
		s_lo = st.x - frame.length_s * 0.5
		s_hi = st.x + frame.length_s * 0.5
	var t_lo := maxf(0.0, st.y - CURVED_GRID_STEPS * step)
	var t_hi := minf(frame.length_t, st.y + CURVED_GRID_STEPS * step)
	var segs := PackedVector3Array()
	var k := ceili((s_lo - rule.origin) / around - 1e-9)
	while rule.origin + k * around <= s_hi + 1e-9:     # a line of constant s runs straight along t
		# The snap's own answer for this place, so a line drawn is a line snapped to (a normal step's seam included).
		var s: float = _Inference.curved_line(frame, rule, rule.origin + k * around).s
		segs.append_array([_Inference.curved_point(frame, s, t_lo), _Inference.curved_point(frame, s, t_hi)])
		k += 1
	k = ceili(t_lo / step - 1e-9)
	var n := maxi(2, ceili((s_hi - s_lo) / minf(5.0, frame.length_s / 72.0)) + 1)
	while k * step <= t_hi + 1e-9:                     # a line of constant t follows the curve: a short step at a time
		var t := k * step
		for i in n - 1:
			segs.append_array([_Inference.curved_point(frame, lerpf(s_lo, s_hi, float(i) / (n - 1)), t),
				_Inference.curved_point(frame, lerpf(s_lo, s_hi, float(i + 1) / (n - 1)), t)])
		k += 1
	hide_curved_grid()
	_curved_grid = lines(segs, Palette.SURFACE_GRID, 1.0)
	_curved_grid.name = "CurvedGrid"
	add_child(_curved_grid)


func hide_curved_grid() -> void:
	if is_instance_valid(_curved_grid): _curved_grid.queue_free()
	_curved_grid = null


func curved_grid_shown() -> bool:
	return is_instance_valid(_curved_grid)


func show_marker(p: Dictionary) -> void:
	if frames != null: frames.start("grid")
	marker_snap = p.get("snap", "")
	m.marker.visible = p.get("hit", false)
	if m.marker.visible and p.has("frame"):
		grid.hide_surface()                 # the flat grid of the tangent plane would lie: this face's grid follows the curve
		show_curved_grid(p)
	else:
		hide_curved_grid()
		if m.marker.visible and p.get("body", "") != "" and p.has("normal"):
			grid.show_surface(p["point"], p["normal"], p.get("grid_step", _Inference.grid))   # H526
		else:
			grid.hide_surface()
	if frames != null: frames.stop("grid")
	var at: Dictionary = p.get("touch", {}) if m.marker.visible else {}
	if at.is_empty() and drawing_touch.is_valid(): at = drawing_touch.call()
	var step: float = p.get("grid_step", _Inference.grid)
	show_touch_plane(at, maxf(step * 5.0, p["point"].distance_to(at["point"]) * 1.3) if not at.is_empty() and m.marker.visible else step * 5.0)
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
		var col: Color = snap_color(marker_snap)
		(m.marker.mesh.material as StandardMaterial3D).albedo_color = col
		_update_marker_scale()


## The dashed lines' fractal zoom phase (grid.gd's update_zoom calls this with the camera distance).
func set_dash_zoom(dist: float) -> void:
	_dash_zoom = log(maxf(dist, 0.01)) / log(4.0)
	for key in _line_mats:
		var mat: ShaderMaterial = _line_mats[key]
		var dp: Variant = mat.get_shader_parameter("dash_px")
		if dp != null and float(dp) > 0.0:
			mat.set_shader_parameter("dash_zoom", _dash_zoom)


## H525: guide dashes are marks on the line in model space: gaps at multiples of a step from the guide's point, the
## step doubling per level. Levels whose period is at least GUIDE_MIN_PX on screen show, fading in over the grid's range
## as you zoom in (Units.grid_levels' fade), so no dash slides and none pops.
func set_guide_gaps(mm_per_px: float) -> void:
	var first := 0
	var px := GUIDE_STEP_MM / maxf(mm_per_px, 1e-6)
	while first < 14 and px * pow(2.0, first) < GUIDE_MIN_PX: first += 1
	_guide_steps = PackedFloat32Array(); _guide_steps.resize(8)
	_guide_fades = PackedFloat32Array(); _guide_fades.resize(8)
	for i in 8:
		var step_mm := GUIDE_STEP_MM * pow(2.0, first + i)
		_guide_steps[i] = step_mm
		_guide_fades[i] = smoothstep(GUIDE_MIN_PX, GUIDE_MIN_PX * 2.5, step_mm / maxf(mm_per_px, 1e-6))
	for key in _line_mats:
		if key[4]: _set_guide_gaps(_line_mats[key])


func _set_guide_gaps(material: ShaderMaterial) -> void:
	if _guide_steps.is_empty(): set_guide_gaps(2.0)
	material.set_shader_parameter("gap_steps_mm", _guide_steps)
	material.set_shader_parameter("gap_fades", _guide_fades)


func _process(_delta: float) -> void:
	if not _outline_tasks.is_empty(): _join_outlines()
	if not _reveal_args.is_empty():
		var cam := _camera()
		if cam != null and not cam.global_transform.is_equal_approx(_reveal_camera):
			reveal(_reveal_args[0], _reveal_args[1], _reveal_args[2], _reveal_args[3])   # orbiting mid-gesture: other boards may be in the way
	if is_instance_valid(m):
		var marker: Variant = m.get("marker")
		if is_instance_valid(marker) and marker.visible:
			_update_marker_scale()
		else:
			if grid.surface_shown(): grid.hide_surface()   # whoever hid the marker hides the surface grid too (H526)
			if curved_grid_shown(): hide_curved_grid()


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


func reveal(points: PackedVector3Array, lines: PackedVector3Array, keep: Array, facing := Vector3.ZERO) -> Array:
	"""T378: fade every board that stands between the camera and a place a gesture could end, and let picks pass
	through it. The places: the model-space points, and on each line (a pair of endpoints) the nearest surface of
	another board, facing along `facing` (either way) when that isn't zero. A board already faded stays faded while
	a line still runs through it, so moving the pointer from a hidden face to its corner doesn't bring the blocker
	back. Boards in keep, hidden boards and greyed ones (no collider on layer 1) are left alone; a board faded
	before that isn't in the way now gets its look back. Returns the faded board ids."""
	var cam := _camera()
	if cam == null:
		clear_reveal()
		return []
	_reveal_args = [points, lines, keep, facing]
	_reveal_camera = cam.global_transform
	var space := cam.get_world_3d().direct_space_state
	var g_facing := Geo.m2g(facing).normalized()          # Vector3.ZERO stays zero
	var targets := []                       # [point (Godot), the board it lies on]
	for p in points: targets.append([Geo.m2g(p), ""])
	var faded := {}                         # mesh instance id -> the board's mesh, kept or newly faded
	var ids := []
	var add := func(hit: Dictionary) -> void:
		var node = hit.collider.get_parent()
		if not node is MeshInstance3D or faded.has(node.get_instance_id()): return
		faded[node.get_instance_id()] = node
		if not ids.has(hit.body): ids.append(hit.body)
	for i in range(0, lines.size() - 1, 2):
		for hit in _surfaces(space, Geo.m2g(lines[i]), Geo.m2g(lines[i + 1]), keep, 0.0):
			if g_facing == Vector3.ZERO or absf(hit.normal.dot(g_facing)) > 0.999:
				targets.append([hit.position, hit.body])
				break
	for t in targets:
		var tol: float = 0.001 + cam.global_position.distance_to(t[0]) * 0.003
		for hit in _surfaces(space, cam.global_position, t[0], keep + [t[1]], tol): add.call(hit)
	for key in _revealed.keys():
		if faded.has(key): continue
		var record: Dictionary = _revealed[key]
		_revealed.erase(key)
		_restore(record)
	for key in faded:
		if not _revealed.has(key): fade_board(faded[key])
	return ids


func clear_reveal() -> void:
	"""Every faded board's look and picking back exactly as they were (a gesture ended, was cancelled or the tool
	changed)."""
	var records := _revealed.values()
	_revealed.clear()
	_reveal_args = []
	for record in records: _restore(record)


func revealed() -> Array:
	"""The mesh instances faded now (tests)."""
	var out := []
	for key in _revealed:
		if is_instance_valid(_revealed[key].node): out.append(_revealed[key].node)
	return out


func _camera() -> Camera3D:
	var vp: Viewport = get_viewport() if is_inside_tree() else null
	var cam: Camera3D = vp.get_camera_3d() if vp != null else null
	return cam if is_instance_valid(cam) else null


static func _surfaces(space: PhysicsDirectSpaceState3D, from: Vector3, to: Vector3, skip: Array, short: float) -> Array:
	"""Boards' surfaces on the segment, nearest first, ending `short` before `to`: [{position, normal, body, collider}].
	Faded boards count (layer FADED_LAYER); a board in skip is passed through."""
	var out := []
	var exclude: Array[RID] = []
	var reach := from.distance_to(to) - short
	for i in REVEAL_HITS:
		var q := PhysicsRayQueryParameters3D.create(from, to, 1 | FADED_LAYER, exclude)
		q.hit_back_faces = true
		var r := space.intersect_ray(q)
		if r.is_empty() or from.distance_to(r.position) >= reach: break
		exclude.append(r.rid)
		var body := String(r.collider.get_meta("body_id", ""))
		if body == "" or skip.has(body) or not r.collider.is_visible_in_tree(): continue
		out.append({"position": r.position, "normal": r.normal, "body": body, "collider": r.collider})
	return out


func fade_board(node: MeshInstance3D) -> void:
	"""Fade a board and let picks pass through it, and through what's drawn on it (H605); its look is show_board's."""
	var base := base_of(node) if node.mesh != null else DEFAULT_BASE
	var faded := SelectionView.see_through(Color(base, REVEAL_ALPHA))      # its own material: other boards are untouched
	var record := {"node": node, "faded": faded, "bodies": {}}
	_revealed[node.get_instance_id()] = record
	var bid := selection_view.board_of(node)
	for rid in profiles.rects:
		if bid == "" or profiles.rects[rid].on != bid or not draft_layer.drafts.has(rid): continue
		for child in draft_layer.drafts[rid].get_children():
			if child is StaticBody3D and child.collision_layer == 2:
				record.bodies[child] = child.collision_layer
				child.collision_layer = FADED_LAYER
	selection_view.show_board(node)


func faded_material(node: MeshInstance3D) -> Material:
	"""The see-through material of a board a gesture has faded, or null."""
	var record = _revealed.get(node.get_instance_id())
	if record != null: return record.faded
	if _faint_body == "" or not node.has_meta("body_mesh"): return null
	var bid := String(node.name)
	return _faint if bid == _faint_body or _faint_copies.has(bid) else null


func set_faint(body: String, copies: Array = []) -> void:
	"""One board (and its linked copies) faint until another is named, whatever mesh it gets meanwhile: show_board asks `faded_material`."""
	var next_copies := [] if body == "" else copies.duplicate()
	if body == _faint_body and next_copies == _faint_copies: return
	var changed := {}
	if _faint_body != "": changed[_faint_body] = true
	if body != "": changed[body] = true
	for b in _faint_copies: changed[b] = true
	for b in next_copies: changed[b] = true
	_faint_body = body
	_faint_copies = next_copies
	_faint = null
	for node in m.bodies_root.get_children():
		if String(node.name) == body and node.has_meta("body_mesh") and node.mesh != null:
			var base := base_of(node)
			_faint = SelectionView.see_through(Color(base, REVEAL_ALPHA))
	if _faint == null and body != "":
		_faint = SelectionView.see_through(Color(DEFAULT_BASE, REVEAL_ALPHA))
	for node in m.bodies_root.get_children():
		if changed.has(String(node.name)) and node.has_meta("body_mesh"): selection_view.show_board(node)
	selection_view.forget_siblings()


func _restore(record: Dictionary) -> void:
	for body in record.bodies:
		if is_instance_valid(body) and body.collision_layer == FADED_LAYER: body.collision_layer = record.bodies[body]
	if is_instance_valid(record.node): selection_view.show_board(record.node)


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
	var color := Palette.SELECTION_BOX if finish.x >= start.x else Palette.SELECTION_BOX_CROSSING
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
	clear_reveal()
	_faint_body = ""
	_faint_copies = []
	_faint = null
	clear_face_highlight()
	history_pictures.reset()
	ties.reset()
	for oid in waves.op_waves.keys(): waves.end_wave(oid)
	draft_layer.clear_drafts()
	profiles.rects.clear()
	profiles.loose_lines.clear()
	profiles.reset_drawing_edits()
	guide_layer.rebuild_guides([])
	for c in m.bodies_root.get_children(): m.bodies_root.remove_child(c)
	board_view.reset()
	draft_layer.bodies.clear()
	body_tris = {}; body_verts = {}; body_edges = {}; body_runs = {}
	cuts.body_cuts = {}; cuts.body_fillets = {}; cuts.body_centre_lines = {}; stock_frames = {}; scale_facts = {}
	for name in ghost_layer.ghosts: ghost_layer.ghosts[name].queue_free()
	ghost_layer.ghosts.clear()


func base_of(mi: MeshInstance3D) -> Color:
	var mat = mi.mesh.surface_get_material(0)
	if mat is ShaderMaterial and mat.shader in [WOOD, BOARD]: return mat.get_shader_parameter("base_color")
	return mat.albedo_color if mat is StandardMaterial3D else DEFAULT_BASE


func forget_op(op: Dictionary, ops: Array, used: Dictionary) -> void:
	if op.type == "guide": guide_layer.forget_saved(op.id)
	ties.forget_draft(String(op.get("id", "")))
	profiles.forget_op(op, ops, used)


func settle_sync_drafts(ops: Array, used: Dictionary, result: Dictionary) -> void:
	if result.has("drawing_owners"):
		profiles.apply_drawing_edits(ops, used, false, result.drawing_owners)
	profiles.drop_confirmed_drafts(used)   # a rejected draft stays until its red wave is done


func step_waves(delta: float) -> void:
	waves.step_waves(delta)
	ties.step(delta)


func apply_context() -> void:
	selection_view.apply_context()


func show_selection() -> void:
	selection_view.show_selection()
	ties.refresh_visibility()


func show_siblings(sib: Array) -> void:
	selection_view.show_siblings(sib)
	ties.refresh_visibility()


## Reference provider: visible board, rectangle and loose-line geometry as currently drawn (excluding `exclude` and hidden items).
func visible_snap_geometry(exclude: String, with_rects: bool, sel_ref) -> Dictionary:
	var verts := {}; var edges := {}; var arc_midpoints := {}; var rect_edges: Array[PackedVector3Array] = []
	for bid in body_verts:
		if bid != exclude and not sel_ref.is_hidden(bid): verts[bid] = body_verts[bid]
	for bid in body_edges:
		if bid != exclude and not sel_ref.is_hidden(bid): edges[bid] = body_edges[bid]
	for rid in profiles.rects:
		if rid == exclude or "rect " + str(rid) == exclude or sel_ref.is_hidden(rid): continue
		var pts := PackedVector3Array(profiles.rects[rid]["pts"])
		var perim := rect_perimeter(pts)
		rect_edges.append(perim)
		if with_rects: verts["rect " + str(rid)] = pts; edges["rect " + str(rid)] = perim
	for lid in profiles.loose_lines:
		if "line " + str(lid) == exclude or str(lid) == exclude or sel_ref.is_hidden(lid): continue
		var line: Dictionary = profiles.loose_lines[lid]
		var did: String = "line " + str(lid)
		verts[did] = PackedVector3Array([line.a, line.b])
		if line.has("pts") and line.has("mid"): arc_midpoints[did] = line.mid
		edges[did] = Profiles.polyline_segments(line.pts) if line.has("pts") else PackedVector3Array([line.a, line.b])
	return {"verts": verts, "edges": edges, "arc_midpoints": arc_midpoints, "rect_edges": rect_edges}


static func rect_perimeter(points: PackedVector3Array) -> PackedVector3Array:
	var segments := PackedVector3Array()
	for i in points.size(): segments.append_array([points[i], points[(i + 1) % points.size()]])
	return segments


func _init() -> void:
	history_pictures.name = "HistoryPictures"
	history_pictures.pres = self
	add_child(history_pictures)
	grid.name = "GridLayer"
	grid.pres = self
	grid.snap_step_shown.connect(func(step: float): _Inference.show_grid_step(step))
	add_child(grid)
	guide_layer.name = "Guides"
	guide_layer.pres = self
	add_child(guide_layer)
	centre_lines.name = "CentreLines"
	centre_lines.pres = self
	centre_lines.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(centre_lines)
	add_child(in_wood)

extends Node3D
## Napkin: tool-first viewport. Records an op log; FreeCAD (worker) catches up.
## Model space = Z-up millimetres (what the op log uses). Godot space = Y-up metres.
##
## Composition root: scene nodes, labels (ui_hint, ui_tip, ui_saved), status, m.cam, input dispatch to keys.gd /
## camera_rig.gd, tool picking, model switching, rejection wave/status glue, and legacy m.* forwarders (_lines,
## _begin_wave, draft_bboxes, force_reject_next, selection property forwarders). Runtime-loads tools and tests
## while those preload Main, avoiding preload cycles; tool_context, tool_geometry, inference and appearance never
## reference Main.
## Entry points: _ready, _make_tools, _make_tool_context, sync, _on_worker, _on_op_removed,
## switch_model, _request_properties, _on_properties, _edit_property.

const Palette := preload("res://palette.gd")
const Status := preload("res://status.gd")
const WorkerClient := preload("res://worker_client.gd")
const Geo := preload("res://tool_geometry.gd")
const Inference := preload("res://inference.gd")
const Presenter := preload("res://presenter.gd")
const Preferences := preload("res://preferences.gd")
const LivePreferences := preload("res://live_preferences.gd")
const ModelFiles := preload("res://model_files.gd")
const Units := preload("res://units.gd")
const ProfileLibrary := preload("res://profile_library.gd")
const Tool := preload("res://tools/tool.gd")
const GRID := Inference.GRID          # the grid and snap settings are inference's (T88); old names for consumers
const SNAP_PX := Inference.SNAP_PX

# ---------------- state ----------------
# The model's actions and their sync with FreeCAD live in the document controller (document.gd, A31, T39). These
# names forward to it; the ops setter installs a list for loading and tests.
const Document := preload("res://document.gd")
var doc: Document = Document.new()
var status := Status.new()
var appearance = load("res://appearance.gd").new(doc, _beside_project)
var ops: Array:
	get: return doc.ops
	set(v): doc.replace_ops(v)
var counters: Dictionary:
	get: return doc.counters
var seq: int:
	get: return doc.seq
var in_flight: bool:
	get: return doc.in_flight
var dirty: bool:
	get: return doc.dirty
var last_sync_ms: int:
	get: return doc.last_sync_ms
var model_path: String:       # the FreeCAD file: the model itself (A21)
	get: return doc.model_path
	set(v): doc.model_path = v
var out_dir: String:
	get: return doc.out_dir
	set(v): doc.out_dir = v
var undo_floor: int:
	get: return doc.undo_floor
var confirmed_ids: Dictionary:  # op ids FreeCAD has already confirmed
	get: return doc.confirmed_ids
var opened: bool:             # the worker has answered our "open"
	get: return doc.opened
var pending_rev: int:
	get: return doc.pending_rev
var saved_rev: int:
	get: return doc.saved_rev
var test_delay_ms: int:       # test hook: ask the worker to sit on its answer
	get: return doc.test_delay_ms
	set(v): doc.test_delay_ms = v
var menus = load("res://menus.gd").new(self, doc.add_op)
var ui = load("res://ui.gd").new(self)
var level_trail: ScrollContainer
var feedback = load("res://feedback.gd").new(self, doc, sel, measure, worker, ui, rejections, pick, _say_status)
var tool := "rect"
var grid_snap := true
var new_board := false       # a shape pulled off a face makes a component (A49); ⌥ joins, B makes a separate board
# The measurements box (typed values, `typing`, lengths FreeCAD is working out) lives in measure_box.gd (T75);
# these names forward to it, so tools and tests keep writing m.vcb, m.apply_vcb().
var measure = load("res://measure_box.gd").new()
var vcb: String:
	get: return measure.vcb
	set(v): measure.vcb = v
var typing: bool:                   # the measurements box has Delete/Backspace (I48)
	get: return measure.typing
	set(v): measure.typing = v
var length_id: int:
	get: return measure.length_id
var length_pending: Dictionary:     # a length FreeCAD is working out
	get: return measure.length_pending
	set(v): measure.length_pending = v
var ui_vcb: Label:
	get: return measure.ui_value
var ui_vcb_label: Label:
	get: return measure.ui_label
var ui_vcb_box: PanelContainer:
	get: return measure.ui_box
func _update_vcb() -> void: measure.update()
func apply_vcb() -> void: measure.apply()
func _on_length(resp: Dictionary) -> void: measure.on_length(resp)


func set_units(spec: String) -> bool:
	return measure.set_units(spec, true)


func current_units() -> String:
	return measure.units if measure != null else Units.DEFAULT_SPEC

var drawing_script := ""
var test_mode := false
var shots_dir := ""

var cam: Camera3D
var camera_rig = load("res://camera_rig.gd").new(self)

var bodies_root: Node3D
var drafts_root: Node3D
var overlay: MeshInstance3D
var overlay_lines: MeshInstance3D
var marker: MeshInstance3D

# What's on screen (boards' triangles, corners, edges and cuts; drafts; confirmed boards; remembered states; waves)
# lives in the presenter (presenter.gd, A33b, T41). These names forward to it, for the window and its test suites.
var pres = Presenter.new()
var body_tris: Dictionary:          # body id -> PackedVector3Array (model mm, 3 per tri)
	get: return pres.body_tris
var body_verts: Dictionary:         # body id -> PackedVector3Array (unique corners)
	get: return pres.body_verts
var rects: Dictionary:              # rect id -> {"tris","n","on","pts"}
	get: return pres.rects
var drafts: Dictionary:             # op id -> Node3D
	get: return pres.drafts
var stock_frames: Dictionary:       # body id -> rectangular stock frame (plane fits, I40)
	get: return pres.stock_frames
var op_waves: Dictionary:           # op id -> wave state
	get: return pres.op_waves
var shown_key: String:              # the confirmed state on screen
	get: return pres.shown_key
var predicted_undo: bool:           # the model on screen is a remembered state; FreeCAD is still catching up
	get: return pres.predicted_undo
	set(v): pres.predicted_undo = v
var trace_wave: String:             # test hook: record this op's front over time
	get: return pres.trace_wave
	set(v): pres.trace_wave = v
var trace_rows: Array[String]:
	get: return pres.trace_rows
func _register_rect(op: Dictionary) -> void: pres.register_rect(op)
func _begin_wave(oid: String, origin_m: Vector3, tris: PackedVector3Array, is_new: bool, body) -> void:
	pres.begin_wave(oid, origin_m, tris, is_new, body)
func _show_state(key: String) -> bool: return pres.show_state(key)


func _make_presenter() -> void:
	pres.name = "Presenter"
	pres.m = self
	pres.sel = sel
	pres.appearance = appearance
	pres.document = doc
	menus.bind_solids(sel, pres, doc.sync)
	pres.mismatch_log = history.mismatch_log
	if history.mismatch_log.enabled(test_mode): doc.mismatch_log = history.mismatch_log   # save checks (H281)
	add_child(pres)
	pres.wave_rejected_done.connect(rejections._on_wave_rejected_done)


var fx_points := {}           # op id -> model point where the operation ended (wave origin)
var fx_test := false
var suite := ""           # --<name>test: the test suite tests.gd runs ("quick", "face", ...)
var true_latency := false   # recording: hold each FreeCAD reply until the video clock has run FreeCAD's real time
var movie_clock := 0.0
var sent_clock := {}
var held_resp: Dictionary = {}
var fast_test := false    # --fast: any suite at the quick test's pace (T48; not for recordings)
const OVERLAY_BIAS := 0.001   # overlays sit 0.1% of the camera distance nearer the eye (invisible, beats z-fighting)
var overlay_bias := OVERLAY_BIAS
var grid_mat: ShaderMaterial
var caption: Label
var draft_bboxes: Dictionary:   # predicted bounds read by the recorded suites
	get: return pres.draft_tests.bounds
var preload_path := ""
var cursor2d: Node2D

var client: Node
var properties_panel: PanelContainer
var properties_request := 0
var properties_seq := -1

var ui_hint: Label
var ui_sync: Label:                  # status label used by the test harness and recorded suites
	get: return status.label
var ui_tip: Label
var ui_saved: Label                 # quiet 'Saving…' / 'Saved' (Q22): the wave means accepted, this means on disk
var saved_shown: Array = []         # tests: what the indicator has said, in order (T45: fast saves can't be missed)

signal confirmed(seq_no: int)

var mat_draft: StandardMaterial3D
var mat_cut: StandardMaterial3D
var mat_rect: ShaderMaterial
var mat_hover: ShaderMaterial
var mat_cut_hl: ShaderMaterial    # hole highlight in Move
var mat_sibling: ShaderMaterial   # linked copies of the board you're editing
var mat_selected: ShaderMaterial  # selected boards
var mat_plane: StandardMaterial3D  # mirror-plane visuals
var mat_edge: StandardMaterial3D
var mat_draft_edge: StandardMaterial3D


# ---------------- coordinates ----------------
# The pure functions live in tool_geometry.gd (T88 step 0); these wrappers keep the old names for main.gd, the
# presenter, panels and tests until each moves to Geo itself.
static func m2g(p: Vector3) -> Vector3: return Geo.m2g(p)
static func g2m(p: Vector3) -> Vector3: return Geo.g2m(p)
static func n_g2m(n: Vector3) -> Vector3: return Geo.n_g2m(n)
static func arr3(v: Vector3) -> Array: return Geo.arr3(v)
static func plane_basis(n: Vector3) -> Array: return Geo.plane_basis(n)

func _from_launch_dir(path: String) -> String:
	"""A relative output path is relative to where the command ran, not to viewport/ (Godot's folder after --path):
	H290 and H291 found their shots under viewport/."""
	var launch_dir := OS.get_environment("PWD")
	return launch_dir.path_join(path) if path.is_relative_path() and launch_dir != "" else path


func _read_args(args: PackedStringArray) -> int:
	"""Set what the command line asks for; returns --port's number (a worker already running there, tests), else -1."""
	var port := -1
	for a in args:
		if a.begins_with("--model="): model_path = a.substr(8)
		elif a.begins_with("--out="): out_dir = _from_launch_dir(a.substr(6))
		elif a.begins_with("--drawing="): drawing_script = a.substr(10)
		elif a.begins_with("--shots="): shots_dir = _from_launch_dir(a.substr(8))
		elif a.begins_with("--port="): port = int(a.substr(7))
		elif a.begins_with("--freecad="): worker.freecad_path = a.substr(10)
		elif a.begins_with("--worker="): worker.worker_script = a.substr(9)
		elif a.begins_with("--worker-log="): worker.worker_log = _from_launch_dir(a.substr(13))
		elif a.begins_with("--shared-port="): worker.SHARED_PORT = int(a.substr(14))
		elif a.begins_with("--preload="): preload_path = a.substr(10)
		elif a == "--test": test_mode = true
		elif a == "--true-latency": true_latency = true
		elif a == "--fast": fast_test = true
		elif a == "--nobias": overlay_bias = 0.0
		elif a.begins_with("--") and a.ends_with("test"):      # --<name>test runs tests.gd's suite <name>
			suite = a.trim_prefix("--").trim_suffix("test")
			test_mode = true
			fx_test = true
			if suite == "lifecycle": worker.lifecycle_test = true
	return port


# ---------------- setup ----------------
func _ready() -> void:
	var status_label := status.create_label()
	appearance.status.connect(_say_status)
	appearance.library_loaded.connect(menus.build_materials_menu)
	appearance.wood_selected.connect(menus.update_wood_checks)
	appearance.wood_selected.connect(func(_key: String): set_tool("paint"))
	_make_presenter()
	var port := _read_args(OS.get_cmdline_user_args())
	# The app redraws only when something on screen changes (project.godot, William 2026-12-06: idle Napkin used half a
	# core). Tests keep drawing every frame, as their timing and shots were tuned for.
	if test_mode: OS.low_processor_usage_mode = false
	files.out_root = out_dir if out_dir != "" else ProjectSettings.globalize_path("user://out")
	if model_path == "":
		model_path = (files.out_root + "/model.FCStd") if test_mode else files._last_model()
	out_dir = files.out_root if test_mode else files._out_for(model_path)
	DirAccess.make_dir_recursive_absolute(out_dir)
	if drawing_script == "" and not test_mode:
		drawing_script = _beside_project("worker/drawing.py")
	if port < 0:
		port = worker.pick_worker()

	line_scale = maxf(1.0, DisplayServer.screen_get_scale())
	get_window().content_scale_factor = line_scale        # the interface at its proper size on a Retina screen
	_make_materials()
	_make_world()
	_make_tools()                 # after the world: inference and the tool context take the camera and overlays
	_make_keys()
	ui.run_menu = menus.run
	ui.feedback_open = feedback.is_open
	history.document = doc
	history.live_preferences = live_prefs
	history.presenter = pres
	history.status = status
	history.reload_units = measure.on_reloaded
	history.format_length = measure.format_length
	measure.status = status
	pres.history_source_camera = cam
	pres.bodies_root = bodies_root
	pres.drafts_root = drafts_root
	pres.profile_material = mat_rect
	pres.history_document = doc
	pres.history_affected = _history_affected
	ui.make_ui(doc, restore_history, history.action_label, mat_draft.albedo_color,
		_history_affected, pres.history_picture, status_label)
	var global_history = ui.model_history_panel
	global_history.redo_chosen.connect(_redo_history_choice)
	global_history.row_hovered.connect(_outline_property_step)
	properties_panel.history_steps_changed.connect(global_history.set_related_steps)
	properties_panel.history_step_hovered.connect(global_history.outline_steps)
	pres.history_picture_changed.connect(global_history.picture_changed)
	feedback.bind_ui(ui.root)
	menus.bind_feedback(feedback.open)
	properties_panel.format_length = measure.format_length
	properties_panel.evaluate_length = func(text: String) -> Dictionary: return Units.evaluate_length(text, measure.default_unit())
	properties_panel.scrub_requested.connect(_scrub_board)
	properties_panel.apply_step_requested.connect(_apply_board_step)
	properties_panel.amber = Color(mat_draft.albedo_color, 1.0)   # the waves' amber on a Board history click (H425)
	menus.make_menus()
	files._set_title()
	if not test_mode: files._remember_model(model_path)
	client = WorkerClient.new()
	client.message_check = worker.new_message_check()
	add_child(client)
	doc.name = "Document"
	doc.client = client
	doc.start_fresh = test_mode and suite != "heavy"
	add_child(doc)
	doc.sync_started.connect(history._on_sync_started)
	doc.sync_started.connect(func(): pres.rebuild_guides(ops))
	doc.sync_started.connect(func(): pres.profiles.apply_drawing_edits(ops, doc.consumed_rects()))
	doc.sent.connect(func(n: int):
		sent_clock[n] = movie_clock
		doc.model_history_tree.note_sent(n, undo_floor))
	doc.answered.connect(_on_answered)
	doc.prediction_ready.connect(pres.draw_prediction)
	doc.predictions_restored.connect(pres.restore_predictions)
	doc.op_added.connect(history.capture_action_name)
	doc.op_added.connect(pres.capture_history_action)
	doc.op_added.connect(func(op: Dictionary):
		if not doc.BOARD_HISTORY_OPS.has(op.get("type", "")) and properties_panel != null: properties_panel.edited())
	measure.mismatch_log = history.mismatch_log
	doc.sync_failed.connect(status.sync_failed)
	doc.save_changed.connect(ui.update_saved)
	prompts.name = "SavePrompts"
	add_child(prompts)
	doc.close_ready.connect(prompts.close_now)
	doc.close_blocked.connect(prompts.ask_close)
	get_tree().set_auto_accept_quit(false)       # closing waits for the latest save first (I55, prompts.request_close)
	doc.op_removed.connect(history._on_op_removed)
	doc.removed.connect(history._on_removed)
	doc.history_selected.connect(history._on_history_selected)
	doc.idle.connect(_request_properties)
	doc.outside_waiting.connect(prompts.on_outside_waiting)
	doc.outside_failed.connect(prompts.on_outside_failed)
	doc.outside_keep_failed.connect(prompts.on_outside_keep_failed)
	doc.outside_actions_landed.connect(prompts.on_outside_actions_landed)
	doc.kept_mine.connect(prompts.on_kept_mine)
	_make_selection()
	level_trail = preload("res://level_trail.gd").new()
	ui.root.add_child(level_trail)
	ui.bind_level_trail(level_trail)
	level_trail.level_pressed.connect(sel.go_to_level)
	client.replied.connect(_on_worker)
	client.link_up.connect(_on_link_up)
	client.link_down.connect(_on_link_down)
	client.start(worker.resolve_port(port))
	camera_rig.camera = cam
	camera_rig.update_camera()
	_warm_up_previews()
	set_tool("rect")
	# open the model file; the worker answers with its history, which we adopt (tests start clean)
	measure.waiting_for_startup_units = true
	client.send({"cmd": "hello"})
	_send_open()
	if test_mode:                     # scripted tests live in tests.gd (T4)
		var t: Node = load("res://tests.gd").new()
		t.name = "Tests"
		t.m = self
		add_child(t)
		t.run.call_deferred()


func _warm_up_previews() -> void:
	"""Draw every preview material once, too small to see, so the first drag with each tool doesn't stall
	~100 ms while the renderer prepares it (measured on the first Rectangle and Push/Pull drags)."""
	var tri := PackedVector3Array([Vector3(0, 0, 0), Vector3(0.001, 0, 0), Vector3(0, 0.001, 0)])
	var holder := Node3D.new()
	holder.position = Vector3(0, 0, -0.5)          # in front of the camera, a speck far below a pixel
	cam.add_child(holder)
	var mats: Array = [mat_draft, mat_cut, mat_plane, mat_rect, mat_hover, mat_cut_hl, mat_sibling, mat_selected]
	for mat in mats:
		var mi := MeshInstance3D.new()
		var am := ArrayMesh.new()
		var arr := []; arr.resize(Mesh.ARRAY_MAX); arr[Mesh.ARRAY_VERTEX] = tri
		arr[Mesh.ARRAY_NORMAL] = PackedVector3Array([Vector3.BACK, Vector3.BACK, Vector3.BACK])
		am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		am.surface_set_material(0, mat)
		mi.mesh = am
		holder.add_child(mi)
	var ahead := g2m(cam.global_position - cam.global_transform.basis.z * 0.5)
	var lines := _lines(PackedVector3Array([ahead, ahead + Vector3(0.001, 0, 0)]), Color(0.6, 0.35, 0.0))
	add_child(lines)
	for i in 3: await get_tree().process_frame
	holder.queue_free()
	# The confirmation wave shaders stalled the first Push/Pull's draft (H266: 200 ms, 13 with both ready). Each takes
	# ~100 ms to prepare, so they go one a frame after the window's first draw, which would otherwise grow by them.
	var face := ShaderMaterial.new(); face.shader = preload("res://confirm_wave.gdshader")
	var speck := MeshInstance3D.new()
	speck.mesh = pres.tri_mesh(PackedVector3Array([ahead, ahead + Vector3(0.001, 0, 0), ahead + Vector3(0, 0, 0.001)]), face)
	add_child(speck)
	await get_tree().process_frame
	var face_opaque := ShaderMaterial.new(); face_opaque.shader = preload("res://confirm_wave_opaque.gdshader")
	speck.material_override = face_opaque
	await get_tree().process_frame
	var edge := ShaderMaterial.new(); edge.shader = preload("res://confirm_wave_lines.gdshader")
	lines.material_override = edge
	for i in 3: await get_tree().process_frame
	speck.queue_free(); lines.queue_free()


func _overlay_mat(col: Color) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = preload("res://overlay.gdshader")
	m.set_shader_parameter("color", col)
	m.set_shader_parameter("bias", overlay_bias)
	return m


func _make_materials() -> void:
	mat_draft = StandardMaterial3D.new()
	mat_draft.albedo_color = Color(0.95, 0.72, 0.3, 0.55)
	mat_draft.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat_draft.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat_cut = mat_draft.duplicate()
	mat_cut.albedo_color = Palette.CUT    # violet: red is kept for rejections
	mat_plane = mat_draft.duplicate()
	mat_plane.albedo_color = Color(0.35, 0.55, 0.95, 0.35)
	mat_plane.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat_rect = _overlay_mat(Palette.DRAWING_FILL)
	mat_hover = _overlay_mat(Palette.HOVER)
	mat_hover.render_priority = 2
	mat_cut_hl = _overlay_mat(Color(0.5, 0.3, 0.85, 0.5))
	mat_sibling = _overlay_mat(Palette.LINKED)      # linked copies, while you edit one
	mat_selected = _overlay_mat(Palette.SELECTED)      # what the Select tool picked
	mat_cut_hl.render_priority = 2
	mat_edge = StandardMaterial3D.new()
	mat_edge.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat_edge.albedo_color = Color(0.08, 0.08, 0.08)
	mat_edge.render_priority = 1
	mat_draft_edge = mat_edge.duplicate()
	mat_draft_edge.albedo_color = Color(0.6, 0.35, 0.0)


func _make_world() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.background_color = Color(0.86, 0.89, 0.92)
	if RenderingServer.get_current_rendering_method() != "gl_compatibility":
		# Forward+ (Metal) tone-maps the background: this renders the same colour as before
		env.background_color = Color(0.835, 0.88, 0.94)
		env.background_energy_multiplier = 0.9
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(1, 1, 1)
	env.ambient_light_energy = 0.42
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-55, -35, 0)
	sun.light_energy = 0.62
	add_child(sun)
	var fill := DirectionalLight3D.new()
	fill.rotation_degrees = Vector3(-20, 140, 0)
	fill.light_energy = 0.3
	add_child(fill)
	cam = Camera3D.new()
	cam.fov = 45
	cam.near = 0.005
	add_child(cam)
	bodies_root = Node3D.new(); bodies_root.name = "Confirmed"; add_child(bodies_root)
	drafts_root = Node3D.new(); drafts_root.name = "Drafts"; add_child(drafts_root)
	overlay = MeshInstance3D.new(); add_child(overlay)
	overlay_lines = MeshInstance3D.new(); add_child(overlay_lines)
	marker = MeshInstance3D.new()
	var sm := SphereMesh.new(); sm.radius = 0.006; sm.height = 0.012
	var mm := StandardMaterial3D.new(); mm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mm.no_depth_test = true; mm.albedo_color = Color(0.1, 0.6, 0.1)
	sm.material = mm
	marker.mesh = sm
	marker.visible = false
	add_child(marker)
	# ground grid + axes (model X red, Y green, Z blue, like SketchUp)
	grid_mat = pres.build_grid_and_axes(self)
	camera_rig.grid_mat = grid_mat
	camera_rig.pres = pres


# ---------------- mesh helpers ----------------
const LINE_PX := Presenter.LINE_PX          # width of edges and outlines, in points (doubled on a Retina screen)
var line_scale := 1.0         # physical pixels per point


func _lines(segs_m: PackedVector3Array, color: Color, width_pt := LINE_PX, bias := -1.0) -> MeshInstance3D:
	return pres.lines(segs_m, color, width_pt, bias)


static func _ekey(p: Vector3, q: Vector3) -> String: return Geo.edge_key(p, q)
static func feature_edges(tris: PackedVector3Array) -> PackedVector3Array: return Geo.feature_edges(tris)
static func unique_verts(tris: PackedVector3Array) -> PackedVector3Array: return Geo.unique_verts(tris)


# ---------------- tools ----------------
# Each tool is its own object in tools/ (T4); they all snap through inference.gd. This section only hands
# them the cursor, clicks and typed values.
var tools := {}                     # "rect" / "push" / "move" -> tool object
var tool_list: Array = []           # each tool's TOOL dictionary, in toolbar order (tool_registry.gd)
var tool_info := {}                 # tool id -> its TOOL dictionary
var tool_keys := {}                 # keycode -> tool id (keys.gd)
var infer                           # inference.gd: the one snapping engine
var tool_ctx                        # tool_context.gd: what every tool may use (T88)


func _make_tools() -> void:
	"""Every tool in tools/ that declares a TOOL (tool_registry.gd): adding a tool needs no edit here."""
	infer = Inference.new()
	infer.cam = cam
	infer.world = get_world_3d()
	infer.pres = pres
	infer.sel = sel
	infer.grid_enabled = func() -> bool: return grid_snap
	tool_ctx = _make_tool_context()
	var registry = load("res://tool_registry.gd")
	tool_list = registry.found()
	for p in registry.problems(tool_list): push_error("tools: " + p)
	for t in tool_list:
		tools[t["id"]] = t["script"].new()
		tools[t["id"]].setup_context(tool_ctx)
		tool_info[t["id"]] = t
		if t["key"] != KEY_NONE: tool_keys[t["key"]] = t["id"]


func _make_tool_context():
	"""Wire the capability owners and window callbacks shared by every tool."""
	return load("res://tool_context.gd").new({
		"infer": infer, "pres": pres, "sel": sel, "doc": doc, "measure": measure,
		"cursor": _cursor_pos,
		"tri_mesh": pres.tri_mesh, "line_mesh": pres.line_mesh, "overlay": overlay, "overlay_lines": overlay_lines,
		"materials": {"hover": mat_hover, "profile": mat_rect, "draft": mat_draft, "cut": mat_cut, "cut_highlight": mat_cut_hl},
		"show_marker": pres.show_marker, "hide_marker": func(): marker.visible = false,
		"push_filter": pres.draft_tests.filter if test_mode else Callable(),
		"refresh_tip": _update_tip, "clear_rejection": func(): reject_note = "", "show_rejection": _say_rejection,
		"refresh_hint": func(): ui_hint.text = tools[tool].hint(),
		"show_status": _say_status, "tool_active": func(id: String) -> bool: return tool == id,
		"new_board": func() -> bool: return new_board, "pick_list": func(rows, hover, remove): ui.show_pick_list(rows, hover, remove),
		"profile_strip": func(items, current, pick, new, add, manage): ui.show_profile_strip(items, current, pick, new, add, manage),
		"option_strip": func(title, rows, pick): ui.show_option_strip(title, rows, pick),
		"profile_editor": func(variant, entry, done): ui.open_profile_editor(variant, entry, done, measure.default_unit()),
		"appearance": appearance,
	})


# the tests reach these two by their old names
var move_state: Dictionary:
	get: return tools["move"].state
	set(v): tools["move"].state = v
var hover: Dictionary:
	get: return tools["push"].hover
	set(v): tools["push"].hover = v


func pick(screen: Vector2) -> Dictionary:
	return infer.pick(screen)


func snap(p: Dictionary, screen: Vector2) -> Dictionary:
	return infer.snap(p, screen)


func set_tool(t: String, from_shortcut := false) -> void:
	length_pending = {}
	tool = t
	for k in tools: tools[k].reset()
	vcb = ""
	measure.clear_last()
	pres.clear_guides()
	if ui_tip: ui_tip.visible = false
	marker.visible = false
	overlay.mesh = null; overlay_lines.mesh = null
	ui_hint.text = tools[t].hint()
	# set_pressed_no_signal skips the button group, so set every tool's button: only this one stays lit
	for k in ui.tool_buttons: ui.tool_buttons[k].set_pressed_no_signal(k == t)
	if from_shortcut:
		var screen := _cursor_pos()
		tools[t].shortcut_started(screen, ui.is_over_view(screen))
	ui.update_toolbar_hint(tools[t].toolbar_hint())
	_update_vcb()


func tool_move(screen: Vector2) -> void:
	if not length_pending.is_empty(): return
	tools[tool].mouse_moved(screen)
	_show_siblings(pick(screen).get("body", ""))
	_update_tip(screen)


func tool_click(screen: Vector2) -> void:
	if tool != "move": tools["move"].last_oid = ""
	tools[tool].click(screen)
	_update_vcb()


static func _rect_pts(origin: Vector3, x: Vector3, y: Vector3, du: float, dv: float) -> PackedVector3Array:
	return Geo.rect_points(origin, x, y, du, dv)


func _update_tip(screen: Vector2) -> void:
	if ui_tip == null: return
	ui.update_toolbar_hint(tools[tool].toolbar_hint())
	var txt: String = tools[tool].tip()
	if marker.visible and pres.marker_snap in ["on guide", "guide crossing", "centre"]:
		if not txt.ends_with(pres.marker_snap):
			if txt != "": txt += "\n"
			txt += pres.marker_snap
	var n := sel.siblings_of(hover_body).size()
	if n > 0 and (tool != "push" or not sel.outside_push_scope(hover_body)):
		txt = ((txt + "\n") if txt != "" else "") + "changes %d linked board%s" % [n + 1, "" if n == 0 else "s"]
	ui_tip.visible = txt != ""
	ui_tip.text = doc.readable_ids(txt)
	ui_tip.position = screen + Vector2(22, 20)


# ---------------- selection and context (selection.gd, A33b, T41) ----------------
# What a click stands for, the entered assembly or array, hidden boards and the board under the cursor live in
# selection.gd (`m.sel`); it adds hide / assembly / unlink ops through the document. These properties forward to it,
# while callers use m.sel.* directly for its methods. main draws what its signals say.
const Selection := preload("res://selection.gd")
var sel: Selection = Selection.new()
var selection: Array:
	get: return sel.selection
var context: String:                # "" outside; "assembly:<id>" or "row:<original>" inside
	get: return sel.context
var body_assembly: Dictionary:      # board id -> assembly id, "" if none
	get: return sel.body_assembly
var body_row: Dictionary:           # board id -> the original its array row was copied from, "" if none
	get: return sel.body_row
var body_mirror_plane: Dictionary:  # mirrored board id -> [point, normal] of its plane (model mm)
	get: return sel.body_mirror_plane
var body_family: Dictionary:        # board id -> its family (shared definition), "" if it isn't linked
	get: return sel.body_family
var body_array: Dictionary:         # board id -> the array it's a copy in, "" if none
	get: return sel.body_array
var body_hidden: Dictionary:        # board id -> true while it's hidden
	get: return sel.body_hidden
var show_hidden: bool:              # View > Hidden geometry: hidden boards ghosted and pickable
	get: return sel.show_hidden
var hover_body: String:             # the board under the cursor (Make unique / Detach / Hide act on it)
	get: return sel.hover_body
	set(v): sel.hover_body = v
var _plane_node: MeshInstance3D:    # the mirror plane, shown inside an entered mirror group (A11b; the presenter's)
	get: return pres.plane_node
var mat_hidden_ghost: StandardMaterial3D:
	get: return pres.mat_hidden_ghost


func _make_selection() -> void:
	sel.name = "Selection"
	sel.doc = doc
	sel.has_board = func(b): return body_tris.has(b)
	sel.drawing_owner = pres.profiles.drawing_owner
	add_child(sel)
	sel.selection_changed.connect(_on_selection_changed)
	sel.selection_changed.connect(func(): ui.model_history_panel.set_selection(selection))
	sel.context_changed.connect(_on_context_changed)
	sel.hidden_changed.connect(_on_hidden_changed)
	sel.links_changed.connect(pres.forget_siblings)
	sel.say.connect(_say_status)


func _on_context_changed() -> void:
	_apply_context()
	level_trail.display(sel.context_path())
	if context == "": ui_hint.text = tools[tool].hint()
	else: ui_hint.text = "Up or Esc goes up one level"


func _on_hidden_changed(by_op: bool) -> void:
	_apply_context()
	if by_op:
		if overlay != null: overlay.mesh = null
		pres.forget_siblings()
	else:
		menus.update_menu_checks()


func _apply_context() -> void: pres.apply_context()


func _on_selection_changed() -> void:
	doc.merge_board_scrubs(selection[0] if selection.size() == 1 else "")   # left a board: its Board history clicks become one (U06)
	if properties_panel != null and properties_panel.visible: _request_properties()
	pres.show_selection()
	ui.update_solid_button(menus.solid_ready())
	if not sel.selection.is_empty(): measure.stop_typing()   # selecting boards again gives Delete back to them (I48)


func _request_properties() -> void:
	if properties_panel == null or not properties_panel.visible: return
	properties_request += 1
	properties_seq = -1
	var unit := sel.inspection_unit()
	if unit.is_empty() or selection.is_empty() or selection[0] != str(properties_panel.data.get("body", "")):
		properties_panel.release_history()
	if unit.is_empty():
		properties_panel.message("Select a piece or a compound to inspect its properties.")
		return
	if in_flight or dirty or not opened:
		properties_panel.message("Waiting for FreeCAD…")
		return
	properties_panel.message("Reading properties…")
	var req := {"cmd": "inspect_properties", "model": model_path, "body": selection[0],
		"seq": seq, "request_id": properties_request}
	if unit.kind != "board":
		req["group"] = {"kind": unit.kind, "members": unit.bodies, "source": unit.id}
	client.send(req)

func _on_properties(resp: Dictionary) -> void:
	if properties_panel == null or not properties_panel.visible: return
	if int(resp.get("seq", -1)) != seq or in_flight or dirty: return
	if int(resp.get("request_id", -1)) != properties_request: return
	if not resp.get("ok", false):
		properties_panel.message(str(resp.get("error", "Could not read properties")))
		return
	if resp.get("model") != model_path: return
	if selection.is_empty() or resp.properties.body != selection[0]: return
	properties_seq = seq
	properties_panel.display(resp.properties)

func _edit_property(change: Dictionary) -> void:
	if properties_seq != seq or dirty or in_flight:
		_request_properties()
		return
	if selection.is_empty(): return
	var kind := str(change.get("type", "property_edit"))
	if kind == "rename":
		var target: Dictionary = properties_panel.data.get("summary", {}).get("rename", {})
		if properties_panel.data.body != selection[0] or target.get("kind") != change.get("kind") \
				or target.get("object_id") != change.get("object_id"): return
		change.erase("type")
	elif kind in ["move", "detach"]:              # a copy's typed position or Take out of the row (H285)
		if change.targets.any(func(b): return not selection.has(b)): return
		change.erase("type")
	elif kind == "array_number":                  # a row's Number (H292): each copy it adds gets a board ID, as ×N's do
		if not selection.has(change.body): return
		var made: Array = []
		for i in int(change.adding): made.append(doc.next_id("b"))
		change.erase("type")
		change.erase("adding")
		change["new_ids"] = made
	elif sel.inspection_unit().is_empty() or change.body != selection[0]: return
	var prediction := {}
	if change.has("rotation_draft"):
		var placement: Dictionary = change.rotation_draft
		change.erase("rotation_draft")
		prediction = tools["rotate"].property_prediction(change, placement)
	doc.add_op(kind, change, false, prediction)
	if not prediction.is_empty(): pres.show_selection()
	properties_panel.message("Applying property…")
	sync()

func _scrub_board(body: String, step: int, from_step: int) -> void:
	"""Board history in Properties (T312): one undo step per click while the board stays selected, one in all when you
	leave it (U06, `_on_selection_changed`). Unlike a typed value it doesn't wait for FreeCAD: the panel already
	shows the step."""
	if selection.is_empty() or selection[0] != body: return
	_scrub_op = doc.scrub_board(body, step, from_step)


func _apply_board_step(body: String, step: int, at: int, step_ops: Array) -> void:
	"""Right-click a grey step > Apply just this step (H446): a Board history action like a click (U06). The panel
	already shows it as step `at + 1`, with its wave."""
	if selection.is_empty() or selection[0] != body: return
	_scrub_op = doc.apply_board_step(body, step, at, step_ops)


var _scrub_op := {}     # the latest Board history click's op, whose answer ends the wave on its button (H425)

func _answer_scrub(resp: Dictionary) -> void:
	"""FreeCAD's answer for the latest Board history click: its button finishes green, or red with the reason (H425). A click
	no longer in the list (merged away, back where its run began) left the board on the step shown: green too."""
	if _scrub_op.is_empty() or properties_panel == null: return
	var op := _scrub_op
	_scrub_op = {}
	var step := int(op.at) + 1 if op.type == "board_apply_step" else int(op.step)   # where its button's wave runs
	for o in resp.get("result", {}).get("ops", []):
		if o.get("id", "") == op.id and o.get("status", "") != "ok":
			properties_panel.step_refused(str(op.body), step, doc.readable_ids(str(o.get("message", ""))))
			return
	properties_panel.step_confirmed(str(op.body), step)


func _select_from_panel(action: String, bid: String) -> void:
	"""The Properties panel's Select the row (from a copy) and Select Board 1 (from a row), H285."""
	if action == "select_row":
		var path := sel.context_path()
		var row_level := -1
		for i in path.size():
			if path[i].kind == "row": row_level = i
		if row_level > 0: sel.go_to_level(row_level - 1)
		elif sel.context.begins_with("row:"): sel.leave_context()
		sel.set_selection(sel.unit_of(bid).get("bodies", [bid]))
	elif action == "select_board":
		if sel.unit_of(bid).get("kind", "board") != "board": sel.enter_context_of(bid)
		sel.set_selection([bid])


# ---------------- linked boards (T12: A22c, I28, Q28, Q29) ----------------
# Copies share one definition: editing one edits all. While a tool is over a linked board its copies get a soft
# tint and the tooltip counts them; U (Edit > Make unique) frees the board under the cursor, Edit > Detach from
# array frees its position.


func _show_siblings(bid: String) -> void:
	hover_body = bid
	pres.show_siblings(sel.siblings_of(bid) if tool_info.get(tool, {}).get("show_links", false) else [])


func _say_status(txt: String) -> void:
	status.note(txt)


func _say_rejection(txt: String) -> void:
	reject_note = txt
	last_reject_note = txt
	feedback.record_rejection(txt)
	status.rejection(txt)


# ---------------- snapping visuals (the engine is inference.gd) ----------------
const SNAP_COLORS := Presenter.SNAP_COLORS   # the rendering constants are the presenter's (T88)


func _cursor_pos() -> Vector2:
	return cursor2d.position if test_mode and cursor2d != null else get_viewport().get_mouse_position()


# ---------------- axes ----------------
const AXIS_COLORS := Presenter.AXIS_COLORS

static func _axis_vec(ax: int) -> Vector3: return Geo.axis_vector(ax)
static func reflect_tris(tris: PackedVector3Array, p: Vector3, n: Vector3) -> PackedVector3Array: return Geo.reflect_tris(tris, p, n)
static func _mirror_tris(tris: PackedVector3Array, ax: int, c: float) -> PackedVector3Array: return Geo.mirror_triangles(tris, ax, c)

# ---------------- open, undo, sync (history.gd) ----------------
var history = load("res://history.gd").new(self)
func undo() -> void:
	ui.model_history_panel.close_chooser()
	var tip: Dictionary = ops.back() if not ops.is_empty() else {}
	history.undo(); measure.clear_last(); _update_vcb()
	var gone: bool = ops.is_empty() or ops.back().get("id", "") != tip.get("id", "")
	if doc.BOARD_HISTORY_OPS.has(tip.get("type", "")) and gone and properties_panel != null:   # a Board history click taken back (U06)
		properties_panel.show_step(str(tip.body), int(tip.get("prev_step", 0)))


func redo() -> void:
	var panel = ui.model_history_panel
	if not doc.history_blocked():
		var choices := doc.model_history_tree.redo_choices(doc.model_history_tree.current)
		if choices.size() > 1:
			if panel.chooser_open(): panel.choose_redo()
			else: ui.offer_history_redo(choices)
			return
	history.redo(); measure.clear_last(); _update_vcb()
	var tip: Dictionary = ops.back() if not ops.is_empty() else {}
	if properties_panel != null and doc.BOARD_HISTORY_OPS.has(tip.get("type", "")): properties_panel.show_step(str(tip.body), _shows(tip))


func _redo_history_choice(node: String) -> void:
	restore_history(node)
	measure.clear_last()
	_update_vcb()
	var tip: Dictionary = doc.model_history_tree.nodes[node].op
	if doc.BOARD_HISTORY_OPS.has(tip.type): properties_panel.show_step(str(tip.body), _shows(tip))


static func _shows(op: Dictionary) -> int:
	"""The step a Board history op leaves its board showing: a click's step; an Apply's new step, `at + 1` (H446)."""
	return int(op.at) + 1 if op.type == "board_apply_step" else int(op.step)


func _outline_property_step(id: String) -> void:
	var node: Dictionary = doc.model_history_tree.display_step(id)
	var op: Dictionary = node.get("op", {})
	var keys := [op.id] if not op.is_empty() else []
	if op.has("object"): keys.append("feature:" + str(op.object))
	if op.get("type", "") == "set_board_tip":
		if str(op.body) == str(properties_panel.data.get("body", "")):
			var steps: Array = properties_panel._steps()
			var step := int(op.step) - 1
			if step >= 0 and step < steps.size(): keys.append("feature:" + str(steps[step].feature))
	properties_panel.outline_history_step(keys)


func _history_affected(op: Dictionary) -> Array:
	if op.is_empty(): return []
	var kind: String = op.type
	var made: Array = op.get("new_ids", []).duplicate()
	if kind == "mirror" or op.get("copy", false): return made
	var plane: Dictionary = op.get("plane", {}).get("on", {})
	var target: Dictionary = op.get("target", {})
	var refs: Array = op.get("targets", []).duplicate()
	refs.append_array(op.get("reach", []))
	if kind == "rename":
		refs.append(op.object_id)
	else:
		refs.append(op.get("body", ""))
		refs.append(Document._read_dotted_path(op, "cut.body"))
		refs.append(target.get("face", op.get("face", plane)).get("body", ""))
		if target.has("rect") and kind != "new_board":
			var profile := doc.op_of(target.rect)
			refs.append(profile.get("plane", {}).get("on", {}).get("body", ""))
	for ref in refs:
		var id: String = ref.get("body", "") if ref is Dictionary else "" if ref == null else str(ref)
		if id.is_empty() or made.has(id): continue
		made.append(id)
		if not sel.body_family.has(id) and id.begins_with("a"):
			for member in sel.members_of(id):
				if not made.has(member): made.append(member)
		if kind in ["push_pull", "resize_stock", "fillet", "chamfer", "profile_cut", "profile_add",
				"hole", "property_edit", "set_material", "turn_grain"]:
			for sibling in sel.siblings_of(id):
				if not made.has(sibling): made.append(sibling)
	return made


func restore_history(node: String) -> void:
	if doc.history_blocked():
		_say_status("FreeCAD’s saved version is loading")
		return
	if node == doc.model_history_tree.current or not doc.model_history_tree.restorable(node): return
	set_tool(tool)   # leave the unfinished gesture before changing its model
	if doc.restore(node):
		status.waiting("● Restoring history… (%d ops)" % ops.size())


func _rebuild_rect_drafts() -> void: history._rebuild_rect_drafts()
func sync() -> void: history.sync()
func _on_worker(resp: Dictionary) -> void:
	if resp.get("cmd") == "hello":
		if not resp.get("ok", false) or worker.worker_of(resp, client.port) == "" or not Units.set_facts(resp.get("facts")):
			status.worker_message("✗ couldn't load shared facts from the FreeCAD worker")
			return
		var contracts = resp.get("op_contracts")
		if contracts is Dictionary:
			op_contracts = contracts
			doc.op_contracts = op_contracts
		var presets = resp.get("profiles")
		if presets is Dictionary: ProfileLibrary.presets = presets
		if resp.get("holes") is Dictionary: tools["hole"].set_presets(resp["holes"])
		_init_preferences()
		if not opened and not measure.units_user_set:
			measure.units = measure.default_units()
		tools["polygon"].apply_waiting_for_sides()
		menus.update_units_menu()
		_update_vcb()
		print("NAPKIN hello received (%d ms after launch)" % Time.get_ticks_msec())
		return
	if not Units.has_facts(): return
	var command: String = resp.get("cmd", "")
	var open_current: bool = command == "open" and resp.get("ok", false) and doc.is_current_open(resp)
	var tree := doc.model_history_tree
	if command in ["sync", "replay"] and resp.get("ok", false) and doc.in_flight \
			and Document.seq_of(resp) == doc.in_flight_seq:
		tree.note_reply(doc.in_flight_seq, resp.result)
	if command == "saved" and resp.get("model", "") == model_path.simplify_path():
		tree.note_saved(int(resp.get("rev", 0)))
	history._on_worker(resp)
	if open_current:
		tree.note_saved_baseline(saved_rev, doc.history_confirmed)
		ui.model_history_panel.invalidate()
	if resp.get("cmd") == "open" and opened and measure.waiting_for_startup_units:
		measure.apply_waiting_for_facts()


func _on_answered(resp: Dictionary) -> void:
	history.apply_answer(resp)
	var is_reload: bool = resp.get("cmd", "") == "reload"
	if is_reload:
		prompts.on_reloaded(resp)
		doc.model_history_tree.note_saved_baseline(int(resp.get("rev", 0)), "")
		ui.model_history_panel.invalidate()
	else:
		pres.capture_history_confirmation(resp)
		_answer_scrub(resp)
		if rejections.reject_note != "": feedback.record_rejection(rejections.reject_note)
	var result: Dictionary = resp if is_reload else resp.result
	sel.update_level_paths(result.get("level_paths", {}))


static func _ops_key(list: Array) -> String: return Document.ops_key(list)


# ---------------- the frame & rejections (rejections.gd) ----------------
const DEFAULT_BASE := Presenter.DEFAULT_BASE   # a board's colour before FreeCAD says (tools start waves with it)
var rejections = load("res://rejections.gd").new(self)
var reject_note: String:
	get: return rejections.reject_note
	set(v): rejections.reject_note = v
var last_reject_note: String:        # the latest rejection message (kept for tests; the status bar clears on your next action)
	get: return rejections.last_reject_note
	set(v): rejections.last_reject_note = v
var force_reject_next: bool:
	get: return rejections.force_reject_next
	set(v): rejections.force_reject_next = v


func _process(delta: float) -> void:
	movie_clock += delta
	worker.watch_worker(delta)
	if not held_resp.is_empty():
		var waited: float = movie_clock - float(sent_clock.get(int(held_resp["seq"]), movie_clock))
		if waited * 1000.0 >= float(held_resp["wall_ms"]):
			var r := held_resp
			held_resp = {}
			r["_released"] = true
			_on_worker(r)
	pres.step_waves(delta)


func _on_rejected(o: Dictionary, w, drop_now: Array) -> void:
	rejections._on_rejected(o, w, drop_now)
	var step: Dictionary = doc.model_history_tree.nodes.get(o.id, {})
	if step.get("failed", false):
		step["reason"] = doc.readable_ids(str(o.get("message", "FreeCAD refused this action")))


# ---------------- the FreeCAD worker (T6) ----------------
var worker = load("res://worker_process.gd").new(self, status)
var _first_open := true

# The window <-> worker protocol's version (docs/protocol.md): bump it when a message or shared-file field changes.
var op_contracts: Dictionary = {}   # op_type -> {"creates", "refers_to"} from hello (H298)


func _send_open() -> void:
	doc.send_open()


func _on_link_down() -> void:
	if worker.worker_pid > 0 or opened:
		status.worker_message("● lost the FreeCAD worker - reconnecting")


func _on_link_up(first: bool) -> void:
	if first: return
	if not Units.has_facts(): client.send({"cmd": "hello"})
	doc.on_link_up()
	measure.on_link_up()


func _exit_tree() -> void:
	worker.shutdown_worker()


var prompts = load("res://save_prompts.gd").new(self, status)


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		prompts.request_close()


# ---------------- model files (model_files.gd, T8) ----------------
const SETTINGS := ModelFiles.SETTINGS
var files := ModelFiles.new(self, status)
var _model_before: String:
	get: return files._model_before
	set(v): files._model_before = v
func _beside_project(rel: String) -> String: return ModelFiles._beside_project(rel)
func switch_model(path: String, fresh := false) -> void: files.switch_model(path, fresh)
func _reset_model_state() -> void: files._reset_model_state()


# ---------------- preferences (live_preferences.gd, I63, T111) ----------------
const PREFERENCES_PATH := LivePreferences.PREFERENCES_PATH
const PREFERENCES_KEY := LivePreferences.PREFERENCES_KEY
var live_prefs := LivePreferences.new(self)
var preferences_path: String:
	get: return live_prefs.preferences_path
	set(v): live_prefs.preferences_path = v
var prefs: Preferences:
	get: return live_prefs.prefs
	set(v): live_prefs.prefs = v
var _prefs_timer: Timer:
	get: return live_prefs._prefs_timer
	set(v): live_prefs._prefs_timer = v
func _init_preferences() -> void: live_prefs._init_preferences()
func _start_preferences() -> void: live_prefs._start_preferences()
func _apply_preferences(values: Dictionary) -> void: live_prefs._apply_preferences(values)
func _open_preferences() -> void: live_prefs._open_preferences()


func new_window() -> void:
	"""Another window on a new Untitled model, sharing this window's FreeCAD worker (W13)."""
	var docs := OS.get_system_dir(OS.SYSTEM_DIR_DOCUMENTS).path_join("Napkin")
	DirAccess.make_dir_recursive_absolute(docs)
	var path := ""
	for i in range(2, 1000):
		path = docs.path_join("Untitled %d.FCStd" % i)
		if not FileAccess.file_exists(path): break
	var args := OS.get_cmdline_args()             # the engine's own arguments (--path when run from source)
	args.append("--")
	for a in OS.get_cmdline_user_args():
		if not (a.begins_with("--model=") or a.begins_with("--out=")): args.append(a)
	args.append("--model=" + path)
	var pid := OS.create_process(OS.get_executable_path(), args)
	print("NAPKIN new window pid %d on %s" % [pid, path])


# ---------------- drawing export ----------------
var drawing_pending := false

func export_drawing() -> void:
	drawing_pending = true
	doc.request_drawing()


func _run_drawing_script() -> void:
	"""drawing.py OUTDIR MODEL.FCStd (H249), with FreeCAD's own python (it has Qt for the PDF; the system python3
	has neither Qt nor CairoSVG). It takes ~1 s, so it runs beside the window (G01) and the status line says when
	it's done."""
	if drawing_script == "":
		status.drawing("no drawing script to write the PDF (--drawing=<path to drawing.py>)")
		return
	var python := "python3"
	if worker.freecad_path != "" and FileAccess.file_exists(worker.freecad_path.get_base_dir().path_join("python")):
		python = worker.freecad_path.get_base_dir().path_join("python")
	var t0 := Time.get_ticks_msec()
	var outdir := out_dir                   # this model's, even if the window switches model meanwhile
	var proc := OS.execute_with_pipe(python, [drawing_script, outdir, model_path], false)
	if proc.is_empty():
		status.drawing("✗ drawing failed: couldn't start %s" % python)
		return
	status.drawing("… making the drawing")
	while OS.is_process_running(proc.pid):
		await get_tree().create_timer(0.05).timeout
	var code := OS.get_process_exit_code(proc.pid)
	var said: String = proc.stdio.get_as_text().strip_edges()
	var err: String = proc.stderr.get_as_text().strip_edges()
	var ms := Time.get_ticks_msec() - t0
	if code != 0:
		var lines := err.split("\n") if err != "" else said.split("\n")
		status.drawing("✗ drawing failed: %s" % lines[lines.size() - 1])
	elif FileAccess.file_exists(outdir.path_join("drawing.pdf")):
		status.drawing("✓ drawing written to %s/drawing.pdf (%d ms)" % [outdir, ms])
	else:
		status.drawing("✓ %s (%d ms)" % [said.trim_prefix("DRAWING: "), ms])


# ---------------- input ----------------
# Keys go to keys.gd (T75), camera input to camera_rig.gd (T113).
var keys = load("res://keys.gd").new()


func _make_keys() -> void:
	keys.name = "Keys"
	keys.m = self
	keys.appearance = appearance
	keys.bind_menu(menus.run)
	add_child(keys)


func _input(e: InputEvent) -> void:
	feedback.record_input(e)
	if feedback.is_open(): return
	if keys.before_gui(e): get_viewport().set_input_as_handled()     # Tab / Option in Push/Pull (I40)


var finish_reference_click := false  # the release of the click that picked a Properties reference is eaten too

func _unhandled_input(e: InputEvent) -> void:
	if feedback.is_open(): return
	if ui.profile_editor != null and ui.profile_editor.handle_key(e):
		get_viewport().set_input_as_handled()
		return
	if e is InputEventKey and e.pressed and not e.echo:
		var panel = ui.model_history_panel
		if e.keycode == KEY_Y and (e.meta_pressed or e.ctrl_pressed) and not e.alt_pressed and not e.shift_pressed:
			panel.cycle_size()
			get_viewport().set_input_as_handled()
			return
		if panel.choose_key(e):
			get_viewport().set_input_as_handled()
			return
	if e is InputEventMouseButton and e.pressed: ui.model_history_panel.close_chooser()
	if (e is InputEventKey and e.pressed) or (e is InputEventMouseButton and e.pressed): length_pending = {}
	if fx_test and cursor2d != null and (e is InputEventMouseMotion or e is InputEventMouseButton) \
			and e.position.distance_to(cursor2d.position) > 0.5:
		return       # tests: the real pointer over the window isn't the test's cursor; ignore it
	if finish_reference_click and e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
		finish_reference_click = false
		if not e.pressed: return
	if properties_panel.visible and properties_panel.picking_axis >= 0:   # Properties: pick a face to fit to
		if e is InputEventKey and e.pressed and e.keycode == KEY_ESCAPE:
			properties_panel.cancel_pick()
			_request_properties()
			return
		if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT:
			if e.pressed:
				finish_reference_click = true
				var hit := pick(e.position)
				var near: Dictionary = infer.point(e.position, str(properties_panel.data.body))
				if near.get("kind", "") in ["midpoint", "on edge", "endpoint"] and properties_panel.data.boards.has(near.body):
					hit = near
				properties_panel.pick_reference(hit)
			return
	if (e is InputEventPanGesture or e is InputEventMagnifyGesture) and _repeat_gesture(e):
		return       # Godot 4.6 hands an injected gesture over twice in the same frame (seen in tests); act once
	if camera_rig.handle_input(e):
		return
	if e is InputEventMouseButton:
		if e.button_index == MOUSE_BUTTON_LEFT and e.pressed and e.double_click:
			tools[tool].double_click(e.position)
		elif e.button_index == MOUSE_BUTTON_LEFT and e.pressed:
			measure.stop_typing()      # picking in the view again gives Delete back to the model (I48)
			tool_click(e.position)
		elif e.button_index == MOUSE_BUTTON_LEFT:
			tools[tool].release(e.position)
			_update_vcb()
	elif e is InputEventMouseMotion:
		tool_move(e.position)
	elif e is InputEventKey and e.pressed and not e.echo:
		keys.press(e)


var _last_gesture := ""


func _repeat_gesture(e: InputEventGesture) -> bool:
	var amount: Variant = e.delta if e is InputEventPanGesture else e.factor
	var sig := "%d|%s|%s|%s|%s" % [Engine.get_process_frames(), e.get_class(), amount, e.position, e.shift_pressed]
	if sig == _last_gesture: return true
	_last_gesture = sig
	return false

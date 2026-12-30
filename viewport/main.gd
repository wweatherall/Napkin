extends Node3D
## Napkin: tool-first viewport. Records an op log; FreeCAD (worker) catches up.
## Model space = Z-up millimetres (what the op log uses). Godot space = Y-up metres.
##
## Composition root: scene nodes, labels (ui_hint, ui_tip, ui_saved), status, m.cam, input dispatch to keys.gd /
## camera_rig.gd, tool picking, model switching, worker reply wiring. Runtime-loads tools and tests
## while those preload Main, avoiding preload cycles; tool_context, tool_geometry, inference and appearance never
## reference Main.
## Entry points: _ready, _make_tools, _make_tool_context, undo, redo,
## restore_history.

const Computer := preload("res://computer.gd")
const Palette := preload("res://palette.gd")
const Commands := preload("res://commands.gd")
const Status := preload("res://status.gd")
const WorkerClient := preload("res://worker_client.gd")
const Exports := preload("res://exports.gd")
const RenderExport := preload("res://render_export.gd")
const PropertiesController := preload("res://properties_controller.gd")
const Geo := preload("res://tool_geometry.gd")
const Inference := preload("res://inference.gd")
const Presenter := preload("res://presenter.gd")
const Rejections := preload("res://rejections.gd")
const Preferences := preload("res://preferences.gd")
const LivePreferences := preload("res://live_preferences.gd")
const ModelFiles := preload("res://model_files.gd")
const Units := preload("res://units.gd")
const ProfileLibrary := preload("res://profile_library.gd")
const Tool := preload("res://tools/tool.gd")
const LeftHand := preload("res://left_hand.gd")

# ---------------- state ----------------
# The model's actions and their sync with FreeCAD live in the document controller (document.gd, A31, T39): callers
# read `m.doc.ops`, `m.doc.seq`, ...; `m.doc.replace_ops(list)` installs a list for loading and tests.
const Document := preload("res://document.gd")
var doc: Document = Document.new()
var status := Status.new()
var mismatch_log := preload("res://mismatch_log.gd").new()
var prompts = load("res://save_prompts.gd").new(self, status, doc)
var files := ModelFiles.new(self, doc, status, prompts)
var appearance = load("res://appearance.gd").new(doc, _beside_project)
var menus = load("res://menus.gd").new(self, doc, files.switch_model)
var ui = load("res://ui.gd").new(self)
var level_trail: ScrollContainer
var tool := "rect"
var grid_snap := true
var new_board := false       # a shape pulled off a face makes a component (A49); ⌥ joins, B makes a separate board
# The measurements box (typed values, `typing`, lengths FreeCAD is working out) lives in measure_box.gd (T75);
# tools and tests write m.measure.vcb; `apply_vcb()` stays.
var measure = load("res://measure_box.gd").new()
var frames = load("res://frame_meter.gd").new(func() -> String: return tool)    # frame times, for the status bar and feedback (H803)
func apply_vcb() -> void: measure.apply()


func set_units(spec: String) -> bool:
	return measure.set_units(spec, true)


func current_units() -> String:
	return measure.units if measure != null else Units.DEFAULT_SPEC

var drawing_script := ""
var test_mode := false
var pips := false                 # --pips: the Pips walker game on top (pips/pips.gd)
var pips_debug := false           # --pips-debug: tutorial debug mode (desktop only; never in web build)
var shots_dir := ""

var cam: Camera3D
var camera_rig = load("res://camera_rig.gd").new(self)
var touch: Node

var bodies_root: Node3D
var drafts_root: Node3D
var overlay: MeshInstance3D
var overlay_lines: MeshInstance3D
var marker: MeshInstance3D

# What's on screen (boards' triangles, corners, edges and cuts; drafts; confirmed boards; remembered states; waves)
# is composed by the presenter (A33b, T41). Callers use each drawing owner's API.
var pres = Presenter.new()
func _register_rect(op: Dictionary) -> void: pres.profiles.register_rect(op)


func _make_presenter() -> void:
	pres.name = "Presenter"
	pres.m = self
	pres.sel = sel
	pres.frames = frames
	pres.appearance = appearance
	pres.document = doc
	pres.grid.current_units = current_units
	pres.grid.snaps_to_grid = func() -> bool: return grid_snap
	pres.grid.drawing = func() -> Dictionary: return tools[tool].drawing_plane() if tools.has(tool) else {}
	pres.grid.pointer = _cursor_pos
	pres.grid.step_at = func(point: Vector3, on: String) -> float: return infer.step_at(point, on)
	menus.bind_solids(sel, pres, ui)
	pres.mismatch_log = mismatch_log
	pres.drawing_touch = func() -> Dictionary:
		var drawing = tools[tool].get("state") if tool != "" else null
		return drawing.get("touch", {}) if drawing is Dictionary else {}
	if mismatch_log.enabled(test_mode): doc.mismatch_log = mismatch_log   # save checks (H281)
	add_child(pres)
	pres.waves.rejection_finished.connect(rejections.on_wave_finished)


var fx_points := {}           # op id -> model point where the operation ended (wave origin)
const TEST_GESTURE_DEVICE := -42
var fx_test := false
var suite := ""           # --<name>test: the test suite tests.gd runs ("quick", "face", ...)
var true_latency := false   # recording: hold each FreeCAD reply until the video clock has run FreeCAD's real time
var movie_clock := 0.0
var held_resp: Dictionary = {}
var fast_test := false    # --fast: any suite at the quick test's pace (T48; not for recordings)
const OVERLAY_BIAS := 0.001  # tunable: How far highlights, drafts and lines are pulled toward the camera, as a fraction of their distance (invisible; beats flicker). (W11, W12)
const DRAFT_ALPHA := 0.55  # tunable [draft_alpha]: Opacity of draft (unconfirmed) boards. (W05)
var overlay_bias := OVERLAY_BIAS
var line_scale := 1.0         # physical pixels per point
var grid_mat: ShaderMaterial
var caption: Label
var draft_bboxes: Dictionary:   # predicted bounds read by the recorded suites
	get: return pres.draft_layer.draft_tests.bounds
var preload_path := ""
var cursor2d: Node2D

var client: WorkerClient
var properties: PropertiesController
var properties_panel: PanelContainer:
	get: return ui.properties_panel

var ui_hint: Label
var ui_sync: Label:                  # status label used by the test harness and recorded suites
	get: return status.label
var ui_tip: Label
var ui_badge: Label     # H680: the active tool's mode (copy "+", mirror, joined / separate) beside the cursor
var ui_saved: Label                 # quiet 'Saving…' / 'Saved' (Q22): the wave means accepted, this means on disk
var saved_shown: Array = []         # tests: what the indicator has said, in order (T45: fast saves can't be missed)

signal confirmed(seq_no: int)

var mat_draft: StandardMaterial3D
var mat_cut: StandardMaterial3D
var mat_rect: ShaderMaterial
var mat_hover: ShaderMaterial
var mat_cut_hl: ShaderMaterial    # cuts lying on a face
var mat_sibling: ShaderMaterial   # linked copies of the board you're editing
var mat_selected: ShaderMaterial  # selected boards
var mat_face: ShaderMaterial      # a face offered or locked to: the hover's colour, standing still
var mat_pull: ShaderMaterial      # a live pull, and a live cut (T578)
var mat_pull_cut: ShaderMaterial
var mat_plane: StandardMaterial3D  # mirror-plane visuals
var mat_edge: StandardMaterial3D
var mat_draft_edge: StandardMaterial3D


# ---------------- coordinates ----------------
# The pure functions live in tool_geometry.gd (T88 step 0); these wrappers keep the old names for main.gd, the
# presenter, panels and tests until each moves to Geo itself.
static func m2g(p: Vector3) -> Vector3: return Geo.m2g(p)
static func arr3(v: Vector3) -> Array: return Geo.arr3(v)

func _from_launch_dir(path: String) -> String:
	"""A relative output path is relative to where the command ran, not to viewport/ (Godot's folder after --path):
	H290 and H291 found their shots under viewport/."""
	var launch_dir := OS.get_environment("PWD")
	return launch_dir.path_join(path) if path.is_relative_path() and launch_dir != "" else path


func _read_args(args: PackedStringArray) -> int:
	"""Set what the command line asks for; returns --port's number (a worker already running there, tests), else -1."""
	var port := -1
	for a in args:
		if a.begins_with("--model="): doc.model_path = a.substr(8)
		elif a.begins_with("--out="): doc.out_dir = _from_launch_dir(a.substr(6))
		elif a.begins_with("--drawing="): drawing_script = a.substr(10)
		elif a.begins_with("--shots="): shots_dir = _from_launch_dir(a.substr(8))
		elif a.begins_with("--port="): port = int(a.substr(7))
		elif a.begins_with("--freecad="): worker.freecad_path = a.substr(10)
		elif a.begins_with("--worker="): worker.worker_script = a.substr(9)
		elif a.begins_with("--worker-log="): worker.worker_log = _from_launch_dir(a.substr(13))
		elif a.begins_with("--shared-port="): worker.SHARED_PORT = int(a.substr(14))
		elif a.begins_with("--preload="): preload_path = a.substr(10)
		elif a == "--play": Commands.start_play_only()
		elif a == "--pips": pips = true              # the Pips game on top (pips/pips.gd, spike)
		elif a == "--pips-debug":
			pips = true
			pips_debug = true
		elif a == "--test": test_mode = true
		elif a == "--assembly": files.assembly = true        # Napkin Assembly (A62); the app finds it by its own name
		elif a == "--true-latency": true_latency = true
		elif a == "--fast": fast_test = true
		elif a == "--nobias": overlay_bias = 0.0
		elif a.begins_with("--") and a.ends_with("test"):      # --<name>test runs tests.gd's suite <name>
			suite = a.trim_prefix("--").trim_suffix("test")
			test_mode = true
			fx_test = true
	return port


# ---------------- setup ----------------
func _ready() -> void:
	var status_label := status.create_label()
	appearance.status.connect(_say_status)
	appearance.library_loaded.connect(menus.build_materials_menu)
	appearance.wood_selected.connect(menus.update_wood_checks)
	appearance.wood_selected.connect(func(_key: String): set_tool("paint"))
	_make_presenter()
	files.assembly = OS.get_executable_path().get_file().begins_with(ModelFiles.APP_NAMES[true])
	var port := _read_args(OS.get_cmdline_user_args())
	if OS.has_feature("web"): ThemeDB.fallback_font.fallbacks = [load("res://fonts/symbols.ttf")]      # a page can't borrow the system's
	# The app redraws only when something on screen changes (project.godot, William 2026-12-06: idle Napkin used half a
	# core). Tests keep drawing every frame, as their timing and shots were tuned for.
	if test_mode:
		OS.low_processor_usage_mode = false
		Computer.system = "macOS"      # the words a check reads are the same on every computer (computer.gd)
	files.out_root = doc.out_dir if doc.out_dir != "" else ProjectSettings.globalize_path("user://out")
	if doc.model_path == "":
		doc.model_path = (files.out_root + "/model.FCStd") if test_mode else files._last_model()
	if files.assembly:            # every path names a project: its model lives in the project folder's .napkin/
		var picked := doc.model_path
		doc.model_path = ModelFiles.project_model(picked)
		if doc.model_path == "": doc.model_path = files._last_model()
		DirAccess.make_dir_recursive_absolute(doc.model_path.get_base_dir())
	doc.out_dir = files.out_root if test_mode else files._out_for(doc.model_path)
	DirAccess.make_dir_recursive_absolute(doc.out_dir)
	if drawing_script == "" and not test_mode:
		drawing_script = _beside_project("worker/drawing.py")
	if port < 0:
		port = 0 if OS.has_feature("web") else worker.pick_worker()      # a page starts its own worker (links/js_link.gd)

	line_scale = maxf(1.0, DisplayServer.screen_get_scale())
	Inference.line_scale = line_scale
	get_window().content_scale_factor = line_scale        # the interface at its proper size on a Retina screen
	_make_materials()
	_make_world()
	_make_tools()                 # after the world: inference and the tool context take the camera and overlays
	_make_keys()
	ui.run_menu = menus.run
	ui.feedback_open = feedback.is_open
	files.measure = measure
	files.rejections = rejections
	measure.status = status
	pres.history_pictures.history_source_camera = cam
	pres.bodies_root = bodies_root
	pres.drafts_root = drafts_root
	pres.profile_material = mat_rect
	pres.history_pictures.history_document = doc
	pres.history_pictures.history_affected = _history_affected
	ui.make_ui(doc, restore_history, measure, mat_draft.albedo_color,
		_history_affected, pres.history_pictures.history_picture, status_label, status.create_bar(), pres.lines)
	status.working_changed.connect(ui.show_export_working)
	frames.connect_tree(get_tree())
	frames.attach(ui_saved.get_parent())
	live_prefs.frames = frames
	var global_history = ui.model_history_panel
	files.open_completed.connect(global_history.invalidate)
	doc.project_written.connect(files.on_project_written)
	global_history.redo_chosen.connect(_redo_history_choice)
	pres.history_pictures.history_picture_changed.connect(global_history.picture_changed)
	feedback.bind_ui(ui.root, frames)
	menus.bind_feedback(feedback.open)
	menus.bind_zoom(camera_rig.zoom_to_fit)
	menus.bind_unfinished(_unfinished)
	camera_rig.view_area = ui.view_area
	camera_rig.properties_panel = ui.properties_panel
	menus.make_menus()
	files._set_title()
	if not test_mode: files._remember_model(doc.model_path)
	client = WorkerClient.new()
	client.message_check = worker.new_message_check()
	add_child(client)
	doc.name = "Document"
	doc.client = client
	exports = Exports.new(doc, client, status)
	doc.drawing_sent.connect(exports.on_drawing_sent)
	files.model_resetting.connect(exports.model_changed)
	var render := RenderExport.new(doc, exports, cam, _beside_project("tools/render.py"))
	menus.bind_exports(exports, render, status)
	prompts.on_close = render.stop
	prompts.units_spec = func() -> String: return measure.units
	doc.start_fresh = test_mode and suite != "heavy"
	add_child(doc)
	doc.model_opened.connect(measure.on_opened)
	doc.model_opened.connect(func(_resp, adopt):
		if adopt: pres.board_view.rebuild_history_drawings())
	doc.model_opened.connect(func(_resp, adopt): camera_rig.model_opened(adopt))
	open_drawing = load("res://open_drawing.gd").new(self)
	doc.history_changed.connect(func(): tools[tool].document_changed(false))
	doc.idle.connect(func(): tools[tool].document_changed(true))
	ui.properties_panel.outline_requested.connect(func(body: String, object: String): open_drawing.open(body, {"object": object}))
	doc.op_added.connect(global_history.capture_action_name)
	doc.op_added.connect(pres.history_pictures.capture_history_action)
	doc.op_added.connect(pres.profiles.region_pushed)
	properties = PropertiesController.new(doc, sel, ui.properties_panel, pres.ties)
	properties.edge_editor = tools["fillet"]
	properties.show_edge_base = pres.board_view.show_edge_base
	properties.restore_edge_base = pres.board_view.restore_edge_base
	properties.rotation_prediction = tools["rotate"].property_prediction
	properties.triangles = func(id: String) -> PackedVector3Array: return pres.body_tris.get(id, PackedVector3Array())
	properties.light_tokens = pres.light_tokens
	pres.ties.tape_broken.connect(ui.properties_panel.crumble_chip)
	properties.rotation_drafted.connect(pres.show_selection)
	ui.properties_panel.affected_changed.connect(pres.show_siblings)
	ui.properties_panel.tape_target_changed.connect(_arm_tape)      # tape links: a length cell, then the tape
	ui.properties_panel.tape_requested.connect(func() -> void: set_tool("guide", true))
	tools["guide"].on_tape = func(tape: Dictionary) -> void:
		if taping_a_pull():
			end_pull_tape(tape)         # H620: the reading is the pull's length
			return
		ui.properties_panel.submit_tape(tape)
		_arm_tape()
	files.model_resetting.connect(properties.invalidate)
	files.model_resetting.connect(menus.reset_trim)
	files.model_resetting.connect(tool_ctx.draw_plane.drop)
	doc.history_selected.connect(func(_redone): menus.reset_trim())
	doc.op_added.connect(func(_op): menus.reset_trim())
	doc.reload_started.connect(menus.reset_trim)
	global_history.row_hovered.connect(properties.outline_history_step)
	doc.sync_started.connect(_on_sync_started)
	doc.sync_started.connect(func(): pres.guide_layer.rebuild_guides(doc.ops))
	doc.sync_started.connect(func(): pres.profiles.apply_drawing_edits(doc.ops, doc.consumed_rects()))
	if true_latency:
		doc.requests.clock = func() -> int: return int(movie_clock * 1000.0)
		doc.defer_sync_reply = _hold_recorded_reply
	doc.answered.connect(_on_answered)
	doc.prediction_ready.connect(pres.draft_layer.draw_prediction)
	doc.predictions_restored.connect(pres.draft_layer.restore_predictions)
	measure.mismatch_log = mismatch_log
	doc.sync_failed.connect(status.sync_failed)
	doc.steps_refused.connect(func(ids):
		for id in ids: rejections.on_rejected({"id": id}, [])
		status.rejection(rejections.reject_note))
	doc.save_changed.connect(ui.update_saved)
	prompts.name = "SavePrompts"
	add_child(prompts)
	doc.close_ready.connect(prompts.close_now)
	doc.close_blocked.connect(prompts.ask_close)
	get_tree().set_auto_accept_quit(false)       # closing waits for the latest save first (I55, prompts.request_close)
	doc.op_removed.connect(pres.board_view.on_op_removed)
	doc.removed.connect(pres.board_view.on_removed)
	doc.history_selected.connect(pres.board_view.on_history_selected)
	doc.history_notice.connect(status.quiet)
	doc.undo_floor_reached.connect(func(): status.error("✗ can't undo past changes made in FreeCAD (yet)"))
	doc.redone.connect(func(): _say_catching_up("↷ redone"))
	doc.outside_waiting.connect(prompts.on_outside_waiting)
	doc.outside_conflict.connect(prompts.on_outside_conflict)
	doc.reload_started.connect(prompts.on_reload_started)
	doc.outside_failed.connect(prompts.on_outside_failed)
	doc.outside_keep_failed.connect(prompts.on_outside_keep_failed)
	doc.outside_actions_landed.connect(prompts.on_outside_actions_landed)
	doc.kept_mine.connect(prompts.on_kept_mine)
	_make_selection()
	level_trail = preload("res://level_trail.gd").new()
	ui.root.add_child(level_trail)
	ui.bind_level_trail(level_trail)
	level_trail.level_pressed.connect(func(index: int):
		open_drawing.close()
		sel.go_to_level(index))
	_bind_worker_replies()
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
	doc.send_open()
	if DisplayServer.get_name() != "headless":
		RenderingServer.frame_post_draw.connect(_on_first_frame, CONNECT_ONE_SHOT)
	if DisplayServer.is_touchscreen_available():
		var touch_layer := CanvasLayer.new()
		touch_layer.layer = 5
		add_child(touch_layer)
		touch = load("res://touch.gd").new(cam, camera_rig, ui,
			func() -> bool:
				var active_tool = tools.get(tool)
				return active_tool != null and active_tool.in_gesture(),
			func() -> void: set_tool(tool))
		add_child(touch)
		touch.make_pad(touch_layer)
	if pips:
		var script = load("res://pips/pips.gd")
		if script == null or not script.can_instantiate():
			push_error("Pips failed to load (in a fresh worktree, run Godot --headless --path viewport --import first)")
			if test_mode:
				get_tree().quit(1)
				return
		else:
			var pips_node = script.new(self, doc, status, ui, sel, measure, worker, camera_rig)
			pips_node.debug_requested = pips_debug and not OS.has_feature("web")
			add_child(pips_node)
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
	var mats: Array = [mat_draft, mat_cut, mat_plane, mat_rect, mat_hover, mat_cut_hl, mat_sibling, mat_selected, mat_pull]
	for mat in mats:
		var mi := MeshInstance3D.new()
		var am := ArrayMesh.new()
		var arr := []; arr.resize(Mesh.ARRAY_MAX); arr[Mesh.ARRAY_VERTEX] = tri
		arr[Mesh.ARRAY_NORMAL] = PackedVector3Array([Vector3.BACK, Vector3.BACK, Vector3.BACK])
		am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		am.surface_set_material(0, mat)
		mi.mesh = am
		holder.add_child(mi)
	var ahead := Geo.g2m(cam.global_position - cam.global_transform.basis.z * 0.5)
	var lines := pres.lines(PackedVector3Array([ahead, ahead + Vector3(0.001, 0, 0)]), Palette.DRAFT_EDGE)
	add_child(lines)
	for i in 3: await get_tree().process_frame
	holder.queue_free()
	# The confirmation wave shaders stalled the first Push/Pull's draft (H266: 200 ms, 13 with both ready). Each takes
	# ~100 ms to prepare, so they go one a frame after the window's first draw, which would otherwise grow by them.
	var face: ShaderMaterial = pres.waves.board_material(true)
	var speck := MeshInstance3D.new()
	speck.mesh = pres.tri_mesh(PackedVector3Array([ahead, ahead + Vector3(0.001, 0, 0), ahead + Vector3(0, 0, 0.001)]), face)
	add_child(speck)
	await get_tree().process_frame
	speck.material_override = pres.waves.board_material(false)
	await get_tree().process_frame
	lines.material_override = pres.waves.line_material()
	for i in 3: await get_tree().process_frame
	speck.queue_free(); lines.queue_free()


func _overlay_mat(col: Color) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = preload("res://overlay.gdshader")
	m.set_shader_parameter("color", col)
	m.set_shader_parameter("bias", overlay_bias)
	return m


func _make_materials() -> void:
	mat_draft = pres.selection_view.see_through(Palette.DRAFT_FILL)
	mat_draft.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat_cut = mat_draft.duplicate()
	mat_cut.albedo_color = Palette.CUT    # violet: red is kept for rejections
	mat_plane = mat_draft.duplicate()
	mat_plane.albedo_color = Palette.MIRROR_PLANE
	mat_plane.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat_rect = _overlay_mat(Palette.DRAWING_FILL)
	mat_hover = _overlay_mat(Palette.HOVER)
	mat_hover.render_priority = 2
	mat_cut_hl = _overlay_mat(Palette.CUT_HIGHLIGHT)
	mat_sibling = _overlay_mat(Palette.LINKED_FILL)      # linked copies, while you edit one
	pres.selection_view.mat_sibling = mat_sibling
	mat_selected = _overlay_mat(Palette.SELECTED)      # what the Select tool picked
	mat_cut_hl.render_priority = 2
	mat_face = mat_hover.duplicate()
	mat_pull = _overlay_mat(Palette.PULL)
	mat_pull_cut = _overlay_mat(Color(Palette.CUT, Palette.PULL.a))
	for mat in [mat_pull, mat_pull_cut]:
		mat.set_shader_parameter("rising", true)
		mat.render_priority = 2
	mat_edge = StandardMaterial3D.new()
	mat_edge.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat_edge.albedo_color = Palette.BOARD_EDGE
	mat_edge.render_priority = 1
	mat_draft_edge = mat_edge.duplicate()
	mat_draft_edge.albedo_color = Palette.DRAFT_EDGE


func apply_palette() -> void:
	"""Push live Palette colours into cached materials, overlays, grid, UI and panels (H728)."""
	if mat_draft != null: mat_draft.albedo_color = Palette.DRAFT_FILL
	if mat_cut != null: mat_cut.albedo_color = Palette.CUT
	if mat_plane != null: mat_plane.albedo_color = Palette.MIRROR_PLANE
	if mat_rect != null: mat_rect.set_shader_parameter("color", Palette.DRAWING_FILL)
	for mat in [mat_hover, mat_face]:
		if mat != null: mat.set_shader_parameter("color", Palette.HOVER)
	if mat_pull != null: mat_pull.set_shader_parameter("color", Palette.PULL)
	if mat_pull_cut != null: mat_pull_cut.set_shader_parameter("color", Color(Palette.CUT, Palette.PULL.a))
	if mat_cut_hl != null: mat_cut_hl.set_shader_parameter("color", Palette.CUT_HIGHLIGHT)
	if mat_sibling != null: mat_sibling.set_shader_parameter("color", Palette.LINKED_FILL)
	if mat_selected != null: mat_selected.set_shader_parameter("color", Palette.SELECTED)
	if mat_edge != null: mat_edge.albedo_color = Palette.BOARD_EDGE
	if mat_draft_edge != null: mat_draft_edge.albedo_color = Palette.DRAFT_EDGE
	if pres != null:
		pres.apply_palette()
	if ui != null:
		ui.apply_palette()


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
	mm.no_depth_test = true; mm.albedo_color = Palette.SNAP_ENDPOINT
	sm.material = mm
	marker.mesh = sm
	marker.visible = false
	add_child(marker)
	# ground grid + axes (model X red, Y green, Z blue, like SketchUp)
	pres.grid.line_scale = line_scale
	grid_mat = pres.grid.build_grid_and_axes(self)
	camera_rig.grid_mat = grid_mat
	camera_rig.grid = pres.grid
	camera_rig.pres = pres
	camera_rig.sel = sel
	camera_rig.fit_on_open = not test_mode


# ---------------- tools ----------------
# Each tool is its own object in tools/ (T4); they all snap through inference.gd. This section only hands
# them the cursor, clicks and typed values.
var tools := {}                     # "rect" / "push" / "move" -> tool object
var tool_list: Array = []           # each tool's TOOL dictionary, in toolbar order (tool_registry.gd)
var tool_info := {}                 # tool id -> its TOOL dictionary
var tool_keys := {}                 # keycode -> tool id (keys.gd)
var infer                           # inference.gd: the one snapping engine
var open_drawing                    # open_drawing.gd: opens the drawing a step was made from (H864)
var tool_ctx                        # tool_context.gd: what every tool may use (T88)


func _make_tools() -> void:
	"""Every tool in tools/ that declares a TOOL (tool_registry.gd): adding a tool needs no edit here."""
	infer = Inference.new()
	infer.frames = frames
	infer.cam = cam
	infer.world = get_world_3d()
	infer.pres = pres
	infer.sel = sel
	infer.grid_enabled = func() -> bool: return grid_snap
	infer.snap_held = func() -> bool:
		if LeftHand.keys_enabled and keys != null and not keys.is_mid_action() and LeftHand.place_printing("J") != KEY_NONE: return false   # idle, J gives way only where it is one of the places
		return Input.is_key_pressed(Inference.NO_SNAP_KEY)
	tool_ctx = _make_tool_context()
	var registry = load("res://tool_registry.gd")
	tool_list = registry.found()
	for p in registry.problems(tool_list): push_error("tools: " + p)
	for t in tool_list:
		tools[t["id"]] = t["script"].new()
		tools[t["id"]].setup_context(tool_ctx)
		tool_info[t["id"]] = t
		if t["key"] != KEY_NONE: tool_keys[t["key"]] = t["id"]
	tool_list = tool_list.filter(func(t): return not t.get("hidden", false))


func _make_tool_context():
	"""Wire the capability owners and window callbacks shared by every tool."""
	var materials := {"hover": mat_hover, "profile": mat_rect, "draft": mat_draft, "cut": mat_cut, "cut_highlight": mat_cut_hl}
	pres.draft_layer.materials = materials
	pres.face_material = mat_face
	pres.selection_view.mat_selected = mat_selected
	pres.light.overlay = overlay
	pres.light.hover_material = mat_hover
	pres.light.selected_material = mat_selected
	pres.light.pull_materials = {"draft": mat_pull, "cut": mat_pull_cut}
	pres.light.pointer = func() -> Dictionary: return infer.pick(_cursor_pos())
	return load("res://tool_context.gd").new({
		"infer": infer, "pres": pres, "profiles": pres.profiles, "cuts": pres.cuts,
		"guides": pres.guide_layer, "drafts": pres.draft_layer, "light": pres.light, "sel": sel, "doc": doc, "measure": measure,
		"cursor": _cursor_pos,
		"tri_mesh": pres.tri_mesh, "line_mesh": pres.line_mesh, "overlay": overlay, "overlay_lines": overlay_lines,
		"materials": materials,
		"show_marker": pres.show_marker, "hide_marker": func(): marker.visible = false,
		"push_filter": pres.draft_layer.draft_tests.filter if test_mode else Callable(),
		"refresh_tip": _update_tip, "clear_rejection": func(): rejections.reject_note = "", "show_rejection": _say_rejection,
		"refresh_hint": func(): ui_hint.text = _hint_of(tool),
		"show_status": _say_status, "tool_active": func(id: String) -> bool: return tool == id,
		"new_board": func() -> bool: return new_board, "pick_list": func(rows, hover, remove): ui.show_pick_list(rows, hover, remove),
		"profile_strip": func(items, current, pick, new, add, manage): ui.show_profile_strip(items, current, pick, new, add, manage),
		"option_strip": func(title, rows, pick): ui.show_option_strip(title, rows, pick),
		"profile_editor": func(variant, entry, done): ui.open_profile_editor(variant, entry, done, measure.default_unit()),
		"appearance": appearance,
		"open_drawing": func(body, of): open_drawing.open(body, of), "leave_drawing": func(): open_drawing.close(),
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


func _hint_of(id: String) -> String:
	"""The tool's hint, and the key that holds snapping off (T393)."""
	if LeftHand.keys_enabled:
		var j := "  ·  hold J: no snapping" if LeftHand.place_printing("J") == KEY_NONE else ""
		return tools[id].hint() + "  ·  %s: fly / lock" % LeftHand.fly_keys_label() + j
	return tools[id].hint() + "  ·  hold J: no snapping"


## H620 (T391): T mid-pull measures with the Guide tool's two clicks (or a typed distance) while the pull stays as it
## was; the reading becomes the pull's length, a live tape link. Esc comes back to the pull (`end_pull_tape` with no tape).
func taping_a_pull() -> bool:
	return tools["guide"].tape_for.get("who", "") == "pull"


func begin_pull_tape() -> void:
	tool = "guide"
	measure.vcb = ""
	tools["guide"].reset()
	tools["guide"].tape_for = {"who": "pull"}
	ui_hint.text = _hint_of("guide")
	_update_tip(_cursor_pos())


func end_pull_tape(tape := {}) -> void:
	tools["guide"].reset()
	tools["guide"].tape_for = {}
	tool = "push"
	measure.vcb = ""
	pres.guide_layer.clear_guides()
	tools["push"].press_reset()
	ui_hint.text = _hint_of("push")
	if tape.is_empty():
		tools["push"].mouse_moved(_cursor_pos())      # back in the pull, as it was
	else:
		tools["push"].take_tape(tape)
	measure.update()


func set_tool(t: String, from_shortcut := false) -> void:
	if properties != null: properties.cancel_edges()
	menus.reset_trim()
	tools["guide"].tape_for = {}
	measure.length_pending = {}
	if tool != t and tools.has(tool): tools[tool].left()
	tool = t
	tools[t].chosen()
	show_levels()
	for k in tools: tools[k].reset()
	measure.vcb = ""
	measure.clear_last()
	if keys != null: keys.clear_idle_size()
	pres.guide_layer.clear_guides()
	if ui_tip: ui_tip.visible = false
	if ui_badge: ui_badge.visible = false
	marker.visible = false
	overlay.mesh = null; overlay_lines.mesh = null
	if t == "guide":
		tools["guide"].tape_for = ui.properties_panel.arm_tape()
	else:
		ui.properties_panel.forget_tape_target()
	ui_hint.text = _hint_of(t)
	# set_pressed_no_signal skips the button group, so set every tool's button: only this one stays lit
	for k in ui.tool_buttons: ui.tool_buttons[k].set_pressed_no_signal(k == t)
	ui.on_tool_changed(t)
	if from_shortcut:
		var screen := _cursor_pos()
		tools[t].shortcut_started(screen, ui.is_over_view(screen))
	ui.update_toolbar_hint(tools[t].toolbar_hint())
	measure.update()


func _arm_tape() -> void:
	"""A length cell clicked (or let go) in Properties while the tape is out: its first measurement goes there."""
	if tool != "guide" or taping_a_pull(): return
	tools["guide"].tape_for = ui.properties_panel.arm_tape(false)
	ui_hint.text = tools["guide"].hint()


func tool_move(screen: Vector2) -> void:
	if properties.edge_input(screen, false): return
	if not measure.length_pending.is_empty(): return
	frames.start("hover")
	tools[tool].mouse_moved(screen)
	_show_siblings(pick(screen).get("body", ""))
	_update_tip(screen)
	frames.stop("hover")


func _press_tool(press: Callable, screen: Vector2) -> void:
	"""A press the tool's gesture didn't end with (it hasn't gone anywhere yet) can still become the drag that ends it:
	tap, then press there and drag, as trackpads teach."""
	var t = press.get_object()
	var going: bool = t.in_gesture()
	press.call(screen)
	if going and t.in_gesture(): t.press_started(screen)


func tool_click(screen: Vector2) -> void:
	if properties.edge_input(screen, true): return
	for k in tools:          # a click elsewhere ends retyping any other tool's last action
		if k != tool: tools[k].forget_last()
	var before := [sel.context, doc.ops.size(), sel.selection.duplicate()]
	frames.start("click")
	_press_tool(tools[tool].click, screen)
	frames.stop("click")
	# A click the tool didn't use (nothing started, made or picked), outside the entered level, leaves it as Esc does
	# (T433). A drawing tool's click on empty space starts drawing, so it stays inside; Select has its own rule.
	if tool != "select" and sel.context != "" and before == [sel.context, doc.ops.size(), sel.selection] \
			and not tools[tool].in_gesture():
		tools["select"].leave_outside(screen)
	measure.update()


func _update_tip(screen: Vector2) -> void:
	if ui_tip == null: return
	ui.update_toolbar_hint(tools[tool].toolbar_hint())
	if ui_badge != null:
		var word: String = tools[tool].mode_badge()
		ui_badge.visible = word != ""
		ui_badge.text = word
		ui_badge.position = screen + Vector2(14, -30)
	var txt: String = tools[tool].tip()
	if marker.visible and pres.marker_snap in ["on guide", "guide crossing", "intersection", "centre", "top", "bottom"] \
			and not (tool == "rotate" and pres.marker_snap == "centre"):     # its marker's colour says it (H876)
		if not txt.ends_with(pres.marker_snap):
			if txt != "": txt += "\n"
			txt += pres.marker_snap
	var body := sel.hover_body
	var action := "changes "
	if tool == "push":
		if tools[tool].busy():
			body = tools[tool].linked_edit_body()
			if body == "": body = tools[tool].pulled_body()
		elif not sel.outside_push_scope(body):
			action = ""
	if tools[tool].edits_from_outside() and sel.outside_push_scope(body):
		# From outside its row an edit lands on this board only (I103, I124, A73): say how to reach every copy.
		if sel.siblings_of(body).size() > 0:
			var paired := sel.is_mirror_group(sel.body_assembly.get(body, ""))
			txt += ("\n" if txt != "" else "") + "%s this board only · double-click into the %s to %s %s" % [
				"adds to" if tool == "push" else "changes", "mirrored pair" if paired else "row",
				"add to" if tool == "push" else "change", "both sides" if paired else "every copy"]
		body = ""
	var n := sel.siblings_of(body).size()
	if n > 0 and tools[tool].level().is_empty():      # in an open drawing the copies' colour alone says it (H864)
		txt += ("\n" if txt != "" else "") + action + "%d linked boards" % (n + 1)
	ui_tip.visible = txt != ""
	ui_tip.text = doc.readable_ids(txt)
	if not ui_tip.visible: return
	ui_tip.reset_size()
	var room := get_viewport().get_visible_rect().end - ui_tip.size - Vector2(8, 40)
	var at := screen + Vector2(22, 20)
	if at.x > room.x: at.x = screen.x - ui_tip.size.x - 22
	if at.y > room.y: at.y = screen.y - ui_tip.size.y - 20
	ui_tip.position = at.max(Vector2(8, 8))


# ---------------- selection and context (selection.gd, A33b, T41) ----------------
# What a click stands for, the entered assembly or array, hidden boards and the board under the cursor live in
# selection.gd (`m.sel`); it adds hide / assembly / unlink ops through the document. These properties forward to it,
# while callers use m.sel.* directly for its methods. main draws what its signals say.
const Selection := preload("res://selection.gd")
var sel: Selection = Selection.new()


func _make_selection() -> void:
	sel.name = "Selection"
	sel.doc = doc
	sel.has_board = func(b): return pres.body_tris.has(b)
	sel.everything = func(): return pres.body_tris.keys() + pres.profiles.drawing_ids().filter(func(id): return pres.profiles.drawing_owner(id) != null)
	sel.drawing_owner = pres.profiles.drawing_owner
	sel.drawing_with = pres.profiles.touching
	sel.sides_without = pres.profiles.sides_without
	doc.op_added.connect(sel.note_drawn)
	add_child(sel)
	sel.selection_changed.connect(_on_selection_changed)
	sel.selection_changed.connect(func(): ui.model_history_panel.set_selection(sel.selection))
	sel.context_changed.connect(_on_context_changed)
	sel.hidden_changed.connect(_on_hidden_changed)
	sel.links_changed.connect(func(): pres.selection_view.forget_siblings())
	sel.say.connect(_say_status)


func _on_context_changed() -> void:
	if menus != null and menus.solid_preview_active(): menus.cancel_solid_preview()
	if tools.has(tool) and not tools[tool].level().is_empty() and sel.entered_board() != tools[tool].body: set_tool("select")
	_apply_context()
	show_levels()
	if sel.context == "": ui_hint.text = _hint_of(tool)
	else: ui_hint.text = "Up or Esc goes up one level; a click on empty space outside leaves it"


func show_levels() -> void:
	"""The breadcrumb: the levels entered, and the drawing open below them (H864)."""
	var own: Dictionary = tools[tool].level() if tools.has(tool) else {}
	level_trail.display(sel.context_path() + ([] if own.is_empty() else [own]))


func _on_hidden_changed(by_op: bool) -> void:
	_apply_context()
	if by_op:
		if overlay != null: overlay.mesh = null
		pres.selection_view.forget_siblings()
	else:
		menus.update_menu_checks()


func _apply_context() -> void: pres.apply_context()


func _unfinished() -> String:
	"""What Select All would cut short, and how to end it; "" when nothing is."""
	if tools[tool].in_gesture() or taping_a_pull(): return "Finish this first, or press Esc, to select everything"
	if not tools[tool].level().is_empty(): return "Press Esc to leave this drawing before selecting everything"
	return "Press Return to use the size typed, or Esc, before selecting everything" if measure.vcb != "" else ""


func _on_selection_changed() -> void:
	if menus != null and menus.solid_preview_active(): menus.cancel_solid_preview()
	pres.show_selection()
	show_centre_lines()
	ui.update_solid_button(menus.solid_ready())
	if not sel.selection.is_empty(): measure.stop_typing()   # selecting boards again gives Delete back to them (I48)


# ---------------- linked boards (T12: A22c, I28, Q28, Q29) ----------------
# Copies share one definition: editing one edits all. While a tool is over a linked board its copies get a soft
# tint and the tooltip counts them; U (Edit > Make unique) frees the selected boards, else the one under the cursor;
# Edit > Detach from array frees its position.


func _show_siblings(bid: String) -> void:
	if tools.has(tool) and not tools[tool].level().is_empty(): bid = sel.entered_board()      # what changes, wherever the pointer is
	sel.hover_body = bid
	if tools.has(tool) and not tools[tool].in_gesture(): show_centre_lines()
	if not ui.properties_panel.affected_boards.is_empty():
		pres.show_siblings(ui.properties_panel.affected_boards)
		return
	pres.show_siblings(sel.siblings_of(bid) if tool_info.get(tool, {}).get("show_links", false) else [])


func show_centre_lines() -> void:
	"""The dotted centre lines of the spun boards selected or under the pointer (H864); an open drawing has its own."""
	if tools[tool].level().is_empty(): pres.centre_lines.show_for(sel.selection + [sel.hover_body], _cursor_pos())
	else: pres.centre_lines.clear()


func _say_status(txt: String) -> void:
	if doc != null: doc.flush_sync()
	status.note(txt)


func _say_rejection(txt: String) -> void:
	rejections.note_refusal(txt)
	feedback.record_rejection(txt)
	status.rejection(txt)


func _cursor_pos() -> Vector2:
	return cursor2d.position if test_mode and cursor2d != null else get_viewport().get_mouse_position()


# ---------------- history controls ----------------
func undo() -> void:
	if tools[tool].take_back(): return
	menus.reset_trim()
	ui.model_history_panel.close_chooser()
	var undone := doc.undo()
	measure.clear_last(); measure.update()
	properties.on_history_undone(undone)


func redo() -> void:
	var panel = ui.model_history_panel
	if not doc.history_blocked():
		var choices := doc.model_history_tree.redo_choices(doc.model_history_tree.current)
		if choices.size() > 1:
			if panel.chooser_open(): panel.choose_redo()
			else: ui.offer_history_redo(choices)
			return
	doc.redo(); measure.clear_last(); measure.update()
	properties.show_history_tip(doc.ops.back() if not doc.ops.is_empty() else {})


func _redo_history_choice(node: String) -> void:
	restore_history(node)
	measure.clear_last()
	measure.update()
	properties.show_history_tip(doc.model_history_tree.nodes[node].op)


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
				"hole", "property_edit", "edit_drawing", "delete_step", "change_edges", "set_material", "turn_grain"] and not op.get("outside", false):
			for sibling in sel.siblings_of(id):
				if not made.has(sibling): made.append(sibling)
	return made


func restore_history(node: String) -> void:
	# Leave the unfinished gesture only if the document can select the requested step.
	if doc.restore(node, func(): set_tool(tool)):
		status.waiting("● Restoring history… (%d ops)" % doc.ops.size())


func _on_sync_started() -> void:
	var message := "↶ undone" if pres.board_view.predicted_undo else "● draft"
	pres.board_view.predicted_undo = false
	_say_catching_up(message)


func _say_catching_up(what: String) -> void:
	status.waiting("%s - %s (%d ops)" % [what, "on hold until FreeCAD's save is settled" if doc.holding() else "FreeCAD catching up", doc.ops.size()])


# ---------------- worker replies ----------------
func _bind_worker_replies() -> void:
	client.reply_handlers = {
		"hello": _on_hello,
		"focus": func(_resp): DisplayServer.window_move_to_foreground(),
		"open": files.on_open_reply,
		"export_progress": menus.on_export_progress,
	}.merged(doc.reply_handlers())
	for cmd in ["export_3mf", "export_web", "export_plans", "export_glb"]: client.reply_handlers[cmd] = exports.on_reply
	client.reply_handlers["sync"] = func(resp):       # a sync's answer is a drawing's too, when it asked for one
		doc.on_sync_reply(resp)
		exports.on_reply(resp)
	client.unhandled_error.connect(func(reason): status.worker_message("✗ worker error: %s" % reason))


func _on_hello(resp: Dictionary) -> void:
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
	if not doc.opened and not measure.units_user_set:
		measure.units = measure.default_units()
	tools["polygon"].apply_waiting_for_sides()
	menus.update_units_menu()
	measure.update()
	print("NAPKIN hello received (%d ms after launch)" % Time.get_ticks_msec())


func _on_answered(resp: Dictionary) -> void:
	frames.start("mesh")
	var is_reload: bool = resp.get("cmd", "") == "reload"
	var result: Dictionary = resp if is_reload else resp.result
	if is_reload:
		measure.on_reloaded(resp)
		pres.board_view.apply_reload(resp)
		prompts.on_reloaded(resp)
		ui.model_history_panel.invalidate()
	else:
		var ok_note: String = pres.board_view.apply_sync(result, rejections, status)
		camera_rig.fit_opened()
		menus.on_solid_answer(result.ops)
		if tool == "fillet": tools[tool].on_cut_answer(result.ops)
		var prefs_note: String = live_prefs._startup_prefs_problem
		if status.sync_answer(doc.last_sync_ms, result.get("how", "") == "rebuilt",
				rejections.reject_note, ok_note, prefs_note if prefs_note != "" else files.project_note):
			if prefs_note != "": live_prefs._startup_prefs_problem = ""
			else: files.project_note = ""
		confirmed.emit(doc.seq)
		pres.history_pictures.capture_history_confirmation(resp)
		properties.on_sync_applied(result)
		if rejections.reject_note != "": feedback.record_rejection(rejections.reject_note)
	sel.update_level_paths(result.get("level_paths", {}))
	show_centre_lines()
	frames.stop("mesh")


# ---------------- the frame & rejections (rejections.gd) ----------------
var rejections := Rejections.new(doc, pres.waves)
var _layout_poll_t := 0.0


func _keys_elsewhere() -> bool:
	"""A field, a dialog or the profile editor has the keyboard: the left-hand keys do nothing, and none lights."""
	if feedback != null and feedback.is_open(): return true
	if ui != null and ui.profile_editor != null and ui.profile_editor.visible: return true
	if live_prefs != null and live_prefs._window != null and is_instance_valid(live_prefs._window) and live_prefs._window.visible and live_prefs._window.has_focus(): return true
	var vp := get_viewport()
	if vp != null:
		var fo := vp.gui_get_focus_owner()
		if fo is LineEdit or fo is TextEdit: return true
	return false


func keys_now() -> Dictionary:
	"""What the key overlay shows now; {} while something else has the keyboard and covers the view."""
	if feedback != null and feedback.is_open() or ui.profile_editor != null and ui.profile_editor.visible: return {}
	return keys.now() if tools.has(tool) and measure != null else {}


func refresh_left_hand() -> void:
	LeftHand.refresh_layout()
	if ui != null:
		ui.update_tool_tips()
		if ui.key_overlay != null:
			ui.key_overlay.refresh()
	if menus != null:
		menus.update_tool_labels()
	if ui_hint != null and tools.has(tool):
		ui_hint.text = _hint_of(tool)


func _process(delta: float) -> void:
	movie_clock += delta
	worker.watch_worker(delta)
	if not held_resp.is_empty():
		if doc.requests.waited_ms(int(held_resp["seq"])) >= int(held_resp["wall_ms"]):
			var r := held_resp
			held_resp = {}
			r["_released"] = true
			client.dispatch_reply(r)
	frames.start("waves")
	pres.step_waves(delta)
	frames.stop("waves")
	pres.light.step(delta)
	if LeftHand.keys_enabled:
		_layout_poll_t += delta
		if _layout_poll_t >= 0.5:
			_layout_poll_t = 0.0
			if LeftHand.refresh_layout():
				refresh_left_hand()
		keys.sync_action_boundary()       # every frame: a move that starts or ends under a held key stops the flight at once
		keys.poll_hold()
		if camera_rig.is_flying():
			if _keys_elsewhere():
				camera_rig.stop_fly()
			elif camera_rig.step_fly(delta, Input.is_key_pressed(KEY_SHIFT) or ui.key_overlay.pressed_special.has("shift")):
				# The model moved under a still pointer: what it's over changes as if the mouse had moved
				if not (camera_rig.orbiting or camera_rig.panning or menus.trim_panel_open()) and ui.is_over_view(_cursor_pos()):
					tool_move(_cursor_pos())
		if ui != null and ui.key_overlay != null:
			frames.start("overlay")
			ui.key_overlay.refresh()
			frames.stop("overlay")
	elif camera_rig.is_flying():
		camera_rig.stop_fly()


func _hold_recorded_reply(resp: Dictionary) -> bool:
	if not resp.get("ok", false) or not resp.has("wall_ms") or resp.get("_released", false):
		return false
	held_resp = resp
	return true


# ---------------- the FreeCAD worker (T6) ----------------
var worker = load("res://worker_process.gd").new(self, status, mismatch_log)
var feedback = load("res://feedback.gd").new(self, doc, sel, measure, worker, ui, rejections, pick, _say_status, pres, camera_rig)

var op_contracts: Dictionary = {}   # op_type -> {"creates", "refers_to"} from hello (H298)


func _on_link_down() -> void:
	doc.on_link_down()
	if exports.link_lost(): return
	if worker.worker_pid > 0 or doc.opened:
		status.worker_message("● lost the FreeCAD worker - reconnecting")


func _on_link_up(first: bool) -> void:
	if first: return
	if not Units.has_facts(): client.send({"cmd": "hello"})
	doc.on_link_up()
	measure.on_link_up()


func _on_first_frame() -> void:
	print("NAPKIN window ready (%d ms after launch)" % Time.get_ticks_msec())


func _exit_tree() -> void:
	if RenderingServer.frame_post_draw.is_connected(_on_first_frame):
		RenderingServer.frame_post_draw.disconnect(_on_first_frame)
	if feedback != null:
		feedback.shutdown()
	var pips_node := get_node_or_null("Pips")
	if pips_node != null and pips_node.get("debug") != null:
		pips_node.debug.shutdown()
	worker.shutdown_worker()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		prompts.request_close()
	elif what in [NOTIFICATION_APPLICATION_FOCUS_OUT, NOTIFICATION_WM_WINDOW_FOCUS_OUT]:
		if keys != null: keys.reset_held()
		if camera_rig != null: camera_rig.stop_fly()
		if ui != null and ui.key_overlay != null: ui.key_overlay.clear_pressed()
	elif what in [NOTIFICATION_APPLICATION_FOCUS_IN, NOTIFICATION_WM_WINDOW_FOCUS_IN]:
		if LeftHand.keys_enabled and LeftHand.refresh_layout():
			refresh_left_hand()


# ---------------- model files (model_files.gd, T8) ----------------
func _beside_project(rel: String) -> String: return ModelFiles._beside_project(rel)


# ---------------- preferences (live_preferences.gd, I63, T111) ----------------
const PREFERENCES_PATH := LivePreferences.PREFERENCES_PATH
var live_prefs := LivePreferences.new(self)
func _init_preferences() -> void: live_prefs._init_preferences()
func _start_preferences() -> void: live_prefs._start_preferences()
func _apply_preferences(values: Dictionary) -> void: live_prefs._apply_preferences(values)
func _open_preferences() -> void: live_prefs._open_preferences()


func new_window() -> void:
	"""Another window on a new Untitled model, sharing this window's FreeCAD worker (W13)."""
	var docs := OS.get_system_dir(OS.SYSTEM_DIR_DOCUMENTS).path_join(ModelFiles.APP_NAMES[files.assembly])
	DirAccess.make_dir_recursive_absolute(docs)
	var path := ""
	for i in range(2, 1000):
		path = docs.path_join("Untitled %d.FCStd" % i)
		if files.assembly:            # a new project never moves into a folder already there, project or not
			path = ModelFiles.project_model(path.get_basename())
			var folder := path.get_base_dir().get_base_dir()
			if not DirAccess.dir_exists_absolute(folder) and not FileAccess.file_exists(folder): break
		elif not FileAccess.file_exists(path): break
	var args := OS.get_cmdline_args()             # the engine's own arguments (--path when run from source)
	args.append("--")
	for a in OS.get_cmdline_user_args():
		if not (a.begins_with("--model=") or a.begins_with("--out=")): args.append(a)
	args.append("--model=" + path)
	var pid := OS.create_process(OS.get_executable_path(), args)
	print("NAPKIN new window pid %d on %s" % [pid, path])


# ---------------- drawing export ----------------
var exports: Exports

func export_drawing() -> void:
	var export := exports.start("Drawing", "Making the drawing…", -1.0, true)
	if export == null: return
	exports.wait_for_sync(export, _run_drawing_script)
	doc.request_drawing()


func _run_drawing_script(_resp: Dictionary, export: Exports.Run) -> void:
	"""drawing.py OUTDIR MODEL.FCStd [DESTDIR] --paper=<Export's pick> (H249, T278), with FreeCAD's own python (it
	has Qt for the PDF; the system python3 has neither Qt nor CairoSVG). It takes ~1 s, so it runs beside the window
	(G01) and the status line says when it's done."""
	if drawing_script == "":
		exports.failed(export, "no drawing script to write the PDF (--drawing=<path to drawing.py>)")
		return
	var python := "python3"
	if worker.freecad_path != "" and FileAccess.file_exists(worker.freecad_path.get_base_dir().path_join("python")):
		python = worker.freecad_path.get_base_dir().path_join("python")
	var t0 := Time.get_ticks_msec()
	var outdir := export.outdir                        # its own model's, even if the window switches model meanwhile
	var model_path := export.model
	var dest_dir := outdir if test_mode else model_path.get_base_dir()
	var args := [drawing_script, outdir, model_path]
	if dest_dir != "" and dest_dir != outdir:
		args.append(dest_dir)
	args.append("--paper=" + menus.drawing_paper)        # Export's paper pick (T278); drawing.py fits the scale to it
	var proc := OS.execute_with_pipe(python, args, false)
	if proc.is_empty():
		exports.failed(export, "✗ drawing failed: couldn't start %s" % python)
		return
	var output := PackedByteArray()
	while OS.is_process_running(proc.pid):
		await get_tree().create_timer(0.05).timeout
		output.append_array(_read_pipe(proc.stdio))
		var count := drawing_sheet_count(output.get_string_from_utf8())
		if count.y > 0: exports.drawing_sheets(export, count.x, count.y)
	output.append_array(_read_pipe(proc.stdio))
	var code := OS.get_process_exit_code(proc.pid)
	var said := "\n".join(Array(output.get_string_from_utf8().split("\n")).filter(func(l): return not l.begins_with("SHEET "))).strip_edges()
	var err: String = proc.stderr.get_as_text().strip_edges()
	var ms := Time.get_ticks_msec() - t0
	var pdf_path := outdir.path_join("drawing.pdf") if dest_dir == outdir or dest_dir == "" else dest_dir.path_join(model_path.get_file().get_basename() + "_drawing.pdf")
	if code != 0:
		var lines := err.split("\n") if err != "" else said.split("\n")
		exports.failed(export, "✗ drawing failed: %s" % lines[lines.size() - 1])
	elif FileAccess.file_exists(pdf_path):
		var shown := not test_mode and OS.shell_open(pdf_path) == OK
		exports.done(export, "✓ drawing written to %s%s (%d ms)" % [pdf_path, " (opened)" if shown else "", ms])
	else:
		exports.done(export, "✓ %s (%d ms)" % [said.trim_prefix("DRAWING: "), ms])


static func _read_pipe(pipe: FileAccess) -> PackedByteArray:
	"""What the program has written since the last read."""
	var out := PackedByteArray()
	while true:
		var some := pipe.get_buffer(4096)
		if some.is_empty(): return out
		out.append_array(some)
	return out


static func drawing_sheet_count(said: String) -> Vector2i:
	"""(done, total) from drawing.py's last whole `SHEET done/total` line; (0, 0) before the first (H793)."""
	var lines := said.split("\n")
	for i in range(lines.size() - 2, -1, -1):        # the last piece has no newline yet
		if not lines[i].begins_with("SHEET "): continue
		var parts := lines[i].substr(6).split("/")
		if parts.size() == 2: return Vector2i(int(parts[0]), int(parts[1]))
	return Vector2i.ZERO


# ---------------- input ----------------
# Keys go to keys.gd (T75), camera input to camera_rig.gd (T113).
var keys = load("res://keys.gd").new()


func _make_keys() -> void:
	keys.name = "Keys"
	keys.m = self
	keys.bind_menu(menus.run)
	keys.bind_camera_rig(camera_rig)
	keys.bind_measure(measure)
	add_child(keys)


func _sync_overlay_key(e: InputEventKey) -> void:
	if ui == null or ui.key_overlay == null: return
	var phys := LeftHand.physical_of(e)
	if e.pressed and _keys_elsewhere(): return
	if not LeftHand.place_of(phys).is_empty():
		ui.key_overlay.set_key_pressed(phys, e.pressed)
	match e.keycode:
		KEY_SHIFT: ui.key_overlay.set_special_pressed("shift", e.pressed)
		KEY_ALT: ui.key_overlay.set_special_pressed("option", e.pressed)
		KEY_CTRL, KEY_META: ui.key_overlay.set_special_pressed(Computer.key_id(e.keycode), e.pressed)
		KEY_TAB: ui.key_overlay.set_special_pressed("tab", e.pressed)
		KEY_SPACE: ui.key_overlay.set_special_pressed("space", e.pressed)


func _input(e: InputEvent) -> void:
	frames.begin()                   # a frame's time starts at its first work (H803)
	if fx_test and e.device != TEST_GESTURE_DEVICE and (e is InputEventPanGesture or e is InputEventMagnifyGesture):
		get_viewport().set_input_as_handled()
		return
	if e is InputEventKey:
		if keys != null:
			if e.pressed: keys.sync_action_boundary()
			keys.track_key_event(e)
		_sync_overlay_key(e)
	elif e is InputEventMouseButton and e.pressed and e.button_index <= MOUSE_BUTTON_MIDDLE:
		keys.cancel_hold()
		keys.clear_idle_size()
	if e is InputEventMouseButton or e is InputEventGesture:
		keys.spoil_ctrl_tap()          # Ctrl with a click or a scroll isn't Ctrl tapped alone
	feedback.record_input(e)
	if feedback.is_open(): return
	if e is InputEventKey and e.pressed and properties.edge_key(e):
		get_viewport().set_input_as_handled()
		return
	if keys.before_gui(e): get_viewport().set_input_as_handled()     # Tab / Option to the tool first (I40)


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
	if e is InputEventKey and e.pressed and not e.echo and menus.handle_solid_preview_key(e):
		get_viewport().set_input_as_handled()
		return
	if e is InputEventMouseButton and e.pressed: ui.model_history_panel.close_chooser()
	if (e is InputEventKey and e.pressed) or (e is InputEventMouseButton and e.pressed): measure.length_pending = {}
	if fx_test and cursor2d != null and (e is InputEventMouseMotion or e is InputEventMouseButton) \
			and e.position.distance_to(cursor2d.position) > 0.5:
		return       # tests: the real pointer over the window isn't the test's cursor; ignore it
	if properties.handle_reference_input(e, infer): return
	if e is InputEventPanGesture or e is InputEventMagnifyGesture:
		if _repeat_gesture(e): return # Godot 4.6 delivers an injected gesture twice in one frame
	menus.view_right_button(e)        # a right click in place opens the view's menu; the camera still gets the button (T433)
	var distance_before: float = camera_rig.dist
	if camera_rig.handle_input(e):
		if camera_rig.dist != distance_before:
			feedback.record_zoom(e, distance_before, camera_rig.dist)
		return
	if e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and properties.edge_input(e.position, e.pressed): return
	if menus.trim_panel_open():
		var click: bool = e is InputEventMouseButton and e.button_index == MOUSE_BUTTON_LEFT and e.pressed
		if click or e is InputEventMouseMotion:
			if menus.trim_point(infer.pick_board(e.position).get("body", ""), click):
				get_viewport().set_input_as_handled()
				return
	if e is InputEventMouseButton:
		if e.button_index == MOUSE_BUTTON_LEFT and e.pressed and e.double_click:
			_press_tool(tools[tool].double_click, e.position)
		elif e.button_index == MOUSE_BUTTON_LEFT and e.pressed:
			measure.stop_typing()      # picking in the view again gives Delete back to the model (I48)
			if tools["guide"].tape_for.is_empty() or taping_a_pull():
				ui.properties_panel.forget_tape_target()    # the tape fills a cell only straight after its click
			tool_click(e.position)
		elif e.button_index == MOUSE_BUTTON_LEFT:
			tools[tool].release(e.position)
			measure.update()
		if keys != null: keys.sync_action_boundary()
	elif e is InputEventMouseMotion:
		tool_move(e.position)
	elif e is InputEventKey and e.pressed and not e.echo:
		keys.press(e)
	tool_ctx.document._send_queued()


var _last_gesture := ""


func _repeat_gesture(e: InputEventGesture) -> bool:
	var amount: Variant = e.delta if e is InputEventPanGesture else e.factor
	var sig := "%d|%s|%s|%s|%s" % [Engine.get_process_frames(), e.get_class(), amount, e.position, e.shift_pressed]
	if sig == _last_gesture: return true
	_last_gesture = sig
	return false

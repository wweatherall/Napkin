extends Node3D
## Pips (spike, branch claude/project-thread-8wb81e, William 2026-12-27): a kitten game on top of Napkin. Kittens drop
## into a 3D yard as soon as a level opens and look for a way to the food bowl; the player builds with Napkin's own
## tools to give them one. `--pips` starts it (main.gd); the web page passes it when its address has "pips" or
## "tutorial" in it. Desktop Napkin without the flag is untouched.
##
## The yard is a grid of TILE squares (pips/levels.gd). Twice a second the game feels each tile's top by casting rays
## down at it: Napkin's boards (the instant draft as much as FreeCAD's mesh: both carry physics shapes on layer 1) and
## the ground. Each kitten plans on what it knows, after kitten-paths: it sees drops and anything it could climb within
## SIGHT, hopes an unknown tile is fine (so it walks an edge looking for a way down), and only learns a tall wall by
## bumping into it. Costs: a step 1, a bound 2.5, a climb 5, a hop down 2, a fall 60. It plans again at each tile and when the
## yard changes, so it reacts to a plank the moment it's drawn. With no way it sits and waits; after PATIENCE it gives
## up and jumps; with no way at all it's out. Kittens don't walk through each other: they queue, go round and shove.
## While its way has a gap in it a kitten walks; once its way goes all the way to the bowl it trots, and near the bowl it
## gallops. It bounds up a small height, catches the top of a bigger one and scrambles up, and at one too big it sits,
## looks at the player and meows. The kittens, their moves and the meows are in pips/kittens/.
## At the bowl they sit and wait until four have arrived, then all eat, and the level is done. Kittens keep dropping
## slowly until the first reaches the bowl, then drop faster and gallop from further back with each kitten that arrives.
## The ground is also a Napkin board per block, so tools snap to the grass; those boards are drawn see-through and any
## action that would change them is taken back. The stone and grass you see are the game's own.
## Entry points: load_level, go, sim, won (tests and the page's hooks).

const Geo := preload("res://tool_geometry.gd")
const LevelFiles := preload("res://pips/level_files.gd")
const Levels := preload("res://pips/levels.gd")
const SelectionView := preload("res://selection_view.gd")

const TILE := Levels.TILE
const GROUND_LAYER := 16
const SNAPPED_TO := ["tie", "ties", "link", "links", "to_face", "fit", "reach", "target_body"]     # where an action names what it stopped at, not what it changes
const STEP := 60.0          # mm a kitten walks up
const BOUND := 130.0        # mm a kitten bounds up
const CLIMB := 200.0        # mm a kitten can catch the top of and scramble up; higher can't be done
const HOP := 400.0          # mm a kitten hops down; further is a fall
const FALLMAX := 1000.0     # mm a kitten survives
const WALK := 170.0         # mm/s while there's no whole way to the bowl yet
const TROT := 290.0         # mm/s once its way goes all the way
const GALLOP := 720.0       # mm/s when dinner is close
const GALLOP_TILES := 4     # how close the first kitten gets before it gallops
const GALLOP_STEP := 3      # extra tiles earlier each kitten gallops after the one before arrives
const GALLOP_MAX := 13      # furthest back a kitten starts galloping
const ACCEL := 900.0        # mm/s²
# the clips' own speeds at KS, mm/s: a clip plays at speed / its own, so the paws don't slide
const CLIP_SPEED := {"moves/Kitten walk": 143.0, "moves/Trot": 275.0, "moves/Gallop": 858.0}
const GRAV := 5200.0        # mm/s²
const GOAL_KITTENS := 4     # kittens at the bowl to finish any level
const MAX_IN_YARD := 6      # most kittens in the yard at once; dropping pauses when full
const SPAWN_SLOW := 6.0     # s between drops before a kitten has made it (or while the way is broken)
const SPAWN_FAST := 1.2     # s between drops once a kitten has reached the bowl and the way is open
const FIRST_DROP := 1.0     # s after a level opens
const PATIENCE := 12.0      # s a kitten waits for a way home before it jumps
const GIVE_UP := 8.0        # s a kitten that gave up waiting looks for any way at all before it's out
const SIGHT := 3            # tiles a kitten sees round it
const EAT_FOR := 3.0        # s everyone eats before the level is done
const BOWL_R := 265.0       # mm from the bowl to a kitten's middle as it eats
const COST := {"step": 1.0, "bound": 2.5, "climb": 5.0, "hop": 2.0, "fall": 60.0}
const SAMPLES := [Vector2.ZERO, Vector2(60, 0), Vector2(-60, 0), Vector2(0, 60), Vector2(0, -60), Vector2(60, 60),
	Vector2(-60, 60), Vector2(60, -60), Vector2(-60, -60)]
const SITTING := ["wait", "land", "splat", "blocked", "peek", "gather", "eat", "line"]
const SENSE_EVERY := 0.5    # s between feeling the yard's heights
const Kitten := preload("res://pips/kittens/kitten.tscn")
const KS := 0.11            # metres per kitten-model unit (about 190 mm to the ear tips)
# a kitten's body for bumping into: its head and its rump, two balls that turn with it (measured off the model, mm)
const HEAD := 82.0            # its radius is head_r
const RUMP := -42.0
const RUMP_R := 48.0
const TALL := 140.0         # mm: kittens nearer in height than this can bump (about 190 to the ear tips)
const PUSH := 700.0         # mm/s at most two kittens are moved apart
const SHOVE := 80.0         # mm/s a kitten shoulders its way past one that's in the way
const PLEA := [1.5, 2.0, 2.8]       # s before a leap it can't make: looks at the player, turns back, winds up, goes
# the Climb clip hangs this far under the top and behind the edge, and ends this far past it (mm; Mocap/Source/game_moves.py)
const HANG_DROP := 121.0
const HANG_BACK := 55.0
const CLIMB_PAST := 100.0
const CLIMB_TIME := 1.7
# a leap at a gap it can't clear: up and out, short of the far side, then down
const LEAP_UP := 1050.0     # mm/s
const LEAP_GRAV := 3400.0   # mm/s² until it's level with where it left
const LEAP_REACH := 0.6     # how much of the gap it clears
const POP_UP := 1150.0      # mm/s when a drawn solid pops a kitten into the air
const HEADROOM := 165.0     # mm above a kitten's feet: a solid below this overlaps it; above this leaves it be
const HATCH_ROOM := 320.0   # mm round the spot under the hatch that's clear before the next one drops
const LOST_AT := -9000.0    # mm down: gone
const WAIL_SOUND := 3.0     # m/s: the speed of sound for a falling kitten's meow (slow, so the Doppler effect is plain)
const WAILS := [1, 4, 7, 10]      # the longest meows, drawn out to last the fall (same recordings, same pitch)
const BOUND_TIME := 1.05
const HOP_TIME := 0.85
const VOID := -100000.0

# coat: Kitten.Coat's order (orange, grey, tortoiseshell, siamese, black, white); fur: the colour of its dots; voice: pitch
const COATS := [
	{"coat": 0, "long": false, "fur": "e9a562", "voice": 1.0},
	{"coat": 1, "long": true, "fur": "a7a39c", "voice": 1.1},
	{"coat": 3, "long": false, "fur": "dcc4a6", "voice": 0.92},
	{"coat": 4, "long": false, "fur": "4a4548", "voice": 1.04},
	{"coat": 2, "long": true, "fur": "cf7a34", "voice": 0.96},
	{"coat": 5, "long": true, "fur": "faf7f2", "voice": 1.15},
	{"coat": 1, "long": false, "fur": "8f8b85", "voice": 1.07},
	{"coat": 0, "long": true, "fur": "d98a3f", "voice": 0.94},
]
# real kittens (Walter Santi's recordings): how each feeling bends one, [pitch, dB]
const MEOWS := {"cute": [1.0, -5.0], "happy": [1.08, -3.0], "effort": [1.16, -9.0], "confused": [0.97, -1.0], "sad": [0.84, -2.0]}
const MEOW_PEAKS := [0.193, 0.185, 0.161, 0.222, 0.203, 0.255, 0.183, 0.242, 0.191, 0.22]     # s to each one's loudest

var m                       # Main
var doc                     # document.gd
var status                  # status.gd
var ui                      # ui.gd
var sel                     # selection.gd
var measure                 # measure_box.gd
var worker                  # worker_process.gd
var rig                     # camera_rig.gd
var debug                   # pips/debug.gd (desktop only; never loaded in web build)
var debug_requested := false
var levels: Array = Levels.all()
var li := 0
var L: Dictionary
var ground_ids: Array = []
var heights := {}           # Vector2i tile -> mm (VOID for a hole)
var heights_rev := 0
var _open_way := false      # whether heights currently has a whole way from hatch to bowl
var spots := {}             # Vector2i tile -> where on it a kitten stands, from its middle (mm)
var kittens: Array = []
var running := false
var ended := false
var hold := false           # tests: the kittens wait while a test builds
var head_r := 78.0          # mm: cheeks and ears and all
var watch: Callable        # tests: called on every step
var spawned := 0
var t_spawn := 0.0
var t_run := 0.0
var t_sense := 0.0
var home := 0               # kittens at the bowl (0..GOAL_KITTENS)
var t_eat := -1.0           # s of dinner left, or -1 before it
var show_paths := true
var lost_why: Array = []     # tests: how each kitten was lost (capped)
var touch                   # pips/touch.gd: fingers, a narrow screen's toolbar, the number pad
var lost := 0
var ready_to_play := false
var level_floor := 0        # ops the level starts with: undo stops there
var _ground_op_count := 0   # how many leading doc.ops belong to the ground
var _override_wood: Array = []
var _use_override_wood := false
var _override_camera: Dictionary = {}
var _override_tool := ""
var _build_mode_load := false
var _load_seq := 0
var _opening := ""          # the model file a level is waiting to open
var _open_wait := 0.0
var _home_model := ""       # the model Napkin had open before Pips: the one it should reopen next time
var _level_dir := ""        # where the levels' scratch model files go
var _kept_home := false

var scenery: Node3D
var kitten_root: Node3D
var bowl_label: Label3D
var banner: PanelContainer
var banner_title: Label
var banner_text: Label
var banner_button: Button
var meows: Array = []
var meow_bag: Array = []
var wails: Array = []
var wailers: Array = []       # players for falling kittens: bent as they play
var players: Array = []
var rng := RandomNumberGenerator.new()


func _init(main, document = null, status_bar = null, main_ui = null, selection = null, measure_box = null, worker_proc = null, camera_rig = null) -> void:
	m = main
	doc = document if document != null else main.doc
	status = status_bar if status_bar != null else main.status
	ui = main_ui if main_ui != null else main.ui
	sel = selection if selection != null else main.sel
	measure = measure_box if measure_box != null else main.measure
	worker = worker_proc if worker_proc != null else main.worker
	rig = camera_rig if camera_rig != null else main.camera_rig
	name = "Pips"


func _ready() -> void:
	scenery = Node3D.new(); scenery.name = "Scenery"; add_child(scenery)
	kitten_root = Node3D.new(); kitten_root.name = "Kittens"; add_child(kitten_root)
	_make_ui()
	m.camera_rig.fit_on_open = false          # each level sets its own view
	# a phone's screen is fine enough that edges smoothed twice look like edges smoothed four times, for half the memory
	if DisplayServer.is_touchscreen_available(): get_viewport().msaa_3d = Viewport.MSAA_2X
	doc.op_added.connect(_on_op_added)
	doc.undo_floor_reached.connect(func(): status.quiet.call_deferred("That's how the level starts."))
	_web_hooks()
	for i in 6:
		var p := AudioStreamPlayer.new()
		add_child(p)
		players.append(p)
	for i in WAILS: wails.append(load("res://pips/kittens/meows/wail_%02d.wav" % i))
	for i in 4:
		var w := AudioStreamPlayer.new()
		w.playback_type = AudioServer.PLAYBACK_TYPE_STREAM      # the web's sample player can't be bent smoothly
		add_child(w)
		wailers.append(w)
	for i in MEOW_PEAKS.size(): meows.append(load("res://pips/kittens/meows/meow_%02d.wav" % (i + 1)))
	if debug_requested and not OS.has_feature("web"):
		open_debug()
	if m.test_mode:
		_start()
	else:
		status.quiet("Pips: getting the workshop ready…")
		doc.model_opened.connect(func(_resp, _adopt): if not ready_to_play: _start.call_deferred(), CONNECT_ONE_SHOT)
		get_tree().create_timer(45.0).timeout.connect(func(): if not ready_to_play: _start())


func _start() -> void:
	ready_to_play = true
	load_level(li)


# ---------------- levels ----------------
func load_level(i: int) -> void:
	_override_wood = []
	_use_override_wood = false
	_override_camera = {}
	_override_tool = ""
	_build_mode_load = false
	var idx := posmod(i, levels.size())
	_load_level_impl(idx, levels[idx])


func load_level_with_state(i: int, level_dict: Dictionary, wood_ops: Array = [], use_wood_override := false, cam_override: Dictionary = {}, tool_override := "", for_build := false) -> void:
	"""Load a level for Build mode (optionally preserving unsaved wood ops, camera, and tool)."""
	_override_wood = wood_ops.duplicate(true) if use_wood_override else []
	_use_override_wood = use_wood_override
	_override_camera = cam_override.duplicate(true)
	_override_tool = tool_override
	_build_mode_load = for_build
	var idx := posmod(i, maxi(1, levels.size()))
	_load_level_impl(idx, level_dict.duplicate(true))


func _rebuild_scenery_nodes() -> void:
	if scenery == null: return
	bowl_label = null
	for c in scenery.get_children(): c.queue_free()
	var ground: Array = L.get("ground", [])
	for g in ground: _block(g)
	var ent: Array = L.get("ent", [0, 0])
	var ex: Array = L.get("exit", [0, 0])
	if ent.size() >= 2 and LevelFiles.ground_at(ground, int(ent[0]), int(ent[1])) != null:
		_hatch()
	if ex.size() >= 2 and LevelFiles.ground_at(ground, int(ex[0]), int(ex[1])) != null:
		_bowl()


func rebuild_ground_in_model(level_dict: Dictionary) -> void:
	"""Rebuild both visible scenery and the invisible Napkin ground boards in doc.ops so tools snap to the new ground,
	while keeping every wood op built on top."""
	L = level_dict.duplicate(true)
	_rebuild_scenery_nodes()
	heights.clear()
	spots.clear()
	_open_way = false
	t_sense = 0.0
	if _opening != "" or not doc.opened:
		return
	var wood_ops := LevelFiles.strip_ground_ops(doc.ops, ground_ids, _ground_op_count)
	if L.get("ground", []).is_empty():
		return
	var temp_level := L.duplicate(true)
	temp_level["wood"] = wood_ops
	var made := Levels.model_ops(temp_level)
	ground_ids = made.ground_ids
	_ground_op_count = int(made.get("ground_op_count", ground_ids.size() * 2))
	doc.undo_floor = _ground_op_count
	doc.replace_ops(made.ops)
	doc.restore_counters()
	level_floor = doc.undo_floor
	m.pres.board_view.rebuild_history_drawings()
	doc.sync()


func _load_level_impl(idx: int, level_data: Dictionary) -> void:
	li = idx
	L = level_data
	_reset_run()
	head_r = 78.0
	banner.visible = false
	_rebuild_scenery_nodes()
	# each start is a fresh model file: FreeCAD writes every board anew, and nothing of the last level lingers
	_load_seq += 1
	if _level_dir == "":
		if not doc.model_path.get_file().begins_with("pips-"): _home_model = doc.model_path
		_level_dir = doc.model_path.get_base_dir()        # a page's own scratch folder
		if not OS.has_feature("web"):                       # on a desktop: the first model's outputs, not beside the
			_level_dir = doc.out_dir.path_join("pips")    # user's own models (a test run: its own --out folder)
			DirAccess.make_dir_recursive_absolute(_level_dir)
	_opening = _level_dir.path_join("pips-%d.FCStd" % _load_seq)
	_kept_home = false
	_open_wait = 0.0
	running = false
	m.files.switch_model(_opening, true)
	_keep_home()
	var saved_cam: Dictionary = _override_camera if not _override_camera.is_empty() else (L.get("camera", {}) if L.get("camera", {}) is Dictionary else {})
	if not saved_cam.is_empty():
		var t: Array = saved_cam.get("target", [])
		if t.size() == 3:
			rig.target = Vector3(float(t[0]), float(t[1]), float(t[2]))
		if saved_cam.has("yaw_deg"): rig.yaw = deg_to_rad(float(saved_cam["yaw_deg"]))
		if saved_cam.has("pitch_deg"): rig.pitch = deg_to_rad(float(saved_cam["pitch_deg"]))
		if saved_cam.has("dist"): rig.dist = float(saved_cam["dist"])
		rig.update_camera()
	else:
		var w: float = L.cols * TILE
		var d: float = L.rows * TILE
		var view: Vector2 = get_viewport().get_visible_rect().size
		var portrait_fit := maxf(1.0, (view.y / maxf(1.0, view.x)) * 1.05) if view.x < view.y else 1.0
		rig.target = Geo.m2g(Vector3(w * 0.5, d * 0.5, 0))
		rig.yaw = deg_to_rad(-18.0)
		rig.pitch = deg_to_rad(-40.0)
		rig.dist = (maxf(w, d) * 0.0011 + 0.7) * portrait_fit
		rig.update_camera()
	heights.clear()
	spots.clear()
	_open_way = false
	t_sense = 0.0
	if debug != null: debug.on_level_changed()


func _unhandled_input(e: InputEvent) -> void:
	if OS.has_feature("web"): return
	if e is InputEventKey and e.pressed and not e.echo and e.keycode == KEY_F12:
		if debug == null: open_debug()
		else: debug.toggle()
		get_viewport().set_input_as_handled()


func open_debug():
	"""Desktop-only tutorial debug bar (H924). Never loads in the web build."""
	if OS.has_feature("web"): return null
	if debug != null:
		debug.open()
		return debug
	if not ResourceLoader.exists("res://pips/debug.gd"): return null
	var script = load("res://pips/debug.gd")
	if script == null or not script.can_instantiate(): return null
	debug = script.new(self, doc, rig, status, ui, worker, sel, measure, m.set_tool, func(): return m.tool, m.cam)
	add_child(debug)
	debug.open()
	return debug


func ground_op_count() -> int:
	return _ground_op_count


func _fill_level() -> void:
	"""The fresh model is open: put the level's boards in it and send the kittens at once (William, 2026-12-27)."""
	_opening = ""
	_keep_home()
	var fill_level := L.duplicate(true)
	if _use_override_wood:
		fill_level["wood"] = _override_wood.duplicate(true)
	var made := Levels.model_ops(fill_level)
	ground_ids = made.ground_ids
	_ground_op_count = int(made.get("ground_op_count", ground_ids.size() * 2))
	measure.set_units("mm:1")             # bare typed numbers are millimetres, as every hint says
	doc.ops.append_array(made.ops)
	doc.restore_counters()
	doc.undo_floor = _ground_op_count if _build_mode_load else doc.ops.size()   # in Play mode, the level's own boards can't be undone away
	m.pres.board_view.rebuild_history_drawings()     # a drawn rectangle shows (and Push/Pull finds it) at once
	level_floor = doc.undo_floor
	doc.sync()
	var start_tool := _override_tool if not _override_tool.is_empty() else str(L.get("tool", ""))
	m.set_tool(start_tool if not start_tool.is_empty() else ("push" if fill_level.wood.size() == 1 else "rect"))
	_override_wood = []
	_use_override_wood = false
	_override_camera = {}
	_override_tool = ""
	_build_mode_load = false
	running = true
	t_spawn = FIRST_DROP


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST: _keep_home()


func _keep_home() -> void:
	"""Napkin opens the user's own model next time, never a level's scratch file (opening a level remembers it)."""
	if not m.test_mode and not OS.has_feature("web") and _home_model != "":
		m.files._remember_model(_home_model)


func _on_op_added(op: Dictionary) -> void:
	"""The ground isn't wood: an action that would change one of its boards is taken back."""
	if not ready_to_play or op.get("type", "") in ["rect", "circle", "polygon", "line", "arc", "curve", "new_board", "guide", "delete_guides"]:
		return
	if _mentions(op, ground_ids):
		(func():
			m.undo()
			m.status.quiet("That's the ground: build with wood instead.")).call_deferred()


func _mentions(v, ids: Array) -> bool:
	if v is String: return v in ids
	if v is Dictionary:
		for k in v:
			var key := String(k)
			if key in SNAPPED_TO or key.ends_with("_ties") or key.ends_with("_link"): continue
			if _mentions(v[k], ids): return true
	if v is Array:
		for x in v: if _mentions(x, ids): return true
	return false


func _process(dt: float) -> void:
	if _opening != "":
		_open_wait += dt
		if doc.model_path == _opening and not _kept_home:
			_kept_home = true
			_keep_home()                                # the switch has happened (it waits for the last level's save)
		if doc.opened and doc.model_path == _opening and not m.prompts.leaving(): _fill_level()
		elif _open_wait > 30.0 and not m.prompts.leaving():     # not while a save is asked about; never fill the last level's model
			_opening = ""
			_keep_home()
			status.error("Level %d didn't open." % (li + 1))
	# the ground's own boards are only there to snap to: drawn see-through, the stone and grass show instead
	for root in [m.bodies_root, m.drafts_root]:
		if root == null: continue
		for n in root.get_children():
			if n is MeshInstance3D and SelectionView.board_of(n) in ground_ids:
				n.layers = 0                     # no camera draws it; picking and snapping still find it
				var edges = n.get_meta("edges", null)
				if edges is VisualInstance3D: edges.layers = 0
				for c in n.get_children():
					if c is VisualInstance3D: c.layers = 0


# ---------------- scenery ----------------
func _mat(c: Color) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = c
	mat.roughness = 0.9
	return mat


func _box(lo: Vector3, hi: Vector3, mat: Material, solid := false, parent: Node3D = null) -> MeshInstance3D:
	"""A box between two model corners (mm)."""
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	var size_m := hi - lo
	bm.size = Vector3(size_m.x, size_m.z, size_m.y) * 0.001
	mi.mesh = bm
	mi.material_override = mat
	mi.position = Geo.m2g((lo + hi) * 0.5)
	(parent if parent != null else scenery).add_child(mi)
	if solid:
		var body := StaticBody3D.new()
		body.collision_layer = GROUND_LAYER
		body.collision_mask = 0
		var cs := CollisionShape3D.new()
		var shape := BoxShape3D.new()
		shape.size = bm.size
		cs.shape = shape
		body.add_child(cs)
		mi.add_child(body)
	return mi


func _block(g: Array) -> void:
	var lo := Vector3(g[0] * TILE, g[1] * TILE, -600)
	var hi := Vector3(g[2] * TILE, g[3] * TILE, g[4])
	_box(lo, Vector3(hi.x, hi.y, hi.z - 9), _mat(Color("8f9aa6")), true)
	_box(Vector3(lo.x, lo.y, hi.z - 9), Vector3(hi.x, hi.y, hi.z - 1), _mat(Color("79b957")), true)


func centre(t: Vector2i) -> Vector3:
	return Vector3((t.x + 0.5) * TILE, (t.y + 0.5) * TILE, 0)


func _ground_at(t: Vector2i) -> float:
	for g in L.ground:
		if t.x >= g[0] and t.x < g[2] and t.y >= g[1] and t.y < g[3]: return float(g[4])
	return VOID


func _hatch() -> void:
	var c := centre(Vector2i(L.ent[0], L.ent[1]))
	var z := _ground_at(Vector2i(L.ent[0], L.ent[1]))
	_box(Vector3(c.x - 90, c.y - 90, z + 380), Vector3(c.x + 90, c.y + 90, z + 480), _mat(Color("3d5566")))
	_box(Vector3(c.x - 90, c.y - 90, z + 376), Vector3(c.x + 90, c.y + 90, z + 382), _mat(Color("ffd23f")))
	_box(Vector3(c.x - 4, c.y - 4, z + 480), Vector3(c.x + 4, c.y + 4, z + 1000), _mat(Color("3d5566")))


func _bowl() -> void:
	"""The food bowl on the goal tile: kittens gather round it and eat once every kitten that can make it is there."""
	var c := centre(goal())
	var z := _ground_at(goal())
	var mi := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.115; cyl.bottom_radius = 0.088; cyl.height = 0.04
	mi.mesh = cyl
	mi.material_override = _mat(Color("d64545"))
	mi.position = Geo.m2g(Vector3(c.x, c.y, z + 20))
	scenery.add_child(mi)
	for i in 9:
		var a := i * TAU / 9.0
		var kib := MeshInstance3D.new()
		var s := SphereMesh.new(); s.radius = 0.012; s.height = 0.02
		kib.mesh = s
		kib.material_override = _mat(Color("9a5b2c"))
		kib.position = Geo.m2g(Vector3(c.x + cos(a) * 55.0 * (i % 3) / 2.0, c.y + sin(a) * 55.0 * (i % 3) / 2.0, z + 42))
		scenery.add_child(kib)
	bowl_label = Label3D.new()
	bowl_label.text = "0/%d" % GOAL_KITTENS
	bowl_label.font_size = 96
	bowl_label.pixel_size = 0.0016
	bowl_label.outline_size = 18
	bowl_label.modulate = Color("ffffff")
	bowl_label.outline_modulate = Color("14232d")
	bowl_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	bowl_label.position = Geo.m2g(Vector3(c.x, c.y, z + 250))
	scenery.add_child(bowl_label)


func _update_bowl_label() -> void:
	if bowl_label == null or not is_instance_valid(bowl_label): return
	var n := mini(home, GOAL_KITTENS)
	bowl_label.text = "%d/%d" % [n, GOAL_KITTENS]
	bowl_label.modulate = Color("ffd23f") if n >= GOAL_KITTENS else Color("ffffff")



# ---------------- feeling the yard ----------------
func _ray(a: Vector3, b: Vector3) -> Dictionary:
	var q := PhysicsRayQueryParameters3D.create(Geo.m2g(a), Geo.m2g(b), 1 | GROUND_LAYER)
	var r := get_world_3d().direct_space_state.intersect_ray(q)
	if not r.is_empty(): r["p"] = Geo.g2m(r.position)
	return r


func surface(x: float, y: float, below := 4000.0) -> float:
	"""The highest top at (x, y) under `below` mm, or VOID."""
	var r := _ray(Vector3(x, y, below), Vector3(x, y, -900))
	return r.p.z if not r.is_empty() else VOID


func _floor_below(x: float, y: float, below: float) -> float:
	"""The highest upward-facing top under `below` mm, or VOID (ignores undersides hit from inside a solid)."""
	var r := _ray(Vector3(x, y, below), Vector3(x, y, -900))
	return r.p.z if not r.is_empty() and r.normal.y > 0.1 else VOID


func _solid_overlap(x: float, y: float, z: float) -> Dictionary:
	"""Whether a solid occupies the kitten's space at (x, y, z) (inside a solid, or a board's underside within
	HEADROOM of its feet). Collects upward ray hits above z + 8 mm: GodotPhysics3D flips backface normals on
	ConcavePolygonShape3D, so odd hit count proves z + 8 mm starts inside a solid (hits[0] is its top) while even hit
	count starts in open air (hits[0] is the lowest ceiling above). Returns {top, ceil} or {}."""
	var hits: Array = []
	var cur := z + 8.0
	for _i in 16:
		var r := _ray(Vector3(x, y, cur), Vector3(x, y, 4000.0))
		if r.is_empty(): break
		hits.append(r.p.z)
		cur = r.p.z + 2.0
	if hits.is_empty(): return {}
	var top := VOID
	var idx := 0
	if hits.size() % 2 == 1:
		top = hits[0]                                       # started inside a solid: first exit is its top
		idx = 1
	else:
		if hits[0] >= z + HEADROOM: return {}               # lowest board above is well above its head
		top = hits[1]                                       # overlapping board [hits[0], hits[1]]
		idx = 2
	var ceil_z := INF
	while idx + 1 < hits.size():
		if hits[idx] < top + HEADROOM:
			top = hits[idx + 1]                             # stacked board leaves no headroom: clear it too
			idx += 2
		else:
			ceil_z = hits[idx]                              # higher board with enough headroom underneath
			break
	return {"top": top, "ceil": ceil_z}


func sense() -> void:
	"""Each tile's height: felt at nine points across it, so a narrow board counts (while ignoring a 1-2 sample corner
	graze when the tile's middle is mostly on a lower solid); and its spot, centred on that top rather than clinging to
	an edge."""
	var changed := false
	for c in L.cols:
		for r in L.rows:
			var t := Vector2i(c, r)
			var o := centre(t)
			var h := VOID
			var found: Array = []
			for d in SAMPLES:
				var at := surface(o.x + d.x, o.y + d.y)
				if at > VOID and at < -500.0: at = VOID     # the bottom of a hole
				found.append(at)
				h = maxf(h, at)
			if h > VOID:
				var top_n := 0
				for at in found:
					if at >= h - 45.0: top_n += 1
				if top_n <= 2 and found[0] > VOID and found[0] < h - 45.0:
					var ctr_n := 0
					for at in found:
						if at > VOID and absf(at - found[0]) <= 45.0: ctr_n += 1
					if ctr_n >= 4:
						h = found[0]
						for at in found:
							if at > VOID and absf(at - found[0]) <= 45.0: h = maxf(h, at)
			var spot := Vector2.ZERO
			if h > VOID:
				var sum := Vector2.ZERO
				var cnt := 0
				for i in SAMPLES.size():
					if found[i] >= h - 45.0 and found[i] <= h + 45.0:
						sum += SAMPLES[i]; cnt += 1
				if cnt == SAMPLES.size():
					spot = Vector2.ZERO
				elif cnt == 1:
					spot = sum
				elif cnt > 1:
					var avg := sum / float(cnt)
					if absf(surface(o.x + avg.x, o.y + avg.y, h + BOUND) - h) <= 45.0:
						spot = avg
					else:
						var best_d := INF
						for i in SAMPLES.size():
							if found[i] >= h - 45.0 and found[i] <= h + 45.0:
								var dd: float = SAMPLES[i].distance_squared_to(avg)
								if dd < best_d: best_d = dd; spot = SAMPLES[i]
			spots[t] = spot
			if absf(heights.get(t, 1e9) - h) > 2.0:
				if heights.has(t):
					for k in kittens: k.known[t] = h      # they see what the player builds or takes away, wherever they are
				heights[t] = h
				changed = true
	if changed:
		heights_rev += 1
		var was_open := _open_way
		_open_way = _check_way_open()
		if _open_way and not was_open and home > 0:
			t_spawn = minf(t_spawn, SPAWN_FAST)


func _check_way_open() -> bool:
	"""Whether the yard currently has a whole way from the hatch to the bowl (no gap, tall wall or bad fall)."""
	if L.is_empty() or heights.is_empty(): return false
	var start := Vector2i(L.ent[0], L.ent[1])
	var g := goal()
	if heights.get(start, VOID) <= VOID or heights.get(g, VOID) <= VOID: return false
	var seen := {start: true}
	var open: Array = [start]
	while not open.is_empty():
		var t: Vector2i = open.pop_front()
		if t == g: return true
		var h: float = heights[t]
		for d in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
			var n: Vector2i = t + d
			if seen.has(n) or not heights.has(n): continue
			var nh: float = heights[n]
			if nh <= VOID or classify(nh - h) in ["tall", "fall"]: continue
			seen[n] = true
			open.append(n)
	return false


func _will_arrive(k: Dictionary) -> bool:
	"""On its way to the bowl with nothing in between: no other needs to drop in for it (William, 2026-12-28)."""
	if k.st in ["gather", "eat", "lost", "ouch", "poof"] or (k.st == "fall" and not k.popped): return false       # there already (`home`), or gone
	return _open_way if k.st in ["drop", "fall"] or k.path.is_empty() else way_is_whole(k)


func _spawn_every() -> float:
	return SPAWN_FAST if home > 0 and _open_way else SPAWN_SLOW


# ---------------- what a kitten knows, and its way (after kitten-paths) ----------------
func classify(dh: float) -> String:
	"""What a height change is to a kitten."""
	if dh > CLIMB: return "tall"
	if dh > BOUND: return "climb"
	if dh > STEP: return "bound"
	if dh >= -60.0: return "step"
	if dh >= -HOP: return "hop"
	return "fall"


func reveal(k: Dictionary, rad: int, all := false) -> void:
	"""A kitten sees drops and anything it could climb within `rad` tiles, and keeps up with tiles it already knows.
	A wall too tall to climb it can't judge until it bumps into it; then it has a good look round (all)."""
	for dc in range(-rad, rad + 1):
		for dr in range(-rad, rad + 1):
			if dc * dc + dr * dr > rad * rad: continue
			var t: Vector2i = k.tile + Vector2i(dc, dr)
			if not heights.has(t): continue
			var h: float = heights[t]
			if all or h <= _here(k) + CLIMB or k.known.has(t): k.known[t] = h


func _here(k: Dictionary) -> float:
	"""The height of the tile a kitten is on, as the yard is felt: what it plans from. (Its own height is where it
	stands, lower on a ramp's tile than the tile's top: planning from that sent kittens back and forth across a ramp.)"""
	var h: float = heights.get(k.tile, k.z)
	return k.z if h <= VOID or h > k.z + BOUND or h < k.z - STEP else h       # a board over it, or it stands on one that only reaches part of the tile


func plan(k: Dictionary, desperate := false) -> Array:
	"""The cheapest tiles to the bowl on what this kitten knows (not counting where it is), or [] when it sees no way.
	An unknown tile could be anything, so it hopes (cost 1.5): that's how it walks the edge looking for a way down and
	finds the stairs. Costs: a step 1, a bound 2.5, a climb 5, a hop down 2, a fall it survives 60. A hole, or a drop it
	wouldn't survive, only once it has given up waiting (desperate), and then it goes on through as if flat."""
	var from: Vector2i = k.tile
	var g := goal()
	var gz: float = heights.get(g, _ground_at(g))
	var full := {}                                     # stuck behind someone: ways round queued or sitting kittens look better
	if k.jam > 0 or k.lined > 1.2:
		for o in kittens:
			if o.i == k.i: continue
			if o.st in ["wait", "blocked", "teeter", "line", "yield"] or _jumping(o):
				var ot := _tile_at(o)
				full[ot] = full.get(ot, 0.0) + 4.0
				if o.st == "line" or _jumping(o):
					full[o.next] = full.get(o.next, 0.0) + 2.0
	var dist := {from: 0.0}
	var est := {from: _here(k)}
	var prev := {}
	var open: Array = [from]
	var done := {}
	while not open.is_empty():
		var best := 0
		for i in open.size():
			if dist[open[i]] < dist[open[best]]: best = i
		var t: Vector2i = open[best]
		open.remove_at(best)
		if done.has(t): continue
		done[t] = true
		if t == g: break
		var hu = est.get(t)
		if hu != null and hu <= VOID:
			if not desperate: continue                     # a hole ends the way
			hu = null
		for d in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
			var n: Vector2i = t + d
			if n.x < 0 or n.y < 0 or n.x >= L.cols or n.y >= L.rows or done.has(n): continue
			var hv = k.known.get(n)
			var c := 1.5
			if hv != null and hu != null:
				if hv <= VOID or hu - hv > FALLMAX:
					if not desperate: continue
					c = 1000.0
				else:
					var dh: float = hv - hu
					var type := classify(dh)
					if type == "tall": continue
					c = COST[type]
					if type == "hop":
						if -dh > CLIMB: c += 8.0                   # too deep to climb back up
						if gz > VOID and hv < minf(hu, gz):        # dropping below the bowl's height throws away elevation
							c += (minf(hu, gz) - hv) * 0.025
			elif hv != null and hv <= VOID:
				if not desperate: continue
				c = 1000.0
			var nd: float = dist[t] + c + full.get(n, 0.0)
			if nd < dist.get(n, INF):
				dist[n] = nd
				est[n] = hv
				prev[n] = t
				open.append(n)
	if not prev.has(g): return []
	var path: Array = []
	var t2 := g
	while t2 != from:
		path.push_front(t2)
		t2 = prev[t2]
	return path


# ---------------- kittens ----------------
func _clear_below() -> bool:
	"""Whether the spot under the hatch is empty, and nobody is dropping into it or waiting under it."""
	var c := centre(Vector2i(L.ent[0], L.ent[1]))
	for o in kittens:
		if o.st == "drop": return false
		if (_solid(o) or (o.st == "fall" and o.popped)) and Vector2(o.x - c.x, o.y - c.y).length() <= HATCH_ROOM:
			return false
	return true


func _spawn() -> void:
	var coat: Dictionary = COATS[spawned % COATS.size()]
	var ent := Vector2i(L.ent[0], L.ent[1])
	var c := centre(ent)
	var top := _ground_at(ent) + 380.0
	var k := {"i": spawned, "tile": ent, "x": c.x, "y": c.y, "z": top, "vz": 0.0, "st": "drop", "t": 0.0, "len": 1.0, "lined": 0.0, "wedged": 0.0, "edge": 0.0, "out": [], "flee": Vector2.ZERO, "flee_for": 0.0, "top": top,
		"yaw": 0.0, "ph": rng.randf() * TAU, "from": c, "to": c, "kind": "", "dur": 1.0, "u": 0.0, "z0": 0.0, "z1": 0.0,
		"waited": 0.0, "gaveup": 0.0, "rev": -1, "path": [], "known": {}, "next": ent, "aim": ent,
		"off": (1.0 if spawned % 2 == 0 else -1.0) * rng.randf_range(6.0, 22.0), 
		"bump": 0.0, "to_bowl": false, "via": Vector2.ZERO, "leg": 1, "best": INF, "stuck": 0.0, "jam": 0, "rail": false, "held": false, "side": 0.0, "side_t": 0.0, "shift": 0.0, "hey": 0.0, "face": 0.0, "dot_t": 0.0, "meow_t": 3.0 + rng.randf() * 5.0, "voice": coat.voice, "coat": coat,
		"v": 0.0, "hang": c, "vyaw": 0.0, "tilt": 0.0, "dz": 0.0, "back": 0.0, "said": false, "play": "", "vx": Vector2.ZERO, "leapt": false, "popped": false, "wail": null, "ear": 0.0, "ear0": 1.0, "base": 1.0,
		"rig": _kitten(coat), "dots": _dots(coat)}
	kittens.append(k)
	spawned += 1


func _say(k: Dictionary, kind: String) -> void:
	"""One of the real meows, never the same twice running, bent a little by the kitten's voice and how it feels."""
	for p in players:
		if p.playing: continue
		if meow_bag.is_empty():
			meow_bag = range(meows.size())
			for i in range(meow_bag.size() - 1, 0, -1):
				var j := rng.randi() % (i + 1)
				var t = meow_bag[i]; meow_bag[i] = meow_bag[j]; meow_bag[j] = t
		var i: int = meow_bag.pop_back()
		p.stream = meows[i]
		p.pitch_scale = k.voice * MEOWS[kind][0] * rng.randf_range(0.97, 1.03)
		p.volume_db = MEOWS[kind][1]
		p.play()
		k.rig.kitten.open_mouth(meows[i].get_length() / p.pitch_scale, MEOW_PEAKS[i] / p.pitch_scale)
		return


func step(dt: float) -> void:
	if not ready_to_play or L.is_empty(): return
	t_sense -= dt
	if t_sense <= 0.0:
		sense()
		t_sense = SENSE_EVERY
	if hold: return
	if running and not ended:
		t_run += dt
		if t_eat < 0.0:
			if kittens.size() < MAX_IN_YARD and home + kittens.filter(_will_arrive).size() < GOAL_KITTENS:
				t_spawn -= dt
				if t_spawn <= 0.0:
					if _clear_below():
						_spawn()
						t_spawn = _spawn_every()
					else:
						var hc := centre(Vector2i(L.ent[0], L.ent[1]))
						for o in kittens:
							if o.st == "wait" and Vector2(o.x - hc.x, o.y - hc.y).length() <= HATCH_ROOM:
								_give_way(o)
			else:
				t_spawn = maxf(t_spawn - dt, 0.0)
	for k in kittens: _kitten_step(k, dt)
	_crowd(dt)
	if watch.is_valid(): watch.call()
	for k in kittens.filter(func(k): return k.st == "lost" or (k.st in ["ouch", "poof"] and k.t > 1.4)):
		k.rig.root.queue_free()
		k.dots.queue_free()
		kittens.erase(k)
	if running and not ended:
		if t_eat < 0.0 and home >= GOAL_KITTENS:
			t_eat = EAT_FOR                           # four kittens are at the bowl: dinner
			var eaters := kittens.filter(func(k): return k.st == "gather")
			for k in eaters: _go(k, "eat")
			if not eaters.is_empty(): _say(eaters[0], "happy")
		elif t_eat >= 0.0:
			t_eat -= dt
			if t_eat < 0.0:
				ended = true; running = false; _finish_run()


func _go(k: Dictionary, st: String) -> void:
	k.st = st
	k.t = 0.0


func _lose(k: Dictionary, st: String) -> void:
	lost_why.append("kitten %d %s while %s (%s u %.2f stuck %.1f) on tile %s at %s z %.0f (fell from %.0f) after %.0f s, path %s" % [
		k.i, st, k.st, k.kind, k.u, k.stuck, k.tile, Vector2(k.x, k.y).round(), k.z, k.top, t_run, k.path.slice(0, 4)])
	if lost_why.size() > 32: lost_why.pop_front()
	_go(k, st)
	lost += 1
	k.path = []
	_draw_path(k)


func _poof(k: Dictionary) -> void:
	"""A kitten that can't find any way at all goes home the long way: it's out of the level."""
	_lose(k, "poof")
	_say(k, "sad")


func _landing_clear(p: Vector2, me: Dictionary, z: float) -> bool:
	"""Whether landing at (p, z) avoids overlapping any solid kitten or another dropping/popped kitten."""
	if not _room_at(Vector3(p.x, p.y, 0), me.vyaw, z, me, 8.0): return false
	for o in kittens:
		if o.i == me.i: continue
		if o.st == "drop" or (o.st == "fall" and o.popped):
			if Vector2(o.x, o.y).distance_to(p) < 170.0: return false
	return true


func _clear_landing(k: Dictionary, z: float) -> Vector2:
	"""Nearest clear spot on surface z to (k.x, k.y) so popped/dropping kittens don't land on another kitten."""
	var here := Vector2(k.x, k.y)
	if _landing_clear(here, k, z): return here
	for rad in [95.0, 155.0, 215.0]:
		for i in 12:
			var a: float = i * TAU / 12.0 + float(k.i) * 0.7
			var p: Vector2 = here + Vector2.from_angle(a) * rad
			if p.x < 40.0 or p.y < 40.0 or p.x > L.cols * TILE - 40.0 or p.y > L.rows * TILE - 40.0: continue
			if supported(Vector3(p.x, p.y, 0), z) and _landing_clear(p, k, z): return p
	return here


func _start_fall(k: Dictionary) -> void:
	if k.st == "gather":
		home = maxi(0, home - 1)
		_update_bowl_label()
	k.vz = 0.0
	k.top = k.z
	k.v = 0.0
	k.leapt = false
	k.popped = false
	k.vx = Vector2.ZERO
	k.path = []
	_draw_path(k)
	_go(k, "fall")


func _pop_up(k: Dictionary, hit: Dictionary) -> void:
	"""Pop a kitten up into the air with a meow when a solid overlaps its space, landing cleanly on top."""
	var top_z: float = hit.top
	var ceil_z: float = hit.ceil
	if k.st == "gather":
		home = maxi(0, home - 1)
		_update_bowl_label()
	var old_z: float = k.z
	var max_rise: float = (ceil_z - HEADROOM - (top_z + 28.0)) if ceil_z < INF else 1000.0
	var vz: float = POP_UP if max_rise >= 130.0 else sqrt(2.0 * GRAV * maxf(10.0, max_rise))
	k.z = top_z + 8.0
	k.vz = vz
	k.top = minf(old_z, top_z)       # safe landing on top_z, or back on old_z if a refused draft vanishes
	k.v = 0.0
	k.leapt = false
	k.popped = true
	k.vx = Vector2.ZERO
	var landing := _clear_landing(k, top_z)
	if landing.distance_to(Vector2(k.x, k.y)) > 2.0:
		var air := maxf(0.18, 2.0 * vz / GRAV)
		k.vx = (landing - Vector2(k.x, k.y)) / air
	k.path = []
	_draw_path(k)
	_go(k, "fall")
	_say(k, "confused")


func _kitten_step(k: Dictionary, dt: float) -> void:
	k.t += dt
	k.bump = maxf(0.0, k.bump - dt * 3.0)
	if not k.st in ["lost", "ouch", "poof"]:
		var overlap := _solid_overlap(k.x, k.y, k.z)
		if not overlap.is_empty():
			var step_ok: bool = k.st == "move" and ((_jumping(k) and overlap.top <= maxf(k.z0, k.z1) + 25.0)
				or (k.kind == "walk" and overlap.top <= k.z + STEP + 5.0 and overlap.top <= maxf(k.z0, k.z1) + 10.0))
			if not step_ok:
				_pop_up(k, overlap)
				_pose(k, dt)
				return
		if k.st in ["wait", "land", "splat", "blocked", "peek", "teeter", "yield", "out", "line", "gather", "eat"]:
			var under := _floor_below(k.x, k.y, k.z + STEP)
			if under > k.z - 90.0 and under < k.z + STEP + 30.0:
				k.z = move_toward(k.z, under, 500.0 * dt)
			elif not _held_up(Vector2(k.x, k.y), k.z):
				_start_fall(k)
				_pose(k, dt)
				return
	match k.st:
		"drop", "fall":
			k.vz -= (LEAP_GRAV if k.leapt and k.z > k.top else GRAV) * dt
			if k.leapt:
				if k.z < k.top: k.vx *= exp(-5.0 * dt)          # it had its go
				k.x += k.vx.x * dt; k.y += k.vx.y * dt
				_wail(k, dt)
			elif k.popped:
				k.x += k.vx.x * dt; k.y += k.vx.y * dt
			var nz: float = k.z + k.vz * dt
			var land := _floor_below(k.x, k.y, k.z + 1.0)
			if land > VOID and land >= nz and k.vz <= 0.0:
				var drop: float = k.top - land
				var was_drop: bool = k.st == "drop"
				var was_pop: bool = k.popped
				k.z = land
				k.leapt = false
				k.popped = false
				k.vx = Vector2.ZERO
				if was_drop and not _room_at(Vector3(k.x, k.y, 0), k.vyaw, land, k, 2.0):
					var clear := _clear_landing(k, land)
					k.x = clear.x; k.y = clear.y
				k.tile = Vector2i(floori(k.x / TILE), floori(k.y / TILE))
				if drop > FALLMAX:
					_lose(k, "ouch"); _say(k, "sad")
				elif not was_drop and not was_pop and drop > HOP:
					_go(k, "splat"); _say(k, "sad")            # dazed, then it shakes it off
				else:
					_go(k, "land")
					if not was_pop: _say(k, "happy" if was_drop else "confused")
			else:
				k.z = nz
				if k.z < LOST_AT: _lose(k, "lost")
		"land":
			if k.t > 0.35: _choose(k)
		"splat":
			if k.t > 1.5: _choose(k)
		"blocked":                                   # too tall: it sits, looks at the player and meows, then has a good look round
			if k.t > 0.55 and not k.said:
				k.said = true
				_say(k, "confused")
			if k.t > 2.4:
				reveal(k, SIGHT, true)
				for o in kittens:                      # the others watched: they know that wall now too
					if o != k:
						for t in k.known:
							if absi(t.x - k.tile.x) <= SIGHT and absi(t.y - k.tile.y) <= SIGHT: o.known[t] = k.known[t]
				_choose(k)
		"peek":                                      # a drop it didn't expect: looks down, shakes its head, thinks again
			if k.t > 1.2: _choose(k)
		"teeter":                                    # a fall it means to take: wobbles at the edge, then slips off
			if k.rev != heights_rev: _choose(k)       # something was built: maybe it needn't
			elif not _is_leap(k):
				if k.t > 0.9: _start_move(k)
			else:                                      # a last look at the player first
				if k.t > 0.9 and k.t < PLEA[0] and k.wedged < 7.0 and absf(angle_difference(k.vyaw, _yaw_to_player(k))) > 0.95:
					if k.wedged > 0.8:
						for o in kittens:
							if (o.st == "wait" or o.st == "teeter" and o.i > k.i and o.t < PLEA[0]) and Vector2(o.x - k.x, o.y - k.y).length() < 320.0: _give_way(o)
					k.t -= dt; k.wedged += dt              # boxed in: it keeps at it till it has turned far enough to look
				if k.t > 0.45 and not k.said: k.said = true; _say(k, "sad")
				if k.t > PLEA[2]: _leap(k)
		"yield":
			_back_off(k, dt)
		"out":
			_crawl(k, dt)
		"line":                                      # someone's where it would land
			if k.t > (0.1 if k.lined < 0.5 else 0.25): _start_move(k)
		"wait":
			k.waited += dt
			if k.waited > PATIENCE: k.gaveup += dt
			if k.gaveup > GIVE_UP: _poof(k)
			elif k.rev != heights_rev or k.t > 1.5: _choose(k)
		"move":
			_walk(k, dt)
		"gather":                                    # at the bowl, waiting for four to arrive
			k.yaw = lerp_angle(k.yaw, _face_bowl(k), minf(1.0, dt * 6.0))
		"eat":
			k.yaw = _face_bowl(k)
	k.meow_t -= dt
	if k.meow_t <= 0.0 and k.st in ["move", "wait", "gather", "eat"]:
		_say(k, "happy" if k.st == "eat" else ("confused" if k.st == "wait" else "cute"))
		k.meow_t = (2.0 if k.st == "eat" else 6.0) + rng.randf() * 6.0
	_pose(k, dt)


func _walk(k: Dictionary, dt: float) -> void:
	"""One frame of a move between tiles."""
	if k.kind == "walk": _stroll(k, dt)
	else: _jump(k, dt)


func _stroll(k: Dictionary, dt: float) -> void:
	"""Walks, trots or gallops for the next tile, round whoever is in the way."""
	var pos := Vector2(k.x, k.y)
	if k.to_bowl: k.to = _ring_at(k)
	var to := Vector2(k.to.x, k.to.y)
	if k.leg == 0 and (pos.distance_to(k.via) < 16.0 or (to - k.via).dot(pos - k.via) > 0.0): k.leg = 1
	var aim: Vector2 = k.via if k.leg == 0 else to
	var left: float = pos.distance_to(aim) + (k.via.distance_to(to) if k.leg == 0 else 0.0)
	var want := _pace(k)
	if k.to_bowl: want = minf(want, 60.0 + sqrt(2.0 * ACCEL * left))      # it brakes for the bowl
	k.held = false
	var steer := _round(k, pos, (aim - pos).normalized(), want, dt)
	var way := Vector2(steer.x, steer.y)
	k.v = move_toward(k.v, steer.z, ACCEL * dt * (4.0 if steer.z < k.v else 1.0))
	var go_by := way * minf(k.v * dt, maxf(left, 1.0))
	var at := pos + go_by
	var over_gap: bool = k.rail and surface(at.x, at.y) < k.z + STEP + 15.0
	if not over_gap and not _firm(at, k.z):
		at = pos + Vector2(go_by.x, 0)
		if absf(go_by.x) < 0.2 or not _firm(at, k.z): at = pos + Vector2(0, go_by.y)
		if not _firm(at, k.z) or at.distance_to(pos) < 0.1: at = pos
	k.edge = k.edge + dt if k.v > 8.0 and at.distance_to(pos) < 0.05 else 0.0      # stopped by the ground, not by a kitten
	if at != pos and not _fits(k, at, k.vyaw): at = pos
	k.x = at.x; k.y = at.y
	if k.v > 8.0: k.yaw = way.angle()
	var under := _floor_below(at.x, at.y, k.z + STEP + 15.0)
	if under > k.z - 75.0 and under < k.z + STEP + 30.0: k.z = move_toward(k.z, under, 500.0 * dt)
	elif not _held_up(at, k.z) and (not k.rail or not _held_up(Vector2(k.to.x, k.to.y), k.z)):        # the plank went away under it
		_start_fall(k); return
	k.u = clampf(1.0 - left / maxf(1.0, k.len), 0.0, 1.0)
	k.dot_t -= dt
	if k.dot_t <= 0.0 and show_paths:
		k.dot_t = 0.25
		_draw_path(k)
	# getting nowhere?
	if left < k.best - 3.0: k.best = left; k.stuck = 0.0
	else: k.stuck += dt
	if k.edge > 0.5 and _covered(k): k.edge = 0.0; k.tile = _tile_at(k); _choose(k); return
	if k.edge > 0.5 or k.stuck > 0.6 and not k.held:   # an awkward corner, or a small gap: straight over it
		k.rail = true; k.stuck = 0.0; k.edge = 0.0
	elif k.stuck > 1.5:                                # a kitten: they compare notes, and it looks for a way round
		k.jam += 1
		_compare_notes(k)
		if _outranked(k): _give_way(k); return
		if k.to_bowl: k.best = INF; k.stuck = 0.0
		else: k.tile = _tile_at(k); _choose(k); return
	if k.to_bowl:
		var c := centre(goal())
		if absf(at.distance_to(Vector2(c.x, c.y)) - BOWL_R) < 9.0: _arrive(k)
	elif k.leg == 1:
		var line: Vector2 = to - (k.via if k.via.distance_to(to) > 5.0 else Vector2(k.from.x, k.from.y))
		if at.distance_to(to) < 8.0 or line.dot(to - at) <= 0.0: k.jam = 0; _arrive(k)


func _compare_notes(k: Dictionary) -> void:
	"""Stuck in a crowd, it has a good look round and learns what those near it know, so they don't pull against each other."""
	reveal(k, SIGHT, true)
	for o in kittens:
		if o.i != k.i and Vector2(o.x - k.x, o.y - k.y).length() < 340.0:
			for t in o.known: k.known[t] = o.known[t]


func _claim(k: Dictionary) -> Array:
	"""Who goes first in a jam: whoever is about to jump, longest wait first, then the nearest to dinner."""
	return [0, -k.lined, k.i] if k.st == "line" or _jumping(k) else [1, float(k.path.size()), k.i]


func _outranked(k: Dictionary) -> bool:
	for o in kittens:
		if o.i == k.i or not o.st in ["line", "move"] or (absf(o.z - k.z) > TALL and not (k.st == "line" and absf(o.z - k.z1) < TALL)) or Vector2(o.x - k.x, o.y - k.y).length() > 340.0: continue
		if _claim(o) < _claim(k): return true
	return false


func _give_way(k: Dictionary) -> void:
	"""It backs off into the most open space near it for a moment, so whoever goes first can."""
	var pos := Vector2(k.x, k.y)
	var best := -INF
	k.flee = Vector2.ZERO
	for i in 16:
		var d := Vector2.from_angle(i * TAU / 16.0)
		if not (_firm(pos + d * 50.0, k.z) and _firm(pos + d * 120.0, k.z)): continue
		var open := 0.0 if _firm(pos + d * 220.0, k.z) else -60.0
		var near := 600.0
		for o in kittens:
			if o.i != k.i and _solid(o) and absf(o.z - k.z) < TALL: near = minf(near, (pos + d * 170.0).distance_to(Vector2(o.x, o.y)))
		if open + near > best: best = open + near; k.flee = d
	k.tile = _tile_at(k)
	k.flee_for = rng.randf_range(0.9, 1.9)
	k.v = 0.0
	_go(k, "yield")


func _back_off(k: Dictionary, dt: float) -> void:
	var at: Vector2 = Vector2(k.x, k.y) + k.flee * WALK * dt
	k.v = 0.0
	if k.t < k.flee_for * 0.7 and k.flee != Vector2.ZERO:
		k.yaw = k.flee.angle()
		if _firm(at, k.z) and _fits(k, at, k.vyaw):
			k.x = at.x; k.y = at.y; k.v = WALK
			k.z = move_toward(k.z, surface(at.x, at.y), 500.0 * dt)
	k.tile = _tile_at(k)
	if k.t > k.flee_for: _choose(k)


func _tile_at(k: Dictionary) -> Vector2i:
	return Vector2i(floori(k.x / TILE), floori(k.y / TILE))


func _firm(p: Vector2, z: float) -> bool:
	"""Whether a kitten at height z can put itself at p: ground there, no wall, no edge."""
	var h := surface(p.x, p.y)
	return h > z - 75.0 and h < z + STEP + 15.0


func _held_up(p: Vector2, z: float) -> bool:
	"""Whether there's anything under a kitten at all: under its middle or a paw (never a board overhead)."""
	for d in [Vector2.ZERO, Vector2(50, 0), Vector2(-50, 0), Vector2(0, 50), Vector2(0, -50)]:
		if _floor_below(p.x + d.x, p.y + d.y, z + STEP) > z - 90.0: return true
	return false


func _balls(k: Dictionary) -> Array:
	"""Its head and its rump: [middle, radius] each."""
	return _balls_at(Vector2(k.x, k.y) - Vector2.from_angle(k.vyaw) * k.back, k.vyaw)


func _balls_at(p: Vector2, yaw: float) -> Array:
	var d := Vector2.from_angle(yaw)
	return [[p + d * HEAD, head_r], [p + d * RUMP, RUMP_R]]


func _inside(k: Dictionary, p: Vector2, yaw: float) -> float:
	"""How far into another kitten it would be there (mm)."""
	var mine := _balls_at(p - Vector2.from_angle(yaw) * k.back, yaw)
	var deep := 0.0
	for o in kittens:
		if o.i == k.i or not _solid(o) or absf(o.z - k.z) > TALL or Vector2(o.x, o.y).distance_to(p) > 320.0: continue
		for b in _balls(o):
			for a in mine: deep = maxf(deep, a[1] + b[1] - a[0].distance_to(b[0]))
	return deep


func _fits(k: Dictionary, p: Vector2, yaw: float) -> bool:
	"""Whether it can move or turn like that: it may lean on another (which makes room, _crowd) but not go into it."""
	var deep := _inside(k, p, yaw)
	return deep < (14.0 if k.st == "teeter" else 6.0) or deep <= _inside(k, Vector2(k.x, k.y), k.vyaw)


func _solid(k: Dictionary) -> bool:
	return not k.st in ["drop", "fall", "lost", "ouch", "poof"]


func _jumping(k: Dictionary) -> bool:
	return k.st == "move" and k.kind != "walk"


func _room_at(p: Vector3, yaw: float, z: float, me, spare := -6.0) -> bool:
	"""Whether a kitten would fit there: nobody in it, and nobody on the way to landing in it."""
	var mine := _balls_at(Vector2(p.x, p.y), yaw)
	for o in kittens:
		if me != null and o.i == me.i: continue
		var theirs: Array = []
		if _solid(o) and (absf(o.z - z) < TALL or _jumping(o) and absf(o.z0 - z) < TALL): theirs += _balls(o)
		if _jumping(o) and absf(o.z1 - z) < TALL: theirs += _balls_at(Vector2(o.to.x, o.to.y), o.yaw)
		for a in mine:
			for b in theirs:
				if a[0].distance_to(b[0]) < a[1] + b[1] + spare: return false
	return true


func _before(a: Dictionary, b: Dictionary) -> bool:
	"""Whose turn it is of two waiting to jump: the one that has waited longer."""
	return a.i < b.i if absf(a.lined - b.lined) < 0.3 else a.lined > b.lined


func _way_clear(k: Dictionary) -> bool:
	"""Whether nobody stands beside the way over to where it lands."""
	for u in [0.3, 0.5, 0.7]:
		var p: Vector3 = k.from.lerp(k.to, u)
		for o in kittens:
			if o.i == k.i or not _solid(o) or (absf(o.z - k.z0) > TALL and absf(o.z - k.z1) > TALL): continue
			for a in _balls_at(Vector2(p.x, p.y), k.yaw):
				for b in _balls(o):
					if a[0].distance_to(b[0]) < a[1] + b[1] - 10.0 and (b[0] - Vector2(k.x, k.y)).dot(Vector2.from_angle(k.yaw)) > 0.0: return false
	return true


func _first(k: Dictionary, o: Dictionary) -> bool:
	"""Who goes first when two meet head on: the one with a whole way, then the nearer to dinner."""
	var a := [0 if way_is_whole(k) else 1, k.path.size(), k.i]
	var b := [0 if way_is_whole(o) else 1, o.path.size(), o.i]
	return a < b


func _round(k: Dictionary, pos: Vector2, ahead: Vector2, want: float, dt: float) -> Vector3:
	"""Which way to step and how fast (x, y, mm/s): it follows a kitten going its way, goes round one that isn't where
	there's room beside it, and shoulders it along where there isn't."""
	k.side_t -= dt
	var side := ahead.orthogonal()
	var look: float = 90.0 + k.v * 0.45
	var gap := INF
	var lead = null
	var off := 0.0
	for o in kittens:
		var falls: bool = o.st == "drop" and o.top - k.z < 500.0      # one coming down from the hatch
		if o.i == k.i or not falls and not (_solid(o) and absf(o.z - k.z) < TALL) and not (_jumping(o) and absf(o.z1 - k.z) < TALL): continue
		if (k.to_bowl or k.path.size() <= 3) and o.st in ["gather", "eat"]:                # they shuffle up for it (_crowd)
			if pos.distance_to(Vector2(o.x, o.y)) < 330.0: want = minf(want, 150.0); k.held = true
			continue
		var theirs := _balls(o)
		if _jumping(o): theirs = (theirs if absf(o.z - k.z) < TALL else []) + (_balls_at(Vector2(o.to.x, o.to.y), o.yaw) if absf(o.z1 - k.z) < TALL else [])
		for b in theirs:
			var rel: Vector2 = b[0] - pos
			var f := rel.dot(ahead)
			var l := rel.dot(side)
			if f < 0.0 or absf(l) > b[1] + head_r + 3.0: continue
			var g: float = f - HEAD - head_r - b[1]
			if g < look and g < gap: gap = g; lead = o; off = l
	if lead == null: return Vector3(ahead.x, ahead.y, want)
	var their := Vector2.from_angle(lead.yaw)
	if lead.st == "move" and their.dot(ahead) > 0.3 and (lead.v > want * 0.5 or lead.kind != "walk" or _first(lead, k)):
		k.held = true
		return Vector3(ahead.x, ahead.y, clampf(lead.v + (gap - 14.0) * 3.0, 0.0, want))
	if k.side_t <= 0.0: k.side = -signf(off) if absf(off) > 20.0 else -1.0
	for s in [k.side, -k.side]:
		var q: Vector2 = Vector2(lead.x, lead.y) + side * s * (head_r * 2.0 + 14.0)
		if not (_firm(q, k.z) and _firm(q + ahead * 90.0, k.z) and _firm(q - ahead * 90.0, k.z)): continue
		if not _room_at(Vector3(q.x, q.y, 0), ahead.angle(), k.z, k): 
			if not _only_blocks(q, ahead.angle(), k, lead): continue
		k.side = s; k.side_t = 0.8
		var h: Vector2 = (q + ahead * (40.0 if gap > 0.0 else 130.0) - pos).normalized()
		if gap < 10.0 and h.dot(side * s) < 0.5: h = (side * s + ahead * 0.5).normalized()
		k.held = true
		return Vector3(h.x, h.y, minf(want, 110.0 + maxf(0.0, gap) * 2.0))
	k.held = true
	var pushy: bool = not _jumping(lead) and lead.st != "teeter" and (lead.st != "move" or _first(k, lead))
	return Vector3(ahead.x, ahead.y, clampf((gap - 6.0) * 4.0, SHOVE if pushy else 0.0, want))


func _only_blocks(q: Vector2, yaw: float, k: Dictionary, lead: Dictionary) -> bool:
	"""Whether the only one in that place is the one being passed (it's a bit long to clear exactly)."""
	for o in kittens:
		if o.i == k.i or o.i == lead.i or not _solid(o) or absf(o.z - k.z) > TALL: continue
		for a in _balls_at(q, yaw):
			for b in _balls(o):
				if a[0].distance_to(b[0]) < a[1] + b[1]: return false
	return true


func _give(k: Dictionary) -> float:
	"""How easily it's moved."""
	match k.st:
		"wait", "gather", "yield": return 1.0
		"eat", "land", "splat", "line", "blocked", "peek": return 0.5
		"teeter": return 0.1
		"move": return 0.0 if k.kind != "walk" else (0.2 if k.to_bowl else 0.5)
	return 0.0


func _crowd(dt: float) -> void:
	"""Kittens are solid: any two that touch are moved apart, never over an edge or into a wall. One that's about to land
	somewhere clears the place first."""
	var was: Array = []
	for k in kittens: was.append(Vector2(k.x, k.y))
	for turn in 4:
		for i in kittens.size():
			var a: Dictionary = kittens[i]
			if a.st == "drop" or (a.st == "fall" and a.popped):      # make room under a dropping or popped kitten
				var pa := _balls(a).map(func(x): return [x[0], x[1] + 25.0])
				for b in kittens:
					if b.i != a.i and _solid(b) and absf(a.z - b.z) < 500.0 and not _jumping(b):
						_apart(a, b, pa, _balls(b), 0.0, 1.0, 450.0 * dt * 0.25)
				continue
			if not _solid(a): continue
			for j in kittens.size():
				if j == i: continue
				var b: Dictionary = kittens[j]
				if not _solid(b): continue
				if j > i and absf(a.z - b.z) < TALL and absf(a.x - b.x) < 300.0 and absf(a.y - b.y) < 300.0: _apart(a, b, _balls(a), _balls(b), _give(a), _give(b), PUSH * dt * 0.25)
				if a.st == "line" and (b.st in SITTING or b.st == "yield") and absf(a.z - b.z) < TALL and (b.st != "line" or _before(a, b)):
					for u in [0.0, 0.3, 0.5, 0.7]:            # out of its way as it turns, and over
						var p: Vector3 = a.from.lerp(a.to, u)
						_apart(a, b, _balls_at(Vector2(p.x, p.y), a.yaw), _balls(b), 0.0, 1.0, 140.0 * dt * 0.25)
				if (_jumping(a) or a.st == "line") and absf(a.z1 - b.z) < TALL and (b.st in SITTING or b.st == "yield" or b.st == "move" and b.kind == "walk"):
					_apart(a, b, _balls_at(Vector2(a.to.x, a.to.y), a.yaw).map(func(x): return [x[0], x[1] + 18.0]), _balls(b), 0.0, 1.0, 140.0 * dt * 0.25)      # and a bit to spare, as _room_at wants
	for i in kittens.size():
		var k: Dictionary = kittens[i]
		if not _solid(k) or _jumping(k): continue
		if k.st in ["move", "wait", "yield"]:                      # its cheeks and flanks stay out of walls beside it
			var side := Vector2.from_angle(k.vyaw).orthogonal()
			for b in _balls(k):
				for s in [-1.0, 1.0]:
					var p: Vector2 = b[0] + side * s * b[1]
					if surface(p.x, p.y) > k.z + STEP + 25.0 and surface(b[0].x, b[0].y) < k.z + STEP: _shift(k, -side * s * 90.0 * dt)
		var moved: float = Vector2(k.x, k.y).distance_to(was[i]) / maxf(dt, 0.0001)
		k.shift = lerpf(k.shift, moved, 1.0 - exp(-10.0 * dt))
		k.hey -= dt
		if k.st in SITTING and moved > 1.0:
			if k.shift > 45.0 and k.hey <= 0.0 and k.st == "wait": k.hey = 9.0; _say(k, "cute")
			if k.st == "wait": k.tile = _tile_at(k)
			if k.st == "line" and k.tile != _tile_at(k): k.tile = _tile_at(k); _choose(k); continue
			var h := surface(k.x, k.y)
			if absf(h - k.z) < 75.0: k.z = h


func _apart(a: Dictionary, b: Dictionary, pa: Array, pb: Array, ga: float, gb: float, most: float) -> void:
	if ga + gb <= 0.0: return
	var deep := 0.0
	var n := Vector2.ZERO
	for x in pa:
		for y in pb:
			var d: Vector2 = y[0] - x[0]
			var over: float = x[1] + y[1] - d.length()
			if over > deep:
				deep = over
				n = d.normalized() if d.length() > 1.0 else Vector2.from_angle(a.i * 2.4)
	if deep <= 0.0: return
	if a.st == "move" and b.st == "move" and ga > 0.0 and gb > 0.0 and Vector2.from_angle(a.yaw).dot(Vector2.from_angle(b.yaw)) < -0.3:
		if _first(a, b): ga = 0.04; gb = 1.0
		else: ga = 1.0; gb = 0.04
	deep = minf(deep, most)
	var ma := _shift(a, -n * deep * ga / (ga + gb)) if ga > 0.0 else 0.0
	var mb := _shift(b, n * (deep - ma)) if gb > 0.0 else 0.0
	if ma + mb < deep - 0.01 and ga > 0.0: _shift(a, -n * (deep - ma - mb))      # the other had nowhere to go


func _shift(k: Dictionary, d: Vector2) -> float:
	"""Moves a kitten aside if it can stand there; how far it went (mm)."""
	var pos := Vector2(k.x, k.y)
	if k.st in ["gather", "eat"]:                         # round the bowl
		var c := Vector2(centre(goal()).x, centre(goal()).y)
		var p := c + (pos + d - c).normalized() * BOWL_R
		if p.distance_to(pos) < d.length() * 0.35:
			var turn := signf((pos - c).cross(d))
			if absf((pos - c).normalized().cross(d.normalized())) < 0.05: turn = 1.0 if k.i % 2 == 0 else -1.0
			for s in [turn, -turn]:
				p = c + (pos - c).normalized().rotated(s * d.length() / BOWL_R) * BOWL_R
				if _ring_ok((p - c).angle(), k.z) and _fits(k, p, (c - p).angle()): break
		if not _ring_ok((p - c).angle(), k.z): return 0.0
		k.x = p.x; k.y = p.y
		k.yaw = (c - p).angle()
		return p.distance_to(pos)
	for way in [d, Vector2(d.x, 0), Vector2(0, d.y)]:
		if way.length() < 0.01: continue
		var p: Vector2 = pos + way
		if k.st in ["teeter", "blocked", "peek"]:      # these are about the tile they're on
			var tc := centre(k.tile)
			p = p.clamp(Vector2(tc.x - 92.0, tc.y - 92.0), Vector2(tc.x + 92.0, tc.y + 92.0))
		if p.distance_to(pos) < 0.01 or not _firm(p, k.z) or not _fits(k, p, k.vyaw): continue
		k.x = p.x; k.y = p.y
		return p.distance_to(pos)
	return 0.0


func _jump(k: Dictionary, dt: float) -> void:
	"""A bound, climb, hop or fall: timed to its clip."""
	var nu: float = minf(1.0, k.u + dt / k.dur)
	var nxt := _along(k, nu)
	k.u = nu
	k.dot_t -= dt
	if k.dot_t <= 0.0 and show_paths:
		k.dot_t = 0.25
		_draw_path(k)
	var u: float = k.u
	k.x = nxt.x; k.y = nxt.y
	match k.kind:
		"climb": k.z = lerpf(lerpf(k.z0, k.z1 - HANG_DROP, smoothstep(0.13, 0.28, u)), k.z1, smoothstep(0.56, 0.8, u))
		"bound": k.z = lerpf(k.z0, k.z1, smoothstep(0.26, 0.52, u))      # the clip's own jump is on top of these
		"hop": k.z = lerpf(k.z0, k.z1, smoothstep(0.45, 0.8, u))
	if k.kind == "climb":
		if k.u < 0.13 and not _held_up(Vector2(k.x, k.y), k.z):
			_start_fall(k); return
		if k.u >= 0.13 and _floor_below(k.to.x, k.to.y, k.z1 + STEP) < k.z1 - BOUND:
			_start_fall(k); return
	if k.kind == "fall" and u >= 0.5:
		k.vz = 0.0; k.top = k.z0; _go(k, "fall"); return
	if u >= 1.0: k.jam = 0; _arrive(k)


func _arrive(k: Dictionary) -> void:
	"""The end of a move: at the bowl, or on a tile with the next one to choose."""
	if k.to_bowl:
		_go(k, "eat" if t_eat >= 0.0 else "gather")
		if home < GOAL_KITTENS:
			home += 1
			_update_bowl_label()
			if home == 1 and _open_way:
				t_spawn = minf(t_spawn, SPAWN_FAST)
		_say(k, "happy")
		k.path = []
		_draw_path(k)
		return
	k.tile = _tile_at(k)
	var under := surface(k.x, k.y, k.z + STEP)
	if under <= VOID or under < k.z - BOUND:              # the plank went away under it (a smaller drop: down a ramp)
		if k.kind != "walk" or not _held_up(Vector2(k.x, k.y), k.z):
			k.vz = 0.0; k.top = k.z; _go(k, "fall"); return
	else: k.z = under
	_choose(k)


func _along(k: Dictionary, u: float) -> Vector3:
	"""Where a move has got to over the ground: steady for a walk, timed to the clip for a jump or a climb."""
	match k.kind:
		"bound", "hop": return k.from.lerp(k.to, smoothstep(0.24, 0.76, u))
		"climb": return k.from.lerp(k.hang, smoothstep(0.13, 0.28, u)).lerp(k.to, smoothstep(0.64, 0.9, u))
	return k.from.lerp(k.to, u)


func _is_leap(k: Dictionary) -> bool:
	"""Whether what's next is a gap (a hole, or a drop it wouldn't survive) and not just a fall."""
	var hb: float = heights.get(k.next, VOID)
	return hb <= VOID or _here(k) - hb > FALLMAX


func _leap(k: Dictionary) -> void:
	"""It has waited long enough: it leaps for the far side, and doesn't make it."""
	var dir := Vector2(k.next - k.tile).normalized()
	var near := -1.0
	var far := 700.0
	for s in range(0, 1200, 20):
		var solid: bool = surface(k.x + dir.x * s, k.y + dir.y * s, k.z + 500.0) > k.z - HOP
		if near < 0.0 and not solid: near = s
		elif near >= 0.0 and solid: far = s; break
	near = maxf(near, 0.0)
	var reach := near + minf(far - near, 700.0) * LEAP_REACH
	k.vz = LEAP_UP
	k.vx = dir * reach / (2.0 * LEAP_UP / LEAP_GRAV)
	k.top = k.z; k.leapt = true; k.path = []
	_draw_path(k)
	for w in wailers:
		if w.playing: continue
		w.stream = wails[rng.randi() % wails.size()]
		k.wail = w; k.base = k.voice * 1.12
		k.ear = _ear(k); k.ear0 = k.ear
		w.pitch_scale = k.base; w.volume_db = 0.0
		w.play()
		k.rig.kitten.open_mouth(2.4, 0.3)
		break
	_go(k, "fall")


func _ear(k: Dictionary) -> float:
	"""Metres from the player to a kitten."""
	return m.cam.global_position.distance_to(Geo.m2g(Vector3(k.x, k.y, k.z)))


func _wail(k: Dictionary, dt: float) -> void:
	"""The Doppler effect: its meow drops as it falls away faster and faster, and fades with distance."""
	if k.wail == null: return
	var d := _ear(k)
	var away: float = (d - k.ear) / maxf(dt, 0.0001)
	k.ear = d
	k.wail.pitch_scale = clampf(k.base / (1.0 + maxf(away, -1.0) / WAIL_SOUND), 0.2, 2.0)
	k.wail.volume_db = -26.0 * log(maxf(1.0, d / k.ear0)) / log(10.0)


func way_is_whole(k: Dictionary) -> bool:
	"""Whether the way it means to go really gets to the bowl, on the yard as it is now: no gap, wall or bad fall."""
	if k.path.is_empty(): return k.to_bowl
	var h: float = _here(k)
	for t in k.path:
		var n: float = heights.get(t, VOID)
		if n <= VOID or classify(n - h) in ["tall", "fall"]: return false
		h = n
	return true


func _gallop_tiles() -> int:
	return mini(GALLOP_TILES + home * GALLOP_STEP, GALLOP_MAX)


func _pace(k: Dictionary) -> float:
	if not way_is_whole(k): return WALK
	if k.path.size() > _gallop_tiles(): return TROT
	var h: float = _here(k)
	for t in k.path:                                  # nothing left to climb on the way
		if classify(heights.get(t, VOID) - h) != "step": return TROT
		h = heights[t]
	return GALLOP


func _covered(k: Dictionary) -> bool:
	"""Whether there's something over it: a board put above it, or on it."""
	return surface(k.x, k.y) > k.z + STEP + 15.0


func _get_out(k: Dictionary) -> bool:
	"""A board sits well above it (overlapping solids are already popped by _pop_up): walk out from under it."""
	var from := _tile_at(k)
	var prev := {from: from}
	var open: Array = [from]
	while not open.is_empty():
		var t: Vector2i = open.pop_front()
		var c := centre(t)
		if t != from and absf(surface(c.x, c.y) - k.z) < 75.0:
			k.out = []
			while t != from: k.out.push_front(Vector2(centre(t).x, centre(t).y)); t = prev[t]
			k.path = []; _draw_path(k)
			_go(k, "out")
			return true
		for d in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
			var n: Vector2i = t + d
			if n.x < 0 or n.y < 0 or n.x >= L.cols or n.y >= L.rows or prev.has(n): continue
			var nc := centre(n)
			if absf(_floor_below(nc.x, nc.y, k.z + HEADROOM) - k.z) > 75.0 or not _open_between(c, nc, k.z): continue
			prev[n] = t
			open.append(n)
	return false


func _open_between(a: Vector3, b: Vector3, z: float) -> bool:
	return _ray(Vector3(a.x, a.y, z + 80.0), Vector3(b.x, b.y, z + 80.0)).is_empty()


func _crawl(k: Dictionary, dt: float) -> void:
	"""Out from under what was built over it."""
	if k.out.is_empty() or k.t > 12.0:
		k.v = 0.0; k.tile = _tile_at(k); _go(k, "land"); return
	var pos := Vector2(k.x, k.y)
	var way: Vector2 = k.out[0] - pos
	if way.length() < 12.0: k.out.pop_front(); return
	var at := pos + way.normalized() * WALK * dt
	k.yaw = way.angle()
	k.v = WALK if _fits(k, at, k.vyaw) else 0.0
	if k.v > 0.0: k.x = at.x; k.y = at.y


func _choose(k: Dictionary) -> void:
	"""At a tile: what it can see now, then the next tile of the cheapest way it knows, or sit and wait."""
	if _covered(k) and _get_out(k): return
	if k.tile == goal():                              # landed by the bowl
		k.next = k.tile
		_start_move(k)
		return
	reveal(k, SIGHT)
	k.rev = heights_rev
	var desperate: bool = k.waited > PATIENCE
	var path := plan(k, desperate)
	k.path = path
	if path.is_empty():
		_draw_path(k)
		if k.st != "wait":
			_say(k, "confused")
			_go(k, "wait")
		else: k.t = 0.0
		return
	var n: Vector2i = path[0]
	if path.size() <= 4 and _level_to(k, path): n = goal()      # straight to its place at the bowl
	var hb: float = heights.get(n, VOID)
	var knew: bool = k.known.has(n) and absf(k.known[n] - hb) < 2.0
	var here := _here(k)
	if hb <= here + CLIMB: k.known[n] = hb         # the next tile it sees, unless it's a wall it can't judge
	k.next = n
	k.yaw = atan2(n.y - k.tile.y, n.x - k.tile.x)
	_draw_path(k)
	var type := classify(hb - here) if hb > VOID else "fall"
	match type:
		"tall":
			_go(k, "blocked"); k.said = false               # it hoped it was lower
			return
		"fall":
			if not knew:
				_go(k, "peek")                             # a drop it didn't see coming
				return
			_go(k, "teeter"); k.said = false; k.wedged = 0.0; k.face = k.yaw
			return
	_start_move(k)


func _level_to(k: Dictionary, path: Array) -> bool:
	var h := _here(k)
	for t in path:
		var n: float = heights.get(t, VOID)
		if n <= VOID or classify(n - h) != "step": return false
		h = n
	var to := _ring_at(k)
	var from := Vector3(k.x, k.y, 0)
	var z: float = k.z
	for i in range(1, int(from.distance_to(to) / 40.0) + 1):          # and nothing in the way as it goes straight there
		var p := from.move_toward(to, i * 40.0)
		if not _firm(Vector2(p.x, p.y), z): return false
		z = surface(p.x, p.y)
	return true


func stand(t: Vector2i) -> Vector3:
	"""Where a kitten stands on a tile."""
	var s: Vector2 = spots.get(t, Vector2.ZERO)
	return centre(t) + Vector3(s.x, s.y, 0)


func supported(p: Vector3, h: float, tol := 40.0) -> bool:
	"""Whether a kitten standing at p would be on a top at about height h (not off an edge)."""
	return absf(surface(p.x, p.y, h + BOUND) - h) <= tol


func _start_move(k: Dictionary) -> void:
	var n: Vector2i = k.next
	var hb: float = heights.get(n, VOID)
	var dh: float = hb - _here(k)
	var d := Vector2(n - k.tile)
	var side := Vector3(-d.y, d.x, 0)
	k.from = Vector3(k.x, k.y, 0)
	k.to = stand(n)
	if hb > VOID and supported(k.to + side * k.off, hb): k.to += side * k.off      # its own lane, where there's room
	k.to_bowl = n == goal()
	if k.to_bowl: k.to = _ring_at(k)
	k.z0 = k.z
	k.u = 0.0
	k.best = INF; k.stuck = 0.0; k.rail = false
	# onto the next tile in line with where it will stand there, so it doesn't cut a narrow board's corner
	k.via = Vector2(k.to.x, k.to.y); k.leg = 1
	if not k.to_bowl:
		var door := Vector2(k.to.x, k.to.y) - d * 96.0
		if absf(d.dot(Vector2(k.x, k.y) - door)) > 20.0 and absf(d.orthogonal().dot(Vector2(k.x, k.y) - door)) > 25.0: k.via = door; k.leg = 0
	k.yaw = atan2(k.to.y - k.from.y, k.to.x - k.from.x)
	var len := Vector2(k.to.x - k.from.x, k.to.y - k.from.y).length()
	k.len = len
	var top := surface(k.to.x, k.to.y, hb + BOUND) if hb > VOID else VOID
	if top > VOID and absf(top - hb) <= 45.0: hb = top         # the height right where it will stand (a ramp)
	if hb <= VOID or -dh > HOP:
		k.kind = "fall"; k.z1 = k.z; k.dur = maxf(0.3, len / WALK)
	elif dh > BOUND:
		k.kind = "climb"; k.z1 = hb; k.dur = CLIMB_TIME
		var dir: Vector3 = (k.to - k.from).normalized()
		var edge := len * 0.5
		for s in range(0, int(len), 5):                 # the edge it catches
			if surface(k.from.x + dir.x * s, k.from.y + dir.y * s, hb + 45.0) >= hb - 25.0: edge = s; break
		k.hang = k.from + dir * (edge - HANG_BACK)
		var past: Vector3 = k.from + dir * (edge + CLIMB_PAST)
		if not k.to_bowl and supported(past, hb): k.to = past
	elif dh > STEP:
		k.kind = "bound"; k.z1 = hb; k.dur = BOUND_TIME
	elif dh < -60.0:
		k.kind = "hop"; k.z1 = hb; k.dur = HOP_TIME
	else:
		k.kind = "walk"; k.z1 = hb; k.dur = maxf(0.3, len / WALK)
	if k.waited <= PATIENCE: k.waited = 0.0
	k.gaveup = 0.0
	if k.kind != "walk":
		k.v = 0.0
		if k.kind != "fall" and not (absf(angle_difference(k.vyaw, k.yaw)) < 0.25 and _room_at(k.to, k.yaw, k.z1, k, 14.0) and _way_clear(k)):      # it waits till there's room to land
			if k.st != "line": k.lined = 0.0; _go(k, "line")
			k.lined += k.t; k.t = 0.0
			if k.lined > 1.5:
				var was: Vector2i = k.next
				_compare_notes(k)                          # their way may be the better one
				var better := plan(k)
				if not better.is_empty() and better[0] != was: k.lined = 0.0; _choose(k)
				elif k.lined > 2.5 and _outranked(k): _give_way(k)
			return
	if k.kind == "climb": _say(k, "effort")
	_go(k, "move")


# ---------------- the food bowl ----------------
func goal() -> Vector2i:
	return Vector2i(L.exit[0], L.exit[1])


func _ring_ok(a: float, z: float) -> bool:
	"""Whether there's ground to stand on at that side of the bowl."""
	var c := centre(goal())
	var d := Vector2.from_angle(a)
	for r in [BOWL_R - 60.0, BOWL_R, BOWL_R + 30.0]:
		if not _firm(Vector2(c.x, c.y) + d * r, z): return false
	return true


func _ring_at(k: Dictionary) -> Vector3:
	"""Its place at the bowl: the side it comes from (or the nearest with ground); whoever sits there shuffles round."""
	var c := centre(goal())
	var h: float = heights.get(goal(), k.z)
	var a := atan2(k.y - c.y, k.x - c.x)
	for i in 37:
		var b := a + (i + 1) / 2 * (0.0873 * (1.0 if i % 2 == 0 else -1.0))
		if _ring_ok(b, h): return Vector3(c.x + cos(b) * BOWL_R, c.y + sin(b) * BOWL_R, 0)
	return Vector3(c.x + cos(a) * BOWL_R, c.y + sin(a) * BOWL_R, 0)


func _face_bowl(k: Dictionary) -> float:
	var c := centre(goal())
	return atan2(c.y - k.y, c.x - k.x)


# ---------------- a kitten's look (after the kitten spike's smooth kitten) ----------------
func _ellipsoid(parent: Node3D, mat: Material, scale_v: Vector3, pos: Vector3) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var s := SphereMesh.new()
	s.radius = 1.0; s.height = 2.0; s.radial_segments = 16; s.rings = 8
	mi.mesh = s
	mi.material_override = mat
	mi.scale = scale_v
	mi.position = pos
	parent.add_child(mi)
	return mi


func _kitten(coat: Dictionary) -> Dictionary:
	var root := Node3D.new()
	kitten_root.add_child(root)
	var squash := Node3D.new(); root.add_child(squash)
	var kit := Kitten.instantiate()
	kit.coat = coat.coat
	kit.long_hair = coat.long
	kit.layers = 4 if DisplayServer.is_touchscreen_available() else 8       # a phone draws less fur
	kit.min_layers = 3 if DisplayServer.is_touchscreen_available() else 4
	kit.full_fur_distance = 1.2
	kit.scale = Vector3.ONE * KS
	kit.rotation.y = PI / 2.0                          # it's made facing +Z; Pips's kittens face +X
	kit.autoplay = "moves/Fall"
	squash.add_child(kit)
	return {"root": root, "squash": squash, "kitten": kit, "heart": _heart(root)}


func _pose(k: Dictionary, dt: float) -> void:
	"""The clip, the head and the whole body's lean for what a kitten is doing."""
	var kit = k.rig.kitten
	var t: float = k.t
	var p := {"sq": 1.0, "scale": 1.0, "spin": 0.0, "lift": 0.0, "roll": 0.0}
	var nod := Vector2.ZERO
	var look := 0.0                                   # how much it looks at the player
	var back := 0.0                                   # mm it stands back so its nose isn't in the wall
	var walks := false
	match k.st:
		"drop", "fall":
			if (k.leapt and t < 0.6) or (k.popped and k.vz > 0.0): kit.act("moves/Leap", 1.0, 0.06)
			else: kit.act("moves/Fall", 1.6 if k.leapt else 1.0, 0.15)
			p.scale = smoothstep(0.0, 0.25, t) if k.st == "drop" else 1.0
		"land":
			kit.act("Idle", 1.0, 0.12)
			p.sq = 1.0 - 0.22 * sin(PI * clampf(t / 0.35, 0, 1))
		"wait":                                      # sits and looks to the player for help, or about for a way
			kit.act("moves/Sit", 1.0, 0.3)
			look = 1.0 if fmod(t + k.waited + k.i * 1.7, 5.0) < 3.4 else 0.0
			if look == 0.0: nod.x = sin((k.waited + k.i) * 1.6) * 0.6
		"blocked":
			kit.act("moves/Sit", 1.0, 0.25)
			look = 1.0
			back = 30.0
			if t < 0.3: p.sq = 1.0 - 0.12 * sin(PI * t / 0.3)
			var over := angle_difference(_yaw_to_player(k), k.yaw)       # it turns round as far as its neck can't
			if absf(over) > 0.8 and t > 0.25: k.yaw = rotate_toward(k.yaw, _yaw_to_player(k) + signf(over) * 0.8, dt * 5.0)
		"line":
			kit.act("Idle", 1.0, 0.2)
		"yield", "out":
			if k.v > 0.0: kit.act("moves/Kitten walk", 1.1, 0.15)
			else: kit.act("Idle", 1.0, 0.2)
		"peek":                                      # looks down over the edge, shakes its head
			kit.act("Idle", 1.0, 0.2)
			nod.y = 0.55 * smoothstep(0.0, 0.25, t)
			if t > 0.7: nod.x = sin(t * 26.0) * 0.4
		"teeter":                                    # wobbles at the edge, then slips off
			if _is_leap(k):
				if t < PLEA[0]:                          # looks to the player: is nobody going to help?
					kit.act("Idle", 1.0, 0.25)
					look = 1.0
					var over := angle_difference(_yaw_to_player(k), k.yaw)
					if absf(over) > 0.8 and t > 0.15: k.yaw = rotate_toward(k.yaw, _yaw_to_player(k) + signf(over) * 0.8, dt * 5.0)
				else:
					k.yaw = rotate_toward(k.yaw, k.face, dt * 7.0)
					kit.act("Idle" if t < PLEA[1] else "moves/Wiggle", 1.0, 0.2)          # then winds itself up for it
			else:
				kit.act("Idle", 2.0, 0.2)
				nod.y = 0.4; p.roll = sin(t * 16.0) * 0.16
		"splat":                                     # flat and dazed, then it gets up and shakes it off
			kit.act("Idle", 1.0, 0.1)
			if t < 0.6: p.sq = 0.55
			elif t < 1.0: p.sq = lerpf(0.55, 1.0, (t - 0.6) / 0.4)
			else:
				nod.x = sin(t * 32.0) * 0.45; p.roll = sin(t * 32.0) * 0.1
		"move":
			match k.kind:
				"climb": kit.at("moves/Climb", k.u * 1.7); back = 36.0 if k.u < 0.13 else 0.0
				"bound": kit.at("Bound", k.u * 1.6); back = 30.0 if k.u < 0.22 else 0.0
				"hop": kit.at("Bound", k.u * 1.6)
				_:
					walks = true
					var clip: String = kit._clip
					if k.v < 15.0: clip = "Idle"
					elif k.v < (205.0 if clip == "moves/Trot" else 230.0): clip = "moves/Kitten walk"
					elif k.v < (430.0 if clip == "moves/Gallop" else 480.0): clip = "moves/Trot"
					else: clip = "moves/Gallop"
					kit.act(clip, k.v / CLIP_SPEED[clip] if CLIP_SPEED.has(clip) else 1.0, 0.15)
			p.sq = 1.0 - 0.1 * k.bump
		"gather":                                    # by the bowl, waiting for the others: sits, and plays a bit
			var turn := fmod(t + k.i * 2.3, 9.0)
			if turn > 6.0 and k.play == "": k.play = ["moves/Bat", "moves/High five"][rng.randi() % 2]
			elif turn < 6.0: k.play = ""
			if k.play == "" or turn > 6.0 + (2.6 if k.play == "moves/Bat" else 3.0): kit.act("moves/Sit", 1.0, 0.3)
			else: kit.act(k.play, 1.3 if k.play == "moves/High five" else 1.0, 0.25)
			look = 1.0 if fmod(t + k.i * 1.3, 4.0) < 1.6 else 0.0
		"eat":
			kit.act("moves/Eat", 1.0 + 0.04 * k.i, 0.25)
		"ouch":
			kit.act("Idle", 0.0)
			p.sq = 0.4; p.scale = maxf(0.001, 1.0 - maxf(0.0, t - 0.6) / 0.8)
		"poof":
			kit.act("moves/Sit", 1.0, 0.2)
			p.spin = t * t * 14.0; p.scale = maxf(0.001, 1.0 - t / 1.2); p.lift = t * 0.12
	if k.st in ["wait", "gather", "eat", "line"] and k.shift > 22.0:      # moved along: it takes little steps
		kit.act("moves/Kitten walk", clampf(k.shift / CLIP_SPEED["moves/Kitten walk"], 0.5, 2.0), 0.15)
	kit.look_at_point(m.cam.global_position, look)
	kit.nod = nod
	# its feet follow the ground: up and down a ramp, over treads
	var dir := Vector3(cos(k.vyaw), sin(k.vyaw), 0)
	var tilt := 0.0
	var dz := 0.0
	if walks or k.st in SITTING or k.st == "yield":
		var h := [0.0, 0.0]
		for i in 2:
			var at: float = surface(k.x + dir.x * (84.0 * i - 42.0), k.y + dir.y * (84.0 * i - 42.0), k.z + STEP + 25.0)
			h[i] = at - k.z if at > k.z - 75.0 else 0.0
		tilt = clampf(atan2(h[1] - h[0], 84.0), -0.6, 0.6)
		dz = (h[0] + h[1]) * 0.5
	k.tilt = lerpf(k.tilt, tilt, 1.0 - exp(-12.0 * dt))
	k.dz = lerpf(k.dz, dz, 1.0 - exp(-14.0 * dt))
	k.back = move_toward(k.back, back, 260.0 * dt)
	var turned := lerp_angle(k.vyaw, k.yaw, 1.0 - exp(-11.0 * dt))
	if absf(angle_difference(turned, k.vyaw)) < 0.001 or not _solid(k) or _jumping(k) or _fits(k, Vector2(k.x, k.y), turned): k.vyaw = turned
	var root: Node3D = k.rig.root
	root.position = Geo.m2g(Vector3(k.x, k.y, k.z + k.dz) - dir * k.back) + Vector3.UP * p.lift
	root.rotation.y = k.vyaw + p.spin
	root.scale = Vector3.ONE * p.scale
	k.rig.squash.scale = Vector3(1.0 / sqrt(p.sq), p.sq, 1.0 / sqrt(p.sq))
	k.rig.squash.rotation = Vector3(p.roll, 0, k.tilt)
	var heart: Node3D = k.rig.heart
	heart.visible = k.st == "eat"
	if heart.visible:
		var c := fmod(t + k.ph * 0.2, 1.3) / 1.3
		heart.position = Vector3(0.06, 0.2 + c * 0.16, 0)
		heart.scale = Vector3.ONE * (0.12 + 0.12 * sin(PI * c))


func _yaw_to_player(k: Dictionary) -> float:
	var c: Vector3 = Geo.g2m(m.cam.global_position)
	return atan2(c.y - k.y, c.x - k.x)


func _heart(parent: Node3D) -> Node3D:
	"""A little heart over an eating kitten (shapes, so it needs no font)."""
	var h := Node3D.new()
	parent.add_child(h)
	var pink := _mat(Color("ff5c8a"))
	pink.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	for s in [-1, 1]: _ellipsoid(h, pink, Vector3.ONE * 0.06, Vector3(0, 0.03, s * 0.045))
	var mi := MeshInstance3D.new()
	var cone := CylinderMesh.new()
	cone.top_radius = 0.0; cone.bottom_radius = 0.095; cone.height = 0.11; cone.radial_segments = 4
	mi.mesh = cone
	mi.material_override = pink
	mi.rotation = Vector3(PI, PI / 4, 0)
	mi.position.y = -0.04
	h.add_child(mi)
	h.rotation.y = PI / 2
	h.visible = false
	return h


# ---------------- the Paths view (kitten-paths' dotted routes) ----------------
func _dots(coat: Dictionary) -> MultiMeshInstance3D:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	var s := SphereMesh.new()
	s.radius = 0.009; s.height = 0.018; s.radial_segments = 8; s.rings = 4
	var mat := _mat(Color(coat.fur).darkened(0.15))
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	s.material = mat
	mm.mesh = s
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	mmi.visible = show_paths
	kitten_root.add_child(mmi)
	return mmi


func _draw_path(k: Dictionary) -> void:
	"""Dots along the way the kitten means to go, on the heights it believes."""
	var mm: MultiMesh = k.dots.multimesh
	var pts: Array = []
	if not k.path.is_empty():
		pts.append(Vector3(k.x, k.y, k.z))
		var z: float = k.z
		for t in k.path:
			var h = k.known.get(t)
			if h != null:
				if h <= VOID: break
				z = h
			var c := stand(t)
			pts.append(Vector3(c.x, c.y, z))
	var at: Array = []
	for i in range(1, pts.size()):
		var a: Vector3 = pts[i - 1]
		var b: Vector3 = pts[i]
		var n := int(Vector2(b.x - a.x, b.y - a.y).length() / 45.0)
		for j in n: at.append(a.lerp(b, float(j) / maxf(1.0, n)))
		if at.size() > 300: break
	mm.instance_count = at.size()
	for i in at.size():
		mm.set_instance_transform(i, Transform3D(Basis(), Geo.m2g(at[i] + Vector3(0, 0, 12))))


# ---------------- runs ----------------
func _physics_process(dt: float) -> void:
	step(dt)


func go() -> void:
	"""Restart the kitten stream with the build kept (used by test hooks)."""
	banner.visible = false
	_reset_run()
	running = true
	t_spawn = FIRST_DROP


func _reset_run() -> void:
	for k in kittens:
		k.rig.root.queue_free()
		k.dots.queue_free()
	kittens.clear()
	for w in wailers: w.stop()
	for p in players: p.stop()
	running = false; ended = false; spawned = 0; t_spawn = 0.0; t_run = 0.0; home = 0; lost = 0; t_eat = -1.0; lost_why = []
	_update_bowl_label()


func _finish_run() -> void:
	banner.visible = true
	banner_title.text = "You built it all!" if li == levels.size() - 1 else "Level done"
	banner_text.text = "All %d kittens made it to the bowl and ate." % GOAL_KITTENS
	banner_button.text = "Next level" if li < levels.size() - 1 else "Play again"


func _banner_pressed() -> void:
	banner.visible = false
	load_level(li + 1)


func sim(seconds: float) -> void:
	"""Tests: run the kittens this long at once."""
	for i in int(seconds * 60.0): step(1.0 / 60.0)


func won() -> bool:
	return ended and home >= GOAL_KITTENS


# ---------------- the page's test hooks ----------------
var _js_callbacks: Array = []     # held, or the page's functions stop working


func _web_hooks() -> void:
	"""In a page: window.pipsScreen(x, y, z) puts a model point's place on the canvas in window.pipsOut as JSON;
	window.pipsState() puts the level, home, lost and whether the run ended there. For trying the page from a script."""
	if not OS.has_feature("web"): return
	var win = JavaScriptBridge.get_interface("window")
	var screen := JavaScriptBridge.create_callback(func(args):
		var at: Vector2 = m.cam.unproject_position(Geo.m2g(Vector3(float(args[0]), float(args[1]), float(args[2]))))
		win.pipsOut = JSON.stringify([at.x, at.y]))
	var state := JavaScriptBridge.create_callback(func(_args):
		win.pipsOut = JSON.stringify({"level": li + 1, "home": home, "need": GOAL_KITTENS, "lost": lost, "ended": ended, "won": won(), "ops": doc.ops.size(),
			"kittens": kittens.size(), "spawned": spawned, "eating": t_eat >= 0.0,
			"label": bowl_label.text if bowl_label != null and is_instance_valid(bowl_label) else "",
			"cam": [m.camera_rig.dist, m.camera_rig.yaw, m.camera_rig.pitch, m.camera_rig.target.x, m.camera_rig.target.z],
			"tool": m.tool, "phone": touch.touched, "flowed": touch.flowed, "phone_bar": ui.phone_mode(), "toolbar_h": ui._bar.size.y,
			"view": get_viewport().get_visible_rect().size}))
	var level := JavaScriptBridge.create_callback(func(args): load_level(int(args[0]) - 1))
	var start := JavaScriptBridge.create_callback(func(_args): go())
	var pause := JavaScriptBridge.create_callback(func(args): hold = bool(args[0]))
	var rect := JavaScriptBridge.create_callback(func(args):
		var c: Control = null
		var what := String(args[0])
		if what == "keys": c = touch.pad_button
		elif what == "banner": c = banner_button
		elif what.begins_with("pad:"):
			for b in touch.pad.get_child(0).get_children(): if b.text == what.substr(4): c = b
		elif what.begins_with("tool:"): c = ui.tool_buttons.get(what.substr(5))
		var r := c.get_global_rect() if c != null and c.is_visible_in_tree() else Rect2()
		win.pipsOut = JSON.stringify([r.position.x, r.position.y, r.size.x, r.size.y]))
	_js_callbacks = [screen, state, level, start, pause, rect]
	win.pipsRect = rect
	win.pipsScreen = screen
	win.pipsState = state
	win.pipsLevel = level
	win.pipsGo = start
	win.pipsHold = pause


# ---------------- interface ----------------
func _button(text: String, on_press: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(44, 40)
	b.pressed.connect(on_press)
	b.focus_mode = Control.FOCUS_NONE           # keys stay with Napkin's tools
	return b


func _make_ui() -> void:
	var layer := CanvasLayer.new()
	layer.layer = 5
	add_child(layer)
	touch = load("res://pips/touch.gd").new(m, self, ui)
	add_child(touch)
	touch.make_pad(layer)
	banner = PanelContainer.new()
	banner.set_anchors_preset(Control.PRESET_CENTER)
	banner.grow_horizontal = Control.GROW_DIRECTION_BOTH; banner.grow_vertical = Control.GROW_DIRECTION_BOTH
	var bs := StyleBoxFlat.new()
	bs.bg_color = Color("ffffff"); bs.set_corner_radius_all(16); bs.set_content_margin_all(20)
	banner.add_theme_stylebox_override("panel", bs)
	layer.add_child(banner)
	var bb := VBoxContainer.new()
	bb.alignment = BoxContainer.ALIGNMENT_CENTER
	bb.add_theme_constant_override("separation", 10)
	banner.add_child(bb)
	banner_title = Label.new(); banner_title.add_theme_font_size_override("font_size", 28)
	banner_title.add_theme_color_override("font_color", Color("14232d")); banner_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	bb.add_child(banner_title)
	banner_text = Label.new(); banner_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	banner_text.custom_minimum_size = Vector2(340, 0); banner_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	banner_text.add_theme_color_override("font_color", Color("14232d"))
	bb.add_child(banner_text)
	banner_button = _button("Next level", _banner_pressed)
	bb.add_child(banner_button)
	banner.visible = false

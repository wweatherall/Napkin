extends RefCounted
## Tie joint cues (H343, T63, I86): draws a small teal chain at each live tie's joint (I85 LINKED colour)
## while the tied board or its target is selected or hovered, plays a short lock-click animation on new ties,
## and plays a red crumble when a tie breaks. Drafts first (G01): fits and to-face cuts show a chain at once.
## At most one chain for a pair of faces; the preference ties.show_chains shows every board's, or none (H793).
## A draft's ties last until FreeCAD answers its action: a tie the draft guessed and FreeCAD didn't make goes then.
##
## Owned by presenter.gd (`pres.ties`). Holds live preference tunables `lock_ms` (TIE_LOCK_MS) and
## `crumble_ms` (TIE_CRUMBLE_MS). Entry points: apply_confirmed, drop_answered, add_draft_tie, forget_draft,
## refresh_visibility, step, reset.

const PreferenceDefaults := preload("res://preferences.gd").DEFAULTS["tuning"]
const Palette := preload("res://palette.gd")
const Geo := preload("res://tool_geometry.gd")

const LOCK_MS := PreferenceDefaults["TIE_LOCK_MS"]
const CRUMBLE_MS := PreferenceDefaults["TIE_CRUMBLE_MS"]
const ICON_PX := 26.0      # target screen width of the chain icon in CSS-like pixels

static var lock_ms := LOCK_MS
static var crumble_ms := CRUMBLE_MS
## H699 (I125): the preferences' "ties" switches, live; tools send them with each action that can tie (`op.ties`).
static var switches: Dictionary = preload("res://preferences.gd").DEFAULTS["ties"].duplicate()

const VIEW_ONLY := ["move_preview_chains", "show_chains"]   # switches only the window reads: an op's `ties` never carries them (I126)

static func op_switches() -> Dictionary:
	var out := switches.duplicate()
	for k in VIEW_ONLY: out.erase(k)
	return out

signal tape_broken(reference: String)   # H628: a tape reference broke (its chip in Properties crumbles too)

var pres                   # presenter.gd
var _root: Node3D
var _live := {}            # tie_id -> entry dict
var _drafts := {}          # op_id -> entry dict
var _crumbles: Array = []  # [{node, shards, elapsed, duration, pos_g, tie_id}]
var _had_initial := false
var _last_vis_key := ""

var _link_mesh: ArrayMesh
var _link_outline_mesh: ArrayMesh
var _spark_mesh: ArrayMesh
var _shard_mesh: ArrayMesh


func _init(p) -> void:
	pres = p


func _ensure_root() -> Node3D:
	if not is_instance_valid(_root):
		_root = Node3D.new()
		_root.name = "TieCues"
		pres.add_child(_root)
	return _root


static func _chain_color() -> Color:
	return Color(Palette.LINKED.r, Palette.LINKED.g, Palette.LINKED.b, 0.96)


static func _outline_color() -> Color:
	return Color(Palette.LINKED.r * 0.35, Palette.LINKED.g * 0.35, Palette.LINKED.b * 0.35, 0.9)


func apply_palette() -> void:
	"""Recolour every live, draft and crumbling tie cue already on screen (H728)."""
	var chain := _chain_color()
	var outline := _outline_color()
	for bucket in [_live, _drafts]:
		for entry in bucket.values():
			var om: StandardMaterial3D = entry.get("outline_mat")
			var fm: StandardMaterial3D = entry.get("fill_mat")
			var sm: StandardMaterial3D = entry.get("spark_mat")
			if om != null: om.albedo_color = outline
			if fm != null: fm.albedo_color = chain
			if sm != null: sm.albedo_color = Color(chain.r, chain.g, chain.b, sm.albedo_color.a)
	for c in _crumbles:
		var cm: StandardMaterial3D = c.get("mat")
		if cm != null: cm.albedo_color = Color(Palette.TIE_CRUMBLE.r, Palette.TIE_CRUMBLE.g, Palette.TIE_CRUMBLE.b, cm.albedo_color.a)


func _ensure_meshes() -> void:
	if _link_mesh != null:
		return
	_link_mesh = _make_stadium_ring(0.28, 0.145, 0.215, 0.082, 24)
	_link_outline_mesh = _make_stadium_ring(0.28, 0.145, 0.245, 0.055, 24)
	_spark_mesh = _make_circle_ring(0.46, 0.56, 24)
	_shard_mesh = _make_shard_mesh()


static func _stadium_point(half_straight: float, radius: float, t: float) -> Vector2:
	# Parameter t in [0, 1): right semicircle, top edge, left semicircle, bottom edge.
	var p := fposmod(t, 1.0) * 4.0
	if p < 1.0:
		var a := -PI * 0.5 + p * PI
		return Vector2(half_straight + cos(a) * radius, sin(a) * radius)
	if p < 2.0:
		var u := p - 1.0
		return Vector2(lerpf(half_straight, -half_straight, u), radius)
	if p < 3.0:
		var a := PI * 0.5 + (p - 2.0) * PI
		return Vector2(-half_straight + cos(a) * radius, sin(a) * radius)
	var u := p - 3.0
	return Vector2(lerpf(-half_straight, half_straight, u), -radius)


static func _make_stadium_ring(half_straight: float, _unused: float, outer_r: float, inner_r: float, segs: int) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in segs:
		var t0 := float(i) / float(segs)
		var t1 := float(i + 1) / float(segs)
		var o0 := _stadium_point(half_straight, outer_r, t0)
		var o1 := _stadium_point(half_straight, outer_r, t1)
		var i0 := _stadium_point(half_straight, inner_r, t0)
		var i1 := _stadium_point(half_straight, inner_r, t1)
		var v0 := Vector3(o0.x, o0.y, 0.0)
		var v1 := Vector3(o1.x, o1.y, 0.0)
		var v2 := Vector3(i1.x, i1.y, 0.0)
		var v3 := Vector3(i0.x, i0.y, 0.0)
		st.add_vertex(v0); st.add_vertex(v1); st.add_vertex(v2)
		st.add_vertex(v0); st.add_vertex(v2); st.add_vertex(v3)
	return st.commit()


static func _make_circle_ring(inner_r: float, outer_r: float, segs: int) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in segs:
		var a0 := TAU * float(i) / float(segs)
		var a1 := TAU * float(i + 1) / float(segs)
		var o0 := Vector3(cos(a0) * outer_r, sin(a0) * outer_r, 0.0)
		var o1 := Vector3(cos(a1) * outer_r, sin(a1) * outer_r, 0.0)
		var i0 := Vector3(cos(a0) * inner_r, sin(a0) * inner_r, 0.0)
		var i1 := Vector3(cos(a1) * inner_r, sin(a1) * inner_r, 0.0)
		st.add_vertex(o0); st.add_vertex(o1); st.add_vertex(i1)
		st.add_vertex(o0); st.add_vertex(i1); st.add_vertex(i0)
	return st.commit()


static func _make_shard_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for p in [Vector3(-0.14, -0.09, 0.0), Vector3(0.16, -0.05, 0.0), Vector3(0.03, 0.14, 0.0)]:
		st.add_vertex(p)
	return st.commit()


static func _unshaded_mat(color: Color, priority: int) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.no_depth_test = true
	mat.render_priority = priority
	mat.albedo_color = color
	return mat


func _build_chain_node(point_m: Vector3, animate: bool) -> Dictionary:
	_ensure_meshes()
	var root := Node3D.new()
	root.position = Geo.m2g(point_m)
	var tilt := Node3D.new()
	tilt.rotation.z = deg_to_rad(32.0)
	root.add_child(tilt)

	var left := Node3D.new()
	var right := Node3D.new()
	tilt.add_child(left)
	tilt.add_child(right)

	var outline_mat := _unshaded_mat(_outline_color(), 4)
	var fill_mat := _unshaded_mat(_chain_color(), 5)

	for side in [left, right]:
		var bg := MeshInstance3D.new()
		bg.mesh = _link_outline_mesh
		bg.material_override = outline_mat
		bg.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		side.add_child(bg)
		var fg := MeshInstance3D.new()
		fg.mesh = _link_mesh
		fg.material_override = fill_mat
		fg.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		side.add_child(fg)

	var spark := MeshInstance3D.new()
	spark.mesh = _spark_mesh
	var spark_mat := _unshaded_mat(_chain_color(), 6)
	spark_mat.albedo_color.a = 0.0
	spark.material_override = spark_mat
	spark.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	spark.visible = animate
	tilt.add_child(spark)

	_ensure_root().add_child(root)
	var entry := {"node": root, "tilt": tilt, "left": left, "right": right, "spark": spark,
		"outline_mat": outline_mat, "fill_mat": fill_mat,
		"spark_mat": spark_mat, "state": "locking" if animate else "idle", "elapsed": 0.0,
		"duration": maxf(0.05, float(lock_ms) / 1000.0), "scale_mul": 1.0}
	_apply_lock_pose(entry, 0.0 if animate else 1.0)
	return entry


static func _apply_lock_pose(entry: Dictionary, t: float) -> void:
	var left: Node3D = entry["left"]
	var right: Node3D = entry["right"]
	var spark: MeshInstance3D = entry["spark"]
	var spark_mat: StandardMaterial3D = entry["spark_mat"]
	if t < 0.65:
		var u := clampf(t / 0.65, 0.0, 1.0)
		var ease := 1.0 - pow(1.0 - u, 3.0)
		var sep := lerpf(0.72, 0.30, ease)
		var angle := lerpf(0.32, 0.0, ease)
		left.position = Vector3(-sep, 0.0, 0.0)
		right.position = Vector3(sep, 0.0, 0.0)
		left.rotation.z = -angle
		right.rotation.z = angle
		entry["scale_mul"] = lerpf(0.85, 1.0, ease)
		spark.visible = false
	else:
		var v := clampf((t - 0.65) / 0.35, 0.0, 1.0)
		left.position = Vector3(-0.30, 0.0, 0.0)
		right.position = Vector3(0.30, 0.0, 0.0)
		left.rotation.z = 0.0
		right.rotation.z = 0.0
		entry["scale_mul"] = 1.0 + 0.24 * sin(v * PI)
		if t < 1.0:
			spark.visible = true
			var s := lerpf(0.95, 2.05, v)
			spark.scale = Vector3(s, s, 1.0)
			var col := _chain_color()
			col.a = 0.85 * (1.0 - v)
			spark_mat.albedo_color = col
		else:
			spark.visible = false
			entry["scale_mul"] = 1.0


func _spawn_crumble(tie: Dictionary) -> void:
	_ensure_meshes()
	var pt := _vec3(tie.get("point", [0.0, 0.0, 0.0]))
	var root := Node3D.new()
	root.position = Geo.m2g(pt)
	var mat := _unshaded_mat(Palette.TIE_CRUMBLE, 6)
	var shards: Array = []
	var count := 8
	for i in count:
		var a := TAU * float(i) / float(count) + 0.25
		var side := -0.28 if i < count / 2 else 0.28
		var mi := MeshInstance3D.new()
		mi.mesh = _shard_mesh
		mi.material_override = mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.position = Vector3(side + cos(a) * 0.14, sin(a) * 0.12, 0.0)
		mi.rotation.z = a
		root.add_child(mi)
		var speed := 1.15 + 0.45 * float(i % 3)
		shards.append({"node": mi, "start": mi.position, "vel": Vector2(cos(a) * speed, sin(a) * speed + 0.45),
			"spin": (3.8 + 1.4 * float(i % 3)) * (1.0 if i % 2 == 0 else -1.0), "rot0": a})
	_ensure_root().add_child(root)
	_crumbles.append({"node": root, "mat": mat, "shards": shards, "elapsed": 0.0,
		"duration": maxf(0.05, float(crumble_ms) / 1000.0), "pos_g": root.position, "tie_id": String(tie.get("id", ""))})
	_orient_node(root, root.position, 1.0)


func apply_confirmed(boards: Array, replay_events := true) -> void:
	"""Sync tie cues with FreeCAD's confirmed board list (missing fields = no ties, MIN_PROTOCOL 44)."""
	var incoming := {}
	var broken: Array = []
	for b in boards:
		if typeof(b) != TYPE_DICTIONARY:
			continue
		for t in b.get("ties", []):
			if typeof(t) == TYPE_DICTIONARY and t.has("id"):
				incoming[String(t["id"])] = t
		if replay_events:
			for bt in b.get("broken_ties", []):
				if typeof(bt) == TYPE_DICTIONARY:
					broken.append(bt)

	# Remove live ties that are no longer present.
	for tid in _live.keys():
		if not incoming.has(tid):
			var old: Dictionary = _live[tid]
			if is_instance_valid(old.get("node")):
				old["node"].queue_free()
			_live.erase(tid)

	# Add or update live ties, adopting any matching draft cue without replaying its lock-click.
	for tid in incoming:
		var t: Dictionary = incoming[tid]
		var pt := _vec3(t.get("point", [0.0, 0.0, 0.0]))
		if _live.has(tid):
			var cur: Dictionary = _live[tid]
			cur["data"] = t
			cur["point"] = pt
			cur["board"] = String(t.get("board", ""))
			cur["target_board"] = String(t.get("target_board", ""))
			if is_instance_valid(cur.get("node")):
				cur["node"].position = Geo.m2g(pt)
			continue
		var adopted := _take_matching_draft(tid, String(t.get("board", "")), String(t.get("target_board", "")))
		var entry: Dictionary
		if not adopted.is_empty():
			entry = adopted
			if is_instance_valid(entry.get("node")):
				entry["node"].position = Geo.m2g(pt)
		else:
			entry = _build_chain_node(pt, replay_events and _had_initial)
		entry["id"] = tid
		entry["data"] = t
		entry["point"] = pt
		entry["board"] = String(t.get("board", ""))
		entry["target_board"] = String(t.get("target_board", ""))
		_live[tid] = entry

	for bt in broken:
		_spawn_crumble(bt)
		if String(bt.get("id", "")).begins_with("tape:"): tape_broken.emit(String(bt.id).get_slice(":", 2))

	_had_initial = true
	_last_vis_key = ""
	refresh_visibility()
	_update_transforms()


func _take_matching_draft(tid: String, board: String, target_board: String) -> Dictionary:
	for oid in _drafts.keys():
		var d: Dictionary = _drafts[oid]
		if d.get("id", "") == tid or (d.get("board", "") == board and d.get("target_board", "") == target_board):
			_drafts.erase(oid)
			return d
	return {}


func add_draft_tie(op_id: String, tie: Dictionary) -> void:
	"""Show a tie chain immediately when a fit or to-face cut draft is placed (G01)."""
	forget_draft(op_id)
	var pt := _vec3(tie.get("point", [0.0, 0.0, 0.0]))
	var entry := _build_chain_node(pt, true)
	entry["id"] = String(tie.get("id", "draft:" + op_id))
	entry["data"] = tie
	entry["point"] = pt
	entry["board"] = String(tie.get("board", ""))
	entry["target_board"] = String(tie.get("target_board", ""))
	_drafts[op_id] = entry
	refresh_visibility()
	_orient_node(entry["node"], entry["node"].position, entry["scale_mul"])


func forget_draft(op_id: String) -> void:
	for key in _drafts.keys():
		if key != op_id and not String(key).begins_with(op_id + "#"): continue    # an action's several ties (H699)
		var d: Dictionary = _drafts[key]
		if is_instance_valid(d.get("node")):
			d["node"].queue_free()
		_drafts.erase(key)


func drop_answered(statuses: Array) -> void:
	"""FreeCAD answered these actions: its own ties are on screen, so what is left of their drafts was a wrong guess.
	Kept, they pile up on screen and bend the next Move's draft (H793)."""
	if _drafts.is_empty(): return
	for st in statuses: forget_draft(String(st.get("id", "")))


func draft_ties() -> Array:
	"""Every draft tie's data (the viewport's prediction, before FreeCAD answers; H699's P21 check)."""
	var out: Array = []
	for k in _drafts:
		out.append(_drafts[k].get("data", {}))
	return out


func _board_active(bid: String) -> bool:
	if bid.is_empty() or pres.sel == null:
		return false
	if pres.sel.hover_body == bid:
		return true
	return bid in pres.sel.selection


func _is_entry_visible(entry: Dictionary) -> bool:
	if switches.show_chains == "none": return false
	if entry.get("state", "idle") == "locking":
		return true
	var b: String = entry.get("board", "")
	var tb: String = entry.get("target_board", "")
	if pres.sel != null and pres.sel.body_deleted.has(b):
		return false
	if switches.show_chains == "all":
		return pres.sel == null or not (pres.sel.is_hidden(b) or pres.sel.is_hidden(tb))
	return _board_active(b) or _board_active(tb)


static func _faces_key(entry: Dictionary) -> String:
	"""The pair of faces a tie joins: its two boards and the plane they meet in. Two ties on it show one chain."""
	var pair := [String(entry.get("board", "")), String(entry.get("target_board", ""))]
	pair.sort()
	var data: Dictionary = entry.get("data", {})
	var face = data.get("target_face")
	var n := _vec3(data.get("normal"))
	var at: Vector3 = entry.get("point", Vector3.ZERO)
	if face is Dictionary:
		if _vec3(face.get("normal")).length_squared() > 1e-12: n = _vec3(face.normal)
		at = _vec3(face.get("point", at))
	if n.length_squared() < 1e-12: return "%s|%s" % [pair, at.snapped(Vector3.ONE * 0.1)]
	n = n.normalized()
	if n[n.abs().max_axis_index()] < 0.0: n = -n      # the two faces look at each other: one plane, either way round
	n = n.snapped(Vector3.ONE * 0.001) + Vector3.ZERO
	return "%s|%s|%.1f" % [pair, n, snappedf(at.dot(n), 0.1) + 0.0]


func refresh_visibility() -> void:
	var shown := {}
	for dict in [_live, _drafts]:
		for k in dict:
			var entry: Dictionary = dict[k]
			if not is_instance_valid(entry.get("node")): continue
			var show := _is_entry_visible(entry)
			if show:
				var key := _faces_key(entry)
				show = not shown.has(key)
				shown[key] = true
			entry["node"].visible = show


func step(delta: float) -> void:
	# Check hover / selection changes every frame so hover cues respond immediately.
	if pres.sel != null:
		var vis_key := "%s|%s|%s" % [switches.show_chains, pres.sel.hover_body, ",".join(PackedStringArray(pres.sel.selection))]
		if vis_key != _last_vis_key:
			_last_vis_key = vis_key
			refresh_visibility()

	var settled := false
	for dict in [_live, _drafts]:
		for k in dict:
			var entry: Dictionary = dict[k]
			if entry.get("state") == "locking":
				entry["elapsed"] = float(entry["elapsed"]) + delta
				var dur := maxf(0.05, float(entry.get("duration", 0.28)))
				var t := clampf(float(entry["elapsed"]) / dur, 0.0, 1.0)
				_apply_lock_pose(entry, t)
				if t >= 1.0:
					entry["state"] = "idle"
					settled = true
	if settled: refresh_visibility()

	var keep: Array = []
	for c in _crumbles:
		c["elapsed"] = float(c["elapsed"]) + delta
		var dur := maxf(0.05, float(c.get("duration", 0.45)))
		var t := clampf(float(c["elapsed"]) / dur, 0.0, 1.0)
		if t >= 1.0:
			if is_instance_valid(c.get("node")):
				c["node"].queue_free()
			continue
		var mat: StandardMaterial3D = c["mat"]
		var col := Palette.TIE_CRUMBLE
		col.a = 1.0 - t * t
		mat.albedo_color = col
		var sc := lerpf(1.0, 0.52, t)
		for s in c["shards"]:
			var mi: MeshInstance3D = s["node"]
			var vel: Vector2 = s["vel"]
			var start: Vector3 = s["start"]
			mi.position = Vector3(start.x + vel.x * t, start.y + vel.y * t - 1.85 * t * t, 0.0)
			mi.rotation.z = float(s["rot0"]) + float(s["spin"]) * t
			mi.scale = Vector3(sc, sc, 1.0)
		keep.append(c)
	_crumbles = keep
	_update_transforms()


func _update_transforms() -> void:
	for dict in [_live, _drafts]:
		for k in dict:
			var entry: Dictionary = dict[k]
			var node: Node3D = entry.get("node")
			if is_instance_valid(node) and node.visible:
				_orient_node(node, node.position, float(entry.get("scale_mul", 1.0)))
	for c in _crumbles:
		var node: Node3D = c.get("node")
		if is_instance_valid(node):
			_orient_node(node, c["pos_g"], 1.0)


func _orient_node(node: Node3D, pos_g: Vector3, scale_mul: float) -> void:
	var vp: Viewport = pres.get_viewport() if is_instance_valid(pres) else null
	var cam: Camera3D = vp.get_camera_3d() if vp != null else null
	var world_size := 0.024
	if is_instance_valid(cam):
		node.basis = cam.global_basis
		var dist := maxf(0.05, cam.global_position.distance_to(pos_g))
		var vp_h := maxf(240.0, float(vp.get_visible_rect().size.y))
		var world_h := 2.0 * dist * tan(deg_to_rad(cam.fov * 0.5))
		world_size = clampf(world_h * (ICON_PX / vp_h), 0.008, 0.14)
	node.scale = Vector3.ONE * (world_size * scale_mul)


func reset() -> void:
	for dict in [_live, _drafts]:
		for k in dict:
			if is_instance_valid(dict[k].get("node")):
				dict[k]["node"].queue_free()
		dict.clear()
	for c in _crumbles:
		if is_instance_valid(c.get("node")):
			c["node"].queue_free()
	_crumbles.clear()
	_had_initial = false
	_last_vis_key = ""


# ---------------- test / inspection helpers ----------------
func live_count() -> int: return _live.size()
func draft_count() -> int: return _drafts.size()
func crumble_count() -> int: return _crumbles.size()


func visible_count() -> int:
	var n := 0
	for dict in [_live, _drafts]:
		for k in dict:
			var node: Node3D = dict[k].get("node")
			if is_instance_valid(node) and node.visible: n += 1
	return n


func live_ties() -> Array:
	var out: Array = []
	for tid in _live:
		out.append(_live[tid].get("data", {}))
	return out


func follows(bid: String) -> Array:
	"""Every live link on `bid` (what `bid` follows), from the worker's one list (H827)."""
	var out: Array = []
	if bid.is_empty(): return out
	for tid in _live:
		var d: Dictionary = _live[tid].get("data", {})
		if String(d.get("board", "")) == bid: out.append(d)
	return out


func followed_by(bid: String) -> Array:
	"""Every live link on another board that follows `bid` (H827)."""
	var out: Array = []
	if bid.is_empty(): return out
	for tid in _live:
		var d: Dictionary = _live[tid].get("data", {})
		if String(d.get("board", "")) == bid: continue
		var tgts = d.get("targets", [])
		if String(d.get("target_board", "")) == bid or (tgts is Array and tgts.has(bid)):
			out.append(d)
	return out


func no_move_tie(board: String) -> Dictionary:
	"""{BodyId: true} of the boards a Move of `board` never ties it to, as FreeCAD does (H743): those that already
	follow it, directly or through others (a loop), and those a fit or a tied pull already holds it to."""
	var all: Array = live_ties()
	for entry in _drafts.values(): all.append(entry.get("data", {}))
	var out := {}
	for t in all:
		if String(t.get("board", "")) == board and String(t.get("kind", "")) in ["fit", "pad"] \
				and not String(t.get("id", "")).begins_with("tie:"):
			out[String(t.get("target_board", ""))] = true
	var pending := [board]
	while not pending.is_empty():
		var at: String = pending.pop_back()
		for t in all:
			if String(t.get("kind", "")) == "stop" or String(t.get("does", "")) == "paused": continue      # moulding stops and paused fits don't hold their board
			var b := String(t.get("board", ""))
			if String(t.get("target_board", "")) == at and b != board and not out.has(b):
				out[b] = true
				pending.append(b)
	return out


func active_fits() -> Array:
	"""All live and draft plane-fit ties with Vector3 geometry for Followers."""
	var by_key := {}
	for is_draft in [false, true]:
		for entry in (_drafts if is_draft else _live).values():
			var parsed := _parse_fit_tie(entry.get("data", {}), is_draft)
			if parsed.is_empty(): continue
			var key: String = parsed.board + "|" + parsed.target_board + "|" + parsed.id
			if is_draft:
				for k in by_key.keys():
					var cur: Dictionary = by_key[k]
					if cur.id == parsed.id or (cur.board == parsed.board and cur.target_board == parsed.target_board):
						by_key.erase(k); break
			by_key[key] = parsed
	return by_key.values()


static func _parse_fit_tie(data: Dictionary, is_draft := false) -> Dictionary:
	var kind := String(data.get("kind", ""))
	if kind not in ["fit", "pad", "follow"]: return {}      # follow: a board tied at a corner moves with it (H699)
	var does := String(data.get("does", "carry" if kind == "follow" else "end"))
	if does in ["paused", "cut"]: return {}                 # H827 (H817 row 14): a paused fit does nothing until resumed
	var board := String(data.get("board", ""))
	var target_board := String(data.get("target_board", ""))
	if board.is_empty() or target_board.is_empty(): return {}
	var pt := _vec3(data.get("point", [0.0, 0.0, 0.0]))
	var n := _vec3(data.get("normal", [0.0, 0.0, 0.0]))
	var tf: Dictionary = data.get("target_face", {}) if typeof(data.get("target_face")) == TYPE_DICTIONARY else {}
	var t_pt := _vec3(tf.get("point", data.get("point", [0.0, 0.0, 0.0])))
	var t_n := _vec3(tf.get("normal", data.get("normal", [0.0, 0.0, 0.0])))
	if n.length_squared() < 1e-12: n = t_n
	if does != "carry" and n.length_squared() < 1e-12: return {}
	if t_n.length_squared() < 1e-12: t_n = n
	return {"id": String(data.get("id", "")), "board": board, "target_board": target_board,
		"does": does, "how": String(data.get("how", "")),
		"point": pt, "normal": n.normalized() if n.length_squared() >= 1e-12 else Vector3.ZERO,
		"target_face": {"point": t_pt, "normal": t_n.normalized() if t_n.length_squared() >= 1e-12 else Vector3.ZERO},
		"is_draft": is_draft, "follow": kind == "follow"}


func is_tie_visible(tie_id: String) -> bool:
	if not _live.has(tie_id):
		return false
	var node: Node3D = _live[tie_id].get("node")
	return is_instance_valid(node) and node.visible


static func _vec3(v) -> Vector3:
	if v is Vector3:
		return v
	if v is Array and v.size() >= 3:
		return Vector3(float(v[0]), float(v[1]), float(v[2]))
	return Vector3.ZERO

extends "res://tools/tool.gd"
## Move (M) picks up the selection or lets you grab a point on a board (or a hole's wall: the hole).
## Move the cursor, then click or type a distance. The corners of the box round the selection can be taken hold of too,
## where the wood there is rounded away (H878).
## Ctrl/Option toggles copy, M again toggles mirror (the board flips across the plane halfway to the cursor).
## Arrows cycle axis lock -> plane lock -> free (mirroring a board: axis lock -> free, T433). After a copy: 5x, x5, *5 or 5* for an array, /5 to spread copies.
##
## Context-only: uses only `ctx` and `Geo` (never Main or inference). Consumes selection when grab point belongs to it.
## Entry points: commit_move, commit_mirror_move.
## a plain number right after a move changes its distance; an arrow first sends the move along that axis (H788).

const TOOL := {"id": "move", "label": "Move", "key": KEY_M, "order": 50, "show_links": true}   # the toolbar, the Tools menu and the key (tool_registry.gd)
const Computer := preload("res://computer.gd")
const Followers := preload("res://followers.gd")
const Ties := preload("res://ties.gd")

const VARIANTS := [
	{"id": "move", "label": "Move", "keys": "{key}", "icon": "move"},
	{"id": "copy", "label": "Copy", "keys": "{alt_sign} tap", "icon": "move_copy"},
	{"id": "mirror", "label": "Mirror", "keys": "{key} again", "icon": "move_mirror"},
	{"id": "mirror_copy", "label": "Mirror copy", "keys": "{alt_sign} + {key} again", "icon": "move_mirror_copy"},
]   # T290: the toolbar arrow and the Tools submenu
# The pair every question about the mode goes through: what is held (`held_kind`) and how it moves (`how`).
const CANT_DRAWING := "Drawings can be moved. Copy and mirror require boards."
const CANT_HOLE := "Holes can be moved and copied. Mirror requires boards."
const CANT_COUNT := {"drawing": "Copy counts require boards."}
const CANT := {                 # held -> how it can't move -> why; every other pair is allowed
	"drawing": {"copy": CANT_DRAWING, "mirror": CANT_DRAWING, "mirror_copy": CANT_DRAWING},
	"hole": {"mirror": CANT_HOLE, "mirror_copy": CANT_HOLE},
}
const BADGES := {"move": "", "copy": "+", "mirror": "mirror", "mirror_copy": "+ mirror"}
var state := {}
var how := "move"               # a VARIANTS id
var _pickup_pending := false
var _amend_ax := -1     # an arrow pressed since that move ended: the axis a typed distance sends it along
var _hover_key := []
var _hover_tris := PackedVector3Array()
var _box := {}                  # the box round the selection (tool.gd box_of), and what it was worked out from
var _box_from := []
var _corner_shown := false
var _snap_mode := "grab"        # "grab" | "inside" | "middle" | "outside"
var _snap_ax := -1              # axis held by _snap_mode (-1 = follow current move axis / grab)
var _snap_cycle_axes: Array[int] = []  # axis order pinned on first Tab in free/plane move (H721)
var mirror_snap := "mirror_plane"  # "mirror_plane" | "inside" | "middle" | "outside"


func reset() -> void:
	state = {}
	press_reset()
	how = "move"
	forget_last()
	_amend_ax = -1
	_pickup_pending = false
	_hover_key = []
	_hover_tris = PackedVector3Array()
	_snap_mode = "grab"
	_snap_ax = -1
	_snap_cycle_axes.clear()
	mirror_snap = "mirror_plane"
	_box = {}
	_box_from = []
	if ctx != null:
		if _corner_shown: ctx.view.hide_marker()
		_corner_shown = false
		ctx.view.clear_dashed()
		ctx.ui.set_cursor("arrow")


func hint() -> String:
	if state.get("active", false) and state.get("from_shortcut", false):      # I84: M took the selection already
		return Computer.words("Move: you're holding the selection. Click where it goes or type a distance, %s, Esc puts it back. Tab = cycle snap, Ctrl/{alt} = copy, %s again = mirror") % [AXIS_LOCK_HINT, LeftHand.key_of(TOOL)]
	return Computer.words("Move: grab a point on a board, click or type a distance. Tab = cycle snap, Ctrl/{alt} = copy, %s again = mirror, %s. After a copy: 5x or /5") % [LeftHand.key_of(TOOL), AXIS_LOCK_HINT]


func variant() -> String:
	return how


func copying() -> bool:
	return how in ["copy", "mirror_copy"]


func mirroring() -> bool:
	return how in ["mirror", "mirror_copy"]


func held_kind() -> String:
	"""What Move has hold of, or had in the move being retyped: "board", "hole" or "drawing" (any drawing among what's
	held); "" for nothing."""
	if state.is_empty(): return ""
	if not state.get("cut", {}).is_empty(): return "hole"
	return "board" if state.get("drawing_ids", []).is_empty() else "drawing"


static func _variant_of(copying: bool, mirroring: bool) -> String:
	if copying and mirroring: return "mirror_copy"
	return "copy" if copying else ("mirror" if mirroring else "move")


func _toggle(copying: bool, mirroring: bool) -> void:
	var next := _variant_of(copying, mirroring)
	if not refuses_variant(next): set_variant(next)


func ctrl_tapped() -> void:
	_toggle(not copying(), mirroring())


func mode_badge() -> String:
	return BADGES[how]


func refuses_variant(id: String) -> bool:
	"""Say so when what's held can't be copied or mirrored: Move stays as it was."""
	var why := _cant(id)
	if why != "": ctx.ui.show_status(why)
	return why != ""


func _cant(id: String) -> String:
	if not state.get("active", false): return ""
	return CANT.get(held_kind(), {}).get(id, "")


func set_variant(id: String) -> void:
	how = id
	_refresh_mode()


func toolbar_hint() -> String:
	return Computer.words("{alt} = %s (×N or /N)    %s = %s") % ["[Copy]" if copying() else "copy", LeftHand.key_of(TOOL), "[Mirror]" if mirroring() else "mirror"]


func shortcut_started(screen: Vector2, over_view: bool) -> void:
	if ctx.selection.ids().is_empty(): return
	forget_last()
	_pickup_pending = true
	if over_view: _pick_up_selection(screen)


func busy() -> bool:
	return state.get("active", false) or not last_action.is_empty()


func in_gesture() -> bool:
	return _pickup_pending or state.get("active", false)


func keys_now() -> Dictionary:
	return {"axes": state.get("active", false), "tab": "Next snap" if state.get("active", false) else "", "option": "Copy",
		"option_on": copying()}


func can_count() -> bool:
	"""Typing x now starts a count: mid-move, or just after a copy, until something else is done."""
	if state.get("active", false): return not mirroring()
	return not last_action.is_empty() and ctx.document.is_last(last_action.id) and ctx.document.op(last_action.id).get("copy", false)


func mode_now() -> Dictionary:
	return {"mode": variant()}


func takes() -> Array:
	return [{"kind": "count"}, {"kind": "length", "vector": true}]


func accepts(ch: String) -> bool:
	return super.accepts(ch) or ch.to_lower() == "x" or ch in "[]"


func mouse_moved(screen: Vector2) -> void:
	if _pickup_pending and _pick_up_selection(screen): return
	press_moved(screen)
	_move_move(screen)


func click(screen: Vector2) -> void:
	if _pickup_pending and _pick_up_selection(screen): return
	_move_click(screen)


func double_click(screen: Vector2) -> void:
	# The first drop can be reported as a double-click with the preceding Select click.
	if state.get("active", false) and state.get("from_shortcut", false):
		click(screen)


func release(screen: Vector2) -> void:
	# a press-and-drag ends here; a click goes on until the next click (I43). A mirror only if the cursor moved:
	# a long press in place would otherwise mirror the board where it stands.
	var r := press_released()
	if not r.get("drag", false) or not state.get("active", false): return
	if mirroring() and not r["moved"]: return
	_move_move(screen)
	_finish()


func _refresh_mode() -> void:
	var cursor := ctx.pick.cursor()
	if state.get("active", false): _move_move(cursor)
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(cursor)


func key(e: InputEventKey) -> bool:
	if e.keycode == KEY_TAB and state.get("active", false) and not e.ctrl_pressed and not e.meta_pressed and not e.alt_pressed:
		var dir := -1 if e.shift_pressed else 1
		var cursor := ctx.pick.cursor()
		if mirroring() and _next_middle(dir):
			pass                             # two middles are close: Tab takes the other one first (T524)
		elif mirroring():
			var order := _mirror_snap_order()
			var idx := order.find(mirror_snap)
			if idx < 0: idx = 0
			mirror_snap = order[(idx + dir + order.size()) % order.size()]
		else:
			var dest_pt: Vector3 = state.get("dest", state.get("ref", Vector3.ZERO))
			var order := _move_snap_order(dest_pt)
			var idx := -1
			for i in order.size():
				if order[i]["mode"] == _snap_mode and (_snap_mode == "grab" or order[i]["ax"] == _snap_ax):
					idx = i
					break
			if idx < 0: idx = 0
			var picked: Dictionary = order[(idx + dir + order.size()) % order.size()]
			_snap_mode = picked["mode"]
			_snap_ax = picked["ax"]
		_move_move(cursor)
		ctx.ui.refresh_tip(cursor)
		return true
	if e.keycode == KEY_ALT:
		ctrl_tapped()      # SketchUp: tap Ctrl (Option on a Mac) to toggle copy
		return true
	if e.keycode == KEY_M and not e.ctrl_pressed and not e.meta_pressed and not e.alt_pressed:
		if not ctx.ui.typed_text().is_empty(): return false
		_toggle(copying(), not mirroring())
		return true
	if state.get("active", false) and (not mirroring() \
			and perp_lock_key(e, state, state.get("face_normal", Vector3.ZERO)) or axis_lock_key(e, state)):
		if mirroring() and state.get("lock_mode", "free") == "plane":
			# A mirror's arrow lock is its plane's axis (red: the plane square to red). A plane lock would change
			# nothing and draw its grid at the grab point, read as left over (T433, 203226): the arrows go axis, free.
			state["lock"] = -1
			state["lock_mode"] = "free"
		_snap_cycle_axes.clear()
		if state.get("lock_mode", "free") == "axis" and _snap_mode != "grab":
			_snap_ax = state["lock"]
		_move_move(ctx.pick.cursor())
		ctx.ui.refresh_tip(ctx.pick.cursor())
		return true
	if not state.get("active", false) and not mirroring() and not last_action.is_empty() and e.keycode in ARROW_AXES \
			and not (e.keycode == KEY_UP and ctx.selection.context() != ""):      # there Up leaves the level
		var ax: int = ARROW_AXES[e.keycode]
		_amend_ax = -1 if _amend_ax == ax else ax
		ctx.ui.refresh_tip(ctx.pick.cursor())
		return true
	return false


func typed(txt: String) -> void:
	if not state.get("active", false):
		amend_last(txt)
		return
	if mirroring():
		if txt.is_valid_float() and state.get("mir_face", "") != "":
			var fn: Vector3 = state["mir_n"]          # off the snapped face, on its outside (T27)
			commit_mirror(state["mir_p"] + fn * float(txt), fn)
			return
		if txt.is_valid_float():
			var ax: int = state.get("mir_ax", state["face_ax"])
			var d := absf(float(txt))
			var side: float = signf(state["vec"][ax]) if absf(state["vec"][ax]) >= GEOMETRY_TOLERANCE_MM else state["face_sign"]
			var c: float
			if ax == state["face_ax"]:
				c = state["face_c"] + side * d
			else:
				c = state["hi"][ax] + d if side >= 0 else state["lo"][ax] - d
			commit_mirror_move(ax, c)
		return
	var parsed := Units.parse_array_count(txt)
	if not parsed.is_empty():
		if CANT_COUNT.has(held_kind()):
			ctx.ui.show_status(CANT_COUNT[held_kind()])
			return
		how = "copy"
		state["count"] = parsed["count"]
		state["divide"] = parsed["divide"]
		_preview_move()
		ctx.ui.refresh_tip(ctx.pick.cursor())
		return
	var typed_vec = _parse_vector_mm(txt)
	if typed_vec is Vector3:
		commit_move(typed_vec, state.get("count", 1), state.get("divide", false))
		return
	var tl := txt.to_lower()
	if tl.is_valid_float():
		var dist := float(tl)
		if state.get("lock_mode", "free") == "axis":
			var dir := Geo.axis_vector(state["lock"])
			var along: float = state["vec"].dot(dir)
			var s := signf(along) if absf(along) >= GEOMETRY_TOLERANCE_MM else 1.0
			commit_move(dir * (s * absf(dist)), state.get("count", 1), state.get("divide", false))
			return
		if state["vec"].length() >= GEOMETRY_TOLERANCE_MM:
			commit_move(state["vec"].normalized() * absf(dist), state.get("count", 1), state.get("divide", false))


static func _parse_vector_mm(txt: String) -> Variant:
	var parts := Units.split_vector(txt)
	if parts.size() != 3: return null
	for p in parts:
		if not p.is_valid_float(): return null
	return Vector3(float(parts[0]), float(parts[1]), float(parts[2]))


func vcb_label() -> String:
	if mirroring(): return "Face to plane"
	if copying() and state.get("active", false) and state.get("count", 1) > 1:
		return ("Divide /%d" if state.get("divide", false) else "Copy ×%d") % state["count"]
	return "Copy distance" if copying() else "Distance"


func vcb_value() -> String:
	if not state.get("active", false): return ""
	if mirroring() and state.get("mir_face", "") != "":
		return ctx.ui.format_length(absf((state["ref"] - state["mir_p"]).dot(state["mir_n"])))
	if mirroring() and state.has("mir_c"):
		return ctx.ui.format_length(_mirror_face_gap(state["mir_ax"], state["mir_c"]))
	return ctx.ui.format_length(state["vec"].length())


func copy_total() -> String:
	"""H800: what a copy count adds up to, "5 copies · 6 total" (the original isn't a copy); "" when no count is showing, or
	with the left-hand keys off, where nothing changes (H799)."""
	if not LeftHand.keys_enabled: return ""
	var cnt := 1
	var divide := false
	if state.get("active", false) and copying():
		cnt = int(state.get("count", 1)); divide = bool(state.get("divide", false))
	elif not last_action.is_empty():
		var op: Dictionary = ctx.document.op(last_action.id)
		if op.get("copy", false):
			cnt = int(op.get("count", 1)); divide = bool(op.get("divide", false))
	if cnt <= 1 or divide: return ""
	return "%d copies · %d total" % [cnt, cnt + 1]


func tip() -> String:
	var body := _tip_body()
	var total := copy_total()
	return body if total == "" else (body + "\n" if body != "" else "") + total


func _tip_body() -> String:
	var copy := copying()
	var mirror_hold := ("\nHolding: " + _snap_label(mirror_snap)) if mirror_snap != "mirror_plane" else ""
	if state.get("active", false) and mirroring() and state.get("mir_face", "") != "":
		if state.get("mir_middle", false):
			var other := "\nTab = the other middle" if state.get("mir_middles", []).size() > 1 else ""
			return "Mirror%s across the middle of %s (%s plane)%s\ntype a distance to stand the plane off it%s" % [
				" + copy" if copy else "", state.get("mir_label", state["mir_face"]),
				["red", "green", "blue"][state["mir_middle_ax"]], other, mirror_hold]
		return "Mirror%s across %s's face\ntype a distance to stand the plane off it%s" % [" + copy" if copy else "", state["mir_face"], mirror_hold]
	if state.get("active", false) and mirroring() and state.has("mir_c"):
		var g := _mirror_face_gap(state["mir_ax"], state["mir_c"])
		var col: String = ["red", "green", "blue"][state["mir_ax"]]
		return "Mirror%s (%s plane)\nface → plane  %s\nface → mirrored face  %s\npoint at another board's middle to mirror across it%s" % [
			" + copy" if copy else "", col, ctx.ui.format_length(g), ctx.ui.format_length(2.0 * g), mirror_hold]
	if state.get("active", false):
		var k: String = state.get("kind", "")
		var prefix := "Move"
		if copy:
			var cnt: int = state.get("count", 1)
			if cnt > 1:
				prefix = ("Divide /%d" if state.get("divide", false) else "Copy ×%d") % cnt
			else:
				prefix = "Copy +"
		var hold_line := ("\nHolding: " + _snap_label(_snap_mode, _snap_ax)) if _snap_mode != "grab" else ""
		return "%s  %s%s%s" % [prefix, ctx.ui.format_length(state["vec"].length()), ("\n" + k) if k != "" else "", hold_line]
	if not last_action.is_empty() and _amend_ax >= 0:
		return "%s axis\ntype a distance to send that %s along it" % [AXIS_LOCK_AXES[_amend_ax], "copy" if ctx.document.op(last_action.id).get("copy", false) else "move"]
	if not last_action.is_empty() and copy:
		return "type 5x or /5 for more copies"
	if how != "move":
		return ("+ copy " if copy else "") + ("+ mirror" if mirroring() else "")
	return ""


func _snap_axis(dest: Vector3) -> int:
	if state.get("lock_mode", "free") == "axis":
		return state["lock"]
	if state.get("inferred", -1) >= 0:
		return state["inferred"]
	var d := dest - (state["ref"] as Vector3)
	if d.length_squared() >= 1e-6:
		var ax := 0
		if absf(d.y) > absf(d.x) and absf(d.y) >= absf(d.z): ax = 1
		elif absf(d.z) > absf(d.x) and absf(d.z) > absf(d.y): ax = 2
		return ax
	return state.get("face_ax", 0)


func _hold_point_on_axis(mode: String, ax: int, target_val: float) -> Vector3:
	var ref: Vector3 = state["ref"]
	if mode in ["grab", "mirror_plane"]:
		return ref
	var lo: Vector3 = state["lo"]
	var hi: Vector3 = state["hi"]
	var mid_c: float = (lo[ax] + hi[ax]) * 0.5
	var hold := ref
	if mode == "middle":
		hold[ax] = mid_c
	else:
		var near_hi: bool = target_val >= mid_c if absf(target_val - mid_c) >= 1e-4 else (target_val >= ref[ax])
		if mode == "inside":
			hold[ax] = hi[ax] if near_hi else lo[ax]
		else:
			hold[ax] = lo[ax] if near_hi else hi[ax]
	return hold


func _hold_point_along_normal(mode: String, pp: Vector3, n: Vector3) -> Vector3:
	var ref: Vector3 = state["ref"]
	if mode in ["grab", "mirror_plane"]:
		return ref
	var dir := n.normalized()
	if dir.length_squared() < 1e-12:
		return ref
	var lo: Vector3 = state["lo"]
	var hi: Vector3 = state["hi"]
	var mid := (lo + hi) * 0.5
	var half := (hi - lo) * 0.5
	var proj_half := absf(dir.x) * half.x + absf(dir.y) * half.y + absf(dir.z) * half.z
	var mid_p := mid.dot(dir)
	var pp_p := pp.dot(dir)
	var ref_p := ref.dot(dir)
	var delta := 0.0
	if mode == "middle":
		delta = mid_p - ref_p
	else:
		var near_pos: bool = pp_p >= mid_p if absf(pp_p - mid_p) >= 1e-4 else (pp_p >= ref_p)
		var target_p := (mid_p + proj_half if near_pos else mid_p - proj_half) if mode == "inside" else (mid_p - proj_half if near_pos else mid_p + proj_half)
		delta = target_p - ref_p
	return ref + dir * delta


static func _snap_label(mode: String, ax := -1) -> String:
	var base := ""
	match mode:
		"inside": base = "inside face"
		"middle": base = "middle plane"
		"outside": base = "outside face"
		"mirror_plane": base = "mirror plane"
		_: base = "grab point"
	if ax >= 0 and ax < 3 and mode in ["inside", "middle", "outside"]:
		return "%s (%s)" % [base, AXIS_LOCK_AXES[ax]]
	return base


func _move_plane_axis() -> int:
	"""Axis normal to the plane this move slides on (0=red, 1=green, 2=blue), or -1 if none / tilted."""
	var lock_mode: String = state.get("lock_mode", "free")
	if lock_mode == "plane":
		return state.get("lock", -1)
	if lock_mode == "free":
		if state.get("kind", "") == "on face" and state.has("free_plane_normal"):
			var fn: Vector3 = state["free_plane_normal"]
			for a in [0, 1, 2]:
				if absf(fn[a]) >= 0.999:
					return a
			return -1
		if state.has("free_plane") and int(state["free_plane"]) in [0, 1, 2]:
			return int(state["free_plane"])
	return -1


func _move_snap_order(dest_pt: Vector3) -> Array[Dictionary]:
	"""H721 / H919: Tab cycle for Move across the available axes without duplicates.
	Axis-locked moves cycle only that axis; plane-locked moves and free moves on an axis-aligned
	plane cycle only the plane's two axes. The axis order is pinned on the first Tab press so
	cursor motion or a plane change never jumps the holding plane mid-cycle."""
	var lock_mode: String = state.get("lock_mode", "free")
	if _snap_cycle_axes.is_empty():
		var avail: Array[int] = []
		if lock_mode == "axis":
			avail.append(state["lock"])
		else:
			var excluded := _move_plane_axis()
			var first := _snap_ax if (lock_mode == "free" and _snap_ax >= 0 and _snap_ax != excluded) else _snap_axis(dest_pt)
			if first >= 0 and first != excluded:
				avail.append(first)
			for a in [0, 1, 2]:
				if a != excluded and not avail.has(a):
					avail.append(a)
		_snap_cycle_axes = avail
	var ref: Vector3 = state.get("ref", Vector3.ZERO)
	var out: Array[Dictionary] = [{"mode": "grab", "ax": -1}]
	var seen: Array[Vector3] = [ref]
	for ax in _snap_cycle_axes:
		for mode in ["inside", "middle", "outside"]:
			var h := _hold_point_on_axis(mode, ax, dest_pt[ax])
			var dup := false
			for v in seen:
				if v.distance_to(h) < 0.01:
					dup = true
					break
			if dup: continue
			seen.append(h)
			out.append({"mode": mode, "ax": ax})
	return out


static func _hold_marker_snap(mode: String, target_kind: String) -> String:
	if target_kind in Geo.POINT_SNAPS or target_kind in ["on edge", "on guide"]:
		return target_kind
	if mode == "middle": return "midpoint"
	if mode in ["inside", "outside"]: return "on face"
	return target_kind


func _mirror_snap_order() -> Array[String]:
	"""Mirror's Tab cycle without duplicate hold positions (e.g. mirror_plane and inside coincide on a grabbed face)."""
	var base: Array[String] = ["mirror_plane", "inside", "middle", "outside"]
	var ref: Vector3 = state["ref"]
	if state.get("mir_face", "") != "":
		if not state.has("mir_p") or not state.has("mir_n"):
			return base
		var pp: Vector3 = state["mir_p"]
		var n: Vector3 = state["mir_n"]
		var dir := n.normalized()
		if dir.length_squared() < 1e-12:
			return base
		var out_f: Array[String] = []
		var seen_f: Array[float] = []
		for mode in base:
			var hf: float = _hold_point_along_normal(mode, pp, dir).dot(dir)
			var dup_f := false
			for v in seen_f:
				if absf(v - hf) < 0.01:
					dup_f = true
					break
			if dup_f: continue
			seen_f.append(hf)
			out_f.append(mode)
		return out_f if not out_f.is_empty() else base
	var ax: int = state.get("mir_ax", state.get("face_ax", 0))
	var dest_pt: Vector3 = state.get("dest", ref + state.get("vec", Vector3.ZERO))
	var out: Array[String] = []
	var seen: Array[float] = []
	for mode in base:
		var h: float = _hold_point_on_axis(mode, ax, dest_pt[ax])[ax]
		var dup := false
		for v in seen:
			if absf(v - h) < 0.01:
				dup = true
				break
		if dup: continue
		seen.append(h)
		out.append(mode)
	return out if not out.is_empty() else base


func _mirror_axis_and_plane() -> Array:
	var vec: Vector3 = state["vec"]
	var ax: int = state["lock"] if state.get("lock_mode", "free") == "axis" else -1
	if ax < 0:
		ax = state["face_ax"]           # parallel to the face you grabbed, unless an arrow key says otherwise
	var ref: Vector3 = state["ref"]
	var dest_pt: Vector3 = state.get("dest", ref + vec)
	var hold := _hold_point_on_axis(mirror_snap, ax, dest_pt[ax])
	state["mir_hold"] = hold
	return [ax, (hold[ax] + dest_pt[ax]) * 0.5]        # perpendicular bisector: the held point lands under the cursor


func _mirror_face_gap(ax: int, c: float) -> float:
	if ax == state["face_ax"]:
		return absf(c - state["face_c"])
	return c - state["hi"][ax] if c >= (state["lo"][ax] + state["hi"][ax]) * 0.5 else state["lo"][ax] - c


func _face_plane_under_cursor() -> Dictionary:
	"""While mirroring with no arrow-key lock: a face of another board under the cursor (T27, Q12), or its middle.
	With an axis locked (an arrow key): only another board's middle square to that axis (H660), so a tenon mirrored
	along the red axis can land across the rail's middle; elsewhere the locked plane follows the cursor as before."""
	var mode: String = state.get("lock_mode", "free")
	if mode != "free" and mode != "axis": return {}
	var p := ctx.pick.hit(ctx.pick.cursor())
	var b: String = p.get("body", "")
	if not p.get("hit", false) or b == "" or b == state["body"] or state.get("unit", {}).get("bodies", []).has(b) \
			or state.get("mirror_targets", []).has(b): return {}
	var mid := _middle_plane_near(b, p, [state.get("lock", 0)] if mode == "axis" else [0, 1, 2])
	if not mid.is_empty() or mode == "axis": return mid
	return {"p": p["point"], "n": Geo.clean_normal(p["normal"]), "body": b}


func _next_middle(dir: int) -> bool:
	"""Tab between the middle planes crossing near the cursor. False once round (or with only one), so that press also
	goes on to the next hold point, back on the middle it started from."""
	var near: Array = state.get("mir_middles", [])
	if state.get("mir_face", "") == "" or near.size() < 2: return false
	state["mir_middle_pick"] = near[posmod(near.find(state.get("mir_middle_ax", -1)) + dir, near.size())]
	var steps: int = state.get("mir_middle_steps", 0) + dir
	state["mir_middle_steps"] = steps % near.size()
	return absi(steps) < near.size()


const MIDDLE_SNAP_PX := 8.0


func _middle_target(body: String) -> Dictionary:
	"""What object's bounds the hovered board represents: the selection if selected, a group if outside it, else itself."""
	var selected := ctx.selection.ids()
	if selected.has(body) and selected.size() > 1:
		var bodies := selected.filter(func(id): return ctx.model.has_body(id))
		if bodies.size() > 1: return {"bodies": bodies, "label": "the selection"}
	var unit := ctx.selection.unit_of(body, true)
	var bodies: Array = unit.get("bodies", [body])
	if bodies.size() > 1:
		return {"bodies": bodies, "label": "the group"}
	return {"bodies": [body], "label": body}


func _middle_plane_near(body: String, p: Dictionary, axes := [0, 1, 2]) -> Dictionary:
	"""H523 / H533: the plane through the middle of a board, group or selection, on x, y or z (or only `axes`), when
	the cursor is within 8 px of where it crosses the face under the cursor (I104). The nearest one is taken (a tie goes
	to the plane most facing the camera) unless Tab picked another; `near` lists every axis in reach."""
	var target := _middle_target(body)
	var tris: PackedVector3Array = ctx.model.unit_triangles({"bodies": target["bodies"]})
	if tris.is_empty(): return {}
	var lo := Vector3(INF, INF, INF); var hi := -lo
	for q in tris: lo = lo.min(q); hi = hi.max(q)
	var pt: Vector3 = p["point"]
	var here: Dictionary = ctx.pick.project(pt)
	if here.get("behind", true): return {}
	var ray: Vector3 = ctx.pick.ray(ctx.pick.cursor()).direction
	axes = axes.duplicate()
	axes.sort_custom(func(a: int, b: int) -> bool: return absf(ray[a]) > absf(ray[b]))
	var found := {}                  # axis -> its plane, when in reach
	var best := -1
	var best_gap := MIDDLE_SNAP_PX
	var fn: Vector3 = Geo.clean_normal(p["normal"])
	for ax in axes:
		if absf(fn[ax]) > 0.5: continue                       # the face's own thickness is reached from a side face
		var c: float = (lo[ax] + hi[ax]) * 0.5
		var on := pt
		on[ax] = c
		var there: Dictionary = ctx.pick.project(on)
		if there.get("behind", true): continue
		var gap: float = (here["screen"] as Vector2).distance_to(there["screen"])
		if gap >= MIDDLE_SNAP_PX: continue
		var n := Geo.axis_vector(ax) * (1.0 if pt[ax] >= c else -1.0)
		found[ax] = {"p": on, "n": n, "body": body, "label": target["label"],
			"middle": true, "ax": ax, "lo": lo, "hi": hi}
		if gap < best_gap:
			best_gap = gap
			best = ax
	if found.is_empty(): return {}
	var take: int = state.get("mir_middle_pick", -1)
	if not found.has(take):
		take = best
		state.erase("mir_middle_pick")
		state.erase("mir_middle_steps")
	var near := found.keys()
	near.sort()
	found[take]["near"] = near
	return found[take]


static func _middle_outline(ax: int, lo: Vector3, hi: Vector3) -> PackedVector3Array:
	var c: float = (lo[ax] + hi[ax]) * 0.5
	var u := (ax + 1) % 3
	var v := (ax + 2) % 3
	var corners := PackedVector3Array()
	for uv in [[lo[u], lo[v]], [hi[u], lo[v]], [hi[u], hi[v]], [lo[u], hi[v]]]:
		var pt := Vector3.ZERO
		pt[ax] = c; pt[u] = uv[0]; pt[v] = uv[1]
		corners.append(pt)
	return PackedVector3Array([corners[0], corners[1], corners[1], corners[2],
		corners[2], corners[3], corners[3], corners[0]])


func _preview_mirror_move() -> void:
	var fp := _face_plane_under_cursor()
	state["mir_face"] = fp.get("body", "")
	state["mir_middle"] = fp.get("middle", false)
	state["mir_middles"] = fp.get("near", [])
	state["mir_middle_ax"] = fp.get("ax", -1)
	if not state["mir_middle"]:
		state.erase("mir_middle_pick")
		state.erase("mir_middle_steps")
	state["mir_label"] = fp.get("label", state["mir_face"])
	if not fp.is_empty():
		var pp: Vector3 = fp["p"]
		var n: Vector3 = fp["n"]
		var mid_info: Dictionary = fp if fp.get("middle", false) else {}
		if mirror_snap == "mirror_plane":
			state["mir_hold"] = state["ref"]
			_preview_mirror_plane(pp, n, mid_info, null, "midpoint" if not mid_info.is_empty() else "")
		else:
			var hold := _hold_point_along_normal(mirror_snap, pp, n)
			state["mir_hold"] = hold
			var mid_p: Vector3 = pp - n * ((pp - hold).dot(n) * 0.5)
			_preview_mirror_plane(mid_p, n, mid_info, hold, _hold_marker_snap(mirror_snap, "midpoint" if not mid_info.is_empty() else ""))
		return
	ctx.view.clear_dashed()
	var r := _mirror_axis_and_plane()
	var ax: int = r[0]; var c: float = r[1]
	state["mir_ax"] = ax; state["mir_c"] = c
	var mirrored := Geo.mirror_triangles(state["mirror_tris"], ax, c)
	var lo: Vector3 = state["lo"]; var hi: Vector3 = state["hi"]
	for q in mirrored: lo = lo.min(q); hi = hi.max(q)
	var u := (ax + 1) % 3; var v := (ax + 2) % 3
	var corners := PackedVector3Array()
	for uv in [[lo[u] - 60, lo[v] - 60], [hi[u] + 60, lo[v] - 60], [hi[u] + 60, hi[v] + 60], [lo[u] - 60, hi[v] + 60]]:
		var pt := Vector3.ZERO
		pt[ax] = c; pt[u] = uv[0]; pt[v] = uv[1]
		corners.append(pt)
	ctx.view.mirror_preview(mirrored, corners, ax)
	var landed: Vector3 = state.get("mir_hold", state["ref"])
	landed[ax] = 2.0 * c - landed[ax]
	ctx.view.marker({"hit": true, "point": landed, "snap": _hold_marker_snap(mirror_snap, "")})
	ctx.ui.refresh_measurements()


func _preview_mirror_plane(pp: Vector3, n: Vector3, middle := {}, hold_pt = null, marker_snap := "") -> void:
	"""The mirror image and plane for a plane at any angle (a snapped face), or a dashed outline across the object's bounds (middle)."""
	state["mir_p"] = pp; state["mir_n"] = n
	var mirrored := Geo.reflect_tris(state["mirror_tris"], pp, n)
	var dot_pt: Vector3 = hold_pt if hold_pt is Vector3 else state["ref"]
	if not middle.is_empty():
		var ax: int = middle["ax"]
		ctx.view.mirror_preview(mirrored, PackedVector3Array(), ax)
		ctx.view.dashed(_middle_outline(ax, middle["lo"], middle["hi"]), [Palette.SNAP_EDGE, Palette.AXIS_PLANE_Y, Palette.SNAP_FACE][ax] if ax != 1 else Color(Palette.AXIS_PLANE_Y, 1.0))
		ctx.view.marker({"hit": true, "point": Geo.reflect_point(dot_pt, pp, n), "snap": marker_snap if marker_snap != "" else "midpoint"})
		ctx.ui.refresh_measurements()
		return
	ctx.view.clear_dashed()
	var lo: Vector3 = state["lo"]; var hi: Vector3 = state["hi"]
	for q in mirrored: lo = lo.min(q); hi = hi.max(q)
	var bs := Geo.plane_basis(n)
	var c := (lo + hi) * 0.5
	c -= n * (c - pp).dot(n)
	var r := (hi - lo).length() * 0.5 + 60.0
	var u: Vector3 = bs[0] * r; var v: Vector3 = bs[1] * r
	var corners := PackedVector3Array([c - u - v, c + u - v, c + u + v, c - u + v])
	ctx.view.mirror_preview(mirrored, corners)
	ctx.view.marker({"hit": true, "point": Geo.reflect_point(dot_pt, pp, n), "snap": marker_snap})
	ctx.ui.refresh_measurements()


func commit_mirror_move(ax: int, c: float) -> void:
	var pt := Vector3.ZERO
	pt[ax] = c
	commit_mirror(pt, Geo.axis_vector(ax))


func commit_mirror(pp: Vector3, n: Vector3) -> void:
	"""Mirror the grabbed unit across the plane through pp with normal n (any angle)."""
	ctx.ui.clear_rejection()
	n = Geo.clean_normal(n)                      # draft and op reflect across the same plane (H473)
	var targets: Array = state["mirror_targets"]
	var op := {"type": "mirror", "targets": targets, "plane": Geo.face_ref("", n, pp)}
	var made: Array = []
	if copying():
		for b in targets:
			made.append(ctx.document.next_id("b"))
		op["new_ids"] = made
		if state["starts_mirror_group"]:
			op["group"] = ctx.document.next_id("a")
	else:
		op["replace"] = true
		made = targets.duplicate()
	var pieces := []
	var all := PackedVector3Array()
	for i in targets.size():
		var mirrored := Geo.reflect_tris(ctx.model.triangles(targets[i]), pp, n)
		all.append_array(mirrored)
		pieces.append(_board_piece(mirrored, made[i]))
	var landed := Geo.reflect_point(state.get("mir_hold", state["ref"]), pp, n)
	# The prediction goes with the action, so a redo draws it again before FreeCAD answers (H817).
	ctx.document.append(op, {"pieces": pieces, "wave": {"origin": landed, "tris": all, "is_new": copying(), "bodies": made, "attach": "drafts"}})
	forget_last()
	_end_commit()


func _board_piece(tris: PackedVector3Array, id: String, from := "", by := Vector3.ZERO) -> Dictionary:
	"""`moved`: the board these triangles are, moved by `by` (fitted ends aside), for the draft's exact box (H638)."""
	var piece := {"tris": tris, "style": "draft", "line_color": Palette.DRAFT_EDGE, "body_id": id, "replace": not copying()}
	if from != "": piece["moved"] = {"from": from, "by": [by.x, by.y, by.z]}
	return piece


func _end_commit() -> void:
	state["active"] = false
	_amend_ax = -1
	ctx.ui.refresh_hint()
	_snap_mode = "grab"
	_snap_ax = -1
	_snap_cycle_axes.clear()
	ctx.view.clear_guides()
	ctx.view.clear_dashed()
	ctx.view.clear_preview()
	ctx.view.hide_marker()
	var cursor := ctx.pick.cursor()
	ctx.ui.refresh_tip(cursor)
	_update_hover_cursor(cursor)


func _box_corner(screen: Vector2) -> Dictionary:
	"""The corner of the box round the selection under the pointer, as something to take hold of, or {}. A real corner or
	middle at least as near, or wood in front of it, comes first."""
	var boards: Array = ctx.selection.ids().filter(func(id): return ctx.model.has_body(id))
	if boards.is_empty(): return {}
	var tris := ctx.model.unit_triangles({"bodies": boards})
	if _box_from != [boards, tris]:
		_box_from = [boards, tris]
		_box = box_of({"boards": boards, "shown": boards})
	if _box.is_empty(): return {}
	var h := handle_at(_box, screen, handles().filter(_is_corner), ctx.pick.snap_radius())
	if h == Vector3i.ZERO: return {}
	var at := point_of(_box, h)
	if not ctx.pick.visible(at): return {}
	var real := ctx.pick.snap_point(screen)
	if real.get("body", "") != "" and real.get("snap", "") in ["endpoint", "midpoint"] and screen.distance_to(
			ctx.pick.project(real.point).screen) < screen.distance_to(ctx.pick.project(at).screen) + 0.5: return {}
	var toward: Vector3 = ctx.pick.ray(screen).direction
	var normal := Vector3.ZERO
	for i in 3:                                  # the box's side there that faces you most, for Mirror
		var side: Vector3 = _box.axes[i] * h[i]
		if normal == Vector3.ZERO or side.dot(toward) < normal.dot(toward): normal = side
	var body: String = boards[0]
	for b in _box.each:
		if _gap(b, at) < _gap(body, at) - GEOMETRY_TOLERANCE_MM: body = b
	return {"hit": true, "body": body, "point": at, "normal": normal, "snap": "endpoint"}


func _gap(board: String, at: Vector3) -> float:
	"""How far this point is from a board's own box."""
	var own: Array = _box.each.get(board, [])
	if own.is_empty(): return INF
	var off := Vector3.ZERO
	for i in 3:
		var x: float = at.dot(_box.axes[i])
		off[i] = maxf(maxf(own[0][i] - x, x - own[1][i]), 0.0)
	return off.length()


func _can_grab(screen: Vector2, hp: Dictionary) -> bool:
	if hp.get("hit", false) and ctx.model.has_body(hp["body"]):
		return true
	return not ctx.pick.drawing_hit(screen, hp).is_empty()


func _update_hover_cursor(screen: Vector2) -> void:
	var hp := ctx.pick.hit(screen)
	ctx.ui.set_cursor("open" if _can_grab(screen, hp) else "arrow")


func _pick_up_selection(screen: Vector2) -> bool:
	"""False when nothing selected is there to hold (undone since M, or all behind the camera): Move is then free to grab."""
	_pickup_pending = false
	var anchor := {}
	var nearest := INF
	for id in ctx.selection.ids():
		var drawing := ctx.model.drawing(id)
		for point in _pickup_points(id, drawing):
			var p := ctx.pick.project(point)
			if p.behind: continue
			var distance := screen.distance_squared_to(p.screen)
			if distance >= nearest: continue
			nearest = distance
			anchor = {"body": id, "point": point, "screen": p.screen, "normal": drawing.get("normal", Vector3.ZERO)}
	if anchor.is_empty(): return false
	if anchor.normal == Vector3.ZERO:
		anchor.normal = _pickup_normal(ctx.model.triangles(anchor.body), anchor.point, anchor.screen)
	_begin_move(anchor)
	state["from_shortcut"] = true
	ctx.ui.refresh_hint()
	_move_move(screen)
	ctx.ui.refresh_tip(screen)
	return true


func _pickup_points(id: String, drawing: Dictionary) -> PackedVector3Array:
	if drawing.is_empty():
		return Geo.feature_edges(ctx.model.triangles(id))
	var segments: PackedVector3Array = drawing.segments
	if not segments.is_empty():
		return PackedVector3Array([segments[0], segments[-1]])
	var profile := ctx.model.profile(id)
	var corners: PackedVector3Array = profile.pts
	if profile.get("kind") == "circle":
		# The profile's points include opposite ends of a diameter, including after a move.
		return PackedVector3Array([(corners[0] + corners[floori(corners.size() * 0.5)]) * 0.5])
	return corners


func _pickup_normal(tris: PackedVector3Array, corner: Vector3, screen: Vector2) -> Vector3:
	# Mirror uses the grab face. Use the incident face most directly facing the camera.
	var ray: Vector3 = ctx.pick.ray(screen).direction
	var best := Vector3(0, 0, 1)
	var facing := -1.0
	for i in range(0, tris.size(), 3):
		var a := tris[i]; var b := tris[i + 1]; var c := tris[i + 2]
		if corner != a and corner != b and corner != c: continue
		var normal := (b - a).cross(c - a).normalized()
		var dot := -normal.dot(ray)
		if absf(dot) <= facing: continue
		best = normal if dot >= 0.0 else -normal
		facing = absf(dot)
	return best


func _move_click(screen: Vector2) -> void:
	if not state.get("active", false):
		var hit := ctx.pick.hit(screen)
		var p := _box_corner(screen)
		if p.is_empty(): p = ctx.pick.drawing_hit(screen, hit)
		if p.is_empty(): p = ctx.pick.snap_point(screen)
		if not p.get("hit", false) or p["body"] == "": return
		if ctx.model.drawing(p["body"]).is_empty() and not ctx.model.has_body(p["body"]): return
		_begin_move(p)
		press_started(screen)
	else:
		if state.get("from_shortcut", false): _move_move(screen)
		_finish()


func _begin_move(p: Dictionary) -> void:
	forget_last()
	_amend_ax = -1
	_snap_ax = -1
	_snap_cycle_axes.clear()
	var tris := ctx.model.triangles(p["body"])
	var unit := ctx.selection.unit_of(p["body"], true)
	var starts_mirror_group: bool = unit.get("starts_mirror_group", false)
	var mirror_targets: Array = unit.get("mirror_component", [p["body"]])
	var selected := ctx.selection.ids()
	if selected.has(p["body"]) and selected.size() > 1:
		mirror_targets = selected
		if not starts_mirror_group:
			starts_mirror_group = selected.any(func(b): return ctx.selection.unit_of(b, true).get("starts_mirror_group", false))
		unit = {"id": p["body"], "kind": "selection", "bodies": selected}
	elif unit.kind == "component":
		unit.kind = "selection"                # a loose linked component moves through the group path (I82)
		mirror_targets = unit.bodies
	starts_mirror_group = starts_mirror_group or (ctx.selection.context() == ""
		and mirror_targets.all(func(b): return ctx.selection.assembly_of(b) == ""))
	var segments := PackedVector3Array()
	var drawing_ids: Array = unit.bodies.filter(func(id): return not ctx.model.drawing(id).is_empty())
	var cut := ctx.model.cut_at(p["body"], p["point"]) if unit["kind"] == "board" and not selected.has(p["body"]) else {}
	var cut_ref := {}
	if unit["kind"] != "board":
		tris = ctx.model.unit_triangles(unit)
	for id in drawing_ids:
		var profile := ctx.model.drawing(id)
		tris.append_array(profile.tris)
		segments.append_array(profile.segments)
	if not cut.is_empty():                       # clicked a hole: move / copy the hole, not the board
		cut_ref = {"body": p["body"], "op": cut["op"], "kind": cut["kind"]}
		tris = ctx.model.cut_triangles(p["body"], cut["op"])
	var lo := Vector3(INF, INF, INF); var hi := -lo
	for q in tris + segments: lo = lo.min(q); hi = hi.max(q)
	var n: Vector3 = p["normal"]
	var fax := 0
	for i in 3:
		if absf(n[i]) > absf(n[fax]): fax = i
	state = {"active": true, "body": p["body"], "tris": tris, "ref": p["point"], "hold": p["point"],
				  "dest": p["point"], "vec": Vector3.ZERO, "lock": -1, "lock_mode": "free", "inferred": -1, "kind": "",
				  "count": 1, "divide": false, "lo": lo, "hi": hi,
				  "face_ax": fax, "face_c": snappedf(p["point"][fax], 0.01), "face_sign": signf(n[fax]),
				  "face_normal": Geo.clean_normal(n) if n.length_squared() > 0.5 else Vector3.ZERO,
				  "cut": cut_ref, "unit": unit, "drawing_ids": drawing_ids, "segments": segments,
				  "mirror_targets": mirror_targets, "mirror_tris": ctx.model.unit_triangles({"bodies": mirror_targets}),
				  "starts_mirror_group": starts_mirror_group}
	if refuses_variant(how):                     # Copy or Mirror was on before the grab: keep Copy if it can be
		how = "copy" if copying() and _cant("copy") == "" else "move"
		ctx.ui.refresh_tip(ctx.pick.cursor())
	ctx.ui.set_cursor("closed")


func _finish() -> void:
	"""The second click, or the release of a drag: the move (or mirror) is made."""
	if mirroring():
		if state.get("mir_face", "") != "": commit_mirror(state["mir_p"], state["mir_n"])
		elif state.has("mir_ax"): commit_mirror_move(state["mir_ax"], state["mir_c"])
	else:
		# A snap makes the smallest move count, but never a copy on top of its original.
		if not pointer_distance_ok(state["vec"].length(), state.get("point_snap", false) and not copying()): return
		commit_move(state["vec"], state.get("count", 1), state.get("divide", false))


func _move_move(screen: Vector2) -> void:
	if not state.get("active", false):
		var hp := ctx.pick.hit(screen)
		var corner := _box_corner(screen)
		if not corner.is_empty(): ctx.view.marker(corner)
		elif _corner_shown: ctx.view.hide_marker()
		_corner_shown = not corner.is_empty()
		ctx.ui.set_cursor("open" if _corner_shown or _can_grab(screen, hp) else "arrow")
		if hp.get("hit", false) and ctx.model.has_body(hp["body"]):
			var bid: String = hp["body"]
			var hc := ctx.model.cut_at(bid, hp["point"])
			if hc.is_empty():
				var tris := ctx.model.triangles(bid)
				var key := ["body", bid]
				if _hover_key == key and _hover_tris == tris: return
				_hover_key = key; _hover_tris = tris
				ctx.view.preview(tris, "hover")
			else:
				var ht := ctx.model.cut_triangles(bid, hc["op"])
				var key := ["cut", bid, hc["op"]]
				if _hover_key == key and _hover_tris == ht: return
				_hover_key = key; _hover_tris = ht
				ctx.view.preview(ht, "cut_highlight", Geo.feature_edges(ht), Palette.CUT_OUTLINE)
		else:
			_hover_key = []; _hover_tris = PackedVector3Array()
			ctx.view.clear_preview()
		return
	_hover_key = []; _hover_tris = PackedVector3Array()
	var ref: Vector3 = state["ref"]
	var body: String = state["body"]
	var moving_cut := held_kind() == "hole"
	var mode: String = state.get("lock_mode", "free")
	var lax: int = state["lock"]
	var dest = null
	var marker_pt = null
	var kind := ""
	var point_snap := false
	var guide_axis := -1
	# A move leaves out what it carries. A copy leaves the original where it is, to be snapped to like any other board
	# (stairs: each step goes on the last one's far corner). A hole's own board never moves.
	var original_stays := how == "copy" and not moving_cut
	var left_out := "" if original_stays else body
	var point_out := "" if moving_cut else left_out
	var moving: Array = [] if original_stays else state.get("unit", {}).get("bodies", [body])
	if mode == "axis":
		var pt := ctx.pick.point(screen, point_out)
		var ax_v := Geo.axis_vector(lax)
		# H790: an 'on edge' point counts only on a board (the world axes are edges with no body).
		var board_edge: bool = pt.get("kind", "") == "on edge" and pt.get("body", "") != ""
		if not pt.is_empty() and (pt.get("kind", "") in Geo.POINT_SNAPS or board_edge) \
				and (moving_cut or not moving.has(pt.get("body", ""))):
			dest = ref + ax_v * (pt["point"] - ref).dot(ax_v)
			marker_pt = pt["point"]
			kind = pt["kind"]
			point_snap = true
		else:
			# H790 (SketchUp): a face of a board that is not moving, lying square to the locked axis, sets the
			# height too: every point of it is at the same height along the axis.
			var hit := ctx.pick.hit(screen)
			if hit.get("hit", false) and hit.get("body", "") != "" and not moving.has(hit["body"]) \
					and absf((hit["normal"] as Vector3).dot(ax_v)) >= 0.99999:      # truly square: on a tilted face the height differs
				dest = ref + ax_v * (hit["point"] - ref).dot(ax_v)
				marker_pt = hit["point"]
				kind = "on face"
				point_snap = true
			else:
				dest = ctx.pick.axis_dest(screen, ref, lax, left_out)
				kind = axis_lock_label(state)
	elif mode == "perp":
		var pd: Vector3 = state.get("perp_dir", Vector3.ZERO)
		var pt := ctx.pick.point(screen, point_out)
		if not pt.is_empty() and pt.get("kind", "") in Geo.POINT_SNAPS \
				and (moving_cut or not moving.has(pt.get("body", ""))):
			dest = ref + pd * (pt["point"] - ref).dot(pd)
			marker_pt = pt["point"]
			kind = pt["kind"]
			point_snap = true
		else:
			dest = dir_dest(screen, ref, pd, left_out)
			kind = axis_lock_label(state)
	else:
		var plane_n := axis_lock_plane_normal(state)
		if mode == "free":
			state["free_plane"] = ctx.pick.free_plane(ref, state.get("free_plane", 2))
			plane_n = Geo.axis_vector(state["free_plane"])
		var pt := ctx.pick.free_point(screen, point_out) if mode == "free" else ctx.pick.point(screen, point_out)   # a hole can snap to its own board
		if not pt.is_empty():
			dest = pt["point"]
			if mode == "plane":                       # stay on the locked plane
				dest = dest - plane_n * (dest - ref).dot(plane_n)
			kind = pt["kind"]
			point_snap = true
		else:
			var axes := axis_lock_axes(state)
			var inf := ctx.pick.axis(screen, ref, axes, state.get("inferred", -1), mode == "free")
			state["inferred"] = inf
			if inf >= 0:
				dest = ctx.pick.axis_dest(screen, ref, inf, left_out)
				kind = "on " + AXIS_LOCK_AXES[inf] + " axis"
				guide_axis = inf
			else:
				var hit := ctx.pick.hit(screen)
				if hit.get("hit", false) and hit["body"] != "" and hit["body"] != left_out and mode == "free" and ctx.pick.faces_you(screen, hit["normal"]):
					dest = hit["point"]                   # on another board's face
					var fn: Vector3 = hit["normal"]
					if ctx.pick.grid_enabled():
						var vec: Vector3 = dest - ref
						for i in 3:
							if absf(fn[i]) < 0.5: vec[i] = snappedf(vec[i], ctx.pick.grid_step())
						dest = ref + vec
						if ctx.model.drawing(body).get("on", "") == hit["body"]:
							# World-axis rounding can lift a drawing off its sloped board face.
							dest -= fn * (dest - hit["point"]).dot(fn)
					state["free_plane_normal"] = Geo.clean_normal(hit["normal"])
					kind = "on face"
				else:
					dest = ctx.pick.plane_dest(screen, ref, plane_n)
					state.erase("free_plane_normal")
					kind = axis_lock_label(state)
					if mode == "free" and state["free_plane"] != 2: kind = "free, on the %s plane" % AXIS_LOCK_PLANES[state["free_plane"]]
	if dest == null:
		if mode == "axis":
			# Never keep a stale off-axis vector when axis_dest returns null (e.g. looking down the locked axis).
			var ax_v := Geo.axis_vector(lax)
			var along: float = state["vec"].dot(ax_v)
			state["vec"] = ax_v * along if absf(along) >= GEOMETRY_TOLERANCE_MM else Vector3.ZERO
			state["dest"] = state.get("hold", ref) + state["vec"]
			state["kind"] = axis_lock_label(state)
			perp_lock_guides(state.get("hold", ref), state, -1)
		return
	var hold := ref
	if not mirroring():
		var ax: int = _snap_ax if (_snap_mode != "grab" and _snap_ax >= 0) else _snap_axis(dest)
		hold = _hold_point_on_axis(_snap_mode, ax, dest[ax])
	state["hold"] = hold
	state["dest"] = dest
	state["vec"] = dest - hold
	state["kind"] = kind
	state["point_snap"] = point_snap
	ctx.ui.set_cursor("closed")
	perp_lock_guides(hold, state, guide_axis)
	if mirroring():
		_preview_mirror_move()
		return
	ctx.view.marker({"hit": true, "point": marker_pt if marker_pt != null else dest, "snap": _hold_marker_snap(_snap_mode, kind)})
	_preview_move()


func _move_offsets(vec: Vector3, count: int, divide: bool, copy: bool) -> Array:
	var out := []
	if not copy:
		out.append(vec)
		return out
	for i in range(1, count + 1):
		out.append(vec * (float(i) / count) if divide else vec * i)
	return out


func _moved_source_ids(unit: Dictionary, body: String) -> Array:
	var bodies: Array = unit["bodies"] if unit["kind"] != "board" else [body]
	return bodies.filter(func(id): return ctx.model.has_body(id))


func _followers_env() -> Dictionary:
	return {
		"fits": ctx.model.active_fits(),
		"has_body": Callable(ctx.model, "has_body"),
		"triangles": Callable(ctx.model, "triangles"),
		"attached": Callable(ctx.selection, "attached_descendants"),
		"mirror_links": Callable(ctx.selection, "mirror_links"),
	}


func _board_tris(bid: String, unit: Dictionary, body: String, src: PackedVector3Array) -> PackedVector3Array:
	return src if bid == body and unit["kind"] == "board" and held_kind() != "drawing" else ctx.model.triangles(bid)


static func _tris_center(tris: PackedVector3Array) -> Vector3:
	if tris.is_empty(): return Vector3.ZERO
	var lo := Vector3(INF, INF, INF)
	var hi := -lo
	for q in tris:
		lo = lo.min(q)
		hi = hi.max(q)
	return (lo + hi) * 0.5


func _copy_preview_bodies(unit: Dictionary, body: String) -> Array:
	if unit.get("kind", "") == "row":
		var aid: String = ctx.selection.assembly_of(body)
		return ctx.selection.members_of(aid) if aid != "" else [body]
	if unit.get("kind", "") == "board" and ctx.selection.context().begins_with("component:"):
		var aid: String = ctx.selection.assembly_of(body)
		if aid != "":
			var members: Array = ctx.selection.members_of(aid)
			if members.size() > 1 and members[0] == body:
				return members
	if unit.get("kind", "board") != "board":
		return unit.get("bodies", [body])
	return [body]


func _preview_move() -> void:
	var copy := copying()
	var hole := held_kind() == "hole"
	ctx.view.clear_dashed()
	var all := PackedVector3Array()
	var src: PackedVector3Array = state["tris"]
	var unit: Dictionary = state.get("unit", {"kind": "board", "bodies": [state.get("body", "")]})
	var body: String = state.get("body", "")
	var copy_bodies: Array = _copy_preview_bodies(unit, body) if copy and not hole else []
	if not copy_bodies.is_empty() and (copy_bodies.size() > 1 or unit.get("kind", "") == "row"):
		src = ctx.model.unit_triangles({"bodies": copy_bodies})
	var plan := {}
	var sources := []
	if not copy and not hole:
		sources = _moved_source_ids(unit, body)
		plan = Followers.evaluate_move(sources, state["vec"], _followers_env())
	var edges := PackedVector3Array()
	var has_followers: bool = not plan.is_empty() and (plan.order.size() > sources.size()
		or plan.order.any(func(id): return not plan.actions[id].fits.is_empty()))
	if has_followers:
		var any_fits := false
		# H709 (I126): "chains" shows only the moved boards moving; a board tied to them stays put, with a teal chain to
		# the board it follows and a faint outline of where it will end up (it follows on release; the result is the same).
		var chains: bool = Ties.switches.get("move_preview_chains", false)
		var end_outline := PackedVector3Array()
		var chain := PackedVector3Array()
		var moved_c := Vector3.ZERO
		for sid in sources:
			var sc := _tris_center(ctx.model.triangles(sid))
			moved_c += sc + state["vec"]
		if not sources.is_empty(): moved_c /= float(sources.size())
		for bid in plan.order:
			var act: Dictionary = plan.actions[bid]
			if chains and act.get("tied", false) and not sources.has(bid):
				var then := Followers.deform_tris(_board_tris(bid, unit, body, src), act.vector, act.fits)
				end_outline.append_array(Geo.feature_edges(then))
				chain.append(_tris_center(ctx.model.triangles(bid)))
				chain.append(moved_c)
				all.append_array(ctx.model.triangles(bid))
				for q in ctx.model.edges(bid): edges.append(q)
				continue
			all.append_array(Followers.deform_tris(_board_tris(bid, unit, body, src), act.vector, act.fits))
			if not act.fits.is_empty(): any_fits = true
			else:
				for q in ctx.model.edges(bid): edges.append(q + act.vector)
		for did in state.get("drawing_ids", []):
			for q in ctx.model.drawing(did).get("tris", PackedVector3Array()):
				all.append(q + state["vec"])
		if any_fits: edges = Geo.feature_edges(all)
		if chains and not chain.is_empty():
			end_outline.append_array(chain)       # one dashed layer: the end outline's edges and the chains, both teal (palette: linked)
			ctx.view.dashed(end_outline, Color(Palette.LINKED, 1.0))
	else:
		if not state.has("src_edges") or state.get("src_edges_tris") != src:
			state["src_edges_tris"] = src
			var se := PackedVector3Array()
			if not hole:
				var edge_bodies: Array = [body]
				if copy_bodies.size() > 1:
					edge_bodies = copy_bodies
				elif unit.get("kind", "board") != "board":
					edge_bodies = unit.get("bodies", [body])
				for eb in edge_bodies:
					se.append_array(ctx.model.edges(eb))
			if se.is_empty() and not src.is_empty():
				se = Geo.feature_edges(src)
			state["src_edges"] = se
		var src_edges: PackedVector3Array = state["src_edges"]
		var offsets := _move_offsets(state["vec"], state["count"], state["divide"], copy)
		var n_src := src.size()
		var n_edg := src_edges.size()
		all.resize(offsets.size() * n_src)
		edges.resize(offsets.size() * n_edg)
		for oi in offsets.size():
			var off: Vector3 = offsets[oi]
			var base_v := oi * n_src
			for i in n_src: all[base_v + i] = src[i] + off
			var base_e := oi * n_edg
			for i in n_edg: edges[base_e + i] = src_edges[i] + off
	for p in state.get("segments", PackedVector3Array()): edges.append(p + state["vec"])
	ctx.view.preview(all, "cut" if hole else "draft", edges)
	ctx.ui.refresh_measurements()


func commit_move(vec: Vector3, count := 1, divide := false, reuse_oid := "") -> void:
	if vec.length() < GEOMETRY_TOLERANCE_MM: return
	ctx.ui.clear_rejection()
	if held_kind() == "hole":
		_commit_cut_move(vec, count, divide, reuse_oid)
		return
	var body: String = state.get("body", "")
	var unit: Dictionary = state.get("unit", {"kind": "board", "bodies": [body]})
	var copy := copying()
	var hole := held_kind() == "hole"
	# Copying from an assembly row copies the pointed-at assembly, just as copying
	# from a board row copies its pointed-at board.
	var assembly := ctx.selection.assembly_of(body)
	if copy and unit["kind"] == "row" and assembly != "":
		unit = {"id": assembly, "kind": "assembly", "bodies": ctx.selection.members_of(assembly)}
	var assembly_row: bool = unit["kind"] == "row" and assembly != ""
	var targets: Array = unit["bodies"].duplicate() if unit["kind"] in ["selection", "assembly"] or assembly_row else [body]
	var sources: Array = unit["bodies"] if not copy and unit["kind"] != "board" else targets
	sources = sources.filter(func(id): return ctx.model.has_body(id))
	var plan := Followers.evaluate_move(sources, vec, _followers_env()) if not copy else {}
	if not plan.is_empty() and not plan.rejection.is_empty():
		ctx.ui.show_rejection(plan.rejection)
		_end_commit()
		return
	var whole := ctx.selection.whole_groups(targets) if copy else []
	var op := {"type": "move", "targets": targets, "selection": unit["kind"] in ["selection", "assembly"] or assembly_row,
			   "vector": [vec.x, vec.y, vec.z], "copy": copy}
	if not whole.is_empty():                     # each wholly copied assembly comes out as a new one (I47)
		var groups := {}
		for aid in whole:
			var ids := []
			for i in count:
				ids.append(ctx.document.next_id("a"))
			groups[aid] = ids if count > 1 else ids[0]
		op["groups"] = groups
	if not copy and Ties.switches.get("move_snap_ties", false):
		op["ties"] = Ties.op_switches()   # H699: left face to face with another board, it ties (I125)
	if ctx.selection.context().begins_with("row:") or ctx.selection.context().begins_with("component:"):
		# inside an entered array a moved copy moves alone (I32); a new copy goes on every copy (A73, H675)
		op["detach"] = true
	var offsets := _move_offsets(vec, count, divide, copy)
	var made := []
	if copy:
		op["count"] = count
		op["divide"] = divide
		for b in targets:
			for i in offsets.size():
				made.append(ctx.document.next_id("b"))
		op["new_ids"] = made
	if reuse_oid != "": op["id"] = reuse_oid
	var pieces := []
	var all := PackedVector3Array()
	var src: PackedVector3Array = state["tris"]
	var wave_bodies: Array = made if copy else []
	if copy:
		var preview_extra := []
		if not hole:
			var copy_bodies := _copy_preview_bodies(unit, body)
			if copy_bodies.size() > sources.size():
				preview_extra = copy_bodies.filter(func(id): return not sources.has(id))
		for source_id in sources:
			var source := _board_tris(source_id, unit, body, src)
			for offset in offsets:
				var moved := Followers.deform_tris(source, offset, [])
				all.append_array(moved)
				pieces.append(_board_piece(moved, wave_bodies[pieces.size()], source_id, offset))
		for extra_id in preview_extra:
			var extra_tris := ctx.model.triangles(extra_id)
			if extra_tris.is_empty(): continue
			for offset in offsets:
				var moved := Followers.deform_tris(extra_tris, offset, [])
				all.append_array(moved)
				pieces.append(_board_piece(moved, ""))
	else:
		for bid in plan.order:
			var act: Dictionary = plan.actions[bid]
			var moved := Followers.deform_tris(_board_tris(bid, unit, body, src), act.vector, act.fits)
			all.append_array(moved)
			pieces.append(_board_piece(moved, bid, bid, act.vector))
			wave_bodies.append(bid)
	var dest: Vector3 = state.get("hold", state["ref"]) + offsets.back()
	var prediction := {}
	if not pieces.is_empty():
		prediction = {"pieces": pieces, "wave": {"origin": dest, "tris": all, "is_new": copy,
			"bodies": wave_bodies, "attach": "drafts"}}
	var added := ctx.document.append(op, prediction)
	if added.is_empty(): return
	remember_last(added.id, {"tris": src, "ref": state["ref"], "unit": unit.duplicate(true)})   # geometry before the move, pick-up point
	_end_commit()


func _commit_cut_move(vec: Vector3, count: int, divide: bool, reuse_oid: String) -> void:
	"""Move a hole, or copy it (FreeCAD makes the copies a Draft array of the cutter)."""
	var copy := copying()
	var cut: Dictionary = state["cut"]
	var body: String = cut["body"]
	var op := {"type": "move", "targets": [], "cut": {"body": body, "op": cut["op"]},
		"vector": [vec.x, vec.y, vec.z], "copy": copy}
	if copy:
		op["count"] = count
		op["divide"] = divide
	if reuse_oid != "": op["id"] = reuse_oid
	var pieces := []
	var src: PackedVector3Array = state["tris"]
	var offsets := _move_offsets(vec, count, divide, copy)
	for off in offsets:
		var moved := PackedVector3Array()
		for q in src: moved.append(q + off)
		pieces.append({"tris": moved, "style": "cut" if cut["kind"] == "cut" else "draft",
			"line_color": Palette.CUT_OUTLINE, "body_id": "", "replace": false})
	var dest: Vector3 = state.get("hold", state["ref"]) + offsets.back()
	var wave_tris := ctx.model.triangles(body) if ctx.model.has_body(body) else src
	var wave := {"origin": dest, "tris": wave_tris, "is_new": false, "bodies": [body], "attach": "confirmed"}
	var added := ctx.document.append(op, {"pieces": pieces, "wave": wave})
	if added.is_empty(): return
	remember_last(added.id, {"tris": src, "ref": state["ref"], "cut": cut})
	_end_commit()


func _amend_way(vec: Vector3) -> Vector3:
	"""Along the axis an arrow picked after the move ended, to the side the pointer is on now (G06), else the way it went."""
	var dir := Geo.axis_vector(_amend_ax)
	var ref: Variant = last_action.before.get("ref")
	var at: Variant = ctx.pick.axis_dest(ctx.pick.cursor(), ref, _amend_ax) if ref != null else null
	var along: float = (at - ref).dot(dir) if at != null else 0.0
	if absf(along) < GEOMETRY_TOLERANCE_MM: along = vec.dot(dir)
	return -dir if along < -GEOMETRY_TOLERANCE_MM else dir


func amend_last(txt: String) -> void:
	"""SketchUp's after-the-fact typing: a distance, an array count or a divide count, redone from the geometry before
	the move (`last_action.before`)."""
	if last_action.is_empty(): return
	var op := ctx.document.op(last_action.id)
	if op.is_empty(): return
	var vec := Vector3(op["vector"][0], op["vector"][1], op["vector"][2])
	var count: int = op.get("count", 1)
	var divide: bool = op.get("divide", false)
	var t := txt.strip_edges().to_lower()
	var parsed := Units.parse_array_count(txt)
	var typed_vec = _parse_vector_mm(txt)
	if not parsed.is_empty():
		if not op["copy"]:
			if parsed["divide"] and parsed["count"] >= 2:
				vec = vec * (1.0 / float(parsed["count"]))
				count = 1
				divide = false
			else:
				return
		else:
			count = parsed["count"]; divide = parsed["divide"]
	elif typed_vec is Vector3:
		vec = typed_vec
	elif t.is_valid_float():
		# a new distance along the same direction (for an array this sets the spacing; for divide, the total)
		vec = (vec.normalized() if _amend_ax < 0 else _amend_way(vec)) * absf(float(t))
	else:
		return
	var body: String = op["cut"]["body"] if op.has("cut") else op["targets"][0]
	var was: Dictionary = last_action.before
	if was.is_empty(): return     # nothing to redo the move from: leave it as it is
	var was_copy: bool = op["copy"]
	if vec.length() < GEOMETRY_TOLERANCE_MM or not ctx.document.begin_amend(op.id): return
	how = _variant_of(was_copy, mirroring())
	state = {"active": false, "body": body, "tris": was["tris"], "ref": was["ref"], "cut": was.get("cut", {}), "unit": was.get("unit", {"id": body, "kind": "board", "bodies": [body]})}
	commit_move(vec, count, divide, op["id"])

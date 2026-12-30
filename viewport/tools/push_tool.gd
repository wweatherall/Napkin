extends "res://tools/tool.gd"
## Push/Pull (P): click a face, rectangle or circle, move, then click or type a distance + Return (minus = cut). A bare
## typed distance goes the way the pull is going (I02, H654): out of the face until you move, then the way you moved.
##
## Context-only: hands predicted pieces and wave to `view.present_draft`. `_edge_inference` picks the hovered flat or
## curved target (Tab toggles Touch/Conform or Keep shape/Conform far, I117). `_finish_push` sends `to_face` only on a pointer cut whose snap is
## "face behind" (never on a typed distance, nor with `through`, `new_board`, `fit`, or `resize_stock`).
## A61: a profile pulled off a face makes a separate piece or joins. Option flips it; the way a pull is made becomes
## the next pull's start (I123). A hole's floor counts too (H863): up to the hole's face it puts the wood back, past it
## the choice holds, and a separate piece stands on the floor (`state.hole`, `_makes_piece`).
## VARIANTS: `how` is the one picked. Separate and Join are this file's pull; Connect, Sweep and To a point are ways
## of their own (push_way.gd, H892), and `_way()` is where an event goes to one.
## B (New board) makes a free board. A52: from outside a row or component, cuts and pulls stack once.
## /2 (T345) while pointing at another board's face, or right after a pull ended on one (H619, `_amend_share`), goes
## that share of the way and stays linked; a whole board's end then becomes a tied pull, not a fit.
## Entry points: commit_push.

const TOOL := {"id": "push", "label": "Push/Pull", "key": KEY_P, "order": 40, "show_links": true}   # the toolbar, the Tools menu and the key (tool_registry.gd)

const Computer := preload("res://computer.gd")
const Followers := preload("res://followers.gd")
const Ties := preload("res://ties.gd")
const Profiles := preload("res://profiles.gd")
const Regions := preload("res://regions.gd")
const Way := preload("res://tools/push_way.gd")
const WAYS := {"connect": preload("res://tools/push_connect.gd"), "sweep": preload("res://tools/push_sweep.gd"),
	"to_point": preload("res://tools/push_to_point.gd")}
const OPEN_LOOP := "region drawings do not form a closed loop"

var state := {}
const FIT_MODES := ["Touch", "Conform", "Keep shape"]   # I117
const PULL_MODES := ["Join into one solid", "Separate piece"]
const VARIANTS := [
	{"id": "separate", "label": "Separate piece", "keys": "{key}", "icon": "push"},
	{"id": "join", "label": "Join into one solid", "keys": "{alt_sign} on a pull off a face", "icon": "push_join"},
	{"id": "connect", "label": "Connect", "keys": "Tab smooth / ruled", "icon": "connect"},
	{"id": "sweep", "label": "Sweep along a path", "keys": "", "icon": "sweep"},
	{"id": "to_point", "label": "To a point", "keys": "", "icon": "to_point"},
]   # T290, H373, H374, H375: the toolbar arrow and the Tools submenu; the pick stays until changed
# `how` is a VARIANTS id. "separate" and "join" also say how the next pull off a face starts (A61, T290, I123): the
# menu's pick, then the way the last pull was made. It outlives the tool.
static var how := "separate"
var ways := {}           # id -> the Way that does it
var flip := false       # ⌥ pressed before or during a pull flips it (H665: William pressed it, then clicked); Esc clears it
var hover := {}          # the face, rectangle or circle under the cursor
var _hover_cache := {}   # cached hover region for the current face/plane/model snapshot
var _hover_recomputes := 0
var _preview_rebuilds := 0


func setup_context(context: ToolContext) -> void:
	super(context)
	for id in WAYS:
		ways[id] = WAYS[id].new()
		ways[id].setup_way(context, self)


func _way() -> Way:
	"""The way picked, when it isn't a pull."""
	return ways.get(how)


func reset() -> void:
	state = {}
	for way in ways.values(): way.state = {}
	flip = false
	forget_last()
	hover = {}
	_hover_cache = {}
	press_reset()
	ctx.view.clear_face_highlight()
	ctx.view.clear_guides()
	ctx.view.clear_dashed()
	ctx.view.clear_reveal()


func hint() -> String:
	if _way(): return _way().hint()
	return "Push/Pull: click a face, rectangle or circle, move, then click or type a distance + Enter (it goes the way you pull; minus = cut)"


func mode_now() -> Dictionary:
	"""Join or Separate as the click lands (and whether Option flipped the pick), how a pull meeting a board ends."""
	if _way(): return {"mode": how}
	var now := {"mode": "separate" if _separate_now() else "join"}
	now["flipped"] = now.mode != how
	if state.has("edge_fit") and not state.get("tie_only", false): now["fit"] = FIT_MODES[state.edge_fit.get("fit_mode", 0)]
	return now


func takes() -> Array:
	return [{"kind": "share"}, {"kind": "length"}]


func busy() -> bool:
	return _way().busy() if _way() else state.get("active", false)


func mouse_moved(screen: Vector2) -> void:
	press_moved(screen)
	if _way():
		_way().mouse_moved(screen)
	elif state.get("active", false):
		_push_drag(screen)
	else:
		hover_face(screen)


func click(screen: Vector2) -> void:
	if _way():
		_way().click(screen)
		return
	if not state.get("active", false):
		hover_face(screen)
		if _open_edge(screen):
			_reject_open_loop()
			return
		if hover.is_empty(): return
		if _curved_face():
			var board := ctx.model.board_name(hover.body)
			reset()
			ctx.view.clear_preview()
			ctx.ui.show_rejection("Push/Pull moves a flat face or a drawing: that face of %s is curved" % board)
			return
		var profile := ctx.model.profile(hover["rect"])
		if ctx.selection.edit_blocked(hover["body"] if profile.is_empty() else profile.on): return
		forget_last()
		state = hover.duplicate()
		state["line_profile"] = profile.get("kind") == "line"
		if state.has("region"):
			state["drawing_lines"] = _hover_cache.lines
			state["drawing_owner"] = _hover_cache.on
			state["region_sample"] = _hover_cache.hover.anchor
		if profile.get("on", "") != "" and not _curved_drawing():
			state["beyond_edge"] = Profiles.outside_face(ctx.model.triangles(profile.on), state.n, state.get("region", {}), profile)
		state["active"] = true
		state["dist"] = 0.0
		state["lock"] = -1
		state["lock_mode"] = "free"
		state["depths"] = depths_behind(state)
		state["hole"] = _hole_depth()
		_hover_cache = {}
		press_started(screen)
		ctx.ui.refresh_tip(screen)
	else:
		_finish_push()


func release(screen: Vector2) -> void:
	if _way(): return
	# a press-and-drag ends here; a click goes on until the next click (I43)
	if press_released().get("drag", false) and state.get("active", false):
		_push_drag(screen)
		_finish_push()


func double_click(screen: Vector2) -> void:
	if _way(): _way().double_click(screen)


func enter_pressed() -> void:
	if _way(): _way().enter_pressed()


func typed(txt: String) -> void:
	if _way():
		_way().typed(txt)
		return
	if not state.get("active", false):
		amend_last(txt)
		return
	var share := Units.parse_share(txt)
	if not share.is_empty(): _typed_share(share)
	else: commit_push(_typed_way(float(txt), float(state.get("dist", 0.0))))


func amend_last(txt: String) -> void:
	"""A value typed right after a pull: ÷N (`_amend_share`) or a distance (`_amend_pull`), each redoing the pull from
	the state it was made in (`last_action.before`)."""
	var share := Units.parse_share(txt)
	if not share.is_empty(): _amend_share(share)
	elif txt.is_valid_float(): _amend_pull(float(txt))


static func _typed_way(typed: float, went: float) -> float:
	"""I02, H654: a bare typed distance goes the way the pull is going (`went`): into the face (or below a drawing's
	plane) when that is negative, else out of it, also before the pointer has moved. Minus still means a cut during
	a pull, whichever way the pointer went."""
	return typed if typed < 0.0 or went >= 0.0 else -typed


static func _amend_way(typed: float, went: float) -> float:
	"""H934 (202631): retyping right after a pull follows what was just done (`went`), and a minus goes back the
	other way, matching Rotate (I170)."""
	return -typed if went < 0.0 else typed


func accepts_idle(ch: String, typed: String) -> bool:
	"""H619: /2 (÷2) typed with nothing active is for the pull just finished (`_amend_share`), as SketchUp lets you
	retype a finished Push/Pull: the box takes the / and what follows it, and says why when there is nothing to share.
	H631 (T402): a number, with its units, typed the same way redoes that pull at the new distance (`_amend_pull`)."""
	if _way(): return false
	if typed == "" and ch in "/÷" or typed.begins_with("/") or typed.begins_with("÷"): return true
	return super.accepts_idle(ch, typed)


func _share_problem(share: Dictionary) -> String:
	"""Why ÷N can't take the end `state` points at a share of the way to a face, or "" when it can (T345)."""
	if share.has("error"): return share.error
	if not state.has("edge_fit") or state.get("curved", false):
		if state.get("curved", false): return "A share needs a flat face square to the pull: %s's face here is curved" % state.edge_label
		if state.get("unlinked", "") != "": return "A share needs a flat face square to the pull: " + state.unlinked
		return "Point at another board's face first, then type /2 to go halfway there"
	var profile := ctx.model.profile(state.get("rect", ""))
	var on: String = str(profile.get("on", state.get("body", ""))) if not profile.is_empty() else str(state.get("body", ""))
	if ctx.selection.outside_push_scope(on):
		return "A share of the way works on a board itself, not from outside its row or component yet"
	return ""


func _typed_share(share: Dictionary, reuse_oid := "") -> void:
	"""T345: ÷N while the end is on another board's face goes 1/N of the way there and stays linked to that face
	(the worker keeps `to_face.factor`; Properties shows it as a cell). A shape drawn on a board pulled off it or cut
	into it, and (H619) a whole board's end, link this way: a whole end becomes a tied pull, not a fit."""
	if not state.get("active", false): return
	var problem := _share_problem(share)
	if problem != "":
		ctx.ui.show_rejection(problem)
		return
	var divisor: float = share.divisor
	commit_push(float(state.edge_dist) / divisor, state.edge_fit, false, 1.0 / divisor, reuse_oid)


func _amend_share(share: Dictionary) -> void:
	"""H619: ÷N right after a pull finished on another board's face redoes that pull at that share, still linked, in
	its history step (Move's `amend_last`). A whole board's end fitted there becomes a tied pull: an action keeps
	its kind under its ID (the worker's IdRegistry), so the fit is taken out and the pull added in its place. Whatever
	stops it is said on screen, never nothing (G10)."""
	var id: String = last_action.get("id", "")
	if id == "" or ctx.document.op(id).is_empty():
		ctx.ui.show_rejection("Type /2 while pointing at another board's face, or right after a pull to one")
		return
	state = last_action.before.duplicate(true)
	var problem := _share_problem(share)
	var new_kind: bool = problem == "" and _changes_kind(ctx.document.op(id), float(state.edge_dist) / float(share.divisor))
	if problem == "" and not ctx.document.is_last(id):
		problem = "Only the last action can take a share: point at the face and type /2 as you pull"
	if problem == "" and not new_kind and not ctx.document.begin_amend(id):
		problem = "Only the last action can take a share: point at the face and type /2 as you pull"
	if problem != "":
		state = {}
		ctx.ui.show_rejection(problem)
		return
	if new_kind: ctx.document.remove([id])
	_typed_share(share, "" if new_kind else id)


func _amend_pull(d: float) -> void:
	"""H631 (T402): a distance typed right after a pull finished redoes that pull at that distance, in its history step,
	as ÷N does (`_amend_share`), and the way that pull went (H654: a pull down retyped as 2 stays down; minus is a cut
	either way). The typed number is the tool's own, so a tape-linked pull becomes a plain one, and a fitted end becomes
	a pull. Nothing to retype (after Undo, say) changes nothing."""
	var id: String = last_action.get("id", "")
	if id == "" or ctx.document.op(id).is_empty(): return
	if not ctx.document.is_last(id):
		ctx.ui.show_rejection("Only the last action takes a new distance: pull again to set one")
		return
	if absf(d) < GEOMETRY_TOLERANCE_MM:
		ctx.ui.show_rejection("A pull needs a distance other than zero")
		return
	state = last_action.before.duplicate(true)
	var last_op := ctx.document.op(id)
	# the way the finished pull went (H654): its own distance, or for a fitted end the way the pointer went
	var went := float(last_op.get("distance", state.get("dist", 0.0)))
	var next_d := _amend_way(d, went)
	var new_kind := _changes_kind(last_op, next_d)
	if not new_kind and not ctx.document.begin_amend(id):
		state = {}
		ctx.ui.show_rejection("Only the last action takes a new distance: pull again to set one")
		return
	if new_kind: ctx.document.remove([id])
	commit_push(next_d, {}, false, 1.0, "" if new_kind else id)


func _changes_kind(op: Dictionary, d: float) -> bool:
	"""Redoing `op` as a pull of `d` makes another kind of action (a fit, or a separate piece where there was a join or a
	cut): an ID keeps its kind (the worker's IdRegistry), so the old action goes and a new one takes its place."""
	return op.type == "fit" or (op.type == "new_board") != _makes_piece(d)


func vcb_value() -> String:
	if _way(): return _way().vcb_value()
	return ctx.ui.format_length(state["dist"]) if state.get("active", false) else ""


func _separate_now() -> bool:
	return (how == "separate") != flip


func _on_board() -> String:
	"""The board whose face, or a drawing on it, is being pulled."""
	if state.get("beyond_edge", false): return ""
	return ctx.model.profile(state.rect).get("on", "") if state.get("rect", "") != "" else state.get("body", "")


func _usable_axes(s: Dictionary = state) -> Array[int]:
	"""Shared axis availability for both input and the left-hand overlay (I174)."""
	var empty: Array[int] = []
	if not s.get("active", false) or _curved_drawing():
		return empty
	var tol: float = GEOMETRY_TOLERANCE_MM if is_finite(GEOMETRY_TOLERANCE_MM) else Geo.AXIS_TANGENT_TOL
	return Geo.push_usable_axes(s.get("n", Vector3.ZERO), tol)


func _axis_locked(s: Dictionary = state) -> bool:
	return s.get("lock_mode", "free") == "axis" and int(s.get("lock", -1)) in [0, 1, 2]


func _travel_dir(s: Dictionary = state) -> Vector3:
	"""Unit travel direction for positive distance (outward from the face): face normal when free,
	or the locked world axis oriented so `dir.dot(s.n) > 0` (I174)."""
	var n: Vector3 = s["n"]
	if not _axis_locked(s):
		return n
	var v := Geo.axis_vector(int(s["lock"]))
	return v if v.dot(n) >= 0.0 else -v


func _pulls_shape(d: float) -> bool:
	"""A pull of `d` is a shape's (a drawing, or a hole's floor on its way out past the hole's face), not a whole face's."""
	var normal_d: float = d * _travel_dir().dot(state.n) if _axis_locked() else d
	return state.get("rect", "") != "" or state.has("region") \
		or (state.get("hole", 0.0) > 0.0 and normal_d > state.hole + GEOMETRY_TOLERANCE_MM)


func _makes_piece(d: float) -> bool:
	"""A pull of `d` makes a board of its own: off no board, with New board (B) on, or as a separate piece (A61)."""
	if not _pulls_shape(d): return false
	if _on_board() == "": return true
	return d > 0.0 and (ctx.ui.new_board() or (_separate_now() and not _curved_drawing()))


func _hole_depth() -> float:
	return _hole_depth_of(state)


func _hole_depth_of(face: Dictionary) -> float:
	"""How far `face` lies down a hole, or 0.0: every edge round it has a wall going up. The hole's face is
	the top of those walls, with any rounding or chamfer at the mouth. A groove open at an end isn't a hole."""
	if face.get("rect", "") != "" or face.has("region") or face.get("body", "") == "": return 0.0
	var tris: PackedVector3Array = face.get("tris", PackedVector3Array())
	if tris.is_empty(): return 0.0
	var n: Vector3 = face.n
	var at: float = n.dot(tris[0])
	var loop := Way._boundary_loop(tris)
	var middle := Way._loop_center(loop)
	var rim := {}
	for i in loop.size(): rim[Geo.edge_key(loop[i], loop[(i + 1) % loop.size()])] = true
	var all := ctx.model.triangles(face.body)
	var walls := []
	var walled := {}
	for i in range(0, all.size(), 3):
		var u0 := n.dot(all[i]) - at
		var u1 := n.dot(all[i + 1]) - at
		var u2 := n.dot(all[i + 2]) - at
		if maxf(u0, maxf(u1, u2)) < GEOMETRY_TOLERANCE_MM or absf(minf(u0, minf(u1, u2))) > GEOMETRY_TOLERANCE_MM: continue
		for k in 3:
			var key := Geo.edge_key(all[i + k], all[i + (k + 1) % 3])
			if rim.has(key):
				walled[key] = true
				walls.append(i)
	if rim.is_empty() or walled.size() < rim.size(): return 0.0
	# climb from the walls over what faces the hole, until a face square to the pull
	var by_edge := {}
	var turn := signf((tris[1] - tris[0]).cross(tris[2] - tris[0]).dot(n))   # the mesh's winding
	for i in range(0, all.size(), 3):
		var out := (all[i + 1] - all[i]).cross(all[i + 2] - all[i]).normalized() * turn
		var level := n * out.dot(n)
		if level.length() > 0.999 or (out - level).dot(middle - all[i]) <= 0.0: continue
		for k in 3: by_edge.get_or_add(Geo.edge_key(all[i + k], all[i + (k + 1) % 3]), []).append(i)
	var seen := {}
	var top := 0.0
	while not walls.is_empty():
		var i: int = walls.pop_back()
		if seen.has(i): continue
		seen[i] = true
		for k in 3:
			top = maxf(top, n.dot(all[i + k]) - at)
			walls.append_array(by_edge.get(Geo.edge_key(all[i + k], all[i + (k + 1) % 3]), []))
	return clean_pointer_distance(top)


func _new_board_on() -> bool:
	return ctx != null and ctx.ui.new_board()


func _active_target() -> Dictionary:
	return state if state.get("active", false) else hover


func _whole_face_joins(target: Dictionary) -> bool:
	"""A whole face that can only grow or shrink its own board (plain face, groove floor, rabbet floor), never a drawing
	or a hole's floor (A61, H863, H928)."""
	if target.is_empty(): return false
	if target.get("rect", "") != "" or target.has("region"): return false
	if target.get("body", "") == "" or target.get("curved_face", false): return false
	return float(target.get("hole", 0.0)) <= 0.0


func _plain_pull() -> bool:
	return _way() == null


func face_icon() -> String:
	if not _plain_pull(): return ""
	return "push" if _separate_now() else "push_join"


func mode_badge() -> String:
	if not _plain_pull() or not flip or _whole_face_joins(_active_target()) or _new_board_on(): return ""   # only a ⌥ flip that applies differs from the pick
	return "separate" if _separate_now() else "joined"


func variant() -> String:
	return how


func set_variant(id: String) -> void:
	var was := _way()
	how = id
	flip = false
	if _way() != was:         # Separate and Join are one pull, which goes on
		reset()
		ctx.view.clear_preview()
		ctx.view.hide_marker()
	state.erase("_preview_key")
	if state.get("active", false) and _pulling_off_face(): _preview_push(state.dist)
	ctx.ui.refresh_tip(ctx.pick.cursor())


func toolbar_hint() -> String:
	if _way(): return _way().toolbar_hint()
	if _whole_face_joins(_active_target()):
		return "Whole face: grows this board (always joins)"
	var filling: bool = state.get("active", false) and float(state.get("hole", 0.0)) > 0.0 \
		and float(state.get("dist", 0.0)) > 0.0 and not _pulls_shape(state.dist)
	if _new_board_on():
		if filling: return "Fills the hole; past it: New board (B)    B = off"
		return "Pull off a face: New board (B)    B = off"
	var apart := _separate_now()
	if filling:
		return Computer.words("Fills the hole; past it: %s    {alt_sign} = %s") % [PULL_MODES[1 if apart else 0], PULL_MODES[0 if apart else 1].to_lower()]
	return Computer.words("Pull off a face: %s    {alt_sign} before or while pulling out = %s") % [PULL_MODES[1 if apart else 0], PULL_MODES[0 if apart else 1].to_lower()]


func tip() -> String:
	if _way(): return _way().tip()
	if state.has("edge_fit"):
		var lbl: String = state.edge_label
		var conform := bool(state.get("conform", false))
		var pull: String = " · " + _pull_words() if _pulling_off_face() else ""
		if state.get("far_face", false):
			return "%s · Tab %s%s" % [("Conform to %s far face" if conform else "Keep shape (%s)") % lbl, "Keep shape" if conform else "Conform", pull]
		var share := "" if state.get("curved", false) else " · /2 halfway"
		var tab := "" if state.get("tie_only", false) else " · Tab " + ("Touch" if conform else "Conform")
		return "%s%s%s%s" % [("Conform to %s" if conform else "Touch %s") % lbl, share, tab, pull]
	var parts: Array[String] = []
	if state.get("active", false) and state.get("snap", "") != "":
		parts.append("to " + state["snap"])
	if state.get("active", false) and state.get("unlinked_end", false):
		parts.append("not linked: " + state.unlinked)
	if _axis_locked():
		parts.append(axis_lock_label(state))
	if _pulling_off_face():
		parts.append(_pull_words())
	if not parts.is_empty():
		return " · ".join(parts)
	if flip and not state.get("active", false):
		return "" if _whole_face_joins(hover) or _new_board_on() else "Next pull: " + _pull_words()
	return ""


func _pull_words() -> String:
	var filling: bool = state.get("active", false) and not _pulls_shape(state.dist)
	return ("Fills the hole, past it: " if filling else "") + PULL_MODES[1 if _separate_now() else 0] \
		+ Computer.words(" · {alt_sign} ") + PULL_MODES[0 if _separate_now() else 1].to_lower()


func _pulling_off_face() -> bool:
	"""A shape drawn on a board's face, or a hole's floor, being pulled out of it, with New board (B) off (A61)."""
	if not state.get("active", false) or state.get("dist", 0.0) <= 0 or ctx.ui.new_board(): return false
	if state.get("rect", "") != "": return ctx.model.profile(state.rect).get("on", "") != "" and not _curved_drawing()
	if state.get("hole", 0.0) > 0.0: return true
	return state.has("region") and state.get("body", "") != "" and not _curved_drawing()


func _curved_face() -> bool:
	"""The hovered face of a board (no drawing on it) is one of FreeCAD's curved faces (H848): its facets don't all face
	one way. A draft's faces are its flat facets, so FreeCAD says so for those."""
	if hover.get("rect", "") != "" or hover.has("region") or hover.get("body", "") == "": return false
	var tris := ctx.model.face_triangles({"body": hover.body, "normal": hover.n, "point": hover.anchor})
	var n := Vector3.ZERO
	for i in range(0, tris.size(), 3):
		var t := (tris[i + 1] - tris[i]).cross(tris[i + 2] - tris[i])
		if t.length() < 1e-9: continue
		if n == Vector3.ZERO: n = t.normalized()
		elif t.normalized().dot(n) < 0.9999: return true
	return false


func _curved_drawing() -> bool:
	"""The drawing being pulled lies on the plane touching a curved face (H806)."""
	if state.has("region"): return ctx.model.touches_curve(state.get("body", ""), state.region.outline, state.n)
	return state.get("rect", "") != "" and ctx.model.on_curve(state.rect)


func depths_behind(pulled: Dictionary, travel := Vector3.ZERO) -> Array:
	"""How far behind the pushed face each face of the same board lies (the back face, a pocket's floor), as
	negative push distances, deepest last. Measured straight through the board along `travel` (default: face normal)."""
	if pulled.get("beyond_edge", false): return []
	var bid: String = pulled["body"] if pulled.get("rect", "") == "" else ctx.model.profile(pulled["rect"]).on
	var tris: PackedVector3Array = ctx.model.triangles(bid)
	var dir: Vector3 = travel.normalized() if travel.length_squared() > 0.5 else pulled["n"]
	var from: Vector3 = pulled["anchor"] - dir * 0.01
	var found := {}
	for i in range(0, tris.size(), 3):
		var hit = Geometry3D.ray_intersects_triangle(from, -dir, tris[i], tris[i + 1], tris[i + 2])
		if hit == null: continue
		var t: float = clean_pointer_distance((hit - pulled["anchor"]).dot(-dir))
		if t >= GEOMETRY_TOLERANCE_MM: found[-t] = true
	var out := found.keys()
	out.sort()
	out.reverse()            # nearest first: -6 (a pocket floor), then -18 (the back face)
	return out


func _snap_to_face_behind(screen: Vector2) -> void:
	"""Pushing in: within a few pixels of a face behind (the back face for a through-hole), go exactly there.
	Only nearer to it than to the start or the next face along (I45): on a thin board the snap doesn't swallow
	the whole thickness, so the first part of a push in follows the cursor."""
	var depths: Array = state.get("depths", [])
	if depths.is_empty() or state["dist"] >= 0.0: return
	var dir := _travel_dir()
	var screen_at := func(d: float) -> Vector2: return ctx.pick.project(state["anchor"] + dir * d).screen
	var here: Vector2 = screen_at.call(state["dist"])
	var stops := [0.0] + depths                  # the start, then the faces behind, nearest first
	for k in depths.size():
		var c: float = depths[k]
		var at: Vector3 = state["anchor"] + dir * c
		var p: Vector2 = screen_at.call(c)
		var radius := ctx.pick.snap_radius()
		radius = minf(radius, 0.5 * p.distance_to(screen_at.call(stops[k])))
		if k + 1 < depths.size(): radius = minf(radius, 0.5 * p.distance_to(screen_at.call(depths[k + 1])))
		if p.distance_to(here) < radius:
			state["dist"] = c
			state["snap"] = "back face" if k == depths.size() - 1 else "face behind"
			ctx.view.marker({"hit": true, "point": at, "snap": state["snap"]})
			return


func _loop_hit(screen: Vector2, hit: Dictionary) -> Dictionary:
	# A closed loop beyond the board has no solid face for the usual pick to hit.
	var loops := ctx.model.outward_loops()
	if loops.is_empty() or hit.get("rect", "") != "": return hit
	var ray := ctx.pick.ray(screen)
	var nearest: float = INF if hit.get("body", "") == "" else ray.origin.distance_to(hit.point)
	for loop in loops:
		if ctx.selection.is_hidden(loop.body): continue
		var pt = Plane(loop.normal, loop.tris[0]).intersects_ray(ray.origin, ray.direction)
		if pt == null or ray.origin.distance_to(pt) >= nearest or not _point_in_tris(pt, loop.tris): continue
		nearest = ray.origin.distance_to(pt)
		hit = {"hit": true, "body": loop.body, "normal": loop.normal, "point": pt, "rect": "", "beyond_edge": true}
	return hit


func hover_face(screen: Vector2) -> void:
	var p := _loop_hit(screen, ctx.pick.hit(screen))
	ctx.view.hide_marker()
	if not p.get("hit", false):
		hover = {}
		_hover_cache = {}
		ctx.view.clear_preview()
		return
	var n: Vector3 = p["normal"]
	var pt: Vector3 = p["point"]
	var on: String = p["body"]
	var source_tris := PackedVector3Array()
	if p["rect"] != "":
		var profile := ctx.model.profile(p["rect"])
		source_tris = profile.get("tris", PackedVector3Array())
		on = profile.get("on", "")
	elif p["body"] != "":
		source_tris = ctx.model.triangles(p["body"])
	var lines := ctx.model.lines_on(on, n, pt)
	var key := [p["body"], p["rect"], Vector3i(roundi(n.x * 1000.0), roundi(n.y * 1000.0), roundi(n.z * 1000.0)), roundi(pt.dot(n) * 1000.0)]
	if not _hover_cache.is_empty() and _hover_cache["key"] == key and _hover_cache["on"] == on \
			and _hover_cache["source_tris"] == source_tris and _hover_cache["lines"] == lines \
			and _point_in_tris(pt, _hover_cache["hover"]["tris"]):
		hover = _hover_cache["hover"].duplicate()
		hover["n"] = n
		hover["anchor"] = pt
		return
	hover = {}
	_hover_cache = {}
	ctx.view.clear_preview()
	var tris := PackedVector3Array()
	if p["rect"] != "":
		tris = source_tris
	elif p["body"] != "" and not p.has("beyond_edge"):
		tris = coplanar_region(p["body"], n, pt)
	var region: Dictionary = ctx.model.drawn_region(tris, on, n, pt)
	if not region.is_empty(): tris = region.tris
	if tris.is_empty(): return
	_hover_recomputes += 1
	hover = {"rect": p["rect"], "body": p["body"], "n": n, "anchor": pt, "tris": tris}
	if not region.is_empty(): hover["region"] = region
	if p.has("beyond_edge"): hover["beyond_edge"] = true
	if hover.rect == "" and not hover.has("region") and hover.body != "":
		hover["curved_face"] = _curved_face()
		if not hover["curved_face"]: hover["hole"] = _hole_depth_of(hover)
	_hover_cache = {"key": key, "on": on, "source_tris": source_tris, "lines": lines, "hover": hover.duplicate()}
	ctx.view.preview(tris, "hover")


func _open_edge(screen: Vector2) -> bool:
	if hover.has("beyond_edge"): return false
	var hit := ctx.pick.drawing_hit(screen, {})
	if hit.is_empty(): return false
	var drawing := ctx.model.drawing(hit.body)
	var point: Vector3 = hit.point
	var normal: Vector3 = hit.normal
	var owner: String = drawing.on
	if owner == "" and hover.get("body", "") != "" and absf(hover.n.dot(normal)) > 0.9999 \
			and absf((point - hover.anchor).dot(hover.n)) <= Regions.EPS:
		owner = hover.body
		normal = hover.n
	var source := PackedVector3Array()
	var profile := ctx.model.profile(hover.get("rect", ""))
	if not profile.is_empty() and (profile.on == owner or drawing.on == "") and absf(profile.n.dot(normal)) > 0.9999 \
			and absf((point - profile.pts[0]).dot(normal)) <= Regions.EPS:
		source = profile.tris
		owner = profile.on
	elif owner != "":
		source = coplanar_region(owner, normal, point)
	var lines := ctx.model.lines_on(owner, normal, point)
	return Regions.find(source, lines, normal, point, true).is_empty()


func _reject_open_loop() -> void:
	reset()
	ctx.view.clear_preview()
	ctx.view.hide_marker()
	ctx.ui.show_rejection(OPEN_LOOP)


func _changed_drawn_region(profile: Dictionary) -> bool:
	if not state.has("drawing_lines"): return false
	var normal: Vector3 = state.n
	var point: Vector3 = state.region_sample
	var owner: String = state.drawing_owner
	var lines := ctx.model.lines_on(owner, normal, point)
	if lines == state.drawing_lines: return false
	var source: PackedVector3Array = profile.get("tris", PackedVector3Array())
	if state.rect == "" and owner != "" and not state.get("beyond_edge", false):
		source = coplanar_region(owner, normal, point)
	var current := ctx.model.drawn_region(source, owner, normal, point)
	if current.is_empty() or current.outline != state.region.outline or current.holes != state.region.holes:
		return true
	state.region = current
	return false


static func _point_in_tris(p: Vector3, tris: PackedVector3Array) -> bool:
	for i in range(0, tris.size(), 3):
		if point_in_tri(p, tris[i], tris[i + 1], tris[i + 2]):
			return true
	return false


func coplanar_region(bid: String, n: Vector3, p: Vector3) -> PackedVector3Array:
	var all: PackedVector3Array = ctx.model.triangles(bid)
	var snapped := snap_to_face_plane(all, n, p)
	var cand := []
	for i in range(0, all.size(), 3):
		var a := all[i]; var b := all[i + 1]; var c := all[i + 2]
		var tn := (b - a).cross(c - a).normalized()
		if absf(tn.dot(n)) > 0.999 and absf((a - snapped).dot(n)) < GEOMETRY_TOLERANCE_MM:
			cand.append([a, b, c])
	if cand.is_empty(): return PackedVector3Array()
	# flood fill from the triangle under the point, across shared edges
	var start := 0
	for i in cand.size():
		if point_in_tri(p, cand[i][0], cand[i][1], cand[i][2]): start = i; break
	var by_edge := {}
	for i in cand.size():
		for e in [[0, 1], [1, 2], [2, 0]]:
			var k := Geo.edge_key(cand[i][e[0]], cand[i][e[1]])
			if not by_edge.has(k): by_edge[k] = []
			by_edge[k].append(i)
	var seen := {start: true}
	var stack := [start]
	while not stack.is_empty():
		var i: int = stack.pop_back()
		for e in [[0, 1], [1, 2], [2, 0]]:
			for j in by_edge[Geo.edge_key(cand[i][e[0]], cand[i][e[1]])]:
				if not seen.has(j): seen[j] = true; stack.append(j)
	var out := PackedVector3Array()
	for i in seen: out.append_array(PackedVector3Array(cand[i]))
	return out


func _push_drag(screen: Vector2) -> void:
	var ray := ctx.pick.ray(screen)
	var dir := _travel_dir()
	var d: Vector3 = ray.direction
	var w0: Vector3 = state.anchor - ray.origin
	var bb := dir.dot(d); var cc := d.dot(d); var dd := dir.dot(w0); var ee := d.dot(w0)
	var den := dir.dot(dir) * cc - bb * bb
	var parallel := absf(den) < 1e-9
	# An end-on view gives no drag sign. Keep point snaps available in that view.
	var travel := 0.0 if parallel else (bb * ee - cc * dd) / den
	if not parallel:
		state["dist"] = roundf(travel)
	state["snap"] = ""
	# push to a point (Q16): over a corner, midpoint or edge of any board, the face goes to that point's level
	var pt := ctx.pick.point(screen, "", {}, false, {"n": state["n"], "p": state["anchor"]})
	if not pt.is_empty() and _wrong_way_on_self(pt, travel):
		pt = ctx.pick.point(screen, _on_board(), {}, false, {"n": state["n"], "p": state["anchor"]})
	ctx.view.hide_marker()
	if not pt.is_empty():
		var proj: float = (pt["point"] - state["anchor"]).dot(state["n"])
		var denom: float = dir.dot(state["n"])
		state["dist"] = clean_pointer_distance(proj / denom if absf(denom) > 1e-9 else proj)
		state["snap"] = pt["kind"]
		ctx.view.marker({"hit": true, "point": pt["point"], "snap": pt["kind"]})
	elif not parallel:
		_snap_to_face_behind(screen)
	_edge_inference(pt, screen)
	_reveal_targets(pt, screen)
	_preview_push(state["dist"])
	ctx.ui.refresh_measurements()


func _wrong_way_on_self(pt: Dictionary, s: float) -> bool:
	"""H934 (204737): a snap to an edge or midpoint of the board being pulled itself (such as a fillet's far edge
	just behind the face) must not reverse a drag that is going the other way."""
	var own := _on_board()
	if own == "" or pt.get("body", "") != own or absf(s) < GEOMETRY_TOLERANCE_MM: return false
	var pd: float = (pt["point"] - state["anchor"]).dot(state["n"])
	return (s > 0.0 and pd < -GEOMETRY_TOLERANCE_MM) or (s < 0.0 and pd > GEOMETRY_TOLERANCE_MM)


const REVEAL_REACH_MM := 3000.0   # how far ahead of the moving end a face behind other boards is still revealed (T378)


func _reveal_targets(pt: Dictionary, screen: Vector2) -> void:
	"""T378: fade the boards in the way of where this push could end: in front of the moving end, and in front of the
	nearest parallel face under the pointer or straight ahead of the moving end. Push/Pull only says where it works
	and what it keeps (the board it works on, whatever its snap chose); the view finds what's in the way. The snap
	rules don't change: picks pass through a faded board, so a corner or face behind it is found the ordinary way."""
	var dir := _travel_dir()
	var ahead := dir if state["dist"] >= 0.0 else -dir
	var end: Vector3 = state["anchor"] + dir * state["dist"]
	var ray := ctx.pick.ray(screen)
	var lines := PackedVector3Array([ray.origin, ray.origin + ray.direction * REVEAL_REACH_MM * 30.0,
		end, end + ahead * REVEAL_REACH_MM])
	var keep := [state.get("body", "")]
	if state.get("rect", "") != "": keep.append(ctx.model.profile(state.rect).get("on", ""))
	if pt.get("body", "") != "": keep.append(pt.body)
	if state.has("edge_fit"): keep.append(state.edge_fit.get("target_body", ""))
	var points := PackedVector3Array([end])
	if pt.has("point"): points.append(pt.point)  # the snap may be well away from the moving end
	ctx.view.reveal_behind(points, lines, keep, dir)


static func _vec(a: Array) -> Vector3:
	return Vector3(a[0],a[1],a[2])


static func _target_face_plane(target: Dictionary, face: int) -> Dictionary:
	if not target.get("rectangular", true):
		var pfaces: Array = target.get("planar_faces", [])
		if face >= 0 and face < pfaces.size():
			return {"point": _vec(pfaces[face].point), "normal": _vec(pfaces[face].normal)}
		return {}
	var fe = target.get("fitted_end", null)
	if fe is Dictionary and int(fe.get("face", -1)) == face:
		return {"point": _vec(fe.point), "normal": _vec(fe.normal)}
	var i := floori(face / 2.0)
	var axis_n := _vec(target.axes[i])
	var side := face % 2
	return {"point": _vec(target.origin) + axis_n * float(target.sizes[i]) * side, "normal": axis_n if side else -axis_n}


func _curved_hit(tris: PackedVector3Array, p: Vector3, dir: Vector3, far: bool) -> float:
	var best := -INF if far else INF
	for i in range(0, tris.size(), 3):
		var h = Geometry3D.ray_intersects_triangle(p - dir * 0.01, dir, tris[i], tris[i + 1], tris[i + 2])
		if h != null and (h - p).dot(dir) > 0.001:
			best = maxf(best, (h - p).dot(dir)) if far else minf(best, (h - p).dot(dir))
	return best


func _curved_depths(tris: PackedVector3Array, push: Vector3) -> Dictionary:
	"""The nearest and farthest a curved face lies ahead of what's pulled. The pointer doesn't change them, so they're
	worked out once a pull: every motion again took 0.4 s on a turned board and froze the app (William, H870)."""
	var key := [tris, state.anchor, state.tris, push]
	if state.get("depth_memo", {}).get("key") != key:
		var samples := {state.anchor: true}
		for v in state.tris: samples[v] = true
		var near := INF; var far := -INF
		var ahead := _in_line(tris, PackedVector3Array(samples.keys()), push)
		for v in samples:
			near = minf(near, _curved_hit(ahead, v, push, false))
			far = maxf(far, _curved_hit(ahead, v, push, true))
		state["depth_memo"] = {"key": key, "near": near, "far": far}
	return state.depth_memo


static func _in_line(tris: PackedVector3Array, points: PackedVector3Array, dir: Vector3) -> PackedVector3Array:
	"""The triangles a line along `dir` from any of `points` could meet: those overlapping their box seen end on."""
	var u := dir.cross(Vector3.UP if absf(dir.dot(Vector3.UP)) < 0.9 else Vector3.RIGHT).normalized()
	var v := dir.cross(u).normalized()
	var box := Rect2(Vector2(points[0].dot(u), points[0].dot(v)), Vector2.ZERO)
	for p in points: box = box.expand(Vector2(p.dot(u), p.dot(v)))
	box = box.grow(0.01)
	var out := PackedVector3Array()
	for i in range(0, tris.size(), 3):
		var a := Vector2(tris[i].dot(u), tris[i].dot(v))
		var seen := Rect2(a, Vector2.ZERO).expand(Vector2(tris[i + 1].dot(u), tris[i + 1].dot(v))) \
				.expand(Vector2(tris[i + 2].dot(u), tris[i + 2].dot(v)))
		if box.intersects(seen, true): out.append_array([tris[i], tris[i + 1], tris[i + 2]])
	return out


func _clear_edge_inference() -> void:
	for k in ["edge_fit", "tie_only", "unlinked", "unlinked_end", "edge_body", "edge_label", "edge_face_idx", "edge_target_tris"]:
		state.erase(k)
	ctx.view.clear_face_highlight()


func _edge_inference(pt: Dictionary, screen: Vector2) -> void:
	"""The other board's face a push meets (I117, I40). The mouse picks target, face and depth; Tab toggles Touch /
	Conform (or Keep shape / Conform to far face). A whole stock face becomes a `fit`; a drawn shape on a board
	stays tied to a parallel flat face (`to_face`) or fits as a separate piece (`new_board.fit`)."""
	var prev_body: String = state.get("edge_body", "")
	var raw_dist: float = state.get("dist", 0.0)
	var keep_conform := bool(state.get("conform", false))
	_clear_edge_inference()
	if _axis_locked():
		state.erase("conform")
		return
	var body: String = pt.get("body", "")
	if pt.get("kind", "") not in ["on edge", "midpoint", "endpoint"]:
		var hit := ctx.pick.hit(screen)
		if hit.get("body", "") != "": state["last_hover"] = hit
		if not pt.is_empty() or hit.get("body", "") == "": return
		body = hit.body
		pt = hit
	var target := ctx.model.stock_frame(body)
	if body == state.body or target.is_empty(): return
	var source_size := 0.0
	var on_board := ""
	if state.has("region") or state.get("hole", 0.0) > 0.0:
		on_board = _on_board()
		if on_board == "": return
	elif state.rect != "":
		var profile := ctx.model.profile(state.rect)
		if profile.get("kind", "rect") not in ["rect", "circle", "polygon"]: return
		if not (ctx.ui.new_board() and state.dist > 0): on_board = _on_board()
	else:
		var src := ctx.model.stock_frame(state.body)
		if src.is_empty() or not src.has("axes"): return
		if src.get("extrusion", "") != "" and target.get("extrusion", "") == src.extrusion: return
		if src.fitted:
			var end: Dictionary = src.get("fitted_end", {})
			if end.is_empty() or absf(_vec(end.normal).dot(state.n)) > 0.9999: return
			on_board = state.body
		else:
			for i in ([0, 1, 2] if src.get("rectangular", true) else [2]):
				if absf(_vec(src.axes[i]).dot(state.n)) > 0.9999: source_size = src.sizes[i]
			if source_size <= 0: return
	if body == on_board: return
	var edge_point: Vector3 = pt.get("edge_point", pt.point)
	var push: Vector3 = -state.n if (state.rect != "" or on_board != "") and state.dist < 0 else state.n
	var last: Dictionary = state.get("last_hover", {})
	var best := {}
	# the pointer on a face that runs along the pull (a board's top): the pull stops at the side it reaches first
	var along: bool = pt.has("normal") and absf(pt.normal.dot(push)) < 0.001
	var first: float = _curved_depths(ctx.model.triangles(body), push).near if along else INF
	var face_count: int = 6 if target.get("rectangular", true) else target.get("planar_faces", []).size()
	for face in face_count:
		var plane := _target_face_plane(target, face)
		if plane.is_empty(): continue
		var denom: float = plane.normal.dot(push)
		if absf(denom) < 0.00001 or (on_board != "" and absf(denom) < 0.9999): continue
		if along:
			if denom > 0.0: continue
		elif pt.has("normal"):
			if plane.normal.dot(pt.normal) < 0.999: continue
		elif absf(plane.normal.dot(edge_point - plane.point)) > 0.002: continue
		var depth := INF; var far := -INF
		for corner in state.tris:
			var cd: float = plane.normal.dot(plane.point - corner) / denom
			depth = minf(depth, cd); far = maxf(far, cd)
		if along and absf(depth - first) > 0.05: continue
		if depth + source_size <= 0.001 or absf(depth) < GEOMETRY_TOLERANCE_MM: continue
		var score := snappedf(absf(denom), 0.001)
		var hovered: bool = last.get("body", "") == body and plane.normal.dot(last.normal) > 0.999
		if best.is_empty() or score > best.score or (score == best.score and ((hovered and not best.hovered) or (hovered == best.hovered and face < best.face))):
			best = {"face": face, "distance": depth * push.dot(state.n), "far": far * push.dot(state.n), "normal": plane.normal, "plane_point": plane.point, "score": score, "hovered": hovered}
	state["conform"] = keep_conform if prev_body == body else false
	state["raw_dist"] = raw_dist
	if best.is_empty():
		var target_tris := ctx.model.triangles(body)
		if (pt.has("normal") or not target.get("rectangular", true)) and not target_tris.is_empty():
			var depths := _curved_depths(target_tris, push)
			var d_near: float = depths.near; var d_far: float = depths.far
			if d_near < INF and d_near + source_size > 0.001:
				var pd := push.dot(state.n)
				best = {"face": -1, "distance": d_near * pd, "far": (d_far if d_far > -INF else d_near) * pd, "normal": -push if along else pt.get("normal", -push), "plane_point": pt.point, "curved": true}
				state["edge_target_tris"] = target_tris
		if best.is_empty():
			state["unlinked"] = ("%s's face here is curved" if pt.has("normal") else
				"%s's faces at that point aren't flat and square to this pull") % target.label
			state["unlinked_end"] = not pt.has("normal")
			return
	elif on_board != "": state["tie_only"] = true
	var through: bool = best.normal.dot(push) > 0.0 and on_board == "" and _curved_hit(ctx.model.triangles(body), state.anchor, push, false) < absf(best.far) - 0.5
	state.merge({"edge_body": body, "edge_label": target.label, "edge_face_idx": best.face, "edge_dist": best.distance, "edge_far": best.far, "edge_plane_point": best.plane_point, "edge_normal": best.normal, "curved": best.get("curved", false), "far_face": through}, true)
	_apply_edge_mode()
	if not state.curved: ctx.view.face_highlight(coplanar_region(body, best.normal, best.plane_point if along else edge_point))


func _apply_edge_mode() -> void:
	var conform := bool(state.get("conform", false))
	var far_face := bool(state.get("far_face", false))
	var mode := 0 if state.get("tie_only", false) else (1 if conform else (2 if far_face else 0))
	if far_face and not conform:
		state["dist"] = float(state.get("raw_dist", state.edge_far) if state.get("curved", false) else state.edge_far)
	else:
		state["dist"] = float(state.edge_far if far_face else state.edge_dist)
	state["edge_fit"] = {
		"target_body": state.edge_body,
		"face": Geo.face_ref("", state.edge_normal, state.edge_plane_point),
		"fit_mode": 0 if (state.get("curved", false) and far_face and not conform) else mode,
	}


func key(e: InputEventKey) -> bool:
	"""Push/Pull (I117, A61, I174): ⌥ Option switches Join / Separate piece; Tab toggles Touch / Conform
	(or Keep shape / Conform to far face); arrows lock/switch/release a usable world axis on angled faces."""
	if _way(): return _way().key(e)
	if e.keycode == KEY_ALT:
		var pulling := _pulling_off_face()
		if state.get("active", false) and not pulling: return false
		if not state.get("active", false) and (_whole_face_joins(hover) or _new_board_on()): return false
		flip = not flip
		if pulling:
			state.erase("_preview_key")
			_preview_push(state.dist)
		ctx.ui.refresh_tip(ctx.pick.cursor())
		return true
	if e.keycode == KEY_TAB and state.has("edge_fit") and not state.get("tie_only", false):
		state["conform"] = not state.get("conform", false)
		_apply_edge_mode()
		state.erase("_preview_key")
		_preview_push(state.dist)
		ctx.ui.refresh_measurements()
		ctx.ui.refresh_tip(ctx.pick.cursor())
		return true
	if state.get("active", false) and ARROW_AXES.has(e.keycode) \
			and not e.ctrl_pressed and not e.meta_pressed and not e.alt_pressed:
		var ax: int = ARROW_AXES[e.keycode]
		var usable := _usable_axes()
		if usable.is_empty():
			return false
		if not (ax in usable):
			var names: Array[String] = []
			for u in usable:
				names.append(AXIS_LOCK_AXES[u])
			ctx.ui.show_status("%s runs along this face. Try %s." % [AXIS_LOCK_AXES[ax].capitalize(), " or ".join(names)])
			return true
		if _axis_locked() and int(state.get("lock", -1)) == ax:
			state["lock"] = -1
			state["lock_mode"] = "free"
			ctx.view.clear_guides()
		else:
			state["lock"] = ax
			state["lock_mode"] = "axis"
			_clear_edge_inference()
			state.erase("conform")
			axis_lock_guides(state.anchor, state)
		state["depths"] = depths_behind(state, _travel_dir())
		state.erase("_preview_key")
		_push_drag(ctx.pick.cursor())
		if not state.has("_preview_key"):
			_preview_push(state["dist"])
			ctx.ui.refresh_measurements()
		ctx.ui.refresh_tip(ctx.pick.cursor())
		return true
	return false


func _push_shape(d: float, edge_fit = null) -> PackedVector3Array:
	var pr := _push_prism(d, edge_fit)
	pr.append_array(_push_extras(d, edge_fit))
	return pr


func _push_prism(d: float, edge_fit = null) -> PackedVector3Array:
	"""What the push makes: a prism of d, or, conformed to a flat/curved surface (I117), each point run to it."""
	var ef: Dictionary = state.get("edge_fit", {}) if edge_fit == null else edge_fit
	if not _axis_locked() and ef.get("fit_mode", 0) == 1:
		var push: Vector3 = -state.n if d < 0.0 else state.n
		if state.get("curved", false):
			var tris: PackedVector3Array = state.edge_target_tris
			var far := bool(state.get("far_face", false))
			return Geo.prism_by(state["tris"], func(p: Vector3) -> Vector3:
				var h := _curved_hit(tris, p, push, far)
				return push * (absf(d) if is_inf(h) else h))
		var pp: Vector3 = state.edge_plane_point; var pn: Vector3 = state.edge_normal
		var denom := pn.dot(push)
		return Geo.prism_by(state["tris"], func(p: Vector3) -> Vector3: return push * (pn.dot(pp - p) / denom))
	return Geo.prism(state["tris"], _travel_dir(), d)


func _push_extras(d: float, edge_fit = null) -> PackedVector3Array:
	var ef: Dictionary = state.get("edge_fit", {}) if edge_fit == null else edge_fit
	if not _axis_locked() and d > 0.0 and state.get("rect", "") == "" and not state.has("region") and not _makes_piece(d) \
			and ef.is_empty():
		return _fillet_follow_tris(d)
	return PackedVector3Array()


func _fillet_follow_tris(d: float) -> PackedVector3Array:
	"""Draft rounding/chamfer strips that follow a pushed face outward on a filleted board (H394, G01)."""
	var out := PackedVector3Array()
	var bid: String = state.get("body", "")
	if bid == "": return out
	var fillets := ctx.model.fillets(bid)
	if fillets.is_empty(): return out
	var n: Vector3 = state["n"]
	var anchor: Vector3 = state["anchor"]
	var delta: Vector3 = n * d
	for fe in fillets:
		var faces: Array = fe.get("faces", [])
		if faces.size() != 2: continue
		var a := _vec(fe.a); var b := _vec(fe.b)
		var along := b - a
		if along.length() < 0.01: continue
		var da := (a - anchor).dot(n)
		var db := (b - anchor).dot(n)
		var seg_a: Vector3
		var seg_b: Vector3
		if absf(da) < 0.05 and absf(db) < 0.05:
			# Edge lies on the pushed face: its rounding moves with the face.
			seg_a = a + delta; seg_b = b + delta
		elif absf(along.normalized().dot(n)) > 0.999 and (absf(da) < 0.05 or absf(db) < 0.05):
			# Edge runs into the pushed face: its rounding extends along the push.
			var p_end := a if absf(da) < absf(db) else b
			seg_a = p_end; seg_b = p_end + delta
		else:
			continue
		var n0 := _vec(faces[0].normal).normalized(); var i0 := _vec(faces[0].into).normalized()
		var n1 := _vec(faces[1].normal).normalized(); var i1 := _vec(faces[1].into).normalized()
		var turn := acos(clampf(n0.dot(n1), -1.0, 1.0))
		if turn < 0.01 or turn > PI - 0.01: continue
		var alpha := PI - turn
		var ring_a := PackedVector3Array(); var ring_b := PackedVector3Array()
		if String(fe.get("kind", "fillet")) == "fillet":
			var r := float(fe.get("radius", 0.0))
			if r <= 0.0: continue
			var setback := r / maxf(tan(0.5 * alpha), 0.05)
			var off_c := i0 * setback - n0 * r
			var v0 := n0 * r; var v1 := n1 * r
			for k in 7:
				var t := float(k) / 6.0
				var rad := v0.lerp(v1, t)
				if rad.length() < 1e-6: continue
				var off := off_c + rad.normalized() * r
				ring_a.append(seg_a + off); ring_b.append(seg_b + off)
		else:
			var s0 := float(fe.get("size", 0.0))
			if s0 <= 0.0: continue
			var ckind := String(fe.get("chamfer_kind", "equal"))
			var s1 := s0
			if ckind == "distances": s1 = float(fe.get("size2", s0))
			elif ckind == "angle":
				var ang := deg_to_rad(float(fe.get("size2", 45.0)))
				s1 = s0 * sin(ang) / maxf(sin(alpha + ang), 0.05)
			if bool(fe.get("flip", false)):
				var tmp := s0; s0 = s1; s1 = tmp
			ring_a.append(seg_a + i0 * s0); ring_b.append(seg_b + i0 * s0)
			ring_a.append(seg_a + i1 * s1); ring_b.append(seg_b + i1 * s1)
		var out_n := (n0 + n1).normalized()
		if seg_a == a + delta and ring_a.size() >= 2:
			# The rounding rode the pushed face up, so the side wall under it grows by the push too (H573): the
			# strip's far end moved by delta, and the wall from where it was to where it is must be drawn.
			var far := 0 if n0.dot(n) < n1.dot(n) else ring_a.size() - 1
			var wa := ring_a[far] - delta; var wb := ring_b[far] - delta
			var wall_n := n0 if far == 0 else n1
			if (wb - wa).cross(delta).dot(wall_n) >= 0.0:
				out.append_array([wa, wb, ring_b[far], wa, ring_b[far], ring_a[far]])
			else:
				out.append_array([wa, ring_b[far], wb, wa, ring_a[far], ring_b[far]])
		for k in ring_a.size() - 1:
			var p00 := ring_a[k]; var p01 := ring_b[k]; var p10 := ring_a[k + 1]; var p11 := ring_b[k + 1]
			if (p01 - p00).cross(p10 - p00).dot(out_n) >= 0.0:
				out.append_array([p00, p01, p11, p00, p11, p10])
			else:
				out.append_array([p00, p11, p01, p00, p10, p11])
	return out


func _push_style(d: float) -> String:
	# The cap and outer walls of a cut along a drawing lie exactly on the stock (T389).
	if d >= 0 or state.get("beyond_edge", false): return "draft"
	return "cut_highlight" if state.has("region") else "cut"


func edits_from_outside() -> bool:
	return true


func linked_edit_body() -> String:
	"""Use the pulled board for both the prism and the tip. Inside its row a separate piece is made on every copy too
	(A73); a free board (B) is one board."""
	if not state.get("active", false) or absf(state.dist) < GEOMETRY_TOLERANCE_MM: return ""
	if _pulls_shape(state.dist) and state.dist > 0 and ctx.ui.new_board(): return ""
	var on := _on_board()
	return "" if ctx.selection.outside_push_scope(on) else on


func pulled_body() -> String:
	"""The board a running pull is on, even from outside its row (H690: the tip says it adds to this board only)."""
	if not state.get("active", false) or absf(state.dist) < GEOMETRY_TOLERANCE_MM: return ""
	return _on_board()


func _followers_env() -> Dictionary:
	return {
		"fits": ctx.model.active_fits(),
		"has_body": Callable(ctx.model, "has_body"),
		"triangles": Callable(ctx.model, "triangles"),
		"attached": Callable(ctx.selection, "attached_descendants"),
		"mirror_links": Callable(ctx.selection, "mirror_links"),
	}


func _push_followers(d: float) -> Dictionary:
	var bid := String(state.get("body", ""))
	if bid == "" or _axis_locked() or state.get("rect", "") != "" or state.has("region") or _makes_piece(d): return {}
	var env := _followers_env()
	if ctx.selection.outside_push_scope(bid): env.erase("mirror_links")    # this side of the pair alone
	return Followers.evaluate_push(bid, state.anchor, state.n, d, env)


func _preview_push(d: float) -> void:
	var ef: Dictionary = state.get("edge_fit", {})
	var preview_key := [d, ctx.ui.new_board(), ef.get("target_body", ""), state.get("edge_face_idx", -1), ef.get("fit_mode", 0), state.get("conform", false), state.get("far_face", false), state.get("lock_mode", "free"), int(state.get("lock", -1))]
	if state.get("_preview_key") == preview_key:
		return
	state["_preview_key"] = preview_key
	_preview_rebuilds += 1
	if absf(d) < GEOMETRY_TOLERANCE_MM:
		ctx.view.preview(state.tris, "hover")
		return
	var pr := _push_prism(d)
	var face: int = state.tris.size()
	var marks := Geo.prism_marks(pr.size(), face, 2.0 if d < 0.0 else 1.0)      # of a cut the footprint is all you see
	var rim := Geo.prism_rim(pr, face)
	pr.append_array(_push_extras(d))
	_mark_rest(marks, pr.size(), 1.0)
	var base_pr := pr.duplicate()
	var base_marks := marks.duplicate()
	var lines := Geo.feature_edges(pr)
	var on := linked_edit_body()
	if ef.is_empty() and on != "":
		for sibling in ctx.view.linked_push_geometry(on, base_pr):
			pr.append_array(sibling)
			marks.append_array(base_marks)
			lines.append_array(Geo.feature_edges(sibling))
	var plan := _push_followers(d)
	for bid in plan.get("order", []):
		var act: Dictionary = plan.actions[bid]
		var ft := Followers.deform_tris(ctx.model.triangles(bid), act.vector, act.fits)
		pr.append_array(ft)
		if not act.fits.is_empty(): lines.append_array(Geo.feature_edges(ft))
		else:
			for q in ctx.model.edges(bid): lines.append(q + act.vector)
	_mark_rest(marks, pr.size(), 2.0)                 # boards that move along: whole faces, all of them moving
	ctx.view.pull(pr, marks, _push_style(d), absf(d), lines, rim)


static func _mark_rest(marks: PackedVector2Array, size: int, strength: float) -> void:
	while marks.size() < size: marks.append(Vector2(0, strength))


func _finish_push() -> void:
	var snap: String = state.get("snap", "")
	if not pointer_distance_ok(state["dist"], snap != "" or state.has("edge_fit")): return
	var ef: Dictionary = {} if (state.get("curved", false) and state.get("far_face", false) and not state.get("conform", false)) else state.get("edge_fit", {})
	commit_push(state["dist"], ef, snap == "face behind")


## H620 (T391): T pressed mid-pull measures with the tape (main `begin_pull_tape`); a reading lands here. A typed
## distance ({mm}) is a plain length; two points ({a, b, along?}) make the pull's length a live tape link. The pull
## goes the way the pointer was taking it (out of the face when it hadn't moved).
func keys_now() -> Dictionary:
	if _way(): return _way().keys_now()
	var opt := ("Join" if _separate_now() else "Separate") if (_pulling_off_face() or (not state.get("active", false) and not _whole_face_joins(hover) and not _new_board_on())) else ""
	return {"axes": _usable_axes() if state.get("active", false) else false,
		"tab": "Next fit" if state.has("edge_fit") and not state.get("tie_only", false) else "",
		"again": false, "tape": can_tape(), "option": opt}


func can_tape() -> bool:
	return _plain_pull() and state.get("active", false)


func take_tape(tape: Dictionary) -> void:
	if not can_tape(): return
	var reading: float
	if tape.has("mm"):
		reading = float(tape.mm)
	else:
		var span := _vec(tape.b.point) - _vec(tape.a.point)
		if tape.has("along"): span = _vec(tape.along).normalized() * span.dot(_vec(tape.along).normalized())
		reading = absf(span.length())
	var sign_ := -1.0 if float(state.get("dist", 0.0)) < 0.0 else 1.0
	var linked := {} if tape.has("mm") else tape
	commit_push(reading * sign_, {}, false, 1.0, "", linked)


func _reject_push(msg: String) -> void:
	ctx.ui.show_rejection(msg)
	reset()
	ctx.view.clear_preview()
	ctx.view.hide_marker()


func commit_push(d: float, edge_fit := {}, snapped_to_floor := false, factor := 1.0, reuse_oid := "", tape := {}) -> void:
	"""`factor` below 1: the end goes that share of the way to `edge_fit`'s face and stays linked to it (T345, ÷2).
	`reuse_oid`: the pull being redone at a share (`_amend_share`) keeps its ID and history step."""
	if absf(d) < GEOMETRY_TOLERANCE_MM: return
	var pulled := state.duplicate(true)
	var profile := ctx.model.profile(state["rect"])
	if (state.get("line_profile", false) and profile.is_empty()) or _changed_drawn_region(profile):
		_reject_open_loop()
		return
	if state["rect"] != "" and profile.is_empty():       # FreeCAD refused the drawing meanwhile, and says so itself
		reset()
		ctx.view.clear_preview()
		ctx.view.hide_marker()
		return
	ctx.ui.clear_rejection()
	var op: Dictionary
	var on := ""
	var new_id := ""
	var off_face := false   # a pull off a face: the way it's made starts the next one (I123)
	var locked := _axis_locked()
	var travel := _travel_dir()
	if not locked and not edge_fit.is_empty() and state["rect"] == "" and not state.has("region") and factor == 1.0 and state.get("hole", 0.0) == 0.0 \
			and not state.get("tie_only", false):
		on = state["body"]
		var src := ctx.model.stock_frame(on)
		if src.is_empty() or not src.has("axes"):
			_reject_push("Source has no extrudable stock")
			return
		var axes_to_check: Array = [0, 1, 2] if src.get("rectangular", true) else [2]
		var axis := -1
		for i in axes_to_check:
			if absf(_vec(src.axes[i]).dot(state["n"])) > 0.9999:
				axis = i
				break
		if axis == -1:
			_reject_push("Source face no longer matches the chosen dimension")
			return
		var reverse: bool = _vec(src.axes[axis]).dot(state["n"]) < 0.0
		op = {
			"type": "fit",
			"body": on,
			"target_body": edge_fit["target_body"],
			"axis": axis,
			"face": edge_fit["face"],
			"fit_mode": edge_fit.get("fit_mode", 0),
			"reverse": reverse,
		}
	else:
		var target := {}
		on = _on_board()
		if state.get("beyond_edge", false) and d > 0 and not ctx.ui.new_board() and not _separate_now():
			_reject_push("Join needs some of the drawing on the board’s face. Choose Separate piece.")
			return
		if state["rect"] != "":
			target = {"rect": state["rect"]}
		else:
			target = {"face": Geo.face_ref(state["body"], state["n"], state["anchor"])}
		if state.has("region"):
			var r: Dictionary = state.region
			var array3 := func(v: Vector3) -> Array: return [v.x, v.y, v.z]
			target["region"] = {"outline": Array(r.outline).map(array3),
				"holes": r.holes.map(func(h): return Array(h).map(array3)), "lines": r.lines,
				"normal": array3.call(state.n)}
			if on == "": target.erase("face")
		var profile_pull := _pulls_shape(d)
		var outside := ctx.selection.outside_push_scope(on)
		var free_board := profile_pull and d > 0 and ctx.ui.new_board()
		off_face = profile_pull and on != "" and d > 0 and not free_board and not _curved_drawing()
		var as_separate: bool = off_face and _separate_now()
		if _makes_piece(d):
			new_id = ctx.document.next_id("b")
			op = {"type": "new_board", "target": target, "distance": d, "body": new_id}
			op["ties"] = Ties.op_switches()    # H699 (I125): what it ties to, as the preferences say now
			if outside and as_separate and not ctx.selection.in_mirrored_pair(on):
				op["outside"] = true
			elif not free_board or on == "":
				in_entered_group(op)
				if as_separate:
					op["support"] = on
					# A73: inside its row the piece is made on every copy; each copy's piece gets its own board id
					var copies := {}
					for other in ctx.selection.linked_copies(on):
						copies[other] = ctx.document.next_id("b")
					if not copies.is_empty(): op["copies"] = copies
			if not locked and not edge_fit.is_empty() and factor != 1.0:
				# a separate piece a share of the way: tied like a joined pull, not fitted (T345)
				op["to_face"] = edge_fit.face.merged({"body": edge_fit.target_body, "factor": factor})
			elif not locked and not edge_fit.is_empty(): op["fit"] = edge_fit.duplicate(true)
			if locked: op["direction"] = Geo.dir3(travel)
		elif not locked and edge_fit.is_empty() and not outside and not state.has("region") and state.rect == "" and not ctx.model.stock_frame(on).get("fitted", true) and ctx.model.stock_frame(on).get("rectangular", true):
			op = {"type": "resize_stock", "target": target, "distance": d}
		else:
			op = {"type": "push_pull", "target": target, "distance": d}
			if locked: op["direction"] = Geo.dir3(travel)
			if outside: op["outside"] = true
			if d < 0:
				var reach := ctx.selection.cut_reach(on)
				if not reach.is_empty(): op["reach"] = reach
			var depths: Array = state.get("depths", [])
			# a share of the way (÷2) stays linked even when it happens to equal the board's thickness (T345)
			if not locked and d < 0 and factor == 1.0 and not depths.is_empty() and absf(d - float(depths.back())) < 0.01:
				op["through"] = true        # to the opposite face: FreeCAD keeps it through if the board changes (I24)
			if not locked and snapped_to_floor and d < 0 and on != "" and (state.rect != "" or state.has("region")) \
					and not op.has("through"):
				op["to_face"] = Geo.face_ref("", state.n, state.anchor + state.n * d)
			if not locked and not edge_fit.is_empty() and on != "" and not op.has("through"):
				# the end is tied to that board's face, never to whatever else lies on its plane (T334, H600)
				op["to_face"] = edge_fit.face.merged({"body": edge_fit.target_body})
				if factor != 1.0: op["to_face"]["factor"] = factor      # ÷2: halfway, still linked (T345)
	var plan := _push_followers(d)
	if not plan.get("rejection", "").is_empty():
		_reject_push(plan.rejection)
		return
	var pr := _push_shape(d, {} if locked else edge_fit)
	var piece := {"tris": pr, "style": _push_style(d), "line_color": Palette.DRAFT_EDGE,
		"body_id": new_id, "replace": false}
	var is_new := new_id != ""
	var wave := {"origin": state.anchor + travel * d, "tris": pr if is_new or not ctx.model.has_body(on) else ctx.model.triangles(on),
		"is_new": is_new, "bodies": [new_id if is_new else on], "attach": "drafts" if is_new else "confirmed"}
	var pieces := [piece]
	if (not is_new or op.get("share_piece", false) or op.has("copies")) and edge_fit.is_empty() \
			and not op.get("outside", false):
		for sibling in ctx.view.linked_push_geometry(on, pr):
			var preview := piece.duplicate()
			preview.tris = sibling
			preview.body_id = ""
			pieces.append(preview)
	for bid in plan.get("order", []):
		var act: Dictionary = plan.actions[bid]
		var moved := Followers.deform_tris(ctx.model.triangles(bid), act.vector, act.fits)
		pieces.append({"tris": moved, "style": "draft", "line_color": Palette.DRAFT_EDGE,
			"body_id": bid, "replace": true, "moved": {"from": bid, "by": [act.vector.x, act.vector.y, act.vector.z]}})
	if reuse_oid != "": op["id"] = reuse_oid
	if not tape.is_empty() and op.type in ["push_pull", "new_board"] and not op.get("through", false):
		op["tape"] = tape       # the pull's Length follows the tape reading (H620, worker links.py link_tape)
	var added := ctx.document.append(op, {"pieces": pieces, "wave": wave})
	if added.is_empty(): return
	if off_face: how = "separate" if _separate_now() else "join"
	reset()
	remember_last(added.id, pulled)
	ctx.view.clear_preview()
	ctx.view.hide_marker()
	ctx.ui.refresh_tip(ctx.pick.cursor())

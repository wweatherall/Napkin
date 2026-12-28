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
## B (New board) makes a free board. A52: from outside a row or component, cuts and pulls stack once.
## /2 (T345) while pointing at another board's face, or right after a pull ended on one (H619, `_amend_share`), goes
## that share of the way and stays linked; a whole board's end then becomes a tied pull, not a fit.
## Entry points: commit_push.

const TOOL := {"id": "push", "label": "Push/Pull", "key": KEY_P, "order": 40, "show_links": true}   # the toolbar, the Tools menu and the key (tool_registry.gd)

const Computer := preload("res://computer.gd")
const Followers := preload("res://followers.gd")
const Ties := preload("res://ties.gd")
const Regions := preload("res://regions.gd")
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
static var separate := true    # how the next pull off a face starts (A61, T290, I123): the menu's pick, then the way the last pull was made
var flip := false       # ⌥ pressed before or during a pull flips it (H665: William pressed it, then clicked); Esc clears it
var connect_mode := false   # Connect (Loft) variant (H373, T295): multi-section loft between drawings or faces
var connect_ruled := false  # Tab toggles Smooth / Ruled in Connect mode
var sweep_mode := false     # Sweep along a path variant (H374, T295): profile swept along line/arc/curve path
var to_point_mode := false  # To a point variant (H375, T294): drawing tapered to an apex
var hover := {}          # the face, rectangle or circle under the cursor
var _hover_cache := {}   # cached hover region for the current face/plane/model snapshot
var _hover_recomputes := 0
var _preview_rebuilds := 0


func reset() -> void:
	state = {}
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
	if connect_mode:
		return "Connect: click a drawing or face, then another; click more to add sections; Tab Smooth/Ruled; Return or double-click to finish"
	if sweep_mode:
		return "Sweep along a path: click a profile, then click a line, arc or curve path; Return or double-click to finish"
	if to_point_mode:
		return "To a point: click a drawing, move the apex (%s) or type height + Return" % AXIS_LOCK_HINT
	return "Push/Pull: click a face, rectangle or circle, move, then click or type a distance + Enter (it goes the way you pull; minus = cut)"


func mode_now() -> Dictionary:
	"""Join or Separate as the click lands (and whether Option flipped the pick), how a pull meeting a board ends."""
	var mode := variant()
	if not mode in ["separate", "join"]: return {"mode": mode}
	var now := {"mode": "separate" if _separate_now() else "join"}
	now["flipped"] = now.mode != mode
	if state.has("edge_fit") and not state.get("tie_only", false): now["fit"] = FIT_MODES[state.edge_fit.get("fit_mode", 0)]
	return now


func takes() -> Array:
	return [{"kind": "share"}, {"kind": "length"}]


func busy() -> bool:
	return state.get("active", false) or state.get("connect", false) or state.get("sweep", false) or state.get("to_point", false)


func mouse_moved(screen: Vector2) -> void:
	press_moved(screen)
	if connect_mode:
		_connect_hover(screen)
	elif sweep_mode:
		_sweep_hover(screen)
	elif to_point_mode:
		_to_point_hover(screen)
	elif state.get("active", false):
		_push_drag(screen)
	else:
		_push_hover(screen)


func click(screen: Vector2) -> void:
	if connect_mode:
		_connect_click(screen)
		return
	if sweep_mode:
		_sweep_click(screen)
		return
	if to_point_mode:
		_to_point_click(screen)
		return
	if not state.get("active", false):
		_push_hover(screen)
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
		state["active"] = true
		state["dist"] = 0.0
		state["depths"] = _depths_behind()
		state["hole"] = _hole_depth()
		_hover_cache = {}
		press_started(screen)
	else:
		_finish_push()


func release(screen: Vector2) -> void:
	if connect_mode or sweep_mode or to_point_mode: return
	# a press-and-drag ends here; a click goes on until the next click (I43)
	if press_released().get("drag", false) and state.get("active", false):
		_push_drag(screen)
		_finish_push()


func double_click(_screen: Vector2) -> void:
	if connect_mode and state.get("connect", false) and state.get("sections", []).size() >= 2:
		commit_connect()
	elif sweep_mode and state.get("sweep", false) and not state.get("path", []).is_empty():
		commit_sweep()


func enter_pressed() -> void:
	if connect_mode and state.get("connect", false) and state.get("sections", []).size() >= 2:
		commit_connect()
	elif sweep_mode and state.get("sweep", false) and not state.get("path", []).is_empty():
		commit_sweep()
	elif to_point_mode and state.get("to_point", false):
		commit_to_point()


func typed(txt: String) -> void:
	if connect_mode or sweep_mode: return
	if to_point_mode:
		if state.get("to_point", false):
			var h := float(txt)
			state["apex"] = state.center + state.n * h
			state["height"] = h
			state["kind"] = "normal"
			commit_to_point()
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
	plane) when that is negative, else out of it, also before the pointer has moved. Minus still means a cut, whichever
	way the pointer went (the hint's "minus = cut"), so a typed minus never turns into a pull."""
	return typed if typed < 0.0 or went >= 0.0 else -typed


func accepts_idle(ch: String, typed: String) -> bool:
	"""H619: /2 (÷2) typed with nothing active is for the pull just finished (`_amend_share`), as SketchUp lets you
	retype a finished Push/Pull: the box takes the / and what follows it, and says why when there is nothing to share.
	H631 (T402): a number, with its units, typed the same way redoes that pull at the new distance (`_amend_pull`)."""
	if connect_mode or sweep_mode or to_point_mode: return false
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
	var new_kind := _changes_kind(last_op, _typed_way(d, went))
	if not new_kind and not ctx.document.begin_amend(id):
		state = {}
		ctx.ui.show_rejection("Only the last action takes a new distance: pull again to set one")
		return
	if new_kind: ctx.document.remove([id])
	commit_push(_typed_way(d, went), {}, false, 1.0, "" if new_kind else id)


func _changes_kind(op: Dictionary, d: float) -> bool:
	"""Redoing `op` as a pull of `d` makes another kind of action (a fit, or a separate piece where there was a join or a
	cut): an ID keeps its kind (the worker's IdRegistry), so the old action goes and a new one takes its place."""
	return op.type == "fit" or (op.type == "new_board") != _makes_piece(d)


func vcb_value() -> String:
	if to_point_mode and state.get("to_point", false):
		return ctx.ui.format_length(state.get("height", 0.0))
	return ctx.ui.format_length(state["dist"]) if state.get("active", false) else ""


func _separate_now() -> bool:
	return separate != flip


func _on_board() -> String:
	"""The board whose face, or a drawing on it, is being pulled."""
	return ctx.model.profile(state.rect).get("on", "") if state.get("rect", "") != "" else state.get("body", "")


func _pulls_shape(d: float) -> bool:
	"""A pull of `d` is a shape's (a drawing, or a hole's floor on its way out past the hole's face), not a whole face's."""
	return state.get("rect", "") != "" or state.has("region") \
		or (state.get("hole", 0.0) > 0.0 and d > state.hole + GEOMETRY_TOLERANCE_MM)


func _makes_piece(d: float) -> bool:
	"""A pull of `d` makes a board of its own: off no board, with New board (B) on, or as a separate piece (A61)."""
	if not _pulls_shape(d): return false
	if _on_board() == "": return true
	return d > 0.0 and (ctx.ui.new_board() or (_separate_now() and not _curved_drawing()))


func _hole_depth() -> float:
	"""How far the face just clicked lies down a hole, or 0.0: every edge round it has a wall going up. The hole's face is
	the top of those walls, with any rounding or chamfer at the mouth. A groove open at an end isn't a hole."""
	if state.get("rect", "") != "" or state.has("region") or state.get("body", "") == "": return 0.0
	var n: Vector3 = state.n
	var at: float = n.dot(state.tris[0])
	var loop := _boundary_loop(state.tris)
	var middle := _loop_center(loop)
	var rim := {}
	for i in loop.size(): rim[Geo.edge_key(loop[i], loop[(i + 1) % loop.size()])] = true
	var all := ctx.model.triangles(state.body)
	var walls := []
	var walled := {}
	for i in range(0, all.size(), 3):
		var up := [n.dot(all[i]) - at, n.dot(all[i + 1]) - at, n.dot(all[i + 2]) - at]
		if up.max() < GEOMETRY_TOLERANCE_MM or absf(up.min()) > GEOMETRY_TOLERANCE_MM: continue
		for k in 3:
			var key := Geo.edge_key(all[i + k], all[i + (k + 1) % 3])
			if rim.has(key):
				walled[key] = true
				walls.append(i)
	if rim.is_empty() or walled.size() < rim.size(): return 0.0
	# climb from the walls over what faces the hole, until a face square to the pull
	var by_edge := {}
	var turn := signf((state.tris[1] - state.tris[0]).cross(state.tris[2] - state.tris[0]).dot(n))   # the mesh's winding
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


func _plain_pull() -> bool:
	return not (connect_mode or sweep_mode or to_point_mode)


func face_icon() -> String:
	if not _plain_pull(): return ""
	return "push" if _separate_now() else "push_join"


func mode_badge() -> String:
	if not _plain_pull() or _separate_now() == separate: return ""   # only a ⌥ flip differs from the pick
	return "separate" if _separate_now() else "joined"


func variant() -> String:
	if connect_mode: return "connect"
	if sweep_mode: return "sweep"
	if to_point_mode: return "to_point"
	return "separate" if separate else "join"


func set_variant(id: String) -> void:
	var was_connect := connect_mode
	var was_sweep := sweep_mode
	var was_to_point := to_point_mode
	connect_mode = id == "connect"
	sweep_mode = id == "sweep"
	to_point_mode = id == "to_point"
	separate = id == "separate"
	flip = false
	if was_connect != connect_mode or was_sweep != sweep_mode or was_to_point != to_point_mode:
		reset()
		ctx.view.clear_preview()
		ctx.view.hide_marker()
	state.erase("_preview_key")
	if state.get("active", false) and _pulling_off_face(): _preview_push(state.dist)
	ctx.ui.refresh_tip(ctx.pick.cursor())


func toolbar_hint() -> String:
	if connect_mode:
		var mode := "Ruled" if connect_ruled else "Smooth"
		var other := "smooth" if connect_ruled else "ruled"
		return "Connect (%s): click drawings or faces · Tab = %s · Return / double-click finishes" % [mode, other]
	if sweep_mode:
		return "Sweep along a path: click a profile, then path segments · Return / double-click finishes"
	if to_point_mode:
		return "To a point: click a drawing, then move apex · %s · type height + Return" % AXIS_LOCK_HINT
	var apart := _separate_now()
	return Computer.words("Pull off a face: %s    {alt_sign} before or while pulling out = %s") % [PULL_MODES[1 if apart else 0], PULL_MODES[0 if apart else 1].to_lower()]


func tip() -> String:
	if connect_mode:
		if not state.get("connect", false): return ""
		var n: int = state.get("sections", []).size()
		var mode := "Ruled" if connect_ruled else "Smooth"
		var other := "smooth" if connect_ruled else "ruled"
		if n == 1:
			return "Connect (%s): click second drawing or face · Tab %s" % [mode, other]
		return "Connect (%d sections, %s): click next or Return / double-click to finish · Tab %s" % [n, mode, other]
	if sweep_mode:
		if not state.get("sweep", false): return ""
		var n: int = state.get("path", []).size()
		if n == 0:
			return "Sweep: click first line, arc or curve of the path"
		return "Sweep (%d segment%s): click next segment or Return / double-click to finish" % [n, "" if n == 1 else "s"]
	if to_point_mode:
		if not state.get("to_point", false): return ""
		var prefix := "To a point (cut)" if state.get("cut", false) else "To a point"
		var snap_txt: String = state.get("kind", "move apex")
		return "%s: %s · %s · type height + Return" % [prefix, snap_txt, AXIS_LOCK_HINT]
	if state.has("edge_fit"):
		var lbl: String = state.edge_label
		var conform := bool(state.get("conform", false))
		var pull: String = " · " + _pull_words() if _pulling_off_face() else ""
		if state.get("far_face", false):
			return "%s · Tab %s%s" % [("Conform to %s far face" if conform else "Keep shape (%s)") % lbl, "Keep shape" if conform else "Conform", pull]
		var share := "" if state.get("curved", false) else " · /2 halfway"
		var tab := "" if state.get("tie_only", false) else " · Tab " + ("Touch" if conform else "Conform")
		return "%s%s%s%s" % [("Conform to %s" if conform else "Touch %s") % lbl, share, tab, pull]
	var snap: String = "to " + state["snap"] if state.get("active", false) and state.get("snap", "") != "" else ""
	if state.get("active", false) and state.get("unlinked_end", false):
		snap = (snap + " · " if snap != "" else "") + "not linked: " + state.unlinked
	if flip and not state.get("active", false): return "Next pull: " + _pull_words()
	if not _pulling_off_face(): return snap
	return _pull_words() if snap == "" else snap + " · " + _pull_words()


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


func _depths_behind() -> Array:
	"""How far behind the pushed face each face of the same board lies (the back face, a pocket's floor), as
	negative push distances, deepest last. Measured straight through the board, so hidden faces count here."""
	var bid: String = state["body"] if state.get("rect", "") == "" else ctx.model.profile(state["rect"]).on
	var tris: PackedVector3Array = ctx.model.triangles(bid)
	var n: Vector3 = state["n"]
	var from: Vector3 = state["anchor"] - n * 0.01
	var found := {}
	for i in range(0, tris.size(), 3):
		var hit = Geometry3D.ray_intersects_triangle(from, -n, tris[i], tris[i + 1], tris[i + 2])
		if hit == null: continue
		var t: float = clean_pointer_distance((hit - state["anchor"]).dot(-n))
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
	var screen_at := func(d: float) -> Vector2: return ctx.pick.project(state["anchor"] + state["n"] * d).screen
	var here: Vector2 = screen_at.call(state["dist"])
	var stops := [0.0] + depths                  # the start, then the faces behind, nearest first
	for k in depths.size():
		var c: float = depths[k]
		var at: Vector3 = state["anchor"] + state["n"] * c
		var p: Vector2 = screen_at.call(c)
		var radius := ctx.pick.snap_radius()
		radius = minf(radius, 0.5 * p.distance_to(screen_at.call(stops[k])))
		if k + 1 < depths.size(): radius = minf(radius, 0.5 * p.distance_to(screen_at.call(depths[k + 1])))
		if p.distance_to(here) < radius:
			state["dist"] = c
			state["snap"] = "back face" if k == depths.size() - 1 else "face behind"
			ctx.view.marker({"hit": true, "point": at, "snap": state["snap"]})
			return


func _push_hover(screen: Vector2) -> void:
	var p := ctx.pick.hit(screen)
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
	elif p["body"] != "":
		tris = coplanar_region(p["body"], n, pt)
	var region: Dictionary = ctx.model.drawn_region(tris, on, n, pt)
	if not region.is_empty(): tris = region.tris
	if tris.is_empty(): return
	_hover_recomputes += 1
	hover = {"rect": p["rect"], "body": p["body"], "n": n, "anchor": pt, "tris": tris}
	if not region.is_empty(): hover["region"] = region
	_hover_cache = {"key": key, "on": on, "source_tris": source_tris, "lines": lines, "hover": hover.duplicate()}
	ctx.view.preview(tris, "hover")


func _open_edge(screen: Vector2) -> bool:
	var hit := ctx.pick.drawing_hit(screen, {})
	if hit.is_empty(): return false
	var drawing := ctx.model.drawing(hit.body)
	var point: Vector3 = hit.point
	var normal: Vector3 = hit.normal
	var owner: String = drawing.on
	var source := PackedVector3Array()
	var profile := ctx.model.profile(hover.get("rect", ""))
	if not profile.is_empty() and profile.on == owner and absf(profile.n.dot(normal)) > 0.9999 \
			and absf((point - profile.pts[0]).dot(normal)) <= Regions.EPS:
		source = profile.tris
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
	if state.rect == "" and owner != "":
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
	var n: Vector3 = state.n
	var d: Vector3 = ray.direction
	var w0: Vector3 = state.anchor - ray.origin
	var bb := n.dot(d); var cc := d.dot(d); var dd := n.dot(w0); var ee := d.dot(w0)
	var den := n.dot(n) * cc - bb * bb
	if absf(den) < 1e-9: return
	var s := (bb * ee - cc * dd) / den
	state["dist"] = roundf(s)
	state["snap"] = ""
	# push to a point (Q16): over a corner, midpoint or edge of any board, the face goes to that point's level
	var pt := ctx.pick.point(screen, "", {}, false, {"n": state["n"], "p": state["anchor"]})
	ctx.view.hide_marker()
	if not pt.is_empty():
		state["dist"] = clean_pointer_distance((pt["point"] - state["anchor"]).dot(state["n"]))
		state["snap"] = pt["kind"]
		ctx.view.marker({"hit": true, "point": pt["point"], "snap": pt["kind"]})
	else:
		_snap_to_face_behind(screen)
	_edge_inference(pt, screen)
	_reveal_targets(pt, screen)
	_preview_push(state["dist"])
	ctx.ui.refresh_measurements()


const REVEAL_REACH_MM := 3000.0   # how far ahead of the moving end a face behind other boards is still revealed (T378)


func _reveal_targets(pt: Dictionary, screen: Vector2) -> void:
	"""T378: fade the boards in the way of where this push could end: in front of the moving end, and in front of the
	nearest parallel face under the pointer or straight ahead of the moving end. Push/Pull only says where it works
	and what it keeps (the board it works on, whatever its snap chose); the view finds what's in the way. The snap
	rules don't change: picks pass through a faded board, so a corner or face behind it is found the ordinary way."""
	var n: Vector3 = state["n"]
	var ahead := n if state["dist"] >= 0.0 else -n
	var end: Vector3 = state["anchor"] + n * state["dist"]
	var ray := ctx.pick.ray(screen)
	var lines := PackedVector3Array([ray.origin, ray.origin + ray.direction * REVEAL_REACH_MM * 30.0,
		end, end + ahead * REVEAL_REACH_MM])
	var keep := [state.get("body", "")]
	if state.get("rect", "") != "": keep.append(ctx.model.profile(state.rect).get("on", ""))
	if pt.get("body", "") != "": keep.append(pt.body)
	if state.has("edge_fit"): keep.append(state.edge_fit.get("target_body", ""))
	var points := PackedVector3Array([end])
	if pt.has("point"): points.append(pt.point)  # the snap may be well away from the moving end
	ctx.view.reveal_behind(points, lines, keep, n)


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


func _edge_inference(pt: Dictionary, screen: Vector2) -> void:
	"""The other board's face a push meets (I117, I40). The mouse picks target, face and depth; Tab toggles Touch /
	Conform (or Keep shape / Conform to far face). A whole stock face becomes a `fit`; a drawn shape on a board
	stays tied to a parallel flat face (`to_face`) or fits as a separate piece (`new_board.fit`)."""
	var prev_body: String = state.get("edge_body", "")
	var raw_dist: float = state.get("dist", 0.0)
	var keep_conform := bool(state.get("conform", false))
	for k in ["edge_fit", "tie_only", "unlinked", "unlinked_end", "edge_body", "edge_label", "edge_face_idx", "edge_target_tris"]:
		state.erase(k)
	ctx.view.clear_face_highlight()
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
		on_board = state.get("body", "")
		if on_board == "": return
	elif state.rect != "":
		var profile := ctx.model.profile(state.rect)
		if profile.get("kind", "rect") not in ["rect", "circle", "polygon"]: return
		if profile.on != "" and not (ctx.ui.new_board() and state.dist > 0): on_board = profile.on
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
	var face_count: int = 6 if target.get("rectangular", true) else target.get("planar_faces", []).size()
	for face in face_count:
		var plane := _target_face_plane(target, face)
		if plane.is_empty(): continue
		var denom: float = plane.normal.dot(push)
		if absf(denom) < 0.00001 or (on_board != "" and absf(denom) < 0.9999): continue
		if pt.has("normal"):
			if plane.normal.dot(pt.normal) < 0.999: continue
		elif absf(plane.normal.dot(edge_point - plane.point)) > 0.002: continue
		var depth := INF; var far := -INF
		for corner in state.tris:
			var cd: float = plane.normal.dot(plane.point - corner) / denom
			depth = minf(depth, cd); far = maxf(far, cd)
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
				best = {"face": -1, "distance": d_near * pd, "far": (d_far if d_far > -INF else d_near) * pd, "normal": pt.get("normal", -push), "plane_point": pt.point, "curved": true}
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
	if not state.curved: ctx.view.face_highlight(coplanar_region(body, best.normal, edge_point))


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
	"""Push/Pull (I117, A61): ⌥ Option only switches Join / Separate piece; Tab toggles Touch / Conform
	(or Keep shape / Conform to far face). Connect (H373): Tab toggles Smooth / Ruled."""
	if to_point_mode and state.get("to_point", false) and (perp_lock_key(e, state, state.n) or axis_lock_key(e, state)):
		_to_point_hover(ctx.pick.cursor())
		ctx.ui.refresh_tip(ctx.pick.cursor())
		return true
	if connect_mode and e.keycode == KEY_TAB:
		connect_ruled = not connect_ruled
		if state.get("connect", false): _preview_connect()
		ctx.ui.refresh_tip(ctx.pick.cursor())
		return true
	if e.keycode == KEY_ALT and not connect_mode and not sweep_mode and not to_point_mode:
		var pulling := _pulling_off_face()
		if state.get("active", false) and not pulling: return false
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
	return false


func _push_shape(d: float) -> PackedVector3Array:
	var pr := _push_prism(d)
	pr.append_array(_push_extras(d))
	return pr


func _push_prism(d: float) -> PackedVector3Array:
	"""What the push makes: a prism of d, or, conformed to a flat/curved surface (I117), each point run to it."""
	if state.get("edge_fit", {}).get("fit_mode", 0) == 1:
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
	return Geo.prism(state["tris"], state["n"], d)


func _push_extras(d: float) -> PackedVector3Array:
	if d > 0.0 and state.get("rect", "") == "" and not state.has("region") and not _makes_piece(d) \
			and state.get("edge_fit", {}).is_empty():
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
	if d >= 0: return "draft"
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
	if bid == "" or state.get("rect", "") != "" or state.has("region") or _makes_piece(d): return {}
	var env := _followers_env()
	if ctx.selection.outside_push_scope(bid): env.erase("mirror_links")    # this side of the pair alone
	return Followers.evaluate_push(bid, state.anchor, state.n, d, env)


func _preview_push(d: float) -> void:
	var ef: Dictionary = state.get("edge_fit", {})
	var preview_key := [d, ctx.ui.new_board(), ef.get("target_body", ""), state.get("edge_face_idx", -1), ef.get("fit_mode", 0), state.get("conform", false), state.get("far_face", false)]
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
	var plain := not connect_mode and not sweep_mode and not to_point_mode
	var tab := ""
	if connect_mode: tab = "Smooth" if connect_ruled else "Ruled"
	elif state.has("edge_fit") and not state.get("tie_only", false): tab = "Next fit"
	return {"axes": to_point_mode and state.get("to_point", false), "tab": tab, "again": false, "tape": can_tape(),
		"option": ("Join" if _separate_now() else "Separate") if plain and (_pulling_off_face() or not state.get("active", false)) else ""}


func can_tape() -> bool:
	return state.get("active", false) and not connect_mode and not sweep_mode and not to_point_mode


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
	if not edge_fit.is_empty() and state["rect"] == "" and not state.has("region") and factor == 1.0 and state.get("hole", 0.0) == 0.0 \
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
		if state["rect"] != "":
			target = {"rect": state["rect"]}
			on = profile.on
		else:
			target = {"face": Geo.face_ref(state["body"], state["n"], state["anchor"])}
			on = state["body"]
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
			if not edge_fit.is_empty() and factor != 1.0:
				# a separate piece a share of the way: tied like a joined pull, not fitted (T345)
				op["to_face"] = edge_fit.face.merged({"body": edge_fit.target_body, "factor": factor})
			elif not edge_fit.is_empty(): op["fit"] = edge_fit.duplicate(true)
		elif edge_fit.is_empty() and not outside and not state.has("region") and state.rect == "" and not ctx.model.stock_frame(on).get("fitted", true) and ctx.model.stock_frame(on).get("rectangular", true):
			op = {"type": "resize_stock", "target": target, "distance": d}
		else:
			op = {"type": "push_pull", "target": target, "distance": d}
			if outside: op["outside"] = true
			if d < 0:
				var reach := ctx.selection.cut_reach(on)
				if not reach.is_empty(): op["reach"] = reach
			var depths: Array = state.get("depths", [])
			# a share of the way (÷2) stays linked even when it happens to equal the board's thickness (T345)
			if d < 0 and factor == 1.0 and not depths.is_empty() and absf(d - float(depths.back())) < 0.01:
				op["through"] = true        # to the opposite face: FreeCAD keeps it through if the board changes (I24)
			if snapped_to_floor and d < 0 and on != "" and (state.rect != "" or state.has("region")) \
					and not op.has("through"):
				op["to_face"] = Geo.face_ref("", state.n, state.anchor + state.n * d)
			if not edge_fit.is_empty() and on != "" and not op.has("through"):
				# the end is tied to that board's face, never to whatever else lies on its plane (T334, H600)
				op["to_face"] = edge_fit.face.merged({"body": edge_fit.target_body})
				if factor != 1.0: op["to_face"]["factor"] = factor      # ÷2: halfway, still linked (T345)
	var plan := _push_followers(d)
	if not plan.get("rejection", "").is_empty():
		_reject_push(plan.rejection)
		return
	var pr := _push_shape(d)
	var piece := {"tris": pr, "style": _push_style(d), "line_color": Palette.DRAFT_EDGE,
		"body_id": new_id, "replace": false}
	var is_new := new_id != ""
	var wave := {"origin": state.anchor + state.n * d, "tris": pr if is_new or not ctx.model.has_body(on) else ctx.model.triangles(on),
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
	if off_face: separate = _separate_now()
	reset()
	remember_last(added.id, pulled)
	ctx.view.clear_preview()
	ctx.view.hide_marker()
	ctx.ui.refresh_tip(ctx.pick.cursor())


# ---------------- Connect (Loft) variant (H373, T295) ----------------

func _connect_hover(screen: Vector2) -> void:
	_push_hover(screen)
	if state.get("connect", false):
		_preview_connect()


func _connect_click(screen: Vector2) -> void:
	_push_hover(screen)
	if hover.is_empty(): return
	if hover.has("region"): return
	var sec := _connect_section(hover)
	if sec.is_empty(): return
	var sections: Array = state.get("sections", [])
	if sections.is_empty():
		if sec.op.has("face") and ctx.selection.edit_blocked(sec.body): return
		ctx.ui.clear_rejection()
		state = {"connect": true, "sections": [sec]}
	else:
		for existing in sections:
			if existing.key == sec.key:
				return
		var err := _connect_pair_error(sections.back(), sec)
		if err != "":
			ctx.ui.show_rejection(err)
			return
		ctx.ui.clear_rejection()
		sections.append(sec)
	_preview_connect()
	ctx.ui.refresh_tip(screen)


func _connect_section(h: Dictionary) -> Dictionary:
	var tris: PackedVector3Array = h.get("tris", PackedVector3Array())
	if tris.is_empty(): return {}
	var n: Vector3 = h.n.normalized()
	var rect_id: String = h.get("rect", "")
	if rect_id != "":
		var profile := ctx.model.profile(rect_id)
		var loop: PackedVector3Array = profile.get("pts", PackedVector3Array())
		if loop.size() < 3: loop = _boundary_loop(tris)
		if loop.size() < 3: return {}
		return {"key": "rect:" + rect_id, "op": {"rect": rect_id}, "pts": loop, "tris": tris,
			"n": n, "center": _loop_center(loop), "body": ""}
	var body_id: String = h.get("body", "")
	if body_id == "": return {}
	var loop := _boundary_loop(tris)
	if loop.size() < 3: return {}
	var face_ref := Geo.face_ref(body_id, n, h.anchor)
	var pkey := "face:%s:%d:%d:%d:%d" % [body_id, roundi(n.x * 1000.0), roundi(n.y * 1000.0),
		roundi(n.z * 1000.0), roundi(h.anchor.dot(n) * 100.0)]
	return {"key": pkey, "op": {"face": face_ref}, "pts": loop, "tris": tris,
		"n": n, "center": _loop_center(loop), "body": body_id}


static func _connect_pair_error(a: Dictionary, b: Dictionary) -> String:
	if a.key == b.key: return "Loft sections must be distinct"
	if absf(a.n.dot(b.n)) > 0.999 and absf((b.center - a.center).dot(a.n)) < 0.01:
		return "Loft section lies on the same plane as the previous section"
	if _loops_straddle(a.pts, a.center, a.n, b.pts, b.center, b.n):
		return "Loft sections cross each other"
	return ""


static func _loops_straddle(pts_a: PackedVector3Array, ca: Vector3, na: Vector3,
		pts_b: PackedVector3Array, cb: Vector3, nb: Vector3) -> bool:
	var min_b := INF; var max_b := -INF
	for p in pts_b:
		var d := (p - ca).dot(na)
		min_b = minf(min_b, d); max_b = maxf(max_b, d)
	if not (min_b < -0.01 and max_b > 0.01): return false
	var min_a := INF; var max_a := -INF
	for p in pts_a:
		var d := (p - cb).dot(nb)
		min_a = minf(min_a, d); max_a = maxf(max_a, d)
	return min_a < -0.01 and max_a > 0.01


func _preview_connect() -> void:
	var sections: Array = state.get("sections", [])
	if sections.is_empty():
		ctx.view.clear_preview()
		return
	var preview_secs: Array = sections.duplicate()
	if not hover.is_empty() and not hover.has("region"):
		var cand := _connect_section(hover)
		if not cand.is_empty():
			var dup := false
			for s in preview_secs:
				if s.key == cand.key: dup = true; break
			if not dup and _connect_pair_error(preview_secs.back(), cand) == "":
				preview_secs.append(cand)
	if preview_secs.size() < 2:
		ctx.view.preview(sections[0].tris, "hover")
		return
	var mesh := _loft_mesh(preview_secs)
	ctx.view.preview(mesh, "draft", Geo.feature_edges(mesh))


func commit_connect() -> void:
	var sections: Array = state.get("sections", [])
	if sections.size() < 2: return
	ctx.ui.clear_rejection()
	var sections_op: Array = []
	for s in sections:
		sections_op.append(s.op)
	var first_is_face: bool = sections_op[0].has("face")
	var new_id := "" if first_is_face else ctx.document.next_id("b")
	var op := {"type": "loft", "sections": sections_op}
	if connect_ruled: op["ruled"] = true
	if new_id != "":
		op["body"] = new_id
		in_entered_group(op)
	var mesh := _loft_mesh(sections)
	var piece := {"tris": mesh, "style": "draft", "line_color": Palette.DRAFT_EDGE,
		"body_id": new_id, "replace": false}
	var target_bid: String = new_id if new_id != "" else sections_op[0]["face"]["body"]
	var is_new := new_id != ""
	var wave := {"origin": sections.back().center,
		"tris": mesh if is_new or not ctx.model.has_body(target_bid) else ctx.model.triangles(target_bid),
		"is_new": is_new, "bodies": [target_bid], "attach": "drafts" if is_new else "confirmed"}
	if ctx.document.append(op, {"pieces": [piece], "wave": wave}).is_empty(): return
	reset()
	ctx.view.clear_preview()
	ctx.view.hide_marker()
	ctx.ui.refresh_tip(ctx.pick.cursor())


static func _loop_center(pts: PackedVector3Array) -> Vector3:
	var sum := Vector3.ZERO
	for p in pts: sum += p
	return sum / float(maxi(pts.size(), 1))


static func _loop_normal(pts: PackedVector3Array) -> Vector3:
	var n := Vector3.ZERO
	var count := pts.size()
	for i in count:
		var a := pts[i]
		var b := pts[(i + 1) % count]
		n += a.cross(b)
	return n.normalized() if n.length() > 1e-9 else Vector3.UP


static func _boundary_loop(tris: PackedVector3Array) -> PackedVector3Array:
	var edge_counts := {}
	var directed := {}
	var verts := {}
	for i in range(0, tris.size(), 3):
		var t := [tris[i], tris[i + 1], tris[i + 2]]
		for e in [[0, 1], [1, 2], [2, 0]]:
			var a: Vector3 = t[e[0]]; var b: Vector3 = t[e[1]]
			var ek := Geo.edge_key(a, b)
			edge_counts[ek] = int(edge_counts.get(ek, 0)) + 1
			var ak := "%.2f,%.2f,%.2f" % [a.x, a.y, a.z]
			var bk := "%.2f,%.2f,%.2f" % [b.x, b.y, b.z]
			verts[ak] = a; verts[bk] = b
			directed[ek] = [ak, bk]
	var next_of := {}
	for ek in edge_counts:
		if int(edge_counts[ek]) == 1:
			var pair: Array = directed[ek]
			next_of[pair[0]] = pair[1]
	var visited := {}
	var best := PackedVector3Array()
	var best_area := -1.0
	for start in next_of:
		if visited.has(start): continue
		var loop := PackedVector3Array()
		var cur: String = start
		var guard := 0
		while not visited.has(cur) and next_of.has(cur) and guard <= next_of.size():
			visited[cur] = true
			loop.append(verts[cur])
			cur = next_of[cur]
			guard += 1
		if loop.size() >= 3:
			var area := _loop_area(loop)
			if area > best_area:
				best_area = area
				best = loop
	return best


static func _loop_area(pts: PackedVector3Array) -> float:
	var n := Vector3.ZERO
	var count := pts.size()
	for i in count:
		n += pts[i].cross(pts[(i + 1) % count])
	return 0.5 * n.length()


static func _resample_loop(pts: PackedVector3Array, count: int) -> PackedVector3Array:
	if pts.size() == count: return pts
	var n := pts.size()
	var cum: Array[float] = [0.0]
	for i in n:
		cum.append(cum[i] + pts[i].distance_to(pts[(i + 1) % n]))
	var total: float = cum[n]
	if total <= 1e-9: return pts
	var out := PackedVector3Array()
	var seg := 0
	for k in count:
		var target := total * float(k) / float(count)
		while seg < n - 1 and cum[seg + 1] < target:
			seg += 1
		var seg_len := cum[seg + 1] - cum[seg]
		var frac := (target - cum[seg]) / seg_len if seg_len > 1e-9 else 0.0
		out.append(pts[seg].lerp(pts[(seg + 1) % n], clampf(frac, 0.0, 1.0)))
	return out


static func _orient_loop(pts: PackedVector3Array, dir: Vector3) -> PackedVector3Array:
	if _loop_normal(pts).dot(dir) >= 0.0: return pts
	var rev := PackedVector3Array()
	for i in range(pts.size() - 1, -1, -1):
		rev.append(pts[i])
	return rev


static func _loft_mesh(sections: Array) -> PackedVector3Array:
	var out := PackedVector3Array()
	for k in range(sections.size() - 1):
		var sa: Dictionary = sections[k]
		var sb: Dictionary = sections[k + 1]
		var dir: Vector3 = (sb.center - sa.center).normalized()
		if dir.length() < 1e-9: dir = sa.n
		var count: int = sa.pts.size() if sa.pts.size() == sb.pts.size() else maxi(sa.pts.size(), sb.pts.size())
		var a := _orient_loop(_resample_loop(sa.pts, count), dir)
		var b := _orient_loop(_resample_loop(sb.pts, count), dir)
		var best_shift := 0
		var best_cost := INF
		for shift in count:
			var cost := 0.0
			for i in count:
				cost += a[i].distance_squared_to(b[(i + shift) % count])
			if cost < best_cost:
				best_cost = cost
				best_shift = shift
		for i in count:
			var j := (i + 1) % count
			var bi := (i + best_shift) % count
			var bj := (j + best_shift) % count
			out.append_array(PackedVector3Array([a[i], a[j], b[bj], a[i], b[bj], b[bi]]))
	out.append_array(sections[0].tris)
	out.append_array(sections.back().tris)
	return out


# ---------------- Sweep along a path variant (H374, T295) ----------------

func _sweep_hover(screen: Vector2) -> void:
	if not state.get("sweep", false):
		_push_hover(screen)
		return
	var hit := ctx.pick.hit(screen)
	var dh := ctx.pick.drawing_hit(screen, hit)
	hover = dh if dh.get("hit", false) and dh.get("rect", "") == "" else {}
	_preview_sweep()


func _sweep_click(screen: Vector2) -> void:
	if not state.get("sweep", false):
		_push_hover(screen)
		if hover.is_empty(): return
		if hover.get("rect", "") == "":
			ctx.ui.show_rejection("Sweep: click a profile first")
			return
		var sec := _connect_section(hover)
		if sec.is_empty(): return
		var profile := ctx.model.profile(hover["rect"])
		var on_bid: String = profile.get("on", "")
		if on_bid != "" and ctx.selection.edit_blocked(on_bid): return
		ctx.ui.clear_rejection()
		state = {"sweep": true, "profile": sec, "on": on_bid, "path": [], "path_pts": []}
		_preview_sweep()
		ctx.ui.refresh_tip(screen)
		return
	var hit := ctx.pick.hit(screen)
	var dh := ctx.pick.drawing_hit(screen, hit)
	if not dh.get("hit", false) or dh.get("rect", "") != "": return
	var lid: String = dh.body
	var path: Array = state.path
	if lid in path: return
	var pts := _drawing_polyline(lid)
	if pts.size() < 2: return
	var err := _try_append_sweep_segment(state.path_pts, state.profile, pts)
	if err != "":
		ctx.ui.show_rejection(err)
		return
	ctx.ui.clear_rejection()
	path.append(lid)
	_preview_sweep()
	ctx.ui.refresh_tip(screen)


func _drawing_polyline(id: String) -> PackedVector3Array:
	var d := ctx.model.drawing(id)
	var segs: PackedVector3Array = d.get("segments", PackedVector3Array())
	if segs.size() < 2: return PackedVector3Array()
	var out := PackedVector3Array([segs[0]])
	for i in range(0, segs.size(), 2):
		if out[out.size() - 1].distance_to(segs[i]) > 1e-5:
			out.append(segs[i])
		out.append(segs[i + 1])
	return out


static func _reversed_pts(pts: PackedVector3Array) -> PackedVector3Array:
	var rev := PackedVector3Array()
	for i in range(pts.size() - 1, -1, -1):
		rev.append(pts[i])
	return rev


static func _try_append_sweep_segment(path_pts: Array, prof: Dictionary, pts: PackedVector3Array) -> String:
	var n: Vector3 = prof.n
	var center: Vector3 = prof.center
	if path_pts.is_empty():
		var d0 := absf((pts[0] - center).dot(n))
		var d1 := absf((pts[pts.size() - 1] - center).dot(n))
		if minf(d0, d1) > 0.002:
			return "Sweep path does not start on the profile's plane"
		path_pts.append(_reversed_pts(pts) if d1 < d0 else pts)
		return ""
	var prev: PackedVector3Array = path_pts.back()
	var end0 := prev[prev.size() - 1]
	var d_start := end0.distance_to(pts[0])
	var d_end := end0.distance_to(pts[pts.size() - 1])
	var gap := minf(d_start, d_end)
	var flip_new := d_end < d_start
	if path_pts.size() == 1 and absf((prev[prev.size() - 1] - center).dot(n)) <= 0.002:
		var alt0 := prev[0]
		var alt_d0 := alt0.distance_to(pts[0])
		var alt_d1 := alt0.distance_to(pts[pts.size() - 1])
		var alt_gap := minf(alt_d0, alt_d1)
		if alt_gap < gap:
			gap = alt_gap
			flip_new = alt_d1 < alt_d0
			path_pts[0] = _reversed_pts(prev)
	if gap > 0.002:
		return "Sweep path pieces do not join (gap %.3f mm)" % gap
	path_pts.append(_reversed_pts(pts) if flip_new else pts)
	return ""


static func _joined_sweep_polyline(path_pts: Array) -> PackedVector3Array:
	var out := PackedVector3Array()
	for seg in path_pts:
		for i in seg.size():
			if out.is_empty() or out[out.size() - 1].distance_to(seg[i]) > 1e-4:
				out.append(seg[i])
	return out


func _preview_sweep() -> void:
	if not state.get("sweep", false):
		ctx.view.clear_preview()
		return
	var preview_pts: Array = state.path_pts.duplicate()
	if not hover.is_empty():
		var lid: String = hover.get("body", "")
		if lid != "" and not (lid in state.path):
			var cand := _drawing_polyline(lid)
			if cand.size() >= 2:
				_try_append_sweep_segment(preview_pts, state.profile, cand)
	if preview_pts.is_empty():
		ctx.view.preview(state.profile.tris, "hover")
		return
	var spine := _joined_sweep_polyline(preview_pts)
	var mesh := _sweep_mesh(state.profile.pts, state.profile.n, state.profile.tris, spine)
	ctx.view.preview(mesh, "draft", Geo.feature_edges(mesh))


func commit_sweep() -> void:
	var path: Array = state.get("path", [])
	if path.is_empty(): return
	ctx.ui.clear_rejection()
	var on_bid: String = state.get("on", "")
	var new_id := "" if on_bid != "" else ctx.document.next_id("b")
	var op := {"type": "sweep", "profile": state.profile.op, "path": path.duplicate()}
	if new_id != "":
		op["body"] = new_id
		in_entered_group(op)
	var spine := _joined_sweep_polyline(state.path_pts)
	var mesh := _sweep_mesh(state.profile.pts, state.profile.n, state.profile.tris, spine)
	var piece := {"tris": mesh, "style": "draft", "line_color": Palette.DRAFT_EDGE,
		"body_id": new_id, "replace": false}
	var target_bid: String = new_id if new_id != "" else on_bid
	var is_new := new_id != ""
	var wave := {"origin": spine[spine.size() - 1],
		"tris": mesh if is_new or not ctx.model.has_body(target_bid) else ctx.model.triangles(target_bid),
		"is_new": is_new, "bodies": [target_bid], "attach": "drafts" if is_new else "confirmed"}
	if ctx.document.append(op, {"pieces": [piece], "wave": wave}).is_empty(): return
	reset()
	ctx.view.clear_preview()
	ctx.view.hide_marker()
	ctx.ui.refresh_tip(ctx.pick.cursor())


static func _sweep_mesh(prof_pts: PackedVector3Array, prof_n: Vector3, prof_tris: PackedVector3Array,
		spine: PackedVector3Array) -> PackedVector3Array:
	if spine.size() < 2 or prof_pts.size() < 3: return prof_tris
	var out := PackedVector3Array()
	var s0 := spine[0]
	var offsets: Array[Vector3] = []
	for p in prof_pts:
		offsets.append(p - s0)
	var rings: Array = [prof_pts]
	var t_prev := (spine[1] - s0).normalized()
	if t_prev.length() < 1e-9: t_prev = prof_n
	for k in range(1, spine.size()):
		var t_cur := (spine[k] - spine[k - 1]).normalized()
		if t_cur.length() < 1e-9: t_cur = t_prev
		if k > 1 and t_prev.dot(t_cur) < 0.99999:
			var q := Quaternion(t_prev, t_cur)
			for i in offsets.size():
				offsets[i] = q * offsets[i]
		var ring := PackedVector3Array()
		for off in offsets:
			ring.append(spine[k] + off)
		rings.append(ring)
		t_prev = t_cur
	var count := prof_pts.size()
	for k in range(rings.size() - 1):
		var a: PackedVector3Array = rings[k]
		var b: PackedVector3Array = rings[k + 1]
		for i in count:
			var j := (i + 1) % count
			out.append_array(PackedVector3Array([a[i], a[j], b[j], a[i], b[j], b[i]]))
	out.append_array(prof_tris)
	var q_end := Quaternion(prof_n, t_prev) if prof_n.dot(t_prev) < 0.99999 else Quaternion.IDENTITY
	for i in range(0, prof_tris.size(), 3):
		for m in 3:
			out.append(spine[spine.size() - 1] + q_end * (prof_tris[i + m] - s0))
	return out


# ---------------- To a point variant (H375, T294) ----------------

func _to_point_hover(screen: Vector2) -> void:
	if not state.get("to_point", false):
		_push_hover(screen)
		return
	var center: Vector3 = state.center
	var n: Vector3 = state.n
	var mode: String = state.get("lock_mode", "free")
	var lax: int = state.get("lock", -1)
	var dest = null
	var kind := ""
	var guide_axis := -1
	if mode == "axis":
		dest = ctx.pick.axis_dest(screen, center, lax, "")
		kind = axis_lock_label(state)
	elif mode == "perp":
		var pd: Vector3 = state.get("perp_dir", n)
		var pt := ctx.pick.point(screen, "", {}, true)
		if not pt.is_empty() and pt.get("kind", "") in Geo.POINT_SNAPS:
			dest = center + pd * (pt["point"] - center).dot(pd)
			kind = pt["kind"]
		else:
			dest = dir_dest(screen, center, pd, "")
			kind = axis_lock_label(state)
	else:
		var plane_n := axis_lock_plane_normal(state)
		var pt := ctx.pick.point(screen, "", {}, true)
		if not pt.is_empty():
			dest = pt["point"]
			if mode == "plane":
				dest = dest - plane_n * (dest - center).dot(plane_n)
			kind = pt["kind"]
		else:
			var cp := ctx.pick.project(center)
			if cp.get("front", true) and cp.screen.distance_to(screen) <= ctx.pick.snap_radius():
				dest = center
				kind = "centre"
			elif mode == "free":
				var r := ctx.pick.ray(screen)
				var u := n
				var v: Vector3 = r.direction
				var w0: Vector3 = center - r.origin
				var b := u.dot(v)
				var denom := 1.0 - b * b
				if denom > 1e-6:
					var t_line := (b * v.dot(w0) - u.dot(w0)) / denom
					var p_line := center + n * t_line
					var proj := ctx.pick.project(p_line)
					if proj.get("front", true) and proj.screen.distance_to(screen) <= ctx.pick.snap_radius():
						if ctx.pick.grid_enabled():
							t_line = snappedf(t_line, ctx.pick.grid_step())
						dest = center + n * t_line
						kind = "normal"
			if dest == null:
				var axes := axis_lock_axes(state)
				var inf := ctx.pick.axis(screen, center, axes, state.get("inferred", -1))
				state["inferred"] = inf
				if inf >= 0:
					dest = ctx.pick.axis_dest(screen, center, inf, "")
					kind = "on " + AXIS_LOCK_AXES[inf] + " axis"
					guide_axis = inf
				else:
					var hit := ctx.pick.hit(screen)
					if hit.get("hit", false) and hit["body"] != "" and mode == "free":
						dest = hit["point"]
						kind = "on face"
					else:
						dest = ctx.pick.plane_dest(screen, center, plane_n)
						kind = axis_lock_label(state)
	if dest == null: return
	state["apex"] = dest
	state["height"] = (dest - center).dot(n)
	state["cut"] = state.on != "" and state["height"] < -GEOMETRY_TOLERANCE_MM
	state["kind"] = kind
	perp_lock_guides(center, state, guide_axis)
	ctx.view.marker({"hit": true, "point": dest, "snap": kind})
	_preview_to_point()
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(screen)


func _to_point_click(screen: Vector2) -> void:
	if not state.get("to_point", false):
		_push_hover(screen)
		if hover.is_empty(): return
		var rect_id: String = hover.get("rect", "")
		if rect_id == "":
			ctx.ui.show_rejection("To a point: click a drawing first")
			return
		var profile := ctx.model.profile(rect_id)
		var on_bid: String = profile.get("on", "")
		if on_bid != "" and ctx.selection.edit_blocked(on_bid): return
		var sec := _connect_section(hover)
		if sec.is_empty(): return
		ctx.ui.clear_rejection()
		state = {
			"to_point": true, "rect": rect_id, "on": on_bid,
			"pts": sec.pts, "tris": sec.tris, "n": sec.n, "center": sec.center, "anchor": hover.anchor,
			"apex": sec.center, "height": 0.0, "cut": false,
			"lock": -1, "lock_mode": "free", "inferred": -1, "kind": "centre",
		}
		if on_bid != "": state["depths"] = _depths_behind()
		_preview_to_point()
		ctx.ui.refresh_tip(screen)
		return
	_to_point_hover(screen)
	commit_to_point()


func _preview_to_point() -> void:
	if not state.get("to_point", false): return
	var h: float = state.get("height", 0.0)
	if absf(h) < GEOMETRY_TOLERANCE_MM:
		ctx.view.preview(state.tris, "hover")
		return
	var mesh := _to_point_mesh(state.pts, state.tris, state.center, state.apex)
	var style := "cut" if state.get("cut", false) else "draft"
	ctx.view.preview(mesh, style, Geo.feature_edges(mesh))


func _cut_goes_through_board(bid: String, center: Vector3, n: Vector3, apex: Vector3, depths: Array) -> bool:
	var h := (apex - center).dot(n)
	if not depths.is_empty() and h < float(depths.back()) - GEOMETRY_TOLERANCE_MM:
		return true
	var tris: PackedVector3Array = ctx.model.triangles(bid)
	var from := center - n * 0.01
	var seg := apex - from
	var seg_len := seg.length()
	if seg_len < GEOMETRY_TOLERANCE_MM: return false
	for i in range(0, tris.size(), 3):
		var hit = Geometry3D.segment_intersects_triangle(from, apex, tris[i], tris[i + 1], tris[i + 2])
		if hit == null: continue
		if hit.distance_to(from) < seg_len - 0.01:
			return true
	return false


func commit_to_point() -> void:
	if not state.get("to_point", false): return
	var h: float = state.get("height", 0.0)
	if absf(h) < GEOMETRY_TOLERANCE_MM:
		ctx.ui.show_rejection("Apex cannot lie on the drawing's plane")
		return
	var on_bid: String = state.get("on", "")
	var is_cut := on_bid != "" and h < -GEOMETRY_TOLERANCE_MM
	var apex: Vector3 = state.apex
	if is_cut and _cut_goes_through_board(on_bid, state.center, state.n, apex, state.get("depths", [])):
		ctx.ui.show_rejection("Cut goes through the board")
		return
	ctx.ui.clear_rejection()
	var new_id := "" if on_bid != "" else ctx.document.next_id("b")
	var op := {"type": "loft", "sections": [{"rect": state.rect}], "apex": Geo.arr3(apex)}
	if is_cut: op["cut"] = true
	if new_id != "":
		op["body"] = new_id
		in_entered_group(op)
	var mesh := _to_point_mesh(state.pts, state.tris, state.center, apex)
	var piece := {"tris": mesh, "style": "cut" if is_cut else "draft", "line_color": Palette.DRAFT_EDGE,
		"body_id": new_id, "replace": false}
	var target_bid: String = new_id if new_id != "" else on_bid
	var is_new := new_id != ""
	var wave := {"origin": apex,
		"tris": mesh if is_new or not ctx.model.has_body(target_bid) else ctx.model.triangles(target_bid),
		"is_new": is_new, "bodies": [target_bid], "attach": "drafts" if is_new else "confirmed"}
	if ctx.document.append(op, {"pieces": [piece], "wave": wave}).is_empty(): return
	reset()
	ctx.view.clear_preview()
	ctx.view.hide_marker()
	ctx.ui.refresh_tip(ctx.pick.cursor())


static func _to_point_mesh(pts: PackedVector3Array, tris: PackedVector3Array,
		center: Vector3, apex: Vector3) -> PackedVector3Array:
	var dir := (apex - center).normalized()
	var loop := _orient_loop(pts, dir)
	var out := PackedVector3Array()
	var count := loop.size()
	for i in count:
		var a := loop[i]
		var b := loop[(i + 1) % count]
		out.append_array(PackedVector3Array([a, b, apex]))
	out.append_array(tris)
	return out

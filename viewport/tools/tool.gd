extends RefCounted
## A tool owns its state; main.gd hands it the cursor, clicks, keys and typed values (T4). All tools snap
## through the one engine in inference.gd and use the capabilities offered by ctx.
##
## Every tool gets only the tool context (`setup_context`, A40) — never Main. Holds live preference static vars
## `drag_px` and `hold_ms`, and implements the shared press-and-drag / click-and-click rule (I43).
## Entry points: setup_context, reset, click, double_click, release, mouse_moved, key, typed,
## press_started, press_moved, press_released.

const PreferenceDefaults := preload("res://preferences.gd").DEFAULTS["tuning"]
const ToolContext := preload("res://tool_context.gd")
const Geo := preload("res://tool_geometry.gd")
const Units := preload("res://units.gd")
const Inference := preload("res://inference.gd")
const Palette := preload("res://palette.gd")
const LeftHand := preload("res://left_hand.gd")     # key_of(TOOL): this tool's key as it is now, for its hints
# Independent policies (T33): pointer intent, native model resolution, and text only.
const ACCIDENTAL_DRAG_MM := 0.5
static var GEOMETRY_TOLERANCE_MM: float:
	get: return Units.shared_facts().get("geometry_tolerance_mm", NAN)
const DISTANCE_DISPLAY_FORMAT := "%d"  # existing whole-mm display; never round an op with this
const DIMENSIONS_DISPLAY_FORMAT := "%d, %d"

var ctx: ToolContext   # every tool gets this (setup_context)


static func pointer_distance_ok(distance: float, point_snap: bool) -> bool:
	return absf(distance) >= ACCIDENTAL_DRAG_MM or point_snap


static func clean_pointer_distance(distance: float) -> float:
	# Float32 mesh/ray arithmetic can put an integer plane a few microns away.
	# Only remove that noise near whole mm; retain fractional snaps and never touch typed values.
	var whole := roundf(distance)
	return whole if absf(distance - whole) < GEOMETRY_TOLERANCE_MM * 0.1 else distance


static func point_in_tri(p: Vector3, a: Vector3, b: Vector3, c: Vector3) -> bool:
	var v0 := c - a; var v1 := b - a; var v2 := p - a
	var d00 := v0.dot(v0); var d01 := v0.dot(v1); var d11 := v1.dot(v1)
	var d20 := v2.dot(v0); var d21 := v2.dot(v1)
	var den := d00 * d11 - d01 * d01
	if absf(den) < 1e-12: return false
	var v := (d11 * d20 - d01 * d21) / den
	var w := (d00 * d21 - d01 * d20) / den
	return v >= -1e-4 and w >= -1e-4 and v + w <= 1.0001


static func snap_to_face_plane(source: PackedVector3Array, normal: Vector3, point: Vector3) -> Vector3:
	"""Project point onto the nearest aligned triangle plane in source within 0.5 mm (float32 raycast fallback)."""
	var best_in_d := 0.5
	var best_in_plane := Vector3.INF
	var best_any_d := 0.5
	var best_any_plane := Vector3.INF
	for i in range(0, source.size(), 3):
		var a := source[i]; var b := source[i + 1]; var c := source[i + 2]
		var tn := (b - a).cross(c - a).normalized()
		if absf(tn.dot(normal)) <= 0.999: continue
		# A fillet facet can be almost parallel to the picked plane. Only use
		# triangles whose vertices lie on a plane with the requested normal.
		if maxf(absf((b - a).dot(normal)), absf((c - a).dot(normal))) >= GEOMETRY_TOLERANCE_MM: continue
		var d := absf((a - point).dot(normal))
		if d < GEOMETRY_TOLERANCE_MM:
			return point - normal * (point - a).dot(normal)
		if d < best_in_d and point_in_tri(point, a, b, c):
			best_in_d = d
			best_in_plane = a
		elif d < best_any_d:
			best_any_d = d
			best_any_plane = a
	var plane := best_in_plane if best_in_plane.is_finite() else best_any_plane
	if plane.is_finite():
		return point - normal * (point - plane).dot(normal)
	return point


func setup_context(context: ToolContext) -> void:
	"""Every tool: what it may use (tool_context.gd)."""
	ctx = context


## forget any operation in progress (switching tools, Esc)
func reset() -> void:
	pass


# ---------------- a level of its own (H864) ----------------
# A tool that opens something inside a board (a step's drawing) is a level below it. The breadcrumb shows `level()`,
# the window comes back to the board when Esc has nothing left to stop, and these keys go to the tool first.

## The level this tool has open, as a breadcrumb row {kind, id, label}; {} = none.
func level() -> Dictionary:
	return {}


## Esc in a gesture that ends by keeping what is drawn so far (I160's exception): finish it and return true.
func esc_finishes() -> bool:
	return false


## Esc with a level open: stop what is unfinished, else leave it.
func escape() -> void:
	pass


## Delete with a level open.
func delete_picked() -> void:
	pass


## Undo: take back something only this tool knows of yet. False: the model's last action goes back.
func take_back() -> bool:
	return false


## The history changed (an action, an undo, a refusal), or, `idle`, FreeCAD has caught up with it.
func document_changed(_idle: bool) -> void:
	pass


## Another tool is chosen (`reset` also runs when the same one is chosen again).
func left() -> void:
	pass


## This tool is chosen. A tool that doesn't draw lets the drawing plane go (I166).
func chosen() -> void:
	if ctx.draw_plane != null: ctx.draw_plane.drop()
	ctx.view.drawings_in_wood(false)


## Esc with nothing unfinished: let go of a locked or tilted drawing plane; true = there was one (I166).
func esc_lets_go() -> bool:
	return false


## The plane a shape is being drawn on, from its first click until it is done, for the grid there (T621, grid.gd):
## {points: the shape so far, its start first; normal; on: the board drawn on or ""; round: it reaches as far every way
## from its start}. {} when nothing is being drawn.
func drawing_plane() -> Dictionary:
	return {}


## the hint shown in the status bar
func hint() -> String:
	return ""


## A tool chosen by its keyboard shortcut may start a gesture at the cursor.
func shortcut_started(_screen: Vector2, _over_view: bool) -> void:
	pass


## T290: a tool with variants declares `const VARIANTS := [{"id", "label", "keys", "icon"}, ...]` (first = default)
## beside TOOL, and answers `variant()` (the current id) and `set_variant(id)`. The toolbar arrow, the Tools
## submenu and the button's icon are built from them (tool_registry.gd).
func variant() -> String:
	return ""


func refuses_variant(_id: String) -> bool:
	"""True, having said why, when what's held can't work that way: a menu asks before it picks the tool again."""
	return false


func set_variant(_id: String) -> void:
	pass


## H680 (I119): the icon this tool's button wears while a ⌥ / ⇧ mode is on ("" = the variant's or the tool's own).
func face_icon() -> String:
	return ""


func edits_from_outside() -> bool:
	"""Whether an edit made from outside a row or component lands on the one copy picked (I103), so the cursor says so."""
	return false


## H680 (I119): the word or sign shown beside the cursor while a mode differs from the plain tool ("" = none).
func mode_badge() -> String:
	return ""


## For bug reports (feedback.gd): the mode a click lands in, {"mode", and what else the tool says ("flipped", "fit")};
## {} = nothing to say.
func mode_now() -> Dictionary:
	return {}


## For bug reports (feedback.gd): the active lock label ("red axis (locked)", "green plane (locked)", ..., or "free").
func lock_now() -> String:
	var s = get("state")
	return axis_lock_label(s) if s is Dictionary else "free"


## A short modifier hint shown beneath this tool's button while active.
func toolbar_hint() -> String:
	return ""


func mouse_moved(_screen: Vector2) -> void:
	pass


func click(_screen: Vector2) -> void:
	pass


## H741: a click or release that ends a shape first moves the preview to that event's own position, so the
## shape ends where it was clicked, not where the last mouse move happened to be.
func follow(screen: Vector2) -> void:
	if busy(): mouse_moved(screen)


## a double click (Select: enter an assembly or array)
func double_click(_screen: Vector2) -> void:
	pass


## the left button let go (a tool started by press-and-drag finishes here)
func release(_screen: Vector2) -> void:
	pass


## in the middle of an operation: typed characters go to the measurement box
func busy() -> bool:
	return false


func in_gesture() -> bool:
	"""In the middle of drawing, pushing or moving (Esc cancels this before anything else, T31)."""
	return busy()


## An action is under way, from its first click until it's made or dropped (left-hand keys: WASD locks axes instead of
## flying). A lock or a tilted plane chosen before that click isn't one, nor is a finished action you can still retype.
func holding() -> bool:
	return in_gesture()


## What the keys beside the tool's own do at this moment, for the key overlay: "axes" (the arrows lock one), "tab" and
## "option" (a short word), "again" (false: its own key pressed again does nothing now), "again_on" (that switch is on), "option_on" (Option's
## switch is on), "tape" (T measures for this action now),
## "locked" ([mode, axis], for a tool that keeps its lock outside `state`). What's left out does nothing.
func keys_now() -> Dictionary:
	return {}


func accepts(ch: String) -> bool:
	return ch in "0123456789.,-+*/()^÷" or (ctx.ui.typed_text() != "" and ch.to_lower() in " \"'abcdefghijklmnopqrstuvwxyz")


## Called when a digit is typed with nothing picked or under way (keys.gd): say what to pick first, if anything.
func need_pick_first() -> bool:
	return false


## a key the tool handles itself (modifiers, axis locks); true = handled
func key(_e: InputEventKey) -> bool:
	return false


## Ctrl tapped by itself (keys.gd): Move and Rotate turn Copy on or off, as their Alt does on the press
func ctrl_tapped() -> void:
	pass


## a value typed into the measurement box, then Return
func typed(_txt: String) -> void:
	pass


## What typed text means now (I14, I65, G06), the forms the measurements box reads it by (measure_box.gd `read`), the
## first that fits winning: {"kind": "degrees"} (an angle, handed over as typed), {"kind": "sides", "bare"} (8s; with
## bare, 8 too), {"kind": "count"} (3x, /3), {"kind": "factor"} (2x, x2, 50%: handed over as typed), {"kind": "share"} (/2), {"kind": "length", "pair", "r", "angle",
## "vector"} (a length in mm; pair "must" or "may" be two, "r" a radius after it, "angle" 6,30° after a distance,
## "vector" three). Asked afresh each time: what a plain number means changes with the moment. [] = none.
func takes() -> Array:
	return []


func vcb_label() -> String:
	return "Distance"


func vcb_value() -> String:
	return ""


## the tooltip by the cursor
func tip() -> String:
	return ""


# ---------------- press and drag, or click and click (I43) ----------------
# A tool starts on the press and follows the cursor at once; on release it decides what the press was. A drag
# (the cursor moved more than DRAG_PT with the button down) or a hold (over HOLD_MS) ends on release; anything
# else was a click, and the next click ends it. Rectangle, Push/Pull and Move share this rule.
const DRAG_PT := PreferenceDefaults["DRAG_PT"]
const HOLD_MS := PreferenceDefaults["HOLD_MS"]
const ARC_TANGENT_PT := PreferenceDefaults["ARC_TANGENT_PT"]
static var drag_pt := DRAG_PT # live values (I63, preferences.gd); constants above stay the built-in defaults
static var hold_ms := HOLD_MS
static var arc_tangent_pt := ARC_TANGENT_PT
static var closed_curves_smooth := true   # view.closed_curves (H807): a Curve closed on its start is one periodic spline
static var sphere_on_surface := true      # view.sphere_on_surface (H845): Sphere sits on the surface instead of centred on it
static var double_click_opens := true     # view.double_click_face (H864): a double-click on a face opens the drawing that made it
static var face_the_drawing := false      # view.face_the_drawing (H864): opening a drawing turns the view to it
static var scale_features := false        # view.scale_features (H846): Scale scales holes and roundings with the board
static var drag_px: float:
	get: return Inference.px(drag_pt)
static var arc_tangent_px: float:
	get: return Inference.px(arc_tangent_pt)
var _press := {}              # while the button that started a gesture is down: {"at", "t0", "moved"}


func draw_start(screen: Vector2) -> Dictionary:
	"""`ctx.pick.draw_start`, saying why when the face under the cursor can't take a drawing."""
	var p := ctx.pick.draw_start(screen)
	if p.has("refused"): ctx.ui.show_status(p["refused"])
	return p


func press_started(screen: Vector2) -> void:
	"""Call when a press starts a gesture."""
	_press = {"at": screen, "t0": Time.get_ticks_msec(), "moved": false}


func press_moved(screen: Vector2) -> void:
	"""Call on every cursor move."""
	if not _press.is_empty() and screen.distance_to(_press["at"]) > drag_px:
		_press["moved"] = true


func press_released() -> Dictionary:
	"""Call on release: {} if no gesture's press was down; else {"drag": true} for a drag or a hold (end the
	gesture now), {"drag": false} for a click (the next click ends it). "moved" says whether the cursor travelled."""
	if _press.is_empty(): return {}
	var p := _press
	_press = {}
	return {"drag": p["moved"] or Time.get_ticks_msec() - int(p["t0"]) >= hold_ms, "moved": p["moved"]}


func press_reset() -> void:
	_press = {}


# ---------------- the last action: retype after finishing (T525, I14, I65) ----------------
# As SketchUp: a value typed right after an action finished changes that action, in its history step. The one record
# of it is `last_action`: the action's id and what the tool held before making it ("before": whatever it needs to make
# it again). A tool keeps it with `remember_last` as it finishes and drops it with `forget_last` when the next gesture
# starts and in reset(). A value typed with no gesture under way goes to `amend_last(txt)`: by default `retype_op` says
# how the value changes the op, and the base redoes it; a tool whose redo goes back through its own commit overrides
# `amend_last` instead.
var last_action := {}


func remember_last(id: String, before := {}) -> void:
	last_action = {"id": id, "before": before} if id != "" else {}


func forget_last() -> void:
	if not last_action.is_empty() and ctx != null and ctx.ui != null:
		var info: Dictionary = get_script().get_script_constant_map().get("TOOL", {})
		if info.has("id") and ctx.ui.tool_active(info["id"]):
			ctx.ui.clear_typed()
	last_action = {}


func retypable() -> bool:
	var id: String = last_action.get("id", "")
	return id != "" and ctx.document.is_last(id) and not ctx.document.op(id).is_empty()


## Characters taken with no gesture under way (keys.gd): a value for the action just finished.
func accepts_idle(ch: String, typed_so_far: String) -> bool:
	if not retypable(): return false
	if typed_so_far == "": return ch in "0123456789.-"
	return ch in "0123456789.,-+*/÷()^ \"'" or ch.to_lower() in "abcdefghijklmnopqrstuvwxyz"


## Change `op` to the typed value and return its prediction; {} when the text isn't a value for it.
func retype_op(_txt: String, _op: Dictionary) -> Dictionary:
	return {}


func size_ok(size: float, needs: String) -> bool:
	"""Whether a typed size can be drawn. A 0 is refused, saying so, and the gesture goes on, or the shape just made stays
	as it was (G10); `needs`: what the shape needs more than 0 of ("A circle needs a radius")."""
	if is_finite(size) and size >= GEOMETRY_TOLERANCE_MM: return true
	ctx.ui.show_rejection("%s of more than 0: type another%s" % [needs, ", or Esc" if in_gesture() else ""])
	return false


func amend_last(txt: String) -> void:
	if not retypable(): return
	var op := ctx.document.op(last_action.id)
	var prediction := retype_op(txt, op)
	if not prediction.is_empty() and ctx.document.begin_amend(last_action.id): ctx.document.append(op, prediction)


# ---------------- arrow-key axis locks (G05, T314) ----------------
# Shared by Move, Push/Pull (To a point), and Guide: Right/Left/Up lock red/green/blue axis,
# tap again for the plane perpendicular to that axis, third time frees.
const AXIS_LOCK_HINT := "arrows lock axis"
const AXIS_LOCK_AXES := ["red", "green", "blue"]
const AXIS_LOCK_PLANES := ["green/blue", "red/blue", "red/green"]


const ARROW_AXES := {KEY_RIGHT: 0, KEY_LEFT: 1, KEY_UP: 2}      # red, green, blue (SketchUp's arrows)


static func axis_lock_key(e: InputEventKey, state: Dictionary) -> bool:
	"""Cycle state['lock'] and state['lock_mode'] on Right/Left/Up; true = handled."""
	var lock: int = ARROW_AXES.get(e.keycode, -2)
	if lock <= -2: return false
	var mode: String = state.get("lock_mode", "free")
	if state.get("lock", -1) != lock or mode == "free":
		state["lock"] = lock
		state["lock_mode"] = "axis"
	elif mode == "axis":
		state["lock_mode"] = "plane"
	else:
		state["lock"] = -1
		state["lock_mode"] = "free"
	return true


static func perp_lock_key(e: InputEventKey, state: Dictionary, perp_dir: Vector3) -> bool:
	"""Toggle state['lock_mode'] == 'perp' along perp_dir on Down arrow; true = handled."""
	if e.keycode != KEY_DOWN: return false
	if state.get("lock_mode", "free") == "perp":
		state["lock_mode"] = "free"
		state.erase("perp_dir")
		return true
	if perp_dir.length_squared() < 0.5: return false
	state["lock"] = -1
	state["lock_mode"] = "perp"
	state["perp_dir"] = perp_dir.normalized()
	return true


static func lock_dir(state: Dictionary, normal: Vector3) -> Vector3:
	"""The locked axis' direction in the plane with `normal`, or ZERO when not axis-locked (or square to the plane)."""
	if state.get("lock_mode", "free") != "axis": return Vector3.ZERO
	var d: Vector3 = Geo.axis_vector(state.lock).slide(normal)
	return d.normalized() if d.length_squared() > 0.25 else Vector3.ZERO


static func axis_lock_label(state: Dictionary) -> String:
	"""Human-readable label for the current lock mode ('red axis (locked)', 'green/blue plane (locked)', 'perpendicular (locked)', or 'free')."""
	var mode: String = state.get("lock_mode", "free")
	if mode == "perp":
		return "perpendicular (locked)"
	var lax: int = state.get("lock", -1)
	if mode == "axis" and lax >= 0 and lax < 3:
		return AXIS_LOCK_AXES[lax] + " axis (locked)"
	if mode == "plane" and lax >= 0 and lax < 3:
		return AXIS_LOCK_PLANES[lax] + " plane (locked)"
	return "free"


static func axis_lock_axes(state: Dictionary) -> Array:
	"""Axes available for inference given the current lock ('free' -> all 3, 'plane' -> the 2 in the plane)."""
	var mode: String = state.get("lock_mode", "free")
	var lax: int = state.get("lock", -1)
	return [0, 1, 2] if mode != "plane" else [(lax + 1) % 3, (lax + 2) % 3]


static func axis_lock_plane_normal(state: Dictionary) -> Vector3:
	"""Normal of the active plane ('plane' -> locked axis vector, else ground Z)."""
	return Geo.axis_vector(state.get("lock", -1)) if state.get("lock_mode", "free") == "plane" else Vector3(0, 0, 1)


static func _aligned_axis(dir: Vector3) -> int:
	if dir.length_squared() < 0.5: return -1
	var k := dir.abs().max_axis_index()
	return k if absf(dir[k]) > 0.999 else -1


func dir_dest(screen: Vector2, ref: Vector3, dir: Vector3, exclude := "") -> Variant:
	"""Closest point on the line ref + dir * t to the cursor ray, snapped to grid when enabled."""
	var dir_v := dir.normalized()
	if dir_v.length_squared() < 0.5: return null
	var ray := ctx.pick.ray(screen)
	var d: Vector3 = ray.direction
	var bb := dir_v.dot(d)
	var den := 1.0 - bb * bb
	var t := 0.0
	if den > 0.06:
		var w0: Vector3 = ref - ray.origin
		t = (bb * d.dot(w0) - dir_v.dot(w0)) / den
	else:
		var under := ctx.pick.hit(screen)
		if not under.get("hit", false) or (exclude != "" and under.get("body", "") == exclude): return null
		t = (under["point"] - ref).dot(dir_v)
	t = ctx.pick.catch_along(t, ref + dir_v * t) if ctx.pick.grid_enabled() else roundf(t)   # I112 (was a bare snappedf: 1 ft jumps)
	return ref + dir_v * t


func axis_lock_guides(ref: Vector3, state: Dictionary, inferred_axis: int = -1) -> void:
	"""Draw the viewport axis/plane guide lines for the current lock state."""
	var mode: String = state.get("lock_mode", "free")
	var lax: int = state.get("lock", -1)
	ctx.view.guides(ref, lax if mode == "axis" else inferred_axis, lax if mode == "plane" else -1)


func perp_lock_guides(ref: Vector3, state: Dictionary, inferred_axis: int = -1) -> void:
	"""Draw axis/plane guides, plus a magenta dashed line when locked perpendicular off-axis."""
	if state.get("lock_mode", "free") == "perp":
		var pd: Vector3 = state.get("perp_dir", Vector3.ZERO)
		var ax := _aligned_axis(pd)
		if ax >= 0:
			ctx.view.guides(ref, ax, -1)
			ctx.view.clear_dashed()
			return
		ctx.view.guides(ref, -1, -1)
		if pd.length_squared() > 0.5:
			ctx.view.dashed(PackedVector3Array([ref - pd * 5000.0, ref + pd * 5000.0]), Palette.AXIS_LOCK_PLANE)
		return
	ctx.view.clear_dashed()
	axis_lock_guides(ref, state, inferred_axis)


func in_entered_group(op: Dictionary) -> void:
	var group := ctx.selection.context_assembly()
	if group != "": op["assembly"] = group


# ---------------------------------------------------------------- a box round boards, and its corners (Scale, Move)

const STICKS_OUT_MM := 0.6            # nearer than this, a mesh's end is the shape's own (a mesh lies up to 0.5 inside, H855)


func _axes_of(boards: Array) -> Array:
	"""One board's own axes (its stock frame), the same for several that turn alike, else red, green, blue."""
	var world := [Vector3(1, 0, 0), Vector3(0, 1, 0), Vector3(0, 0, 1)]
	var first: Array = []
	for b in boards:
		var frame := ctx.model.stock_frame(b)
		var axes: Array = []
		for a in frame.get("axes", []): axes.append(_v3(a).normalized())
		if axes.size() != 3: return world
		if first.is_empty(): first = axes
		elif not axes.all(func(v): return first.any(func(w): return absf(absf(v.dot(w)) - 1.0) < 1e-6)): return world
	if first.is_empty(): return world
	# keep it right-handed and pointing the way of red, green and blue where it can
	var out := []
	for v in first: out.append(v if v.dot(Vector3.ONE) >= -1e-9 else -v)
	if out[0].cross(out[1]).dot(out[2]) < 0: out[2] = -out[2]
	return out


func box_of(unit: Dictionary) -> Dictionary:
	"""{unit, axes, lo, hi, each: {board: [lo, hi]}}: the box along `axes` round what scales, and each board's own."""
	var axes := _axes_of(unit.boards)
	var lo := [INF, INF, INF]
	var hi := [-INF, -INF, -INF]
	var each := {}
	for b in unit.shown:
		var blo := [INF, INF, INF]
		var bhi := [-INF, -INF, -INF]
		for p in ctx.model.triangles(b):
			for i in 3:
				var x: float = p.dot(axes[i])
				blo[i] = minf(blo[i], x)
				bhi[i] = maxf(bhi[i], x)
		if blo[0] == INF: continue
		var facts := _facts(b, ctx.model.triangles(b))
		if not facts.is_empty():        # a mesh lies a little inside a curve; its ends are where the shape's are
			for i in 3:
				var j := _box_axis(facts, axes, i)
				if j < 0: continue
				var same: bool = _v3(facts.axes[i]).dot(axes[j]) > 0.0
				blo[j] = facts.whole[0][i] if same else -facts.whole[1][i]
				bhi[j] = facts.whole[1][i] if same else -facts.whole[0][i]
		each[b] = [blo, bhi]
		if not unit.boards.has(b): continue
		for i in 3:
			lo[i] = minf(lo[i], blo[i])
			hi[i] = maxf(hi[i], bhi[i])
	if lo[0] == INF: return {}
	return {"unit": unit, "axes": axes, "lo": lo, "hi": hi, "each": each}


static func _is_corner(h: Vector3i) -> bool:
	return h.x != 0 and h.y != 0 and h.z != 0


static func _nonzero(h: Vector3i) -> Array:
	"""The axes a handle sits off the middle of: one for a side, two for an edge, three for a corner."""
	var out := []
	for i in 3:
		if h[i] != 0: out.append(i)
	return out


static func point_of(box: Dictionary, h: Vector3i) -> Vector3:
	"""A handle's place: per axis, the low end (-1), the middle (0) or the high end (1) of the box."""
	var p := Vector3.ZERO
	for i in 3:
		var x: float = box.lo[i] if h[i] < 0 else box.hi[i] if h[i] > 0 else (box.lo[i] + box.hi[i]) * 0.5
		p += box.axes[i] * x
	return p


static func handles() -> Array:
	"""The eight corners, the twelve edges' middles and the six sides' middles."""
	var out := []
	for x in [-1, 1]:
		for y in [-1, 1]:
			for z in [-1, 1]: out.append(Vector3i(x, y, z))
	for i in 3:
		for j in range(i + 1, 3):
			for s in [-1, 1]:
				for t in [-1, 1]:
					var h := Vector3i.ZERO
					h[i] = s
					h[j] = t
					out.append(h)
	for i in 3:
		for s in [-1, 1]:
			var h := Vector3i.ZERO
			h[i] = s
			out.append(h)
	return out


static func _v3(a: Array) -> Vector3:
	return Vector3(float(a[0]), float(a[1]), float(a[2]))


static func _box_axis(facts: Dictionary, axes: Array, i: int) -> int:
	"""Which of the box's axes a board's own axis `i` lies along, or -1."""
	for j in 3:
		if absf(absf(_v3(facts.axes[i]).dot(axes[j])) - 1.0) < 1e-6: return j
	return -1


func _facts(b: String, tris: PackedVector3Array) -> Dictionary:
	"""The worker’s dimensions and how far the finished board reaches along its own axes."""
	var facts := ctx.model.scale_facts(b)
	if facts.is_empty(): return {}
	var whole := [[INF, INF, INF], [-INF, -INF, -INF]]
	for i in 3:
		var a := _v3(facts.axes[i])
		for p in tris:
			whole[0][i] = minf(whole[0][i], p.dot(a))
			whole[1][i] = maxf(whole[1][i], p.dot(a))
		# the mesh lies a little inside a curve: where nothing sticks out, the shape's exact box
		for s in 2:
			if absf(whole[s][i] - facts.box[s][i]) < STICKS_OUT_MM: whole[s][i] = facts.box[s][i]
	facts["whole"] = whole
	return facts


func handle_at(box: Dictionary, screen: Vector2, among: Array, within_px: float) -> Vector3i:
	"""The one of these handles nearest the pointer, zero when none is near; where two meet, the corner, then the edge."""
	var best := Vector3i.ZERO
	var best_d := within_px
	for h: Vector3i in among:
		var s := ctx.pick.project(point_of(box, h))
		if s.behind: continue
		var d: float = s.screen.distance_to(screen)
		if d < best_d or (absf(d - best_d) < 1e-6 and _nonzero(h).size() > _nonzero(best).size()):
			best_d = d
			best = h
	return best

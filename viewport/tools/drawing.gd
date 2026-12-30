extends "res://tools/tool.gd"
## What every tool that draws a shape on a plane shares (H877, I166): the one drawing plane (draw_plane.gd) and its
## wiring into keys, pointer, typed values, the tip and the hint.
##
## A drawing tool extends this and answers the shape's half: `started`, `reset_shape`, `shape_move`, `shape_click`,
## `shape_plane`, `shape_hint`, `shape_takes`, `shape_typed`, `shape_keep_typed`, `shape_label`, `shape_value`, and where it has them
## `hover`, `free_pick`, `shape_tip`, `shape_toolbar_hint`, `shape_key`, `shape_enter`, `axes_now`.
## Entry points: start_pick, turn_to_lock, turn_shape, turn_by_arrow, board_for, stand_on, note_lands, typed_pair.

const DrawPlane := preload("res://draw_plane.gd")
const ARROW_KEYS := [KEY_RIGHT, KEY_LEFT, KEY_UP, KEY_DOWN]

var draw_plane: DrawPlane
var lands := {}        # on an axis-locked plane: the board face the shape so far lies on, {body, normal, point} (H788)
var _over := {}        # before the first click: the pick under the pointer, for the plane's grid (T621)


func setup_context(context: ToolContext) -> void:
	super.setup_context(context)
	if ctx.draw_plane == null:
		var made := DrawPlane.new()
		made.setup(context)
		ctx.draw_plane = made
	draw_plane = ctx.draw_plane


func reset() -> void:
	drop_turn_grid()
	reset_shape()
	forget_last()
	press_reset()
	lands = {}
	_over = {}
	if draw_plane != null: draw_plane.end_gesture()


func chosen() -> void:
	ctx.view.drawings_in_wood(true)      # and the plane stays from one drawing tool to the next


func document_changed(_idle: bool) -> void:
	ctx.view.drawings_in_wood(true)


func esc_lets_go() -> bool:
	if busy() or not draw_plane.held(): return false
	draw_plane.drop()
	return true


func busy() -> bool:
	return started() or draw_plane.is_tilting()


func lock_now() -> String:
	var own := super.lock_now()
	var held := draw_plane.label()
	return held if own == "free" and held != "" else own


func keys_now() -> Dictionary:
	var out := {"axes": axes_now(), "tab": draw_plane.tab_word(not started())}
	var s = get("state")
	if not (s is Dictionary and s.get("lock_mode", "free") != "free"): out["locked"] = draw_plane.locked_pair()
	return out


func takes() -> Array:
	return draw_plane.takes(shape_takes())


func accepts(ch: String) -> bool:
	return (super.accepts(ch) or ch == "°") if draw_plane.is_tilting() else super.accepts(ch)


func typed(txt: String) -> void:
	if not draw_plane.typed(txt): shape_typed(txt)


func enter_pressed() -> void:
	if not draw_plane.enter_pressed(): shape_enter()


func key(e: InputEventKey) -> bool:
	if draw_plane.tab_key(e, not started()):
		if draw_plane.is_tilting():      # the box is the angle's now
			shape_keep_typed()
			ctx.ui.clear_typed()
		forget_last()      # tilting is the next gesture
		return true
	if not started() and draw_plane.lock_key(e):
		var screen := ctx.pick.cursor()
		mouse_moved(screen)
		ctx.ui.refresh_hint()
		ctx.ui.refresh_tip(screen)
		return true
	return shape_key(e)


func mouse_moved(screen: Vector2) -> void:
	press_moved(screen)
	if started():
		shape_move(screen)
	elif draw_plane.mouse_moved(screen):
		_over = draw_plane.pick_point(screen) if draw_plane.has_plane() else {}
	else:
		_over = hover(screen)
		draw_plane.show_at(_over)


func click(screen: Vector2) -> void:
	if not started() and draw_plane.click(screen): return
	shape_click(screen)


func drawing_plane() -> Dictionary:
	return shape_plane() if started() else draw_plane.idle_plane(_over)


func hint() -> String:
	return draw_plane.hint(shape_hint())


func tip() -> String:
	return draw_plane.tip(shape_tip()) + lands_tip()


func toolbar_hint() -> String:
	return draw_plane.toolbar_hint(shape_toolbar_hint())


func vcb_label() -> String:
	return draw_plane.vcb_label(shape_label())


func vcb_value() -> String:
	return draw_plane.vcb_value("" if draw_plane.is_tilting() else shape_value())


# ---------------- where a shape goes ----------------

## Where a first click would start a shape, and on what plane: the locked or tilted one, else `free_pick`.
func start_pick(screen: Vector2) -> Dictionary:
	if draw_plane.fixes_the_plane(): return draw_plane.pick_fixed(screen)
	var p := draw_start(screen)
	if draw_plane.lock.has("axis"): return draw_plane.square(p)
	return free_pick(p, screen)


# ---------------- a shape that turns its plane (H884) ----------------

const PLANE_KEYS := ["n", "on", "tilted", "xdir", "touch"]

## What a shape under way keeps of its plane, to go back to when an arrow lets go.
func plane_of(shape: Dictionary) -> Dictionary:
	var out := {"turned": draw_plane.turned}
	for key in PLANE_KEYS: out[key] = shape[key]
	return out


## Put the shape back on the plane `plane_of` gave.
func go_back(shape: Dictionary) -> void:
	for key in PLANE_KEYS: shape[key] = shape["start"][key]
	draw_plane.turned = shape["start"]["turned"]


## Turn the shape onto the plane with normal `n`, off the board and tilt it started on; `why` ends "plane turned ...".
func turn_shape(shape: Dictionary, n: Vector3, why: String) -> void:
	draw_plane.turned = {"normal": n, "why": why}
	shape.merge({"n": n, "on": "", "tilted": false, "xdir": Vector3.ZERO, "touch": {}}, true)


## After an arrow key with a shape under way (tool.gd `axis_lock_key`), for a shape that has gone through `points`: a plane
## lock stands it in that plane; an axis lock that points straight out of its plane turns the plane to hold the axis. A
## run of lines stays in one plane, so where no plane holds them all, `refused` says so in the shape: draw nothing.
func turn_to_lock(shape: Dictionary, points: PackedVector3Array) -> void:
	go_back(shape)
	shape["refused"] = ""
	var mode: String = shape.get("lock_mode", "free")
	if mode not in ["axis", "plane"]: return
	var axis := Geo.axis_vector(shape["lock"])
	if mode == "plane":
		if points.size() > 1:
			shape["lock_mode"] = "free"
			shape.erase("lock")
			ctx.ui.show_status("A chain stays in its first plane")
		elif absf(axis.dot(shape["n"])) < 0.999:
			turn_shape(shape, axis if axis.dot(ctx.pick.ray(ctx.pick.cursor()).direction) < 0.0 else -axis,
				"square to %s" % DrawPlane.LOCK_PLANES[shape["lock"]])
	elif lock_dir(shape, shape["n"]) == Vector3.ZERO:
		var n := draw_plane.through(points + PackedVector3Array([points[-1] + axis * 100.0]))
		if n != Vector3.ZERO:
			turn_shape(shape, n, "to hold the %s axis" % AXIS_LOCK_AXES[shape["lock"]])
			return
		shape["refused"] = "The %s axis points out of the plane these lines are in: end them (Esc) and start there" % AXIS_LOCK_AXES[shape["lock"]]
		ctx.ui.show_status(shape["refused"])


## An arrow with a shape under way that has gone through one point, `start` (Circle, Polygon, Rectangle; T643): stand it
## square to that arrow's axis through `start`; the same arrow again, or Down, puts it back. The turn ends with the shape,
## and a plane locked before stays as it was underneath. True = the key was an arrow.
func turn_by_arrow(shape: Dictionary, e: InputEventKey, start: Vector3) -> bool:
	if e.keycode not in ARROW_KEYS or e.echo or e.ctrl_pressed or e.meta_pressed or e.alt_pressed: return false
	var axis: int = ARROW_AXES.get(e.keycode, -1)
	if axis >= 0 and not (shape.get("lock_mode", "free") == "plane" and shape["lock"] == axis):
		shape["lock_mode"] = "plane"
		shape["lock"] = axis
	else:
		shape["lock_mode"] = "free"
		shape.erase("lock")
	turn_to_lock(shape, PackedVector3Array([start]))
	shape["turn_grid"] = true
	var held: Dictionary = draw_plane.lock      # the grid: the held arrow's, turned or already square to it, else the lock's
	if shape["lock_mode"] == "plane": ctx.view.guides(start, -1, int(shape["lock"]))
	elif held.has("axis"): ctx.view.guides(start, -1, int(held["axis"]))
	else: ctx.view.clear_guides()
	return true


## The shape is done or given up: the grid an arrow tinted goes with it.
func drop_turn_grid() -> void:
	var shape = get("state")
	if shape is Dictionary and shape.has("turn_grid"): ctx.view.clear_guides()


## After a turn: the words that name the plane.
func refresh_turn() -> void:
	ctx.ui.refresh_hint()
	ctx.ui.refresh_tip(ctx.pick.cursor())


## The board a locked, turned, or unattached plane puts the shape on (H788, H930): `shape` is the tool's state, `samples` points over it.
func board_for(shape: Dictionary, start: Vector3, samples: PackedVector3Array) -> Dictionary:
	if shape.is_empty() or shape.get("on", "") != "" or shape.get("tilted", false): return {}
	if not shape.has("board_cache"): shape["board_cache"] = {}
	return draw_plane.board_under(start, samples, shape.get("clicked", ""), shape["board_cache"], shape.get("n", Vector3.ZERO))


## Put the shape on the board `board_for` found, if any.
func stand_on(shape: Dictionary, board: Dictionary) -> void:
	if board.is_empty(): return
	shape["n"] = board["normal"]
	shape["on"] = board["body"]


## Say in the tip which board the shape would be on.
func note_lands(board: Dictionary) -> void:
	if board.get("body", "") == lands.get("body", ""): return
	lands = board
	ctx.ui.refresh_tip(ctx.pick.cursor())


func lands_tip() -> String:
	return "" if lands.is_empty() else "\non " + draw_plane.face_name(lands)


## Two typed sizes, `along,up` or `width,height`, as [first, second] each with its sign: a size goes the way the pointer is
## (`at`, its place along the plane's two directions) and a minus the other way (H695). [] when it isn't a pair.
static func typed_pair(txt: String, at: Vector2) -> PackedFloat64Array:
	var parts := txt.split(",")
	if parts.size() != 2: return PackedFloat64Array()
	var out := PackedFloat64Array()
	for i in 2:
		if not parts[i].strip_edges().is_valid_float(): return PackedFloat64Array()
		out.append(float(parts[i]) * (-1.0 if at[i] < 0.0 else 1.0))
	return out


## The directions a typed pair is measured in on a plane: along it, and up it.
static func pair_axes(n: Vector3, xdir: Vector3) -> Array:
	return Geo.plane_basis(n) if xdir == Vector3.ZERO else [xdir, n.cross(xdir).normalized()]


static func disc_samples(centre: Vector3, n: Vector3, radius: float) -> PackedVector3Array:
	var b := Geo.plane_basis(n)
	var out := PackedVector3Array([centre])
	for ring in [0.3, 0.6, 0.9]:
		for i in 16:
			out.append(centre + (Vector3(b[0]) * cos(TAU * i / 16) + Vector3(b[1]) * sin(TAU * i / 16)) * radius * ring)
	return out


static func stroke_samples(points: PackedVector3Array) -> PackedVector3Array:
	var out := PackedVector3Array()
	for i in range(1, points.size()):
		for k in 8:
			out.append(points[i - 1].lerp(points[i], (k + 0.5) / 8.0))
	return out


# ---------------- the shape's half: what a tool answers ----------------

## A shape is under way, from its first click.
func started() -> bool:
	return false


func reset_shape() -> void:
	pass


## The pick for a first click with nothing locked or tilted, given the pick under the pointer.
func free_pick(p: Dictionary, _screen: Vector2) -> Dictionary:
	return p


## The pointer before the first click; returns what a click would start on.
func hover(screen: Vector2) -> Dictionary:
	var p := start_pick(screen)
	ctx.view.marker(p)
	return p


func shape_move(_screen: Vector2) -> void:
	pass


func shape_click(_screen: Vector2) -> void:
	pass


func shape_plane() -> Dictionary:
	return {}


func shape_hint() -> String:
	return ""


func shape_tip() -> String:
	return ""


func shape_toolbar_hint() -> String:
	return ""


func shape_takes() -> Array:
	return []


func shape_typed(_txt: String) -> void:
	pass


## Tab is about to empty the box for the tilt's angle: keep what was typed before it, if it counts without Return.
func shape_keep_typed() -> void:
	pass


func shape_enter() -> void:
	pass


func shape_key(_e: InputEventKey) -> bool:
	return false


func shape_label() -> String:
	return "Distance"


func shape_value() -> String:
	return ""


## The arrows lock an axis of the shape under way.
func axes_now() -> bool:
	return false

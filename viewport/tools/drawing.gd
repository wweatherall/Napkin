extends "res://tools/tool.gd"
## What every tool that draws a shape on a plane shares (H877, I166): the one drawing plane (draw_plane.gd) and its
## wiring into keys, pointer, typed values, the tip and the hint.
##
## A drawing tool extends this and answers the shape's half: `started`, `reset_shape`, `shape_move`, `shape_click`,
## `shape_plane`, `shape_hint`, `shape_takes`, `shape_typed`, `shape_label`, `shape_value`, and where it has them
## `hover`, `free_pick`, `shape_tip`, `shape_toolbar_hint`, `shape_key`, `shape_enter`, `axes_now`.
## Entry points: start_pick, board_for, stand_on, note_lands.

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
	reset_shape()
	forget_last()
	press_reset()
	lands = {}
	_over = {}
	if draw_plane != null: draw_plane.end_gesture()


func chosen() -> void:
	pass      # the plane stays from one drawing tool to the next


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
		forget_last()      # tilting is the next gesture
		return true
	if not started() and draw_plane.lock_key(e, true):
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


## The board a locked plane puts the shape on (H788): `shape` is the tool's state, `samples` points over it.
func board_for(shape: Dictionary, start: Vector3, samples: PackedVector3Array) -> Dictionary:
	if shape.is_empty() or shape.get("on", "") != "" or shape.get("tilted", false): return {}
	if not shape.has("board_cache"): shape["board_cache"] = {}
	return draw_plane.board_under(start, samples, shape.get("clicked", ""), shape["board_cache"])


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

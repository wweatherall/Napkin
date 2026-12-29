extends RefCounted
## Orbit, pan and zoom for mouse and trackpad (T113), and Zoom to fit (H787).
##
## Owns orbit target, angles, distance, drag state and live tunables (`trackpad_px`, `zoom_step`); zooms toward cursor
## via `m.pick`; `handle_input` returns false for non-camera events (left button, plain motion).
## Entry points: handle_input, update_camera, zoom_to_fit, fit_opened.

const PreferenceDefaults := preload("res://preferences.gd").DEFAULTS["tuning"]
const Geo := preload("res://tool_geometry.gd")

var m
var camera: Camera3D
var grid_mat: ShaderMaterial
var grid
const START_TARGET := Vector3(0.25, 0.2, -0.15)
const START_DIST := 2.0
var target := START_TARGET
var yaw := deg_to_rad(-38.0)
var pitch := deg_to_rad(-26.0)
var dist := START_DIST
var orbiting := false
var panning := false

const TRACKPAD_PX := PreferenceDefaults["TRACKPAD_PX"]
var trackpad_px := TRACKPAD_PX
const FLY_SPEED := PreferenceDefaults["FLY_SPEED"]
const TURN_SPEED_DEG := 90.0
const FLY_MIN_SPEED := 0.25
const FLY_MAX_DELTA := 0.1           # one slow frame never throws the view (T573)
var fly_speed := FLY_SPEED
var _held_fly := {}                  # physical keycode (W/A/S/D) -> true

const ZOOM_STEP := PreferenceDefaults["ZOOM_STEP"]
const ZOOM_MAX_STEPS := 3.0  # tunable: One scroll event never zooms more than this many notches. (I30)
const DIST_MIN := 0.05       # metres: the closest the camera comes to its target
const DIST_MAX := 50.0
var zoom_step := ZOOM_STEP
var _pointer := Vector2(-1, -1)      # where the last pointer motion was (H655)
var _wheel_at := Vector2(-1, -1)     # the position the last scroll event carried
var _moved_since_wheel := false


var pres             # presenter.gd: the boards' surfaces (`body_tris`) and drawn profiles, for Zoom to fit
var sel              # selection.gd: what's selected, and what's hidden (`is_hidden`)
var fit_on_open := true      # a model opens fitted; main turns it off in test mode, where each test sets its view
var _fit_pending := false
var properties_panel: Control
var _fit_shift := 0.0        # sideways camera displacement per metre of orbit distance
var view_area := Callable()  # ui.view_area: what the toolbar and the status bar leave of the window (H880)
const FIT_MARGIN := 1.1      # tunable [Zoom to fit margin]: Zoom to fit leaves this much room round what it frames (1 = touching the edges). (H787)


func _init(main) -> void:
	m = main


## H787: View > Zoom to fit (Shift+Z), as SketchUp's Zoom Extents: the selection if there is one, else everything
## shown (boards and drawings; hidden ones only while Hidden geometry shows them). The view keeps its direction. An
## empty model goes back to the starting view. Returns what it framed: "selection", "model" or "" (empty).
func zoom_to_fit(whole := false) -> String:
	var ids: Array = [] if whole else sel.selection.filter(func(id): return _points_of(id).size() > 0)
	var framed := "selection" if not ids.is_empty() else "model"
	if ids.is_empty():
		ids = pres.body_tris.keys() + pres.profiles.rects.keys() + pres.profiles.loose_lines.keys()
		ids = ids.filter(func(id): return not sel.is_hidden(id))
	var box := AABB()
	var any := false
	for id in ids:
		for p in _points_of(id):
			var g := Geo.m2g(p)
			if any: box = box.expand(g)
			else: box = AABB(g, Vector3.ZERO); any = true
	if not any:
		target = START_TARGET
		dist = START_DIST
		update_camera()
		return ""
	var vp: Viewport = camera.get_viewport() if camera != null else null
	var size := vp.get_visible_rect().size if vp != null else Vector2(1280, 720)
	var tan_v := tan(deg_to_rad(camera.fov if camera != null else 45.0) / 2.0)
	var tan_h := tan_v * maxf(size.x, 1.0) / maxf(size.y, 1.0)
	var width := 1.0
	if properties_panel != null and properties_panel.visible:
		width = minf(1.0, maxf(properties_panel.get_global_rect().position.x, 1.0) / maxf(size.x, 1.0))
	# Pan to centre the model in the remaining width, even if Properties covers the window centre.
	# The left edge is the tighter limit: the pan leaves this fraction of the distance to its plane.
	var horizontal := sin(atan(tan_h)) * width
	# The turning point stays halfway up the window, so the nearer bar decides (H880: a leg's top was behind the toolbar)
	var clear := size.y / 2.0
	if view_area.is_valid():
		var area: Rect2 = view_area.call()
		clear = clampf(minf(clear - area.position.y, area.end.y - clear), clear * 0.25, clear)
	var half_v := atan(tan_v * clear / maxf(size.y / 2.0, 1.0))
	var radius := maxf(box.size.length() / 2.0, 0.001)
	target = box.get_center()
	dist = clampf(radius * FIT_MARGIN / minf(sin(half_v), horizontal), DIST_MIN, DIST_MAX)
	_fit_shift = tan_h * (1.0 - width)
	place_camera()
	return framed


func _points_of(id) -> PackedVector3Array:
	"""A board's surface or a drawing's points, model mm (empty for anything else, and for a drawing used up by a pull: it
	is kept but not shown, H880)."""
	var id_s := str(id)
	if pres.body_tris.has(id_s): return pres.body_tris[id_s]      # not its corners: a round board has two, on its seam
	if pres.profiles.drawing_owner(id_s) == null: return PackedVector3Array()
	if pres.profiles.rects.has(id_s): return pres.profiles.rects[id_s].get("pts", PackedVector3Array())
	var line: Dictionary = pres.profiles.loose_lines.get(id_s, {})
	if line.is_empty(): return PackedVector3Array()
	return line.get("pts", PackedVector3Array([line.a, line.b]))


func model_opened(adopt: bool) -> void:
	"""A model opened: it is fitted once its boards are shown (fit_opened)."""
	if adopt and fit_on_open: _fit_pending = true


func fit_opened() -> void:
	"""An answer was shown: the first after opening fits the model (H787: a small part opened as a speck)."""
	if not _fit_pending: return
	_fit_pending = false
	zoom_to_fit(true)


func set_fly_key(phys: int, down: bool) -> void:
	if down:
		_held_fly[phys] = true
	else:
		_held_fly.erase(phys)


func stop_fly() -> void:
	_held_fly.clear()


func is_flying() -> bool:
	return not _held_fly.is_empty()


func step_fly(delta: float, shift: bool) -> bool:
	"""Level camera flight (WASD) or vertical/orbit turn (Shift+WASD). Moves target with camera so tilt & dist hold."""
	if _held_fly.is_empty() or delta <= 0.0:
		return false
	delta = minf(delta, FLY_MAX_DELTA)
	var fwd := Vector3(-sin(yaw), 0.0, -cos(yaw))
	var right := Vector3(cos(yaw), 0.0, -sin(yaw))
	var speed := maxf(dist * fly_speed, FLY_MIN_SPEED)
	var moved := false
	if shift:
		var up := 0.0
		if _held_fly.has(KEY_W): up += 1.0
		if _held_fly.has(KEY_S): up -= 1.0
		if up != 0.0:
			target.y += up * speed * delta
			moved = true
		var turn := 0.0
		if _held_fly.has(KEY_D): turn += 1.0      # D orbits right round the model (yaw +=); A orbits left (T573)
		if _held_fly.has(KEY_A): turn -= 1.0
		if turn != 0.0:
			yaw += turn * deg_to_rad(TURN_SPEED_DEG) * delta
			moved = true
	else:
		var move := Vector3.ZERO
		if _held_fly.has(KEY_W): move += fwd
		if _held_fly.has(KEY_S): move -= fwd
		if _held_fly.has(KEY_D): move += right
		if _held_fly.has(KEY_A): move -= right
		if move.length_squared() > 0.0:
			target += move.normalized() * speed * delta
			moved = true
	if moved:
		place_camera()
	return moved


func handle_input(e: InputEvent) -> bool:
	if e is InputEventMouseButton:
		if e.button_index in [MOUSE_BUTTON_MIDDLE, MOUSE_BUTTON_RIGHT]:
			orbiting = e.pressed and not shift_held(e)
			panning = e.pressed and shift_held(e)
		elif e.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN] and e.pressed:
			# zoom by how much was scrolled: a smooth-scrolling mouse (MX Master) sends many small steps per notch
			var amount := clampf(e.factor if e.factor > 0.0 else 1.0, 0.0, ZOOM_MAX_STEPS)
			var step := pow(zoom_step, amount)
			_zoom(step if e.button_index == MOUSE_BUTTON_WHEEL_UP else 1.0 / step, _wheel_point(e.position))
		else:
			return false
	elif e is InputEventPanGesture:
		# trackpad (and Magic Mouse) two-finger drag: orbit; with Shift, pan. A wheel mouse sends wheel buttons instead.
		if e.shift_pressed:
			var k := dist * 0.0012 * trackpad_px
			target += (-camera.global_transform.basis.x * e.delta.x + camera.global_transform.basis.y * e.delta.y) * k
		else:
			yaw -= e.delta.x * 0.008 * trackpad_px
			pitch = clampf(pitch - e.delta.y * 0.008 * trackpad_px, -1.5, 1.5)
		place_camera()
	elif e is InputEventMagnifyGesture:
		_zoom(1.0 / maxf(e.factor, 0.01), e.position)      # pinch out = closer, toward the cursor
	elif e is InputEventMouseMotion:
		_pointer = e.position
		_moved_since_wheel = true
		# Shift is looked at while dragging too (SketchUp, G03): the mouse's middle button may not carry it, or it comes a moment later (H510)
		if orbiting or panning:
			panning = shift_held(e)
			orbiting = not panning
		if orbiting:
			yaw -= e.relative.x * 0.008
			pitch = clampf(pitch - e.relative.y * 0.008, -1.5, 1.5)
			place_camera()
		elif panning:
			var k := dist * 0.0012
			target += (-camera.global_transform.basis.x * e.relative.x + camera.global_transform.basis.y * e.relative.y) * k
			place_camera()
		else:
			return false
	else:
		return false
	return true


func shift_held(e: InputEventWithModifiers) -> bool:
	"""Shift is down: on this event, or on the keyboard (a mouse driver can send its middle button without the modifier)."""
	return e.shift_pressed or Input.is_key_pressed(KEY_SHIFT)


func _wheel_point(at: Vector2) -> Vector2:
	"""Where a scroll zooms toward. A smooth-scrolling mouse keeps sending the position its scroll began at while the
	pointer moves on (H655: bundle 2026-12-19 202342, 90 px stale), so a scroll that repeats the last one's position
	after the pointer has moved zooms toward the pointer instead."""
	var stale := at == _wheel_at and _moved_since_wheel and _pointer.x >= 0.0
	_wheel_at = at
	_moved_since_wheel = false
	return _pointer if stale else at


## I113: the zoom keeps the point under the cursor; the ground only from above and in sight; the live pointer.
func _zoom(f: float, screen: Vector2) -> void:
	var new_dist := clampf(dist * f, DIST_MIN, DIST_MAX)
	var p := _zoom_point(screen) if f < 1.0 else {}
	if not p.is_empty():
		# The point under the cursor stays under it: the camera moves straight toward it by as much as the distance
		# shrank, so it never passes it, nor slides on once the distance stops at DIST_MIN (H655: under the grid).
		var at := Geo.m2g(p["point"])
		target = at + (target - at) * (new_dist / dist)
	dist = new_dist
	place_camera()


func _zoom_point(screen: Vector2) -> Dictionary:
	"""What a zoom in heads for: the board under the cursor, or the ground where it's in sight; else {} (straight in).
	The ground counts only seen from above and within the grid's fade (H655: from under it every scroll caught on its
	underside; near the horizon it pulled the camera a kilometre)."""
	var p: Dictionary = m.pick(screen)
	if not p.get("hit", false): return {}
	if p.get("ground", false):
		var eye := camera.global_position
		if eye.y <= 0.0: return {}
		if eye.distance_to(Geo.m2g(p["point"])) > dist * 3.5 + 1.5: return {}   # the grid's fade_end (update_camera)
	return p


func face(at: Vector3, normal: Vector3) -> void:
	"""Look straight at a plane (model mm), from the side of it the camera is on; as far away as now."""
	var n := Geo.m2g(normal).normalized()
	var middle := Geo.m2g(at)
	if n.dot(camera.position - middle) < 0.0: n = -n
	target = middle
	pitch = clampf(-asin(clampf(n.y, -1.0, 1.0)), -PI * 0.499, PI * 0.499)
	if Vector2(n.x, n.z).length() > 1e-3: yaw = atan2(n.x, n.z)      # over or under a flat drawing the turn stays as it was
	update_camera()


func update_camera() -> void:
	"""Set a fresh view centred on the target."""
	_fit_shift = 0.0
	place_camera()


func place_camera() -> void:
	"""Apply a gesture, keeping the framing chosen by Zoom to fit."""
	var off := Vector3(0, 0, dist).rotated(Vector3.RIGHT, pitch).rotated(Vector3.UP, yaw)
	camera.position = target + off
	camera.look_at(target, Vector3.UP)
	# Keep the model as the pivot through an orbit. Scaling the shift with distance also keeps a zoom on its pick.
	# translate_object_local rewrites the basis even for a zero shift, changing later rays on exact edges.
	if _fit_shift != 0.0:
		camera.position += camera.basis.x * (dist * _fit_shift)
	if grid_mat != null:       # the grid fades out past a few orbit distances (no shimmer toward the horizon)
		var fade := Vector2(dist * 1.5 + 0.5, dist * 3.5 + 1.5)  # tunable [Grid fade]: Where the grid starts and finishes fading out. (W12)
		grid_mat.set_shader_parameter("fade_start", fade.x)
		grid_mat.set_shader_parameter("fade_end", fade.y)
	if grid != null:
		var vp: Viewport = camera.get_viewport() if camera != null else null
		var vp_h := maxf(240.0, float(vp.get_visible_rect().size.y)) if vp != null else 720.0
		var fov_deg := camera.fov if camera != null else 45.0
		grid.update_zoom(dist, vp_h, fov_deg)

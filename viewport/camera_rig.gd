extends RefCounted
## Orbit, pan and zoom for mouse and trackpad (T113).
##
## Owns orbit target, angles, distance, drag state and live tunables (`trackpad_px`, `zoom_step`); zooms toward cursor
## via `m.pick`; `handle_input` returns false for non-camera events (left button, plain motion).
## Entry points: handle_input, update_camera.

const PreferenceDefaults := preload("res://preferences.gd").DEFAULTS["tuning"]
const Geo := preload("res://tool_geometry.gd")

var m
var camera: Camera3D
var grid_mat: ShaderMaterial
var grid
var target := Vector3(0.25, 0.2, -0.15)
var yaw := deg_to_rad(-38.0)
var pitch := deg_to_rad(-26.0)
var dist := 2.0
var orbiting := false
var panning := false

const TRACKPAD_PX := PreferenceDefaults["TRACKPAD_PX"]
var trackpad_px := TRACKPAD_PX

const ZOOM_STEP := PreferenceDefaults["ZOOM_STEP"]
const ZOOM_MAX_STEPS := 3.0  # tunable: One scroll event never zooms more than this many notches. (I30)
const DIST_MIN := 0.05       # metres: the closest the camera comes to its target
const DIST_MAX := 50.0
var zoom_step := ZOOM_STEP
var _pointer := Vector2(-1, -1)      # where the last pointer motion was (H655)
var _wheel_at := Vector2(-1, -1)     # the position the last scroll event carried
var _moved_since_wheel := false


func _init(main) -> void:
	m = main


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
		update_camera()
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
			update_camera()
		elif panning:
			var k := dist * 0.0012
			target += (-camera.global_transform.basis.x * e.relative.x + camera.global_transform.basis.y * e.relative.y) * k
			update_camera()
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
	update_camera()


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


func update_camera() -> void:
	var off := Vector3(0, 0, dist).rotated(Vector3.RIGHT, pitch).rotated(Vector3.UP, yaw)
	camera.position = target + off
	camera.look_at(target, Vector3.UP)
	if grid_mat != null:       # the grid fades out past a few orbit distances (no shimmer toward the horizon)
		var fade := Vector2(dist * 1.5 + 0.5, dist * 3.5 + 1.5)  # tunable [Grid fade]: Where the grid starts and finishes fading out. (W12)
		grid_mat.set_shader_parameter("fade_start", fade.x)
		grid_mat.set_shader_parameter("fade_end", fade.y)
	if grid != null:
		var vp: Viewport = camera.get_viewport() if camera != null else null
		var vp_h := maxf(240.0, float(vp.get_visible_rect().size.y)) if vp != null else 720.0
		var fov_deg := camera.fov if camera != null else 45.0
		grid.update_zoom(dist, vp_h, fov_deg)

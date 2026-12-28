extends Node
## The ground grid and the axes (H487, P3 of docs/proposals/presenter-split.md), `m.pres.grid`: the grid shader quad,
## the model axes (solid positive, negative with gaps at round lengths, H440/H450), zoom (the grid's unit ladder and
## fade follow the camera) and the negative axes' gap materials.

const PreferenceDefaults := preload("res://preferences.gd").DEFAULTS["tuning"]
const Units := preload("res://units.gd")
const Geo := preload("res://tool_geometry.gd")
const Palette := preload("res://palette.gd")
const LINE_SHADER := preload("res://line.gdshader")
const GRID_LINE_PX := 1.0  # tunable: Width of grid lines, in points. (W12)
const GRID_MIN_PX := 8.0        # minimum on-screen spacing between grid lines before stepping up the unit ladder
const GRID_FADE_RANGE := 2.5    # ratio over which the next finer grid level fades in (min_px .. min_px * fade_range)
const GRID_EXTENT_M := 250.0    # half-size of the ground quad in metres (past max fade_end)
const MINOR_ALPHA := 0.45
const MAJOR_ALPHA := 0.95
const AXIS_LINE_PX := 1.75  # tunable: Width of the red/green/blue axes when Bright, in points. (W12)
const QUIET_AXIS_PX := 1.0  # tunable: Width of the axes when Quiet, in points. (T577)
const AXIS_GAP_FRAC := PreferenceDefaults["AXIS_GAP_FRAC"]
static var axis_gap_frac := AXIS_GAP_FRAC   # the live value: preferences.json AXIS_GAP_FRAC (H450); 0 = solid axes
static var _gap_mat_refs: Array[WeakRef] = []   # every presenter's negative-axis materials, so a preference edit reaches them
const GRID_EXTENT := 2000.0   # mm: legacy ground extent kept for reference
const AXIS_EXTENT := 10000.0  # mm: axes run 10 m each way so they don't visibly end at normal zoom
const GRID_SHADER_CODE := """
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_mix, shadows_disabled;

uniform vec4 color : source_color = vec4(0.62, 0.66, 0.7, 1.0);
uniform float width_px = 1.0;
// Seven spacings from the model's unit ladder and one final coarse spacing.
uniform float grid_spacings_mm[8];
uniform vec2 grid_styles[8];   // opacity, line width multiplier
uniform float fade_start = 0.0;
uniform float fade_end = 0.0;
uniform float axis_extent_mm = 10000.0;   // the axes' length: past it the grid draws its own line along them

varying vec3 world_pos;
varying float view_dist;

void vertex() {
	vec4 wp = MODEL_MATRIX * vec4(VERTEX, 1.0);
	world_pos = wp.xyz;
	view_dist = -(VIEW_MATRIX * wp).z;
}

float grid_line_coverage(vec2 pos_mm, vec2 fw_mm, float spacing_mm, float line_w_px, vec2 axis_mask) {
	vec2 coord = pos_mm / spacing_mm;
	vec2 df = max(fw_mm / spacing_mm, vec2(1e-6));
	vec2 dist_px = abs(fract(coord - 0.5) - 0.5) / df;
	dist_px.x = mix(1e6, dist_px.x, axis_mask.x);
	dist_px.y = mix(1e6, dist_px.y, axis_mask.y);
	float d = min(dist_px.x, dist_px.y);
	float cov = clamp(line_w_px * 0.5 + 0.5 - d, 0.0, 1.0);
	float nyquist = 1.0 - smoothstep(spacing_mm * 0.18, spacing_mm * 0.48, max(fw_mm.x, fw_mm.y));
	return cov * nyquist;
}

void fragment() {
	vec2 pos_mm = vec2(world_pos.x, -world_pos.z) * 1000.0;
	vec2 fw_mm = max(fwidth(pos_mm), vec2(1e-5));
	vec2 axis_px = abs(pos_mm) / fw_mm;
	vec2 beyond = step(vec2(axis_extent_mm), abs(pos_mm.yx));   // past the axis's end along it
	vec2 axis_mask = max(vec2(
		step(width_px * 0.5 + 1.0, axis_px.x),
		step(width_px * 0.5 + 1.0, axis_px.y)
	), beyond);
	float a = 0.0;
	for (int i = 0; i < 8; i++) {
		vec2 style = grid_styles[i];
		if (style.x > 0.0) {
			float cov = grid_line_coverage(pos_mm, fw_mm, grid_spacings_mm[i], width_px * style.y, axis_mask);
			a = max(a, cov * style.x);
		}
	}
	if (fade_end > fade_start) {
		a *= 1.0 - smoothstep(fade_start, fade_end, view_dist);
	}
	ALBEDO = color.rgb;
	ALPHA = a * color.a;
}
"""

const SURFACE_GRID_SHADER_CODE := """
// H526, T621: the faint grid on a face or a drawing's plane. Lines lie where the snapped coordinates are multiples of the
// step (Geo.grid_axes, as the snap). It is whole over a box in the plane (round the cursor: a point) and fades out past it.
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_mix, shadows_disabled;

uniform vec4 color : source_color = vec4(0.25, 0.32, 0.45, 0.5);
uniform float bias = 0.001;
uniform float width_px = 1.0;
uniform float step_mm = 10.0;
uniform vec3 axes = vec3(1.0, 1.0, 0.0);      // 1 on the model axes that snap
uniform vec3 origin_mm = vec3(0.0);           // where the lines count from: 0, or a Move's grab point
uniform vec3 centre_mm = vec3(0.0);
uniform vec3 box_u = vec3(1.0, 0.0, 0.0);
uniform vec3 box_v = vec3(0.0, 1.0, 0.0);
uniform vec2 box_half_mm = vec2(0.0);
uniform float fade_in_mm = 25.0;
uniform float fade_out_mm = 100.0;

varying vec3 world_pos;

void vertex() {
	vec4 wp = MODEL_MATRIX * vec4(VERTEX, 1.0);
	world_pos = wp.xyz;
	vec4 v = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	v.xyz *= (1.0 - bias);
	POSITION = PROJECTION_MATRIX * v;
}

void fragment() {
	vec3 mm = vec3(world_pos.x, -world_pos.z, world_pos.y) * 1000.0;
	float a = 0.0;
	for (int i = 0; i < 3; i++) {
		if (axes[i] > 0.5) {
			float fw = max(fwidth(mm[i]), 1e-5);
			float d = abs(fract((mm[i] - origin_mm[i]) / step_mm - 0.5) - 0.5) * step_mm / fw;
			float cov = clamp(width_px * 0.5 + 0.5 - d, 0.0, 1.0);
			float nyquist = 1.0 - smoothstep(step_mm * 0.18, step_mm * 0.48, fw);
			a = max(a, cov * nyquist);
		}
	}
	vec3 rel = mm - centre_mm;
	vec2 out_mm = max(abs(vec2(dot(rel, box_u), dot(rel, box_v))) - box_half_mm, vec2(0.0));
	a *= 1.0 - smoothstep(fade_in_mm, fade_out_mm, length(out_mm));
	ALBEDO = color.rgb;
	ALPHA = a * color.a;
}
"""
const SURFACE_GRID_PX := 130.0   # tunable: how far from the cursor the surface grid reaches, in screen pixels (H526)
const DRAWING_GRID_PX := 100.0   # tunable: how far past the shape and the pointer the grid on the drawing's plane reaches, in screen pixels (T621)
const DRAWING_GRID_ALPHA := 0.95  # tunable: how strong that grid's grey is, 0 to 1. (T621)
const DRAWING_GRID_DARKER := 0.15  # tunable: how much darker than the ground grid it is, so it shows in mid-air over it, 0 to 1. (T621)
const LOCK_TINT := 0.55          # tunable: how much of the axis's colour a locked plane's grid takes on, 0 to 1. (T621)

signal snap_step_shown(step: float)

var pres   # the presenter: m (line_scale, overlay_bias), lines, set_dash_zoom
var line_scale := 1.0            # physical pixels per point (main hands it over before the axes are built)
var current_units: Callable
var snaps_to_grid: Callable = func() -> bool: return true   # the window's grid toggle (H526)
# T621: the grid on the plane being drawn on, from a shape's first click until it is done, and on a plane locked with an arrow.
static var on_drawing_planes := true   # view.drawing_grid (live preference)
var drawing: Callable            # () -> the tool's `drawing_plane()`
var pointer: Callable            # () -> the cursor on screen
var step_at: Callable            # (point, board or "") -> the step a point there snaps by
var locked := {}                 # {ref, axis}: the plane an arrow lock shows (guides.gd), {} = none
var _drawing_up := false         # the surface grid is showing a drawing's plane
var _surface: MeshInstance3D
var _surface_mat: ShaderMaterial
var grid_min_px := GRID_MIN_PX
var grid_fade_range := GRID_FADE_RANGE
var _grid_mat: ShaderMaterial
var _grid_node: MeshInstance3D
var _axis_nodes: Array[Dictionary] = []
var _axis_gap_mats: Array[ShaderMaterial] = []   # the negative axes' own materials (gaps at round lengths, H440)
var _axis_gap_levels := {}                         # the grid levels they last took
var _mm_per_px_at_one_m := 0.0
var _last_grid_dist := 2.0
var _last_grid_vp_h := 720.0
var _last_grid_fov := 45.0
var _last_grid_units := ""


func _axis_px() -> float:
	return QUIET_AXIS_PX if Palette.axes_quiet else AXIS_LINE_PX


func _process(_delta: float) -> void:
	_follow_drawing()      # every frame, so Esc, Undo and a change of tool need no word to the grid
	if _grid_mat != null and current_units.is_valid():
		var vp: Viewport = get_viewport()
		var vp_h := maxf(240.0, float(vp.get_visible_rect().size.y)) if vp != null else _last_grid_vp_h
		var u: String = current_units.call()
		if u != _last_grid_units or not is_equal_approx(vp_h, _last_grid_vp_h):
			update_zoom(_last_grid_dist, vp_h, _last_grid_fov, u)


## A negative axis's material (H440): gaps measured along the axis in model units, on the round marks of the grid's
## unit ladder from its minor step up, so they stay put as you zoom and nest like the grid's lines.
func _axis_gap_mat(color: Color) -> ShaderMaterial:
	var material := ShaderMaterial.new()
	material.shader = LINE_SHADER
	material.set_shader_parameter("color", color)
	material.set_shader_parameter("width_px", _axis_px() * line_scale)
	material.set_shader_parameter("bias", pres.m.overlay_bias)
	material.set_shader_parameter("gap_frac", axis_gap_frac)
	_axis_gap_mats.append(material)
	_gap_mat_refs.append(weakref(material))
	_set_axis_gaps(material)
	return material


## Set the negative axes' gap width (H450, preferences.json AXIS_GAP_FRAC): every live axis takes it at once.
static func set_axis_gap_frac(frac: float) -> void:
	axis_gap_frac = frac
	var live: Array[WeakRef] = []
	for ref in _gap_mat_refs:
		var mat: ShaderMaterial = ref.get_ref()
		if mat == null: continue
		mat.set_shader_parameter("gap_frac", frac)
		live.append(ref)
	_gap_mat_refs = live


func _set_axis_gaps(material: ShaderMaterial) -> void:
	var levels := _axis_gap_levels
	if levels.is_empty():
		levels = Units.grid_levels(Units.DEFAULT_SPEC, 2.0, grid_min_px, grid_fade_range)
	var steps := PackedFloat32Array()
	steps.resize(8)
	var i := 0
	for step in levels["ladder"]:
		# from the grid's minor step up; a step as long as the axis would only bite its end
		if float(step) >= float(levels["minor_mm"]) * 0.999 and float(step) < AXIS_EXTENT and i < 8:
			steps[i] = float(step)
			i += 1
	material.set_shader_parameter("gap_steps_mm", steps)
	material.set_shader_parameter("gap_minor_fade", levels["minor_fade"])


func apply_palette() -> void:
	if _grid_mat != null:
		_grid_mat.set_shader_parameter("color", Palette.GRID)
	for e in _axis_nodes:
		var ax: int = e["ax"]
		var col: Color = Palette.axis_line(ax)
		var pos_mat: ShaderMaterial = (e["pos"] as MeshInstance3D).mesh.surface_get_material(0)
		if pos_mat != null:
			pos_mat.set_shader_parameter("color", col)
			pos_mat.set_shader_parameter("width_px", _axis_px() * line_scale)
		var neg_mat: ShaderMaterial = (e["neg"] as MeshInstance3D).mesh.surface_get_material(0)
		if neg_mat != null:
			neg_mat.set_shader_parameter("color", col)
			neg_mat.set_shader_parameter("width_px", _axis_px() * line_scale)


## Build the ground grid (zoom- and unit-aware shader quad) and model axes (solid positive; negative with gaps at round lengths) under `parent`.
func build_grid_and_axes(parent: Node3D) -> ShaderMaterial:
	var grid := MeshInstance3D.new()
	grid.name = "Grid"
	grid.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var plane := PlaneMesh.new()
	plane.size = Vector2(GRID_EXTENT_M * 2.0, GRID_EXTENT_M * 2.0)
	var shader := Shader.new()
	shader.code = GRID_SHADER_CODE
	var grid_mat := ShaderMaterial.new()
	grid_mat.shader = shader
	grid_mat.set_shader_parameter("color", Palette.GRID)
	grid_mat.set_shader_parameter("width_px", GRID_LINE_PX * pres.m.line_scale)
	grid_mat.set_shader_parameter("axis_extent_mm", AXIS_EXTENT)
	grid_mat.render_priority = -10  # drawn first, so axes and edges are never painted over where grid lines cross
	plane.material = grid_mat
	grid.mesh = plane
	parent.add_child(grid)
	_grid_node = grid
	_grid_mat = grid_mat
	_axis_nodes.clear()
	var axis_names := ["X", "Y", "Z"]
	for ax in 3:
		var dir := Geo.axis_vector(ax)
		var color: Color = Palette.axis_line(ax)
		var pos: MeshInstance3D = pres.lines(PackedVector3Array([Vector3.ZERO, dir * AXIS_EXTENT]), color, _axis_px())
		pos.name = "AxisPos" + axis_names[ax]
		parent.add_child(pos)
		var neg: MeshInstance3D = pres.lines(PackedVector3Array([Vector3.ZERO, -dir * AXIS_EXTENT]), color, _axis_px())
		neg.name = "AxisNeg" + axis_names[ax]
		neg.mesh.surface_set_material(0, _axis_gap_mat(color))
		parent.add_child(neg)
		_axis_nodes.append({"ax": ax, "pos": pos, "neg": neg})
	return grid_mat


## Update the grid's unit ladder spacing/fade and dashed lines' fractal zoom phase from camera distance and viewport height.
func update_zoom(dist: float, vp_h: float, fov_deg: float, unit_spec: String = "") -> void:
	_last_grid_dist = dist
	_last_grid_vp_h = maxf(240.0, vp_h)
	_last_grid_fov = fov_deg
	var spec := unit_spec
	if spec.is_empty():
		spec = current_units.call() if current_units.is_valid() else Units.DEFAULT_SPEC
	_last_grid_units = spec
	_mm_per_px_at_one_m = 2000.0 * tan(deg_to_rad(fov_deg * 0.5)) / _last_grid_vp_h
	var mm_per_px := dist * _mm_per_px_at_one_m
	var levels := Units.grid_levels(spec, mm_per_px, grid_min_px, grid_fade_range)
	if _grid_mat != null:
		_set_grid_levels(levels["ladder"], levels["fades"])
	snap_step_shown.emit(levels["snap_mm"])   # grid snap follows the lines you can see (H439)
	_axis_gap_levels = levels
	for mat in _axis_gap_mats: _set_axis_gaps(mat)
	pres.set_dash_zoom(dist)
	pres.set_guide_gaps(mm_per_px)


## H688: the hovered board may be much closer than the orbit target. Use the same ladder and fade there.
func surface_step(depth: float, fallback: float) -> float:
	if depth <= 0.0 or depth >= _last_grid_dist or _mm_per_px_at_one_m <= 0.0: return fallback
	return Units.grid_levels(_last_grid_units, depth * _mm_per_px_at_one_m, grid_min_px, grid_fade_range).snap_mm


func _set_grid_levels(ladder: Array, fades: PackedFloat32Array) -> void:
	var styles := PackedVector2Array()
	var finer_fade := 0.0
	var second_finer_fade := 0.0
	for fade in fades:
		# This spacing takes on the major line's style as the next finer lines appear, then fades out
		# as there are two finer levels to draw. Its style follows its spacing through every ladder step.
		var alpha := fade * (1.0 - second_finer_fade) * lerpf(MINOR_ALPHA, MAJOR_ALPHA, finer_fade)
		styles.append(Vector2(alpha, lerpf(1.0, 1.15, finer_fade)))
		second_finer_fade = finer_fade
		finer_fade = fade
	_grid_mat.set_shader_parameter("grid_spacings_mm", PackedFloat32Array(ladder))
	_grid_mat.set_shader_parameter("grid_styles", styles)


## H526: a faint grid of `step` mm on the face at `point` (model mm) with unit `normal`, lines where the snap puts the
## point, fading out from the cursor over SURFACE_GRID_PX of screen. Hidden when grid snap is off or `step` is not > 0.
## While a drawing's plane has its grid (T621) that one stays instead: never two.
func show_surface(point: Vector3, normal: Vector3, step: float) -> void:
	if not drawing_plane().is_empty():
		_follow_drawing()
		return
	_drawing_up = false
	var cam := _camera()
	if not snaps_to_grid.call() or step <= 0.0 or cam == null or normal.length() < 0.5:
		hide_surface()
		return
	var radius_mm := SURFACE_GRID_PX * _mm_per_px(cam, point)
	_lay(point, normal, step, Vector2.ZERO, radius_mm * 0.25, radius_mm, Palette.SURFACE_GRID, Vector3.ZERO)


## Whether the grid can show a drawing's plane at all: else a locked plane is drawn as strong lines (guides.gd).
func shows_planes() -> bool:
	return on_drawing_planes and snaps_to_grid.call()


## The plane to put the grid on now, {points, normal, on, round, origin, tint} or {}: the tool's drawing plane, else the
## plane an arrow lock shows. None on the ground, which has its own grid, unless a lock is to be seen there.
func drawing_plane() -> Dictionary:
	if not shows_planes(): return {}
	var d: Dictionary = drawing.call() if drawing.is_valid() else {}
	var axis: int = locked.get("axis", -1)
	if d.is_empty():
		if axis < 0: return {}
		# Move and the like snap the distance travelled, so the lines count from where it started.
		return {"points": [locked.ref], "normal": Geo.axis_vector(axis), "on": "", "origin": locked.ref, "tint": axis}
	var normal: Vector3 = d.normal
	d["tint"] = axis if axis >= 0 and absf(normal.dot(Geo.axis_vector(axis))) > 0.999 else -1
	if d.tint < 0 and d.on == "" and absf(normal.z) > 0.999 and absf(Vector3(d.points[0]).z) < 0.01: return {}
	return d


## The drawing grid's grey, with a hint of the axis's colour (0 to 2) when the plane is locked.
static func drawing_colour(tint: int) -> Color:
	var colour: Color = Palette.GRID.darkened(DRAWING_GRID_DARKER)
	if tint >= 0: colour = colour.lerp([Palette.AXIS_X, Palette.AXIS_Y, Palette.AXIS_Z][tint], LOCK_TINT)
	return Color(colour, DRAWING_GRID_ALPHA)


func _follow_drawing() -> void:
	var d := drawing_plane()
	var cam := _camera()
	if d.is_empty() or cam == null:
		if _drawing_up:
			_drawing_up = false
			hide_surface()
		return
	var normal: Vector3 = Vector3(d.normal).normalized()
	var start: Vector3 = d.points[0]
	# Where the pointer's ray meets the plane; nearly edge-on it runs off, so it is held to a few times the view's depth.
	var screen: Vector2 = pointer.call()
	var from := Geo.g2m(cam.project_ray_origin(screen))
	var ray := Geo.n_g2m(cam.project_ray_normal(screen))
	var to := start
	var den := ray.dot(normal)
	if absf(den) > 1e-4:
		var t := (start - from).dot(normal) / den
		if t > 0.0: to = from + ray * t
	to = start + (to - start).limit_length(from.distance_to(start) * 3.0)
	# The box in the plane over the shape so far and the pointer; a round shape reaches as far every way.
	var basis := Geo.plane_basis(normal)
	var u: Vector3 = basis[0]
	var v: Vector3 = basis[1]
	var lo := Vector2.ZERO
	var hi := Vector2.ZERO
	for p in (d.points as Array) + [to]:
		var at := Vector2(u.dot(p - start), v.dot(p - start))
		lo = lo.min(at)
		hi = hi.max(at)
	if d.get("round", false):
		var r := Vector2.ONE * start.distance_to(to)
		lo = lo.min(-r)
		hi = hi.max(r)
	var mid := (lo + hi) * 0.5
	var reach := DRAWING_GRID_PX * _mm_per_px(cam, to)
	var colour := drawing_colour(d.tint)
	var step: float = step_at.call(to, d.on)
	if step <= 0.0: return
	_lay(start + u * mid.x + v * mid.y, normal, step, (hi - lo) * 0.5, reach * 0.3, reach, colour, d.get("origin", Vector3.ZERO))
	_drawing_up = true


func _camera() -> Camera3D:
	return get_viewport().get_camera_3d() if is_inside_tree() and get_viewport() != null else null


func _mm_per_px(cam: Camera3D, point: Vector3) -> float:
	var vp_h := maxf(240.0, float(get_viewport().get_visible_rect().size.y))
	return 2.0 * cam.global_position.distance_to(Geo.m2g(point)) * tan(deg_to_rad(cam.fov * 0.5)) / vp_h * 1000.0


## The surface grid's quad over the box `half` mm each way round `centre` in the plane, and on out to `fade_out`.
func _lay(centre: Vector3, normal: Vector3, step: float, half: Vector2, fade_in: float, fade_out: float, colour: Color, origin: Vector3) -> void:
	if _surface == null:
		_surface = MeshInstance3D.new()
		_surface.name = "SurfaceGrid"
		_surface.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var quad := QuadMesh.new()
		quad.size = Vector2(2.0, 2.0)
		_surface_mat = ShaderMaterial.new()
		_surface_mat.shader = Shader.new()
		_surface_mat.shader.code = SURFACE_GRID_SHADER_CODE
		_surface_mat.set_shader_parameter("bias", pres.m.overlay_bias)
		_surface_mat.set_shader_parameter("width_px", GRID_LINE_PX * pres.m.line_scale)
		_surface_mat.render_priority = -5     # under the draft and its outline
		quad.material = _surface_mat
		_surface.mesh = quad
		add_child(_surface)
	var basis := Geo.plane_basis(normal.normalized())
	var u: Vector3 = basis[0]
	var v: Vector3 = basis[1]
	_surface.global_transform = Transform3D(Basis(Geo.m2g(u).normalized() * (half.x + fade_out) * 0.001,
		Geo.m2g(v).normalized() * (half.y + fade_out) * 0.001, Geo.m2g(normal).normalized()), Geo.m2g(centre))
	var axes := Vector3.ZERO
	for i in Geo.grid_axes(normal): axes[i] = 1.0
	_surface_mat.set_shader_parameter("color", colour)
	_surface_mat.set_shader_parameter("axes", axes)
	_surface_mat.set_shader_parameter("step_mm", step)
	_surface_mat.set_shader_parameter("origin_mm", origin)
	_surface_mat.set_shader_parameter("centre_mm", centre)
	_surface_mat.set_shader_parameter("box_u", u)
	_surface_mat.set_shader_parameter("box_v", v)
	_surface_mat.set_shader_parameter("box_half_mm", half)
	_surface_mat.set_shader_parameter("fade_in_mm", fade_in)
	_surface_mat.set_shader_parameter("fade_out_mm", fade_out)
	_surface.visible = true


func hide_surface() -> void:
	if not drawing_plane().is_empty(): return     # the drawing's grid stays
	if _surface != null and _surface.visible: _surface.visible = false


func surface_shown() -> bool:
	return _surface != null and _surface.visible


## Reference provider: axes currently drawn and visible (empty when hidden).
func visible_axes() -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for ax in 3:
		var dir := Geo.axis_vector(ax)
		if _axis_nodes.is_empty():
			out.append({"ax": ax, "a": -dir * AXIS_EXTENT, "b": dir * AXIS_EXTENT, "dir": dir}); continue
		var e: Dictionary = _axis_nodes[ax]
		var pv: bool = is_instance_valid(e.pos) and (e.pos as Node3D).visible and (e.pos as Node3D).is_visible_in_tree()
		var nv: bool = is_instance_valid(e.neg) and (e.neg as Node3D).visible and (e.neg as Node3D).is_visible_in_tree()
		if pv or nv: out.append({"ax": ax, "a": -dir * AXIS_EXTENT if nv else Vector3.ZERO, "b": dir * AXIS_EXTENT if pv else Vector3.ZERO, "dir": dir})
	return out


## Reference provider: true when the grid is enabled and drawn (for ground, the ground quad and at least one level must be visible).
func is_grid_visible(on_ground: bool) -> bool:
	if not snaps_to_grid.call(): return false
	if not on_ground: return true
	if _grid_node != null and (not is_instance_valid(_grid_node) or not _grid_node.visible or not _grid_node.is_visible_in_tree()): return false
	if _grid_mat == null: return true
	var styles: PackedVector2Array = _grid_mat.get_shader_parameter("grid_styles")
	for i in mini((_grid_mat.get_shader_parameter("grid_spacings_mm") as PackedFloat32Array).size(), styles.size()):
		if styles[i].x >= MINOR_ALPHA * Units.SNAP_FADE: return true
	return false

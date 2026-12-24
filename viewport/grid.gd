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
// H526: the faint grid on the face under the cursor. Lines lie where the snapped coordinates are multiples of the
// step (the two axes the face's normal doesn't point along, as Inference.on_grid snaps them), fading out from the cursor.
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_mix, shadows_disabled;

uniform vec4 color : source_color = vec4(0.25, 0.32, 0.45, 0.5);
uniform float bias = 0.001;
uniform float width_px = 1.0;
uniform float step_mm = 10.0;
uniform vec3 axes = vec3(1.0, 1.0, 0.0);      // 1 on the model axes that snap
uniform vec3 centre_mm = vec3(0.0);
uniform float radius_mm = 100.0;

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
			float d = abs(fract(mm[i] / step_mm - 0.5) - 0.5) * step_mm / fw;
			float cov = clamp(width_px * 0.5 + 0.5 - d, 0.0, 1.0);
			float nyquist = 1.0 - smoothstep(step_mm * 0.18, step_mm * 0.48, fw);
			a = max(a, cov * nyquist);
		}
	}
	a *= 1.0 - smoothstep(radius_mm * 0.25, radius_mm, length(mm - centre_mm));
	ALBEDO = color.rgb;
	ALPHA = a * color.a;
}
"""
const SURFACE_GRID_PX := 130.0   # tunable: how far from the cursor the surface grid reaches, in screen pixels (H526)

signal snap_step_shown(step: float)

var pres   # the presenter: m (line_scale, overlay_bias), lines, set_dash_zoom
var line_scale := 1.0            # physical pixels per point (main hands it over before the axes are built)
var current_units: Callable
var snaps_to_grid: Callable = func() -> bool: return true   # the window's grid toggle (H526)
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
func show_surface(point: Vector3, normal: Vector3, step: float) -> void:
	var cam: Camera3D = get_viewport().get_camera_3d() if get_viewport() != null else null
	if not snaps_to_grid.call() or step <= 0.0 or cam == null or normal.length() < 0.5:
		hide_surface()
		return
	if _surface == null:
		_surface = MeshInstance3D.new()
		_surface.name = "SurfaceGrid"
		_surface.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var quad := QuadMesh.new()
		quad.size = Vector2(2.0, 2.0)
		_surface_mat = ShaderMaterial.new()
		_surface_mat.shader = Shader.new()
		_surface_mat.shader.code = SURFACE_GRID_SHADER_CODE
		_surface_mat.set_shader_parameter("color", Palette.SURFACE_GRID)
		_surface_mat.set_shader_parameter("bias", pres.m.overlay_bias)
		_surface_mat.set_shader_parameter("width_px", GRID_LINE_PX * pres.m.line_scale)
		quad.material = _surface_mat
		_surface.mesh = quad
		add_child(_surface)
	var centre := Geo.m2g(point)
	var vp_h := maxf(240.0, float(get_viewport().get_visible_rect().size.y))
	var mm_per_px := 2.0 * cam.global_position.distance_to(centre) * tan(deg_to_rad(cam.fov * 0.5)) / vp_h * 1000.0
	var radius_mm := SURFACE_GRID_PX * mm_per_px
	var n := Geo.m2g(normal.normalized()).normalized()
	var u := n.cross(Vector3.UP if absf(n.y) < 0.9 else Vector3.RIGHT).normalized()
	var r := radius_mm * 0.001
	_surface.global_transform = Transform3D(Basis(u * r, n.cross(u) * r, n), centre)
	var axes := Vector3(float(absf(normal.x) < 0.5), float(absf(normal.y) < 0.5), float(absf(normal.z) < 0.5))
	_surface_mat.set_shader_parameter("axes", axes)
	_surface_mat.set_shader_parameter("step_mm", step)
	_surface_mat.set_shader_parameter("centre_mm", point)
	_surface_mat.set_shader_parameter("radius_mm", radius_mm)
	_surface.visible = true


func hide_surface() -> void:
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

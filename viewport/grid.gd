extends Node
## The ground grid and the axes (H487, P3 of docs/proposals/presenter-split.md), `m.pres.grid`: the grid shader quad,
## the model axes (solid positive, negative with gaps at round lengths, H440/H450), zoom (the grid's unit ladder and
## fade follow the camera) and the negative axes' gap materials.

const PreferenceDefaults := preload("res://preferences.gd").DEFAULTS["tuning"]
const Units := preload("res://units.gd")
const Geo := preload("res://tool_geometry.gd")
const LINE_SHADER := preload("res://line.gdshader")
const GRID_LINE_PX := 1.0  # tunable: Width of grid lines, in points. (W12)
const GRID_MIN_PX := 8.0        # minimum on-screen spacing between grid lines before stepping up the unit ladder
const GRID_FADE_RANGE := 2.5    # ratio over which the next finer grid level fades in (min_px .. min_px * fade_range)
const GRID_EXTENT_M := 250.0    # half-size of the ground quad in metres (past max fade_end)
const GRID_COLOR := Color(0.62, 0.66, 0.7)
const MINOR_ALPHA := 0.45
const MAJOR_ALPHA := 0.95
const AXIS_LINE_PX := 1.75  # tunable: Width of the red/green/blue axes, in points. (W12)
const AXIS_GAP_FRAC := PreferenceDefaults["AXIS_GAP_FRAC"]
static var axis_gap_frac := AXIS_GAP_FRAC   # the live value: preferences.json AXIS_GAP_FRAC (H450); 0 = solid axes
static var _gap_mat_refs: Array[WeakRef] = []   # every presenter's negative-axis materials, so a preference edit reaches them
const GRID_EXTENT := 2000.0   # mm: legacy ground extent kept for reference
const AXIS_EXTENT := 10000.0  # mm: axes run 10 m each way so they don't visibly end at normal zoom
const AXIS_LINE_COLORS := [Color(0.85, 0.1, 0.1), Color(0.1, 0.65, 0.1), Color(0.1, 0.25, 0.9)]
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

signal snap_step_shown(step: float)

var pres   # the presenter: m (line_scale, overlay_bias), lines, set_dash_zoom
var current_units: Callable
var grid_min_px := GRID_MIN_PX
var grid_fade_range := GRID_FADE_RANGE
var _grid_mat: ShaderMaterial
var _axis_gap_mats: Array[ShaderMaterial] = []   # the negative axes' own materials (gaps at round lengths, H440)
var _axis_gap_levels := {}                         # the grid levels they last took
var _last_grid_dist := 2.0
var _last_grid_vp_h := 720.0
var _last_grid_fov := 45.0
var _last_grid_units := ""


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
	material.set_shader_parameter("width_px", AXIS_LINE_PX * pres.m.line_scale)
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
	grid_mat.set_shader_parameter("color", GRID_COLOR)
	grid_mat.set_shader_parameter("width_px", GRID_LINE_PX * pres.m.line_scale)
	grid_mat.set_shader_parameter("axis_extent_mm", AXIS_EXTENT)
	grid_mat.render_priority = -10  # drawn first, so axes and edges are never painted over where grid lines cross
	plane.material = grid_mat
	grid.mesh = plane
	parent.add_child(grid)
	_grid_mat = grid_mat
	var axis_names := ["X", "Y", "Z"]
	for ax in 3:
		var dir := Geo.axis_vector(ax)
		var color: Color = AXIS_LINE_COLORS[ax]
		var pos: MeshInstance3D = pres.lines(PackedVector3Array([Vector3.ZERO, dir * AXIS_EXTENT]), color, AXIS_LINE_PX)
		pos.name = "AxisPos" + axis_names[ax]
		parent.add_child(pos)
		var neg: MeshInstance3D = pres.lines(PackedVector3Array([Vector3.ZERO, -dir * AXIS_EXTENT]), color, AXIS_LINE_PX)
		neg.name = "AxisNeg" + axis_names[ax]
		neg.mesh.surface_set_material(0, _axis_gap_mat(color))
		parent.add_child(neg)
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
	var mm_per_px := (2.0 * dist * tan(deg_to_rad(fov_deg * 0.5)) / _last_grid_vp_h) * 1000.0
	var levels := Units.grid_levels(spec, mm_per_px, grid_min_px, grid_fade_range)
	if _grid_mat != null:
		_set_grid_levels(levels["ladder"], levels["fades"])
	snap_step_shown.emit(levels["snap_mm"])   # grid snap follows the lines you can see (H439)
	_axis_gap_levels = levels
	for mat in _axis_gap_mats: _set_axis_gaps(mat)
	pres.set_dash_zoom(dist)
	pres.set_guide_gaps(mm_per_px)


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

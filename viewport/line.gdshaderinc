// Shared by every line shader: a segment is drawn as a thin strip facing the camera, a fixed number of
// pixels wide whatever the distance, with a soft edge (anti-aliasing). Plain GL lines are one pixel wide,
// get no anti-aliasing and thin out to nothing at a distance or a shallow angle.
//
// Each segment is 4 vertices: VERTEX = this end, CUSTOM0.xyz = the other end,
// UV.x = which end (0 = A, 1 = B), UV.y = which side of the strip (-1 / +1). CUSTOM1.xyz, CUSTOM2.xyz: for an edge
// between two facets of a round face, their normals (line_rim_position); nothing for an ordinary line.
// Like overlay.gdshader, the strip is pulled toward the camera along the line of sight (bias, a fraction
// of its distance), so edges lying on a face, and the axes lying on the grid, always win the depth test.

const float LINE_AA_PX = 1.0;          // width of the soft edge, pixels
const float LINE_NEAR = 0.006;         // clip segments just beyond the camera's near plane (0.005 m)

// Edge lines thin with distance (H623): taper = (floor, near_m, far_m). Full width up to near_m from the camera,
// falling to floor times the width at far_m and beyond; taper.x = 1 keeps the width whatever the distance.
// Grid and axis lines pass 1 and never taper.
float line_taper(float depth_m, vec3 taper) {
	return mix(1.0, taper.x, smoothstep(taper.y, taper.z, depth_m));
}

vec4 line_position(vec3 here, vec3 there, vec2 uv, mat4 modelview, mat4 projection, vec2 viewport,
		float width_px, vec3 taper, float bias, out float half_px) {
	vec4 va = modelview * vec4(uv.x < 0.5 ? here : there, 1.0);
	vec4 vb = modelview * vec4(uv.x < 0.5 ? there : here, 1.0);
	// a segment running behind the camera: move its far end onto the near plane (else the strip flips)
	if (va.z > -LINE_NEAR && vb.z <= -LINE_NEAR) va = mix(va, vb, (va.z + LINE_NEAR) / (va.z - vb.z));
	if (vb.z > -LINE_NEAR && va.z <= -LINE_NEAR) vb = mix(vb, va, (vb.z + LINE_NEAR) / (vb.z - va.z));
	// each end keeps its own width, so a long edge tapers from its near end to its far end
	float depth = -(uv.x < 0.5 ? va.z : vb.z);
	va.xyz *= (1.0 - bias);
	vb.xyz *= (1.0 - bias);
	vec4 ca = projection * va;
	vec4 cb = projection * vb;
	vec2 half_vp = viewport * 0.5;
	vec2 sa = ca.xy / ca.w * half_vp;
	vec2 sb = cb.xy / cb.w * half_vp;
	vec2 dir = sb - sa;
	dir = length(dir) > 1e-6 ? normalize(dir) : vec2(1.0, 0.0);
	vec2 perp = vec2(-dir.y, dir.x);
	half_px = width_px * line_taper(depth, taper) * 0.5 + LINE_AA_PX;
	vec4 c = uv.x < 0.5 ? ca : cb;
	vec2 off = perp * uv.y * half_px + dir * (uv.x < 0.5 ? -half_px : half_px) * 0.5;
	c.xy += off / half_vp * c.w;
	return c;
}

// An edge inside a round face is drawn only while one of its two facets faces the camera and the other doesn't: there
// it is the board's outline (H855, outline.gd). An ordinary line (no normals) passes through as `position` has it. Both
// facets hold the edge, so any point on it answers for all of it; end A does, so its four corners agree.
// Just inside the outline the surface comes steeply toward you and hides that half of the strip, so the strip moves out
// by half the line's width (half_px less the soft edge) and shows as wide as the edges it meets.
vec4 line_rim_position(vec4 position, vec3 here, vec3 there, vec2 uv, vec3 normal_a, vec3 normal_b, mat4 modelview,
		mat4 projection, vec2 viewport, float half_px) {
	if (dot(normal_a, normal_a) < 0.25) return position;
	mat3 turn = mat3(modelview);
	bool parallel = projection[3][3] > 0.5;                                // orthographic: every sight line is parallel
	vec3 a = (modelview * vec4(uv.x < 0.5 ? here : there, 1.0)).xyz;
	vec3 sight = parallel ? vec3(0.0, 0.0, -1.0) : a;
	vec3 na = turn * normal_a;
	vec3 nb = turn * normal_b;
	if ((dot(na, sight) < 0.0) == (dot(nb, sight) < 0.0)) return vec4(2.0, 2.0, 2.0, 1.0);     // off the screen: no pixels
	vec3 at = (modelview * vec4(here, 1.0)).xyz;
	vec3 n = na + nb;
	vec2 out_px = parallel ? n.xy : at.xy * n.z - n.xy * at.z;             // the way the surface faces, as seen on screen
	out_px.y *= sign(projection[1][1]);                                    // the renderer may draw upside down
	if (length(out_px) > 1e-9) position.xy += normalize(out_px) * (half_px - LINE_AA_PX) * 2.0 / viewport * position.w;
	return position;
}

// Pixels along the line on screen from end A to this vertex (its strip's end cap included), for dashes measured
// on screen whatever the zoom. Ends found as line_position finds them.
float line_screen_dist(vec3 here, vec3 there, vec2 uv, mat4 modelview, mat4 projection, vec2 viewport, float bias,
		float half_px, float period_px) {
	vec4 va = modelview * vec4(uv.x < 0.5 ? here : there, 1.0);
	vec4 vb = modelview * vec4(uv.x < 0.5 ? there : here, 1.0);
	if (va.z > -LINE_NEAR && vb.z <= -LINE_NEAR) va = mix(va, vb, (va.z + LINE_NEAR) / (va.z - vb.z));
	if (vb.z > -LINE_NEAR && va.z <= -LINE_NEAR) vb = mix(vb, va, (vb.z + LINE_NEAR) / (vb.z - va.z));
	vec4 ca = projection * vec4(va.xyz * (1.0 - bias), 1.0);
	vec4 cb = projection * vec4(vb.xyz * (1.0 - bias), 1.0);
	float len = length((cb.xy / cb.w - ca.xy / ca.w) * viewport * 0.5);
	// A segment shorter on screen than one dash + gap draws solid so short picked edges never vanish into a gap.
	if (period_px > 0.0 && len < period_px) return 1.0;
	return uv.x < 0.5 ? -half_px * 0.5 : len + half_px * 0.5;
}

// Model millimetres along the line from end A to this vertex, with the near-plane clip line_position makes (H440:
// the negative axes' gaps sit at round lengths along the axis). Perspective-correct once interpolated.
float line_model_dist_mm(vec3 here, vec3 there, vec2 uv, mat4 modelview) {
	vec4 va = modelview * vec4(uv.x < 0.5 ? here : there, 1.0);
	vec4 vb = modelview * vec4(uv.x < 0.5 ? there : here, 1.0);
	vec3 a0 = va.xyz;
	if (va.z > -LINE_NEAR && vb.z <= -LINE_NEAR) va = mix(va, vb, (va.z + LINE_NEAR) / (va.z - vb.z));
	if (vb.z > -LINE_NEAR && va.z <= -LINE_NEAR) vb = mix(vb, va, (vb.z + LINE_NEAR) / (vb.z - va.z));
	return length((uv.x < 0.5 ? va.xyz : vb.xyz) - a0) * 1000.0;
}

// How much of this pixel is a gap of one ladder level: a gap gap_frac * step_mm wide centred on every multiple of
// step_mm past the first (none at the origin), so a dash runs from one round mark to the next. mm_px: model mm per
// screen pixel along the line. A gap under a pixel wide only dims the line, in proportion.
float round_gap_coverage(float d_mm, float mm_px, float step_mm, float gap_frac) {
	if (step_mm <= 0.0 || d_mm < step_mm * 0.5) return 0.0;
	float half_gap = step_mm * gap_frac * 0.5;
	float off = abs(mod(d_mm + step_mm * 0.5, step_mm) - step_mm * 0.5);
	return clamp((half_gap - off) / mm_px + 0.5, 0.0, 1.0) * clamp(2.0 * half_gap / mm_px, 0.0, 1.0);
}

// coverage along a dashed line: dash_px on, gap_px off, soft over a pixel at each dash end
float dash_coverage(float d, float dash_px, float gap_px) {
	if (dash_px <= 0.0) return 1.0;
	float m = mod(d, dash_px + gap_px);
	return clamp(min(m, dash_px - m) + 0.5, 0.0, 1.0);
}

// single level of a hierarchical dash pattern: period_px wide, duty [0..1] on
float dash_level_coverage(float d, float period_px, float duty) {
	if (duty >= 0.999) return 1.0;
	float on_px = period_px * duty;
	float m = mod(d, period_px);
	return clamp(min(m, on_px - m) + 0.5, 0.0, 1.0);
}

// fractal dash: clusters of finer dashes merge into a single dash of the larger pattern as you zoom out,
// keeping dash size in screen pixels at every zoom (R = 4.0 periods per cluster).
float fractal_dash_coverage(float d, float dash_px, float gap_px, float dash_zoom) {
	if (dash_px <= 0.0) return 1.0;
	float base_period = dash_px + gap_px;
	float base_duty = clamp(dash_px / base_period, 0.05, 0.95);
	const float R = 4.0;
	const float cluster_duty = 0.65;
	float t = fract(dash_zoom);
	float s = pow(R, -t);
	float p0 = base_period * s;
	float p1 = p0 * R;
	float p2 = p1 * R;
	float duty0 = mix(base_duty, 1.0, smoothstep(0.25, 1.0, t));
	float duty1 = mix(cluster_duty, base_duty, t);
	float duty2 = mix(1.0, cluster_duty, smoothstep(0.0, 0.75, t));
	return dash_level_coverage(d, p0, duty0)
		* dash_level_coverage(d, p1, duty1)
		* dash_level_coverage(d, p2, duty2);
}

// coverage across the strip: 1 in the middle, soft over LINE_AA_PX at the edge. half_px is the strip's half width
// plus the soft edge (line_position's, so it can taper). Pass screen-linear values (vertex: side_w = UV.y * POSITION.w
// and half_w = half_px * POSITION.w; fragment: multiply both by FRAGCOORD.w) so a long or near-clipped strip does not
// perspective-skew its centerline to the edge (T326).
float line_coverage(float side, float half_px) {
	return clamp(half_px - 0.5 * LINE_AA_PX - abs(side) * half_px, 0.0, 1.0);
}

// H409 (a): threads drawn on the plain bore FreeCAD gives with ModelThread = False. No new geometry: each pixel
// works out where it is along the helix and tilts its normal to the thread's flank (ISO 68-1 basic profile,
// the same function as probes/H409-thread-preview.py iso_radius), and darkens the roots a little.
// The mesh's local Y is the hole's axis (top of the hole at y = 0), as Napkin's model Z.
shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;

uniform float pitch = 0.001;           // metres
uniform float major_d = 0.006;         // metres
uniform float drill_d = 0.005;         // the bore the mesh really has (tap drill): crests are cut flat here
uniform vec4 base_color : source_color = vec4(0.8, 0.65, 0.45, 1.0);
uniform float root_shade = 0.45;       // how much darker the root is than the crest

varying vec3 lpos;

void vertex() {
	lpos = VERTEX;
}

// Void radius at axial phase u and its slope dr/du.
vec2 profile(float u) {
	float P = pitch;
	float H = 0.8660254 * P;
	float r_maj = major_d * 0.5;
	float r_min = max(r_maj - 5.0 * H / 8.0, drill_d * 0.5);
	float m = mod(u, P);
	float d = abs(m - P * 0.5);
	float t = clamp((d - P / 16.0) / (5.0 * P / 16.0), 0.0, 1.0);
	float r = r_maj - t * (r_maj - (r_maj - 5.0 * H / 8.0));
	float slope = 0.0;
	if (t > 0.0 && t < 1.0 && r > r_min) {
		slope = -(r_maj - (r_maj - 5.0 * H / 8.0)) / (5.0 * P / 16.0) * sign(m - P * 0.5);
	}
	return vec2(max(r, r_min), slope);
}

void fragment() {
	// Model-space angle (Napkin Z-up: model x = x, model y = -z), as the Python probe.
	float th = atan(-lpos.z, lpos.x);
	float u = lpos.y - pitch * th / 6.2831853;
	vec2 rs = profile(u);
	float rho = length(lpos.xz);
	vec3 rhat = vec3(cos(th), 0.0, -sin(th));
	vec3 that = vec3(-sin(th), 0.0, -cos(th));
	// Into the void (towards the axis): -rho_hat + R_y y_hat + (R_theta / rho) theta_hat, R_theta = r' * -P / 2pi.
	vec3 n_local = normalize(-rhat + rs.y * vec3(0.0, 1.0, 0.0) + (rs.y * -pitch / 6.2831853 / max(rho, 1e-6)) * that);
	NORMAL = normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(n_local, 0.0)).xyz);
	float depth01 = (rs.x - drill_d * 0.5) / max(major_d * 0.5 - drill_d * 0.5, 1e-6);
	ALBEDO = base_color.rgb * (1.0 - root_shade * depth01);
	ROUGHNESS = 0.6;
	SPECULAR = 0.4;
}

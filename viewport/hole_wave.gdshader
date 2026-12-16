// A translucent preview through the wood. Axial distance keeps the front level across the countersink.
shader_type spatial;
render_mode unshaded, cull_disabled, depth_test_disabled, depth_draw_never, shadows_disabled;
uniform vec3 head;
uniform vec3 axis_over_length;
uniform float progress;
uniform float returning = -1.0;
varying float along;

void vertex() {
	along = dot(VERTEX - head, axis_over_length);
}

void fragment() {
	float z = clamp(along, 0.0, 1.0);
	bool failed = returning >= 0.0;
	float front = failed ? mix(1.0, -0.16, returning) : progress;
	float band = 1.0 - smoothstep(0.0, 0.13, abs(z - front));
	float passed = smoothstep(-0.06, 0.06, front - z);
	vec3 amber = vec3(1.0, 0.54, 0.075);
	vec3 red = vec3(0.95, 0.105, 0.045);
	ALBEDO = mix(amber, red, failed ? 1.0 - passed : 0.0);
	ALBEDO = mix(ALBEDO, failed ? red : vec3(1.0, 0.87, 0.39), band);
	float light = 0.42 + 0.58 * (1.0 - abs(NORMAL.z));
	float fade = failed ? 1.0 - smoothstep(0.87, 1.0, returning) : 1.0 - smoothstep(0.95, 1.23, progress);
	ALPHA = (0.12 + 0.26 * (failed ? 1.0 - passed : passed) + 0.42 * band) * light * fade;
}

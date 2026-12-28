shader_type spatial;
// Skin under the fur (painted coat), plus nose, lids, collar and eyes (vertex colours).
render_mode cull_disabled, diffuse_lambert_wrap;

uniform sampler2D coat : source_color, filter_linear;
uniform int part = 0;                 // 0 painted skin, 1 face details, 2 eyes, 3 glints
uniform vec3 nose_colour : source_color = vec3(0.85, 0.55, 0.5);
uniform vec3 lid_colour : source_color = vec3(1.0);
uniform vec3 collar_colour : source_color = vec3(0.56, 0.75, 0.66);
uniform vec3 eye_colour : source_color = vec3(0.45, 0.7, 0.65);
varying vec2 coat_uv;

vec3 vertex_colour(vec3 c) {
	return OUTPUT_IS_SRGB ? mix(1.055 * pow(max(c, vec3(0.0)), vec3(1.0 / 2.4)) - 0.055, c * 12.92, vec3(lessThan(c, vec3(0.0031308)))) : c;
}

void vertex() {
	coat_uv = CUSTOM0.xy;
}

void fragment() {
	vec3 c;
	ROUGHNESS = 0.8;
	SPECULAR = 0.3;
	if (part == 0) {
		c = texture(coat, coat_uv).rgb * 0.97;
	} else {
		c = vertex_colour(COLOR.rgb);
		float v = max(c.r, max(c.g, c.b));
		if (part == 1) {
			float id = COLOR.a;
			if (id > 0.9) {
				c = collar_colour;
			} else if (id > 0.5) {
				c = nose_colour * mix(0.85, 1.1, smoothstep(0.4, 0.9, v));
				ROUGHNESS = 0.45;
			} else if (id > 0.2) {
				c *= lid_colour;
			}
		} else if (part == 2) {
			// swap the iris hue, keep whites, pupil and shading
			float sat = (v - min(c.r, min(c.g, c.b))) / max(v, 0.001);
			float ref = OUTPUT_IS_SRGB ? 0.70 : 0.45;
			c = mix(c, eye_colour * v / ref, smoothstep(0.16, 0.34, sat));
			ROUGHNESS = 0.18;
		} else {
			EMISSION = vec3(0.9);
		}
	}
	ALBEDO = c;
}

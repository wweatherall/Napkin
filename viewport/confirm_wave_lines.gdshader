// Edge lines follow the same fronts as confirm_wave.gdshader. Drawn as anti-aliased strips (line.gdshaderinc).
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_mix, shadows_disabled;

#include "res://line.gdshaderinc"

uniform float width_px;
uniform vec3 taper = vec3(1.0, 1.0, 2.0);   // H623: (floor, near_m, far_m) edge thinning; floor 1 = none
uniform float bias;

uniform vec3 origin;
uniform float t = 0.0;
uniform float duration = 0.8;
uniform float reach = 0.5;
uniform float from_draft = 1.0;
uniform float reject_t = -1.0;
uniform float reject_dur;
uniform float softness;
uniform vec3 draft_edge : source_color = vec3(0.6, 0.35, 0.0);
uniform vec3 final_edge : source_color = vec3(0.08, 0.08, 0.08);
uniform vec3 reject_edge : source_color = vec3(0.7, 0.08, 0.05);

varying vec3 wpos;
varying float side_w;                  // UV.y * POSITION.w (T326): multiply by FRAGCOORD.w in fragment
varying float half_w;                  // half_px * POSITION.w

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float hp;
	POSITION = line_position(VERTEX, CUSTOM0.xyz, UV, MODELVIEW_MATRIX, PROJECTION_MATRIX, VIEWPORT_SIZE,
			width_px, taper, bias, hp);
	POSITION = line_rim_position(POSITION, VERTEX, CUSTOM0.xyz, UV, CUSTOM1.xyz, CUSTOM2.xyz, MODELVIEW_MATRIX,
			PROJECTION_MATRIX, VIEWPORT_SIZE, hp);
	half_w = hp * POSITION.w;
	side_w = UV.y * POSITION.w;
}

void fragment() {
	float r = distance(wpos, origin);
	float d = (t / duration) * (reach + 0.1) - r;
	vec3 col = mix(mix(final_edge, draft_edge, from_draft), final_edge, smoothstep(-softness * 0.3, softness, d));
	float alpha = 1.0;
	if (reject_t >= 0.0) {
		float dr = (reject_t / reject_dur) * (reach + 0.1) - ((reach + 0.05) - r);
		float kr = smoothstep(-softness * 0.3, softness, dr);
		float bandr = exp(-pow((dr - 0.02) / 0.035, 2.0));
		col = mix(col, reject_edge, from_draft > 0.5 ? kr : bandr);
		if (from_draft > 0.5) alpha = 1.0 - smoothstep(0.65, 1.0, reject_t / reject_dur);
	}
	ALBEDO = col;
	ALPHA = alpha * line_coverage(side_w * FRAGCOORD.w, half_w * FRAGCOORD.w);
}

// Lines: board edges, rectangle outlines, previews, guides, the grid and the axes (see line.gdshaderinc).
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_mix, shadows_disabled;

#include "res://line.gdshaderinc"

uniform vec4 color : source_color = vec4(0.08, 0.08, 0.08, 1.0);
uniform float width_px = 1.5;
uniform vec3 taper = vec3(1.0, 1.0, 2.0);   // H623: (floor, near_m, far_m) edge thinning; floor 1 = none
uniform float bias = 0.001;
uniform float fade_start = 0.0;        // metres from the camera; 0 = no fade (the grid fades out with distance)
uniform float fade_end = 0.0;
uniform float dash_px = 0.0;           // > 0: dashed, dash_px on and gap_px off, measured on screen (the negative axes)
uniform float gap_px = 0.0;
uniform float dash_zoom = 0.0;         // log4(camera dist): drives hierarchical dash clustering across zoom
// > 0: gaps at round lengths along the line in model units (the negative axes, H440). gap_steps_mm: the unit ladder's
// steps from the grid's minor up (0 = unused); the first fades in with the grid's minor lines (gap_minor_fade).
uniform float gap_frac = 0.0;
uniform float gap_steps_mm[8];
uniform float gap_minor_fade = 1.0;
// H525: guides. gap_fades[i] (when gap_use_fades) is how far level i's gaps have faded in, as the grid's finer lines
// do, in place of gap_minor_fade; every level's gaps sit at multiples of its step from end A, fixed in model space.
uniform bool gap_use_fades = false;
uniform float gap_fades[8];

varying float side_w;                  // UV.y * POSITION.w: multiply by FRAGCOORD.w in fragment for screen-linear width (T326)
varying float half_w;                  // half_px * POSITION.w: multiply by FRAGCOORD.w in fragment (T326)
varying float view_dist;
varying float dash_dw;                 // screen distance times w, and w: their ratio is linear on screen
varying float dash_w;
varying float along_mm;                // model mm along the line from end A (gap_frac > 0)

void vertex() {
	float hp;
	POSITION = line_position(VERTEX, CUSTOM0.xyz, UV, MODELVIEW_MATRIX, PROJECTION_MATRIX, VIEWPORT_SIZE,
			width_px, taper, bias, hp);
	POSITION = line_rim_position(POSITION, VERTEX, CUSTOM0.xyz, UV, CUSTOM1.xyz, CUSTOM2.xyz, MODELVIEW_MATRIX,
			PROJECTION_MATRIX, VIEWPORT_SIZE, hp);
	half_w = hp * POSITION.w;
	side_w = UV.y * POSITION.w;
	view_dist = -(MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).z;
	if (dash_px > 0.0) {
		dash_w = POSITION.w;
		dash_dw = line_screen_dist(VERTEX, CUSTOM0.xyz, UV, MODELVIEW_MATRIX, PROJECTION_MATRIX, VIEWPORT_SIZE, bias, hp,
				dash_px + gap_px) * POSITION.w;
	}
	if (gap_frac > 0.0) along_mm = line_model_dist_mm(VERTEX, CUSTOM0.xyz, UV, MODELVIEW_MATRIX);
}

void fragment() {
	float a = color.a * line_coverage(side_w * FRAGCOORD.w, half_w * FRAGCOORD.w);
	if (dash_px > 0.0) a *= fractal_dash_coverage(dash_dw / dash_w, dash_px, gap_px, dash_zoom);
	if (gap_frac > 0.0) {
		float mm_px = max(length(vec2(dFdx(along_mm), dFdy(along_mm))), 1e-6);
		float gap = round_gap_coverage(along_mm, mm_px, gap_steps_mm[0], gap_frac) * (gap_use_fades ? gap_fades[0] : gap_minor_fade);
		for (int i = 1; i < 8; i++) gap = max(gap, round_gap_coverage(along_mm, mm_px, gap_steps_mm[i], gap_frac) * (gap_use_fades ? gap_fades[i] : 1.0));
		a *= 1.0 - gap;
	}
	if (fade_end > fade_start) a *= 1.0 - smoothstep(fade_start, fade_end, view_dist);
	ALBEDO = color.rgb;
	ALPHA = a;
}

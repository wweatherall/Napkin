// Highlights and drafts that lie exactly on a board's face. Each vertex is pulled toward the camera
// along its own line of sight (by OVERLAY_BIAS of its distance): nothing moves on screen, but the
// overlay always wins the depth test against the face beneath it. Rendering only: picking is unaffected.
// Light travels over it (T578, light.gd): from `origin` outwards, or, `rising`, up a pull from its footprint.
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_mix;

#include "res://wave_edge.gdshaderinc"

uniform vec4 color : source_color = vec4(0.35, 0.55, 0.95, 0.35);
uniform float bias = 0.001;
uniform float strength = 1.0;
uniform vec3 origin;                   // where the light starts, world metres
uniform float reach = 1.0;             // metres from there to the farthest point (rising: the pull's length)
uniform float progress = 1.0;          // 0..1 of the way; at 1 everything is lit and the front costs nothing
uniform bool rising = false;           // UV.x = how far up the pull a corner is, UV.y = its strength in walls

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec4 v = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	v.xyz *= (1.0 - bias);
	POSITION = PROJECTION_MATRIX * v;
}

void fragment() {
	float lit = 1.0;
	if (progress < 1.0) {
		float soft = min(WAVE_SOFT, reach * 0.3);      // a small face gets a finer edge
		float edge = soft / WAVE_SOFT;
		float along = rising ? UV.x * reach : distance(wpos, origin);
		float ahead = progress * (reach + soft + 0.06 * edge) - 0.03 * edge - along - wave_wobble(wpos, 0.0) * edge;
		lit = max(1.0 - COLOR.r, smoothstep(-soft * 0.3, soft, ahead));      // black corners were lit already
	}
	ALBEDO = color.rgb;
	ALPHA = min(color.a * strength * lit * (rising ? UV.y : 1.0), 1.0);
}

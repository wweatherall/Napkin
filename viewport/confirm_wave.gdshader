// A new board's wave (edits: confirm_wave_opaque.gdshader). Starts the moment you finish an operation, spreading from the cursor.
// Runs to a hold point and breathes there until FreeCAD answers:
//   accepted -> completes into the real material
//   rejected -> a red wave travels back toward the cursor (the board fades away; an edit gets a red ring)
shader_type spatial;
render_mode cull_disabled, depth_prepass_alpha;

#include "res://wave_board.gdshaderinc"

uniform float draft_alpha;
uniform float softness;         // metres of blur across the colour front

void fragment() {
	float r = distance(wpos, origin);
	float wob = wave_wobble(wpos, tn);
	vec2 v = voronoi(wpos / cell_size);

	// forward wave: one smooth, noise-blurred front (no per-cell mosaic)
	// breathing is done by the script moving t back and forth, so the look never changes
	float front = (t / duration) * (reach + 0.1);
	float d = front - (r + wob);
	float k = smoothstep(-softness * 0.3, softness, d);
	float band = wave_band(d, v.y);
	float spot = soft_spots(v, band);

	vec3 base = base_color * carved_tone(wnrm);      // the board it becomes
	vec3 col = mix(draft_color, base, k);
	col = mix(col, pigment, spot * pigment_strength);
	float alpha = mix(draft_alpha, 1.0, smoothstep(0.0, softness, d));

	if (reject_t >= 0.0) {
		float rfront = (reject_t / reject_dur) * (reach + 0.1);
		float dr = rfront - ((reach + 0.05) - r + wob);     // travels inward, toward the cursor
		float kr = smoothstep(-softness * 0.3, softness, dr);
		float bandr = wave_band(dr, v.y);
		float spotr = soft_spots(v, bandr);
		col = mix(col, reject_color, max(kr * 0.8, bandr * 0.8));
		col = mix(col, reject_pigment, spotr * pigment_strength);
		float fade = smoothstep(0.65, 1.0, reject_t / reject_dur);
		alpha = mix(alpha, draft_alpha, kr) * (1.0 - fade);
	}
	ALBEDO = col;
	ALPHA = alpha;
	ROUGHNESS = 0.85;
}

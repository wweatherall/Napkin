// Opaque operation wave for edits of an existing board (always alpha = 1).
// Kept separate from confirm_wave.gdshader so Godot renders the board in the opaque pass with depth writes
// instead of the transparent pass (where cull_disabled + depth_prepass_alpha hid side faces and interior edges).
shader_type spatial;
render_mode cull_back;

#include "res://wave_board.gdshaderinc"

void fragment() {
	float r = distance(wpos, origin);
	float wob = wave_wobble(wpos, tn);
	vec2 v = voronoi(wpos / cell_size);

	float front = (t / duration) * (reach + 0.1);
	float d = front - (r + wob);
	float band = wave_band(d, v.y);
	float spot = soft_spots(v, band);

	// a soft amber band on the front (moving or waiting, same look)
	vec3 col = mix(base_color * carved_tone(wnrm), draft_color, band * 0.4);
	col = mix(col, pigment, spot * pigment_strength);

	if (reject_t >= 0.0) {
		float rfront = (reject_t / reject_dur) * (reach + 0.1);
		float dr = rfront - ((reach + 0.05) - r + wob);     // travels inward, toward the cursor
		float bandr = wave_band(dr, v.y);
		float spotr = soft_spots(v, bandr);
		col = mix(col, reject_color, bandr * 0.65);
		col = mix(col, reject_pigment, spotr * pigment_strength);
	}
	ALBEDO = col;
	ROUGHNESS = 0.85;
}

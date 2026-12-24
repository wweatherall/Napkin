// Carved light (T577): one tone for every shader that draws a board, from the face's direction alone, so two flush
// boards always match. Faces square to the model's axes keep today's colour, and with it the wave's contrast (W10);
// a sloping face darkens the more it looks away from CARVED_KEY.
global uniform float carved;           // 1 = Carved, 0 = Plain (Preferences: view.shading)

// Its three parts differ, so the four bevels round a panel take four tones, on a door lying down or standing either way.
const vec3 CARVED_KEY = vec3(-0.55, 0.78, 0.30);
const vec3 CARVED_AWAY = vec3(0.70, 0.67, 0.62);
const float CARVED_SLOPE = 0.15;       // how soon a slope counts: a 14 degree bevel is near full, a hair's tilt nothing

float carved_shade(vec3 n) {
	vec3 slope = n * (1.0 - n * n);    // zero on faces square to an axis, and smooth between them
	float steep = length(slope);
	return carved * (1.0 - exp(-steep / CARVED_SLOPE)) * 0.5 * (1.0 - dot(slope, CARVED_KEY) / max(steep, 1e-5));
}

vec3 carved_tone(vec3 n) {
	return mix(vec3(1.0), CARVED_AWAY, carved_shade(normalize(n)));
}

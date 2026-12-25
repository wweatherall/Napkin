// What the two board waves share (confirm_wave.gdshader for a new board, confirm_wave_opaque.gdshader for an edit): their
// settings, the pigment cells and the front's band. Lines have their own (confirm_wave_lines.gdshader).
#include "res://carved.gdshaderinc"
#include "res://wave_edge.gdshaderinc"

uniform vec3 base_color : source_color = vec3(0.82, 0.80, 0.76);
uniform vec3 draft_color : source_color = vec3(0.95, 0.72, 0.30);
uniform vec3 pigment : source_color = vec3(0.36, 0.20, 0.10);
uniform vec3 reject_color : source_color = vec3(0.86, 0.18, 0.13);
uniform vec3 reject_pigment : source_color = vec3(0.42, 0.05, 0.04);
uniform vec3 origin;                   // world space, metres
uniform float t = 0.0;                 // forward wave time (moved back and forth by the script while waiting)
uniform float tn = 0.0;                // free-running time: keeps the edge alive while the front waits
uniform float duration = 0.8;
uniform float reach = 0.5;
uniform float reject_t = -1.0;         // seconds since the red return wave started (-1 = none)
uniform float reject_dur;
uniform float cell_size;
uniform float pigment_strength;

varying vec3 wpos;
varying vec3 wnrm;

vec2 voronoi(vec3 p) {
	vec3 i = floor(p);
	vec3 f = fract(p);
	float md = 8.0;
	float id = 0.0;
	for (int z = -1; z <= 1; z++)
	for (int y = -1; y <= 1; y++)
	for (int x = -1; x <= 1; x++) {
		vec3 g = vec3(float(x), float(y), float(z));
		vec3 r = g + hash3(i + g) - f;
		float d = dot(r, r);
		if (d < md) {
			md = d;
			id = hash3(i + g + 17.0).x;
		}
	}
	return vec2(sqrt(md), id);
}

// round, blurry pigment cells (gaussian from the cell centre, not the cell's polygon)
float soft_spots(vec2 v, float band) {
	float rad = mix(0.06, 0.42, band);
	return exp(-(v.x * v.x) / (rad * rad) * 2.0) * band;
}

// how strongly the front shows here: `d` metres behind it, `id` the cell's own number (0..1)
float wave_band(float d, float id) {
	return exp(-pow((d + (id - 0.5) * 0.02 - 0.02) / 0.035, 2.0));
}

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = (MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz;
}

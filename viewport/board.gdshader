// A board without a wood: one flat colour, toned by which way its faces slope (carved.gdshaderinc).
shader_type spatial;
// Not diffuse_burley: with specular_schlick_ggx an Intel HD 3000 (Mesa, Linux) leaves many pixels unlit, a speckle.
render_mode cull_back, diffuse_lambert, specular_schlick_ggx;

#include "res://carved.gdshaderinc"

uniform vec4 base_color : source_color = vec4(0.82, 0.80, 0.76, 1.0);

varying vec3 wnrm;

void vertex() {
	wnrm = (MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz;
}

void fragment() {
	ALBEDO = base_color.rgb * carved_tone(wnrm);
	ROUGHNESS = 0.85;
}

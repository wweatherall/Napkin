shader_type spatial;
// One fur layer. kitten.gd stacks these with next_pass.
// Mesh data: UV + UV2.x = rest position, UV2.y = short length, COLOR.r = long length / 0.3,
// TANGENT = comb direction, CUSTOM0.xy = coat texture UV.
render_mode cull_back, diffuse_lambert_wrap, specular_disabled;

uniform sampler2D coat : source_color, filter_linear;   // rgb colour, a = tuft height
uniform sampler3D strand_map : filter_linear, repeat_enable;
uniform float long_hair = 0.0;        // 0 short, 1 long
uniform float rim_light = 0.10;
uniform float layer = 0.0;            // 0 at the skin, 1 at the tips
uniform float layer_gap = 0.0625;     // distance to the layer below, set by kitten.gd
uniform float length_scale = 1.0;
uniform float strands = 185.0;         // strands per metre
uniform float thickness = 0.66;
uniform float lift = 0.62;            // 0 lies flat, 1 stands up
uniform float root_shade = 0.74;
uniform float far_shade = 0.95;        // overall brightness from a distance
uniform float tuft_pixels = 1.7;      // strands never get narrower than about this on screen
uniform float max_merge = 3.0;        // doublings of tuft size before the coat goes solid
uniform vec3 push = vec3(0.0);        // world-space drag from movement, wind and gravity

varying vec3 rest;
varying float len;
varying vec2 coat_uv;
varying float high;                   // height of this layer here
varying float gap;                    // and how far down the next one is
varying vec3 grow;                    // view-space strand travel per unit of layer

// Shade in linear light. Compatibility hands us sRGB colours, Forward+ linear ones.
vec3 shaded(vec3 c, float amount) {
	return OUTPUT_IS_SRGB ? c * pow(amount, 1.0 / 2.2) : c * amount;
}

void vertex() {
	rest = vec3(UV, UV2.x);
	len = mix(UV2.y, COLOR.r * 0.3, long_hair) * length_scale;
	coat_uv = CUSTOM0.xy;
	vec3 n = normalize(NORMAL);
	vec3 t = normalize(TANGENT);
	// Where the body turns away from view, gaps between layers show most. There, slide the
	// layers up towards the tips: the fur is solid lower down, so none are needed there.
	vec3 to_eye = -normalize((MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz);
	float edge = 1.0 - smoothstep(0.15, 0.75, dot(normalize(mat3(MODELVIEW_MATRIX) * n), to_eye));
	float low = layer - layer_gap;
	high = mix(layer, 0.45 + 0.55 * layer, edge);
	gap = high - (low > 0.01 ? mix(low, 0.45 + 0.55 * low, edge) : 0.0);
	float h = high;
	vec3 bend = (inverse(mat3(MODEL_MATRIX)) * push) * h * h;
	float up = mix(lift, lift * 0.80, long_hair);           // long hair lies down and drapes
	vec3 dir = n * up * h + t * (0.35 * h + 0.55 * h * h) + bend;
	dir += n * max(0.0, 0.25 * h - dot(dir, n));   // never sink into the skin
	VERTEX += dir * len;
	grow = mat3(MODELVIEW_MATRIX) * (n * up + t * (0.35 + 1.1 * h) + bend * 2.0 / max(h, 0.01)) * len;
}

// Distance to the nearest strand centre (x) and that strand's random id (y),
// baked by Source/model/strands.py: one lookup in place of eight hashes.
vec2 strand(vec3 p) {
	return textureLod(strand_map, p / 16.0, 0.0).rg * vec2(1.2, 1.0);
}

void fragment() {
	if (len < 0.0012) {
		discard;
	}
	float density = strands * mix(1.0, 0.72, long_hair);
	vec3 p = rest * density;
	vec3 px = dFdx(p);
	vec3 py = dFdy(p);
	// Strands smaller than a pixel turn into dark speckle, so with distance they
	// merge into tufts of a steady on-screen size, and finally into a solid coat.
	// Measured across the view, so surfaces seen edge-on keep their strands.
	float area = length(cross(px, py));
	float major = max(length(px), length(py));
	float foot = 1.6 * mix(area / max(major, 1e-5), sqrt(area), 0.4);
	float merge = max(0.0, log2(max(foot, 1e-5) * tuft_pixels));
	float far = smoothstep(max_merge - 1.0, max_merge, merge);
	float step_ = floor(merge);
	float blend = smoothstep(0.5, 1.0, merge - step_);
	float size = exp2(-step_);

	// Trace the view ray through the gap down to the next layer, following the curve
	// of the body, so that even a few layers show whole strands and a clean outline.
	vec3 vx = dFdx(VERTEX);
	vec3 vy = dFdy(VERTEX);
	vec3 g = cross(vx, vy);
	float gg = max(dot(g, g), 1e-20);
	vec3 n = g / sqrt(gg);                                        // the way this fur layer faces, not the skin
	n *= dot(n, VIEW) < 0.0 ? -1.0 : 1.0;
	float c = max(dot(n, VIEW), 0.03);
	vec3 along = n * c - VIEW;                                    // ray direction across the skin
	vec2 to = vec2(dot(cross(along, vy), g), dot(cross(vx, along), g)) / gg;
	float bend = clamp(dot(dFdx(NORMAL) * to.x + dFdy(NORMAL) * to.y, along) / max(dot(along, along), 0.05), 0.3, 14.0);
	float rise = max(dot(grow, n), 0.12 * len);                    // metres per unit of layer
	bend /= 1.0 + bend * rise * high;                            // fur stands out from the body, so curves less
	float drop = rise * gap;
	float inside = c * c - 2.0 * bend * drop;
	float reach = inside > 0.0 ? 2.0 * drop / (c + sqrt(inside)) : 2.0 * c / bend;
	vec3 lean = grow - n * dot(grow, n);
	vec2 comb = vec2(dot(cross(lean, vy), g), dot(cross(vx, lean), g)) / gg;
	vec3 p_to = px * to.x + py * to.y;
	vec3 p_comb = px * comb.x + py * comb.y;
	vec2 ux = dFdx(coat_uv);
	vec2 uy = dFdy(coat_uv);

	// No strand here is tall enough to reach this layer: nothing to trace.
	if (high - gap > mix(1.0, textureLod(coat, coat_uv, 0.0).a + 0.12, 0.7 * long_hair)) {
		discard;
	}
	float stout = clamp(foot * size * 0.45, 0.0, 0.5);   // tips never thinner than about a pixel

	bool hit = false;
	float id = 0.0;
	float at = high;
	float go = 0.0;
	vec4 paint = vec4(0.0);
	for (int i = 0; i < 9; i++) {
		float down = clamp((c * go - 0.5 * bend * go * go) / rise, 0.0, gap);
		at = high - down;
		vec3 q = p + p_to * go + p_comb * down;
		vec2 s = strand(q * size);
		if (blend > 0.0) {
			s = mix(s, strand(q * size * 0.5), blend);
		}
		id = s.y;
		vec2 duv = ux * (to.x * go + comb.x * down) + uy * (to.y * go + comb.y * down);
		duv *= min(1.0, 0.0045 / max(length(duv), 1e-6));     // stay inside the painted margin
		paint = textureLod(coat, coat_uv + duv, 0.0);
		float tip = mix(0.8, 1.0, id);                  // strands differ in height
		tip *= mix(1.0, paint.a, 0.7 * long_hair);     // long hair gathers into locks
		float r = thickness * sqrt(max(0.0, 1.0 - at / tip));
		r = at < tip ? max(r, stout) : -1.0;
		r = mix(r, layer <= 0.61 ? 1.8 : -0.4, far);
		if (s.x <= r) {
			hit = true;
			break;
		}
		if (go >= reach) {
			break;
		}
		// the map holds distances, so stride straight to the next strand
		float pace = max(length(p_to + p_comb * (c - bend * go) / rise) * size, 1e-3);
		go = min(reach, go + max(max(s.x - r, 0.22) / pace, reach / 8.0));
	}
	if (!hit) {
		discard;
	}
	float calm = clamp(merge / 2.0, 0.0, 1.0);      // less contrast between root and tip far away
	float root = mix(1.0, root_shade - 0.14 * long_hair, smoothstep(0.004, 0.035, len));   // short fur hides no shadow
	float shade = mix(root, 1.03, pow(max(at, 0.0), 0.8)) * mix(0.95, 1.03, id);
	shade = mix(shade, far_shade, 0.8 * calm);
	vec3 col = shaded(paint.rgb, shade);
	ALBEDO = col;
	ROUGHNESS = 0.9;
	float rim = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	EMISSION = (col + 0.05) * rim * rim_light * mix(at, 0.5, calm);      // light catching the tips
}

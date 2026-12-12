shader_type spatial;
render_mode cull_back, specular_schlick_ggx;

uniform vec2 origin_xz;
uniform vec2 grid_m = vec2(10.0, 7.0);
uniform float angle_rad;

// Stone courses and wider dark setts, drawn in world metres on the original deck.
float varied(vec2 id) {
	return fract(sin(dot(id, vec2(127.1, 311.7))) * 43758.5453);
}

void fragment() {
	vec2 rel = UV - origin_xz;
	float c = cos(angle_rad);
	float s = sin(angle_rad);
	vec2 p = vec2(c * rel.x + s * rel.y, -s * rel.x + c * rel.y);
	vec2 aa = max(fwidth(p), vec2(0.002));
	vec2 strip_dist = abs(fract(p / grid_m + 0.5) - 0.5) * grid_m;
	vec2 strips = 1.0 - smoothstep(vec2(0.09), vec2(0.11) + aa, strip_dist);
	float strip = max(strips.x, strips.y);
	vec2 slab = vec2(0.60, 0.43);
	vec2 running = p + vec2(mod(floor(p.y / slab.y), 2.0) * slab.x * 0.5, 0.0);
	vec2 j = abs(fract(running / slab + 0.5) - 0.5) * slab;
	vec2 grout = (1.0 - smoothstep(vec2(0.0035), vec2(0.008) + aa, j)) * (1.0 - smoothstep(vec2(0.013), vec2(0.14), aa));
	float joint = max(grout.x, grout.y);
	float variation = (varied(floor(running / slab)) - 0.5) * 0.035 * (1.0 - smoothstep(0.04, 0.30, max(aa.x, aa.y)));
	vec3 stone = vec3(0.43, 0.425, 0.408) + variation;
	ALBEDO = mix(stone * (1.0 - joint * 0.32), vec3(0.175, 0.175, 0.16), strip);
	ROUGHNESS = 0.91;
}

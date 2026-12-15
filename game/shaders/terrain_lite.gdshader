shader_type spatial;
render_mode cull_back, diffuse_lambert, specular_disabled;

// Same mesh, elevations and ownership mask as the full material. This path
// keeps terrain colours and broad paving but avoids regional microdetail.
uniform bool use_chunk_mask = false;
uniform sampler2D chunk_mask_tex : filter_nearest, repeat_disable, hint_default_black;
uniform vec2 grid_origin_world_xz;
uniform float chunk_size_m = 500.0;
uniform ivec2 grid_size_xy;
uniform bool paving_rollout_enabled = false;
uniform bool physical_sidewalks = false;
uniform sampler2D paving_rollout_index : filter_nearest, repeat_disable;
uniform sampler2DArray paving_rollout_atlas : filter_linear, repeat_disable;
uniform vec2 paving_rollout_origin;
uniform ivec2 paving_rollout_size;

varying vec3 world_pos;
varying vec3 world_normal;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

vec2 paving_at(vec2 pos) {
	vec2 page = (pos - paving_rollout_origin) / 125.0;
	ivec2 cell = ivec2(floor(page));
	if (any(lessThan(cell, ivec2(0))) || any(greaterThanEqual(cell, paving_rollout_size))) { return vec2(0.0); }
	vec2 encoded = texelFetch(paving_rollout_index, cell, 0).rg;
	float id = round(encoded.r * 255.0) + 256.0 * round(encoded.g * 255.0) - 1.0;
	if (id < 0.0) { return vec2(0.0); }
	float slot = mod(id, 16.0);
	vec2 base = 137.0 * vec2(mod(slot, 4.0), floor(slot / 4.0));
	vec2 uv = (base + fract(page) * 125.0 + 6.0) / 548.0;
	return texture(paving_rollout_atlas, vec3(uv, floor(id / 16.0))).rg;
}

void fragment() {
	if (use_chunk_mask) {
		ivec2 tile = ivec2(floor(vec2(world_pos.x - grid_origin_world_xz.x, grid_origin_world_xz.y - world_pos.z) / chunk_size_m));
		if (all(greaterThanEqual(tile, ivec2(0))) && all(lessThan(tile, grid_size_xy))) {
			if (texelFetch(chunk_mask_tex, tile, 0).r > 0.5) { discard; }
		}
	}
	float h = world_pos.y;
	float slope = 1.0 - clamp(normalize(world_normal).y, 0.0, 1.0);
	vec3 low_grass = vec3(0.28, 0.48, 0.24);
	vec3 high_grass = vec3(0.36, 0.50, 0.25);
	vec3 col = mix(low_grass, high_grass, smoothstep(2.2, 90.0, h));
	col = mix(col, vec3(0.42, 0.44, 0.30), smoothstep(90.0, 220.0, h));
	col = mix(vec3(0.76, 0.71, 0.56), col, smoothstep(1.35, 2.2, h));
	col = mix(col, vec3(0.46, 0.45, 0.42), smoothstep(0.20, 0.44, slope));
	if (h < -0.15) { col = vec3(0.11, 0.21, 0.27); }
	if (paving_rollout_enabled && h > 1.15) {
		vec2 cover = paving_at(world_pos.xz);
		if (!physical_sidewalks) {
			col = mix(col, vec3(0.59, 0.565, 0.523), smoothstep(0.14, 0.8, cover.r) * smoothstep(1.65, 2.2, h));
		}
		col = mix(col, vec3(0.23, 0.24, 0.27), smoothstep(0.22, 0.79, cover.g) * smoothstep(1.15, 2.0, h));
	}
	ALBEDO = col;
	ROUGHNESS = 0.92;
}

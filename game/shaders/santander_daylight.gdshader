shader_type sky;

// Linear sky colors. Static maritime fair weather keeps radiance updates out of the frame loop.
uniform vec3 zenith = vec3(0.133, 0.323, 0.63);
uniform vec3 horizon = vec3(0.57, 0.72, 0.82);
uniform vec3 ground_tint = vec3(0.12, 0.19, 0.24);
uniform float coverage : hint_range(0.3, 0.75) = 0.595;

float hash21(vec2 p) {
	vec3 h = fract(vec3(p.xyx) * 0.1031);
	h += dot(h, h.yzx + 33.33);
	return fract((h.x + h.y) * h.z);
}

float value_noise(vec2 p) {
	vec2 q = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash21(q), hash21(q + vec2(1.0, 0.0)), u.x),
		mix(hash21(q + vec2(0.0, 1.0)), hash21(q + vec2(1.0, 1.0)), u.x), u.y);
}

float cloud_field(vec2 uv) {
	const mat2 turn = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8));
	float a = 0.54 * value_noise(uv);
	uv = turn * uv * 2.08 + vec2(8.7, 5.3);
	a += 0.26 * value_noise(uv);
	uv = turn * uv * 2.13 + vec2(3.5, 7.0);
	a += 0.13 * value_noise(uv);
	return a + 0.07 * value_noise(turn * uv * 2.18 + 3.0);
}

void sky() {
	vec3 ray = normalize(EYEDIR);
	float height = clamp(ray.y, 0.0, 1.0);
	vec3 sun_dir = normalize(LIGHT0_ENABLED ? LIGHT0_DIRECTION : vec3(-0.4, 0.73, 0.55));
	float sun_dot = max(0.0, dot(ray, sun_dir));
	vec3 clear_sky = mix(horizon, zenith, 1.0 - exp(-3.15 * pow(height, 0.73)));
	// A small amount of warm, directional haze, with extra separation at the water line.
	clear_sky += vec3(0.14, 0.102, 0.061) * pow(sun_dot, 9.0) * exp(-height * 2.2);
	clear_sky = mix(clear_sky, ground_tint, smoothstep(0.0, 0.32, -ray.y));

	if (!AT_CUBEMAP_PASS && height > 0.018) {
		vec2 uv = ray.xz / (height + 0.31) * vec2(2.9, 3.15) + vec2(2.2, -8.1);
		vec2 warp = vec2(value_noise(uv * 0.63 + 2.0), value_noise(uv * 0.57 - 4.0)) - 0.5;
		uv += 0.92 * warp;
		float f = cloud_field(uv);
		float bank = smoothstep(coverage - 0.040, coverage + 0.103, f);
		float relief = clamp(0.53 + 2.25 * (f - cloud_field(uv + sun_dir.xz * 0.40)), 0.0, 1.0);
		vec3 cloud = mix(vec3(0.56, 0.65, 0.73), vec3(0.98, 0.985, 0.96), relief);
		cloud = mix(cloud, horizon * 1.09, 0.54 * exp(-height * 5.8));
		float fade = smoothstep(0.018, 0.19, height);
		float opacity = bank * fade * 0.78;
		clear_sky = mix(clear_sky, cloud, opacity);
		float disk = smoothstep(0.99986, 0.99996, sun_dot);
		float glow = pow(sun_dot, 180.0) * 0.13;
		clear_sky += vec3(1.0, 0.92, 0.76) * (disk * 1.85 + glow) * (1.0 - opacity * 0.86);
	}
	// Retain sky reflections without an overbright, turquoise water line.
	COLOR = AT_CUBEMAP_PASS ? clear_sky * 0.77 : clear_sky;
}

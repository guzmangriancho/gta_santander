shader_type spatial;

// Keep the baked classes and collision mesh. The ordinary hard path/stair
// tint is the only class that takes the same stone as the physical sidewalk.
uniform sampler2D stone : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec3 stone_tint : source_color = vec3(.74,.71,.67);
uniform vec3 stone_scale = vec3(1.0);
varying vec3 world_position;
varying vec3 world_normal;

void vertex() {
	world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize(MODEL_NORMAL_MATRIX * NORMAL);
}

void fragment() {
	ALBEDO = COLOR.rgb;
	if (all(lessThan(abs(COLOR.rgb - vec3(.85,.77,.66)), vec3(.009)))) {
		vec3 p = world_position * stone_scale;
		vec3 weight = pow(abs(normalize(world_normal)), vec3(4.0));
		weight /= max(dot(weight, vec3(1.0)), .001);
		vec3 tiled = texture(stone, p.zy).rgb * weight.x
			+ texture(stone, p.xz).rgb * weight.y
			+ texture(stone, p.xy).rgb * weight.z;
		ALBEDO = tiled * stone_tint;
	}
	ROUGHNESS = .88;
}

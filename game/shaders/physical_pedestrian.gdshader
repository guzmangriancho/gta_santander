shader_type spatial;

// GTAP keeps its original triangles. RGB tags are baked classes, not a
// green-hue heuristic: park deck and its skirt, or the ordinary stone deck.
#include "res://shaders/native_turf.gdshaderinc"

uniform bool stone_enabled = false;
uniform bool turf_enabled = false;
uniform sampler2D turf : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D stone : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec3 stone_tint : source_color = vec3(.74,.71,.67);
uniform vec3 stone_scale = vec3(1.0);
varying vec3 world_position;
varying vec3 world_normal;
varying flat int park_class;

bool is_class(vec3 rgb, vec3 tag) {
	return all(lessThan(abs(rgb - tag), vec3(.005)));
}

void vertex() {
	world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize(MODEL_NORMAL_MATRIX * NORMAL);
	// Both codes are reserved by pipeline/src/urban_boolean.py. GTAP exports
	// uniformly tagged triangles which survive mesh welding and clipping.
	park_class = is_class(COLOR.rgb,vec3(.35,.65,.37)) ? 1 :
		(is_class(COLOR.rgb,vec3(.25,.47,.27)) ? 2 : 0);
}

void fragment() {
	ALBEDO = COLOR.rgb;
	if (turf_enabled && park_class == 1) {
		ALBEDO = sample_native_turf(turf,world_position.xz,world_position.y);
	} else if (turf_enabled && park_class == 2) {
		// Project the small vertical skirt from the side, not top-down.
		vec3 weight = pow(abs(normalize(world_normal)),vec3(4.0));
		weight /= max(dot(weight,vec3(1.0)),.001);
		vec3 edge = texture(turf,world_position.zy/3.8).rgb*weight.x
			+ texture(turf,world_position.xz/3.8).rgb*weight.y
			+ texture(turf,world_position.xy/3.8).rgb*weight.z;
		ALBEDO = edge*.77;
	} else if (stone_enabled && all(lessThan(abs(COLOR.rgb - vec3(.85,.77,.66)), vec3(.009)))) {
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

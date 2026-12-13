class_name OverviewTerrain
extends Node3D

## Manages the infinite sea plane at y=0 and the coarse 50m OverviewTerrain horizon mesh.
## Automatically discards any fragment covered by a currently streamed high-detail 500m chunk.

var _grid_nx: int = 44
var _grid_ny: int = 20
var _chunk_mask_img: Image
var _chunk_mask_tex: ImageTexture
var _overview_mi: MeshInstance3D
var _sea_mi: MeshInstance3D
var _mask_dirty: bool = false


const TERRAIN_SHADER_SRC := """shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;

uniform bool use_chunk_mask = false;
uniform sampler2D chunk_mask_tex : filter_nearest, repeat_disable, hint_default_black;
uniform vec2 grid_origin_world_xz = vec2(-14692.0, 5940.0);
uniform float chunk_size_m = 500.0;
uniform ivec2 grid_size_xy = ivec2(44, 20);

uniform bool pilot_enabled = false;
uniform bool pilot_coast = false;
uniform bool pilot_beach = false;
uniform sampler2D pilot_atlas : filter_linear, repeat_disable;
uniform sampler2D pilot_grains : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec4 pilot_bounds;

varying vec3 v_world_pos;
varying vec3 v_world_nrm;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_nrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	if (use_chunk_mask) {
		int cx = int(floor((v_world_pos.x - grid_origin_world_xz.x) / chunk_size_m));
		int cy = int(floor((grid_origin_world_xz.y - v_world_pos.z) / chunk_size_m));
		if (cx >= 0 && cx < grid_size_xy.x && cy >= 0 && cy < grid_size_xy.y) {
			float loaded = texelFetch(chunk_mask_tex, ivec2(cx, cy), 0).r;
			if (loaded > 0.5) {
				discard;
			}
		}
	}

	float y = v_world_pos.y;
	float slope = 1.0 - clamp(v_world_nrm.y, 0.0, 1.0);

	vec3 col_seabed = vec3(0.11, 0.21, 0.27);
	vec3 col_sand = vec3(0.76, 0.71, 0.56);
	vec3 col_grass_low = vec3(0.28, 0.48, 0.24);
	vec3 col_grass_high = vec3(0.36, 0.50, 0.25);
	vec3 col_hill_top = vec3(0.42, 0.44, 0.30);
	vec3 col_cliff = vec3(0.46, 0.45, 0.42);

	vec3 col;
	if (y < -0.15) {
		col = col_seabed;
	} else if (y < 2.2) {
		float t = clamp((y + 0.15) / 2.35, 0.0, 1.0);
		col = mix(col_sand, col_grass_low, smoothstep(0.65, 1.0, t));
	} else if (y < 90.0) {
		col = mix(col_grass_low, col_grass_high, clamp((y - 2.2) / 88.0, 0.0, 1.0));
	} else {
		col = mix(col_grass_high, col_hill_top, clamp((y - 90.0) / 130.0, 0.0, 1.0));
	}

	// Cliffs & synthetic channel banks shaded with Cantabrian limestone rock
	float rock_t = smoothstep(0.20, 0.44, slope);
	if (y > -0.5) {
		col = mix(col, col_cliff, rock_t);
	}

	// Primera del Sardinero beside Maremondo: this surveyed upper beach sits
	// above the generic 2.2 m altitude cutoff for sand. Color the native terrain
	// in a feathered strip, so both LODs follow the actual terrain without overlaps.
	if (v_world_pos.x > 1460.0 && v_world_pos.x < 1680.0 && v_world_pos.z > -1300.0 && v_world_pos.z < -1060.0) {
		vec2 p = v_world_pos.xz - vec2(1584.0, -1112.0);
		float u = dot(p, vec2(0.7141, 0.7001));
		float v = dot(p, vec2(0.7001, -0.7141));
		float inland = 9.6 + 0.095 * max(u - 38.0, 0.0) * max(u - 38.0, 0.0);
		float limits = smoothstep(-190.0, -106.0, u) * (1.0 - smoothstep(62.0, 72.0, u));
		float sand = limits * smoothstep(inland - 0.8, inland + 1.8, v);
		sand *= (1.0 - smoothstep(5.1, 6.8, y)) * (1.0 - smoothstep(0.38, 0.55, slope));
		float grain = fract(sin(dot(floor(v_world_pos.xz * 43.0), vec2(12.9898, 78.233))) * 43758.5453);
		col = mix(col, vec3(0.73, 0.65, 0.48) * mix(0.96, 1.03, grain), sand);
	}

	if (pilot_enabled && (y > 0.035 || (pilot_coast && y >= 0.0))) {
		vec2 uv_pilot = (v_world_pos.xz - pilot_bounds.xy) / pilot_bounds.zw;
		if (min(uv_pilot.x, uv_pilot.y) > 0.0 && max(uv_pilot.x, uv_pilot.y) < 1.0) {
			vec3 classes = texture(pilot_atlas, uv_pilot).rgb;
			if (pilot_beach) {
				// Beach paint must never wash onto the cliff top above the cove.
				classes.r *= 1.0 - smoothstep(4.2, 7.0, y);
			}
			vec3 grain = texture(pilot_grains, v_world_pos.xz / 8.0).rgb;
			vec3 broad = texture(pilot_grains, v_world_pos.xz / 33.0 + vec2(0.4,0.7)).rgb;
			float bed = smoothstep(0.16, 0.33, slope);
			vec3 sand_p = vec3(0.72,0.62,0.44) * (0.88 + grain.r*0.13 + broad.r*0.05);
			vec3 rock_p = mix(vec3(0.44,0.39,0.32), vec3(0.57,0.53,0.47), clamp(broad.g*0.54 + 0.27+bed*.14,0.,1.)) * (0.82+grain.g*.21);
			vec3 grass_p = vec3(0.30,0.37,0.20) * (0.78 + grain.b*.21 + broad.b*.10);
			col = mix(col, grass_p, classes.b * (0.9 - 0.30*bed));
			col = mix(col, sand_p, classes.r * (1.0 - smoothstep(0.18, 0.42, slope)));
			float rock_cover = classes.g * (0.88 + 0.12*bed);
			if (pilot_coast) {
				rock_cover = mix(rock_cover, classes.g, smoothstep(0.28,0.88,classes.g));
				rock_p *= mix(0.84, 1.0, smoothstep(0.1, 2.4, y));
			}
			col = mix(col, rock_p, rock_cover);
		}
	}
	ALBEDO = col;
	ROUGHNESS = 0.92;
	METALLIC = 0.0;
}
"""


static func create_terrain_material(
	use_mask: bool,
	mask_tex: Texture2D,
	grid_origin_world_xz: Vector2,
	chunk_size_m: float,
	grid_size_xy: Vector2i,
) -> ShaderMaterial:
	var sh := Shader.new()
	sh.code = TERRAIN_SHADER_SRC
	var mat := ShaderMaterial.new()
	mat.shader = sh
	mat.set_shader_parameter("use_chunk_mask", use_mask)
	if mask_tex != null:
		mat.set_shader_parameter("chunk_mask_tex", mask_tex)
	mat.set_shader_parameter("grid_origin_world_xz", grid_origin_world_xz)
	mat.set_shader_parameter("chunk_size_m", chunk_size_m)
	mat.set_shader_parameter("grid_size_xy", grid_size_xy)
	return mat


func build(world_dir: String, world_idx: Dictionary) -> ShaderMaterial:
	var gxy: Array = world_idx["grid_size_x_y"]
	_grid_nx = int(gxy[0])
	_grid_ny = int(gxy[1])
	var chunk_size := float(world_idx["chunk_size_m"])
	var wb: Array = world_idx["world_bounds_xz"]
	# South-West corner of the chunk grid in Godot world XZ: (xmin, zmax)
	var grid_origin_world_xz := Vector2(float(wb[0]), float(wb[3]))

	_chunk_mask_img = Image.create_empty(_grid_nx, _grid_ny, false, Image.FORMAT_R8)
	_chunk_mask_img.fill(Color(0.0, 0.0, 0.0, 1.0))
	_chunk_mask_tex = ImageTexture.create_from_image(_chunk_mask_img)

	# 1. Sea plane at y=0 spanning beyond the visible horizon
	var plane := PlaneMesh.new()
	plane.size = Vector2(52000.0, 42000.0)
	var sea_mat := StandardMaterial3D.new()
	sea_mat.albedo_color = Color(0.06, 0.25, 0.40)
	sea_mat.roughness = 0.22
	sea_mat.metallic = 0.08
	_sea_mi = MeshInstance3D.new()
	_sea_mi.name = "SeaSurface"
	_sea_mi.mesh = plane
	_sea_mi.material_override = sea_mat
	_sea_mi.position = Vector3(-3000.0, float(world_idx.get("sea_level_m", 0.0)), 1000.0)
	_sea_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_sea_mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	add_child(_sea_mi)

	# 2. Coarse OverviewTerrain mesh (50 m/cell)
	var ov_meta: Variant = WorldDataLoader.load_json(world_dir.path_join("overview_terrain_meta.json"))
	if ov_meta is Dictionary:
		var om := ov_meta as Dictionary
		var ogw := int(om["grid_w"])
		var ogh := int(om["grid_h"])
		var ov_indices := WorldDataLoader.build_grid_indices(ogw, ogh)
		var ov_mat := create_terrain_material(
			true, _chunk_mask_tex, grid_origin_world_xz, chunk_size, Vector2i(_grid_nx, _grid_ny)
		)
		var ov_mesh := WorldDataLoader.load_terrain_mesh(world_dir.path_join("overview_terrain.bin"), ov_indices, ov_mat)
		if ov_mesh != null:
			_overview_mi = MeshInstance3D.new()
			_overview_mi.name = "OverviewTerrainMesh"
			_overview_mi.mesh = ov_mesh
			_overview_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			_overview_mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
			add_child(_overview_mi)

	# 3. Return shared detail terrain material (without discard) for high-res chunks
	return create_terrain_material(
		false, null, grid_origin_world_xz, chunk_size, Vector2i(_grid_nx, _grid_ny)
	)


func set_overview_visible(vis: bool) -> void:
	if _overview_mi != null:
		_overview_mi.visible = vis


func set_chunk_loaded(cx: int, cy: int, loaded: bool) -> void:
	if _chunk_mask_img == null:
		return
	if cx < 0 or cx >= _grid_nx or cy < 0 or cy >= _grid_ny:
		return
	var v := 1.0 if loaded else 0.0
	_chunk_mask_img.set_pixel(cx, cy, Color(v, 0.0, 0.0, 1.0))
	_mask_dirty = true


func flush_mask_texture() -> void:
	if _mask_dirty and _chunk_mask_tex != null:
		_chunk_mask_tex.update(_chunk_mask_img)
		_mask_dirty = false

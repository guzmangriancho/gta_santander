class_name WorldManager
extends Node3D

## Manages spatial 500x500m chunk streaming, 3-tier LOD/culling, OverviewTerrain handoff,
## Parayas airport rendering, and proximity POI labels around the camera.

const BUILDING_WALL_SHADER_SRC := """
shader_type spatial;
render_mode cull_back, specular_schlick_ggx;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec2 tile_size_m = vec2(2.0, 2.0);
uniform vec4 tint_color : source_color = vec4(1.0, 1.0, 1.0, 1.0);
uniform float roughness_val : hint_range(0.05, 1.0) = 0.85;
uniform float normal_strength : hint_range(0.0, 2.0) = 0.90;
uniform float weathering_strength : hint_range(0.0, 0.25) = 0.04;

varying vec3 v_world_pos;
varying vec3 v_world_nrm;

void vertex() {
	vec2 nh = NORMAL.xz;
	float nl = length(nh);
	if (nl > 0.001) {
		nh /= nl;
		TANGENT = vec3(nh.y, 0.0, -nh.x);
		BINORMAL = vec3(0.0, -1.0, 0.0);
	}
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_nrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec2 nh = v_world_nrm.xz;
	float nl = length(nh);
	nh = (nl > 0.001) ? (nh / nl) : vec2(0.0, 1.0);
	float u_m = dot(v_world_pos.xz, vec2(nh.y, -nh.x));
	float v_m = -v_world_pos.y;
	vec2 uv = vec2(u_m, v_m) / max(tile_size_m, vec2(0.01));

	vec3 alb = texture(albedo_tex, uv).rgb * tint_color.rgb;
	float w_noise = sin(v_world_pos.x * 0.17 + v_world_pos.z * 0.23) * cos(v_world_pos.y * 0.31 - v_world_pos.x * 0.09);
	alb *= (1.0 + w_noise * weathering_strength);

	// Normales OpenGL +Y nativas de Godot (nunca invertir el canal verde).
	vec3 nrm = texture(normal_tex, uv).rgb;
	ALBEDO = alb;
	NORMAL_MAP = nrm;
	NORMAL_MAP_DEPTH = normal_strength;
	ROUGHNESS = roughness_val;
	METALLIC = 0.0;
}
"""

const BUILDING_ROOF_SHADER_SRC := """
shader_type spatial;
render_mode cull_back, specular_schlick_ggx;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec2 tile_size_m = vec2(2.0, 2.0);
uniform vec4 tint_color : source_color = vec4(1.0, 1.0, 1.0, 1.0);
uniform float roughness_val : hint_range(0.05, 1.0) = 0.88;
uniform float normal_strength : hint_range(0.0, 2.0) = 0.85;
uniform int roof_mode = 0;

varying vec3 v_world_pos;
varying vec3 v_world_nrm;

void vertex() {
	TANGENT = vec3(1.0, 0.0, 0.0);
	BINORMAL = vec3(0.0, 0.0, 1.0);
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_nrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec2 horiz_nrm = v_world_nrm.xz;
	float horiz_len = length(horiz_nrm);
	float is_sloped = smoothstep(0.06, 0.16, horiz_len);
	vec2 slope_dir = horiz_len > 0.001 ? (horiz_nrm / horiz_len) : vec2(0.0, 1.0);
	vec2 eave_dir = vec2(-slope_dir.y, slope_dir.x);
	vec2 uv_slope = vec2(dot(v_world_pos.xz, eave_dir), dot(v_world_pos.xz, slope_dir));
	vec2 uv_m = mix(v_world_pos.xz, uv_slope, is_sloped);
	vec2 tex_uv = uv_m / max(tile_size_m, vec2(0.01));
	vec3 base_alb = texture(albedo_tex, tex_uv).rgb;
	vec3 base_nrm = texture(normal_tex, tex_uv).rgb;

	float macro = sin(v_world_pos.x * 0.13 + v_world_pos.z * 0.19) * cos(v_world_pos.z * 0.11 - v_world_pos.x * 0.17);
	float facet_shade = 1.0 + is_sloped * (slope_dir.x * 0.045 - slope_dir.y * 0.035);
	vec3 col = base_alb * tint_color.rgb * facet_shade;
	vec3 final_nrm = base_nrm;

	if (roof_mode == 0) {
		// Cubierta cantabra de teja ceramica (acanalado + solapes por hiladas).
		float rib_phase = uv_m.x / 0.27;
		float course_phase = uv_m.y / 0.34;
		float rib_id = floor(rib_phase);
		float course_id = floor(course_phase);
		float rib_wave = cos(rib_phase * 6.2831853);
		float rib_slope = sin(rib_phase * 6.2831853);
		float course_f = fract(course_phase);
		float course_lip = smoothstep(0.0, 0.12, course_f);
		// Suppress sub-pixel procedural detail before it becomes aerial moire.
		float visible_detail = 1.0 - smoothstep(0.15, 0.65, max(fwidth(rib_phase), fwidth(course_phase)));
		float tile_var = (fract(sin(dot(vec2(rib_id, course_id), vec2(12.9898, 78.233))) * 43758.5453) - 0.5) * visible_detail;
		vec3 tile_tint = tint_color.rgb * facet_shade * (1.0 + tile_var * 0.10 + macro * 0.11);
		float tex_luma = dot(base_alb, vec3(0.299, 0.587, 0.114));
		col = tile_tint * mix(0.84, 1.12, tex_luma);
		col *= mix(0.91, (0.86 + 0.14 * (0.5 + 0.5 * rib_wave)) * (0.82 + 0.18 * course_lip), visible_detail);
		col *= (1.0 + (base_alb.r - 0.43) * 0.18);
		vec2 proc_nxy = vec2(rib_slope * 0.22, (1.0 - course_lip) * 0.25) * visible_detail;
		final_nrm = clamp(base_nrm + vec3(proc_nxy * 0.5, 0.0), vec3(0.0), vec3(1.0));
	} else {
		// Las cubiertas planas siguen siendo mates; donde hay inclinación,
		// se lee una pizarra de piezas solapadas en lugar de paneles grandes.
		float roof_slope = 1.0 - abs(v_world_nrm.y);
		vec2 piece = uv_m / vec2(0.28, 0.34);
		piece.x += mod(floor(piece.y), 2.0) * 0.5;
		vec2 cell = fract(piece);
		float joint = max(1.0 - smoothstep(0.0, 0.12, cell.y), 1.0 - smoothstep(0.0, 0.08, cell.x));
		float visual_pitch = smoothstep(0.025, 0.16, roof_slope);
		visual_pitch *= 1.0 - smoothstep(0.18, 0.70, max(fwidth(piece.x), fwidth(piece.y)));
		col *= (1.0 - joint * 0.13 * visual_pitch) * (1.0 + macro * 0.06);
	}

	ALBEDO = col;
	NORMAL_MAP = final_nrm;
	NORMAL_MAP_DEPTH = normal_strength;
	ROUGHNESS = roughness_val;
	METALLIC = 0.0;
}
"""

const MAX_ASYNC_CHUNK_IO := 2
const STARTUP_COLLISION_MARGIN_M := 100.0
const HARDSCAPE_MID_EXTENSION_M := 250.0
const MAX_ASYNC_AF_OCC := 1
const AUTO_ROOF_BUILDER := preload("res://scripts/assets/AutoRoofBuilder.gd")

var world_index: Dictionary = {}
var _world_dir: String = ""
var stream_debug: bool = false
var _stream_phase_begin_us := 0
var _stream_costs: Dictionary = {}
var _stream_targets: Dictionary = {}


func _profile_phase(key: String, target: Variant = null) -> void:
	if not stream_debug:
		return
	var now := Time.get_ticks_usec()
	_stream_costs[key] = float(_stream_costs.get(key, 0.0)) + (now - _stream_phase_begin_us) / 1000.0
	if target != null:
		_stream_targets[key] = str(target)
	_stream_phase_begin_us = now


func get_stream_debug() -> Dictionary:
	_io_mutex.lock()
	var ready_io := _chunk_io_ready.size()
	var ready_deco := _af_occ_ready.size()
	_io_mutex.unlock()
	return {"tile": str(_last_cam_chunk), "active": _loaded_chunks.size(), "candidates": _pending_loads_count,
		"io_running": _chunk_io_tasks.size(), "io_ready": ready_io, "assembling": str(_chunk_assembly.get("key", "-")), "assembly_stage": int(_chunk_assembly.get("stage", -1)),
		"deco_running": _af_occ_tasks.size(), "deco_ready": ready_deco, "parts": _stream_costs.duplicate(), "targets": _stream_targets.duplicate()}

var _overview: OverviewTerrain
var _airport: AirportGen

var _shared_terrain_indices: PackedInt32Array
var _shared_terrain_indices_mid: PackedInt32Array
var _terrain_mat: ShaderMaterial
var _bldg_wall_shader: Shader
var _bldg_roof_shader: Shader
var _fallback_alb_tex: ImageTexture
var _fallback_nrm_tex: ImageTexture
var _bldg_mats: Array[Material] = []
var _road_mat: StandardMaterial3D
var _sidewalk_mat: StandardMaterial3D
var _markings_mat: StandardMaterial3D
var _ped_mat: ShaderMaterial
var _pereda_turf_mat: StandardMaterial3D
var _poi_mat: StandardMaterial3D
var _poi_box_mesh: BoxMesh
var _debug_mat: StandardMaterial3D

var asset_catalog: AssetCatalog
var zone_interpreter: ZoneMapInterpreter
var auto_facade_system: AutoFacadeSystem
var _asset_overlay_vis_m: float = 520.0
var _asset_lod_near_only: bool = true
var _asset_tier_cfg: Dictionary = {
	"small": 125.0,
	"medium": 240.0,
	"large": 520.0,
	"landmark": 2000.0,
	"surface": 550.0,
}
var _last_zone_reload_ms: float = 0.0
var _auto_facade_queue: Array[Vector2i] = []
var _auto_facade_queued_set: Dictionary = {}
var _max_auto_facades_per_frame: int = 1

var _chunk_metas: Dictionary = {}        # Vector2i(cx, cy) -> Dictionary
var _chunk_centers: Dictionary = {}      # Vector2i(cx, cy) -> Vector2
var _loaded_chunks: Dictionary = {}      # Vector2i(cx, cy) -> WorldChunk
var _hidden_story_groups: Dictionary = {} # Session-only; default present-day visibility.
var _grid_origin_world_xz: Vector2 = Vector2.ZERO
var _grid_nx: int = 44
var _grid_ny: int = 20
var _chunk_size: float = 500.0

var _near_radius: float = 900.0
var _mid_radius: float = 1850.0
var _unload_radius: float = 2200.0
var _auto_facade_radius: float = 950.0
var _auto_facade_unload_radius: float = 1150.0
var _occluder_radius: float = 650.0
var _poi_label_radius: float = 250.0
var _max_loads_per_frame: int = 2
var _max_unloads_per_frame: int = 6
var _max_collider_builds_per_frame: int = 1
var _max_stream_budget_ms: float = 6.0
var _detail_scale: float = 1.0
var _occlusion_enabled: bool = true
var _quality_preset_name: String = "Equilibrado"
var _last_scan_pos: Vector2 = Vector2(1e9, 1e9)
var _last_scan_msec: int = 0

var _layer_flags: Dictionary = {
	"buildings": true,
	"roads": true,
	"pedestrian": true,
	"pois": true,
	"auto_facades": true,
	"overview": true,
	"canopy": true,
	"debug_logic": false,
}

var _label_pool: Array[Label3D] = []
var _pending_loads_count: int = 0
var _last_cam_chunk: Vector2i = Vector2i(-1, -1)

var _io_mutex: Mutex = Mutex.new()
var _chunk_io_tasks: Dictionary = {}
var _chunk_io_ready: Dictionary = {}
var _chunk_assembly: Dictionary = {}
var _af_occ_tasks: Dictionary = {}
var _af_occ_ready: Dictionary = {}
var _manual_ids_snapshot: Dictionary = {}


func _exit_tree() -> void:
	_drain_all_worker_tasks()


func _drain_all_worker_tasks() -> void:
	for k_v in _chunk_io_tasks.keys():
		var tid: int = int(_chunk_io_tasks[k_v])
		WorkerThreadPool.wait_for_task_completion(tid)
	_chunk_io_tasks.clear()
	for k_v in _af_occ_tasks.keys():
		var tid2: int = int(_af_occ_tasks[k_v])
		WorkerThreadPool.wait_for_task_completion(tid2)
	_af_occ_tasks.clear()
	_io_mutex.lock()
	_chunk_io_ready.clear()
	_chunk_assembly.clear()
	_af_occ_ready.clear()
	_io_mutex.unlock()


func initialize(world_dir: String, texture_max_size: int = 0, terrain_lite: bool = false) -> Dictionary:
	_world_dir = world_dir
	var idx_data: Variant = WorldDataLoader.load_json(world_dir.path_join("world_index.json"))
	if idx_data == null or not (idx_data is Dictionary):
		push_error("WorldManager: failed to load world_index.json from " + world_dir)
		return {}
	world_index = idx_data as Dictionary

	_chunk_size = float(world_index["chunk_size_m"])
	var gxy: Array = world_index["grid_size_x_y"]
	_grid_nx = int(gxy[0])
	_grid_ny = int(gxy[1])
	var wb: Array = world_index["world_bounds_xz"]
	_grid_origin_world_xz = Vector2(float(wb[0]), float(wb[3]))

	var st_cfg: Dictionary = world_index.get("streaming", {})
	_near_radius = float(st_cfg.get("near_radius_m", 1500.0))
	_mid_radius = float(st_cfg.get("mid_radius_m", 3200.0))
	_unload_radius = float(st_cfg.get("unload_radius_m", 3600.0))
	_poi_label_radius = float(st_cfg.get("poi_label_radius_m", 250.0))
	_max_loads_per_frame = int(st_cfg.get("max_loads_per_frame", 3))
	_max_unloads_per_frame = int(st_cfg.get("max_unloads_per_frame", 6))

	var cfg_v: Variant = WorldDataLoader.load_json("res://config/asset_streaming.json")
	if cfg_v is Dictionary:
		var cfg := cfg_v as Dictionary
		_near_radius = float(cfg.get("near_radius_m", _near_radius))
		_mid_radius = float(cfg.get("mid_radius_m", _mid_radius))
		_unload_radius = float(cfg.get("unload_radius_m", _unload_radius))
		_auto_facade_radius = float(cfg.get("auto_facade_radius_m", _auto_facade_radius))
		_auto_facade_unload_radius = float(cfg.get("auto_facade_unload_radius_m", _auto_facade_unload_radius))
		_occluder_radius = float(cfg.get("occluder_radius_m", _occluder_radius))
		_max_loads_per_frame = int(cfg.get("max_loads_per_frame", _max_loads_per_frame))
		_max_collider_builds_per_frame = int(cfg.get("max_collider_builds_per_frame", _max_collider_builds_per_frame))
		_max_auto_facades_per_frame = int(cfg.get("max_auto_facades_per_frame", _max_auto_facades_per_frame))
		_max_stream_budget_ms = float(cfg.get("max_stream_budget_ms", _max_stream_budget_ms))
		_asset_overlay_vis_m = float(cfg.get("asset_overlay_visibility_m", _asset_overlay_vis_m))
		_asset_lod_near_only = bool(cfg.get("asset_lod_near_only", true))
		_asset_tier_cfg = {
			"small": float(cfg.get("small_asset_visibility_m", 125.0)),
			"medium": float(cfg.get("medium_asset_visibility_m", 240.0)),
			"large": float(cfg.get("large_asset_visibility_m", _asset_overlay_vis_m)),
			"landmark": float(cfg.get("landmark_asset_visibility_m", 2000.0)),
			"surface": float(cfg.get("surface_overlay_visibility_m", 550.0)),
		}

	for ch_v in world_index.get("chunks", []):
		var ch: Dictionary = ch_v as Dictionary
		var key := Vector2i(int(ch["cx"]), int(ch["cy"]))
		_chunk_metas[key] = ch
		var ca: Array = ch["center_world_xz"] as Array
		_chunk_centers[key] = Vector2(float(ca[0]), float(ca[1]))

	asset_catalog = AssetCatalog.new()
	asset_catalog.texture_max_size = texture_max_size
	asset_catalog.ensure_loaded()
	zone_interpreter = ZoneMapInterpreter.new()
	zone_interpreter.reload_all(world_index)
	_manual_ids_snapshot = zone_interpreter.get_manual_facade_ids().duplicate()
	auto_facade_system = AutoFacadeSystem.new()
	auto_facade_system.reload(asset_catalog)

	_init_shared_resources()

	_overview = OverviewTerrain.new()
	_overview.name = "OverviewAndSea"
	add_child(_overview)
	_terrain_mat = _overview.build(_world_dir, world_index, _sidewalk_mat, _road_mat, terrain_lite)
	var native_grass := _terrain_mat.get_shader_parameter("pereda_grass") as Texture2D
	if native_grass == null:
		native_grass = OverviewTerrain._load_pereda_grass()
	if native_grass != null:
		_ped_mat.set_shader_parameter("turf", native_grass)
		_ped_mat.set_shader_parameter("turf_enabled", true)
		_pereda_turf_mat = StandardMaterial3D.new()
		_pereda_turf_mat.resource_name = "cesped_pereda_nativo"
		_pereda_turf_mat.albedo_texture = native_grass
		_pereda_turf_mat.roughness = 0.93
		_pereda_turf_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	_overview.mount_bay_silhouettes(_world_dir, world_index, _bldg_mats)

	var dune_grass := preload("res://scripts/world/PuntalDryGrass.gd").new()
	dune_grass.name = "PuntalDryGrass"
	add_child(dune_grass)
	dune_grass.build()

	_airport = AirportGen.new()
	_airport.name = "ParayasAirport"
	add_child(_airport)
	_airport.build(_world_dir)

	return world_index


func _ensure_fallback_textures() -> void:
	if _fallback_alb_tex == null:
		var img_a := Image.create(4, 4, false, Image.FORMAT_RGBA8)
		img_a.fill(Color.WHITE)
		_fallback_alb_tex = ImageTexture.create_from_image(img_a)
	if _fallback_nrm_tex == null:
		var img_n := Image.create(4, 4, false, Image.FORMAT_RGBA8)
		img_n.fill(Color(0.5, 0.5, 1.0, 1.0))
		_fallback_nrm_tex = ImageTexture.create_from_image(img_n)


func _make_or_update_wall_mat(
	idx: int,
	mat_id: String,
	tint: Color,
	rough: float,
	nrm_depth: float,
	weather: float
) -> ShaderMaterial:
	var mat: ShaderMaterial = null
	if idx < _bldg_mats.size() and _bldg_mats[idx] is ShaderMaterial:
		mat = _bldg_mats[idx] as ShaderMaterial
	if mat == null:
		mat = ShaderMaterial.new()
	mat.shader = _bldg_wall_shader
	var pair: Dictionary = asset_catalog.get_texture_pair(mat_id) if asset_catalog != null else {}
	var alb: Texture2D = pair.get("albedo") as Texture2D
	var nrm: Texture2D = pair.get("normal") as Texture2D
	var tile_m: Vector2 = asset_catalog.get_material_tile_m(mat_id) if asset_catalog != null else Vector2(2.0, 2.0)
	mat.set_shader_parameter("albedo_tex", alb if alb != null else _fallback_alb_tex)
	mat.set_shader_parameter("normal_tex", nrm if nrm != null else _fallback_nrm_tex)
	mat.set_shader_parameter("tile_size_m", tile_m)
	mat.set_shader_parameter("tint_color", tint)
	mat.set_shader_parameter("roughness_val", rough)
	mat.set_shader_parameter("normal_strength", nrm_depth)
	mat.set_shader_parameter("weathering_strength", weather)
	return mat


func _make_or_update_roof_mat(
	idx: int,
	mat_id: String,
	tint: Color,
	rough: float,
	nrm_depth: float,
	roof_mode: int
) -> ShaderMaterial:
	var mat: ShaderMaterial = null
	if idx < _bldg_mats.size() and _bldg_mats[idx] is ShaderMaterial:
		mat = _bldg_mats[idx] as ShaderMaterial
	if mat == null:
		mat = ShaderMaterial.new()
	mat.shader = _bldg_roof_shader
	var pair: Dictionary = asset_catalog.get_texture_pair(mat_id) if asset_catalog != null else {}
	var alb: Texture2D = pair.get("albedo") as Texture2D
	var nrm: Texture2D = pair.get("normal") as Texture2D
	var tile_m: Vector2 = asset_catalog.get_material_tile_m(mat_id) if asset_catalog != null else Vector2(2.0, 2.0)
	mat.set_shader_parameter("albedo_tex", alb if alb != null else _fallback_alb_tex)
	mat.set_shader_parameter("normal_tex", nrm if nrm != null else _fallback_nrm_tex)
	mat.set_shader_parameter("tile_size_m", tile_m)
	mat.set_shader_parameter("tint_color", tint)
	mat.set_shader_parameter("roughness_val", rough)
	mat.set_shader_parameter("normal_strength", nrm_depth)
	mat.set_shader_parameter("roof_mode", roof_mode)
	return mat


func _init_building_materials() -> void:
	_ensure_fallback_textures()
	if _bldg_wall_shader == null:
		_bldg_wall_shader = Shader.new()
		_bldg_wall_shader.code = BUILDING_WALL_SHADER_SRC
	if _bldg_roof_shader == null:
		_bldg_roof_shader = Shader.new()
		_bldg_roof_shader.code = BUILDING_ROOF_SHADER_SRC

	var wall_specs: Array[Array] = [
		["tex_revoco_arena", Color(0.955, 0.925, 0.855), 0.86, 0.85, 0.035],
		["tex_revoco", Color(0.905, 0.830, 0.715), 0.86, 0.85, 0.040],
		["tex_revoco", Color(0.900, 0.895, 0.870), 0.82, 0.75, 0.030],
		["tex_revoco", Color(0.885, 0.770, 0.680), 0.86, 0.85, 0.040],
		["tex_silleria_crema", Color(0.925, 0.895, 0.845), 0.88, 0.95, 0.045],
		["tex_piedra", Color(0.845, 0.795, 0.720), 0.90, 1.00, 0.050],
		["tex_ladrillo", Color(0.960, 0.918, 0.880), 0.85, 0.95, 0.040],
		["tex_ladrillo_apagado", Color(0.96, 0.95, 0.94), 0.87, 0.95, 0.045],
		["tex_revoco", Color(0.810, 0.835, 0.855), 0.88, 0.75, 0.040],
		["tex_piedra", Color(0.785, 0.760, 0.720), 0.92, 1.00, 0.050],
	]
	var next_mats: Array[Material] = []
	for i in range(wall_specs.size()):
		var sp: Array = wall_specs[i] as Array
		next_mats.append(
			_make_or_update_wall_mat(i, str(sp[0]), sp[1] as Color, float(sp[2]), float(sp[3]), float(sp[4]))
		)
	next_mats.append(_make_or_update_roof_mat(10, "tex_teja_atlantica", Color(0.75, 0.40, 0.25), 0.86, 0.72, 0))
	next_mats.append(_make_or_update_roof_mat(11, "tex_pizarra_grafito", Color(0.56, 0.60, 0.65), 0.90, 0.58, 1))
	_bldg_mats = next_mats


func _init_shared_resources() -> void:
	_shared_terrain_indices = WorldDataLoader.build_grid_indices(101, 101)
	_shared_terrain_indices_mid = WorldDataLoader.build_grid_indices(51, 51)
	_init_building_materials()

	_road_mat = asset_catalog.make_ground_material("tex_asfalto", 0.84, Color.WHITE)
	_road_mat.resource_name = "asfalto_calzada"
	_sidewalk_mat = asset_catalog.get_sidewalk_material()

	_markings_mat = StandardMaterial3D.new()
	_markings_mat.vertex_color_use_as_albedo = true
	_markings_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED

	_ped_mat = ShaderMaterial.new()
	_ped_mat.resource_name = "acabados_nativos_gtap"
	_ped_mat.shader = preload("res://shaders/physical_pedestrian.gdshader")
	if int(world_index.get("sidewalk_geometry_version", 0)) == 1 and _sidewalk_mat.albedo_texture != null:
		_ped_mat.set_shader_parameter("stone_enabled", true)
		_ped_mat.set_shader_parameter("stone", _sidewalk_mat.albedo_texture)
		_ped_mat.set_shader_parameter("stone_tint", _sidewalk_mat.albedo_color)
		_ped_mat.set_shader_parameter("stone_scale", _sidewalk_mat.uv1_scale)

	_poi_mat = StandardMaterial3D.new()
	_poi_mat.vertex_color_use_as_albedo = true
	_poi_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED

	_debug_mat = StandardMaterial3D.new()
	_debug_mat.vertex_color_use_as_albedo = true
	_debug_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_debug_mat.no_depth_test = false

	_poi_box_mesh = BoxMesh.new()
	_poi_box_mesh.size = Vector3(1.6, 4.5, 1.6)

	for i in range(18):
		var lbl := Label3D.new()
		lbl.name = "GlobalPoiLabel_%d" % i
		lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		lbl.font_size = 26
		lbl.pixel_size = 0.06
		lbl.outline_size = 6
		lbl.outline_modulate = Color(0.05, 0.05, 0.08, 0.92)
		lbl.no_depth_test = true
		lbl.visible = false
		add_child(lbl)
		_label_pool.append(lbl)


func toggle_layer(key: String) -> bool:
	var new_val := not bool(_layer_flags.get(key, true))
	_layer_flags[key] = new_val
	if key == "buildings" and _overview != null:
		_overview.set_bay_silhouettes_enabled(new_val)
	if key == "overview" and _overview != null:
		_overview.set_overview_visible(new_val)
	else:
		_last_scan_msec = 0
		for key_c in _loaded_chunks:
			var ch: WorldChunk = _loaded_chunks[key_c]
			ch.apply_lod(ch.lod_tier, _layer_flags)
			if key == "auto_facades" and new_val and ch.building_count > 0 and not ch.has_auto_facades() and ch.lod_tier == 0:
				_enqueue_auto_facade(key_c as Vector2i)
	return new_val


func get_layer_flags() -> Dictionary:
	return _layer_flags


func apply_quality_preset(preset: Dictionary) -> void:
	if preset.is_empty():
		return
	_quality_preset_name = str(preset.get("name", _quality_preset_name))
	_near_radius = float(preset.get("near", _near_radius))
	_mid_radius = float(preset.get("mid", _mid_radius))
	_unload_radius = float(preset.get("unload", _unload_radius))
	_auto_facade_radius = float(preset.get("auto", _auto_facade_radius))
	_auto_facade_unload_radius = float(preset.get("auto_unload", _auto_facade_unload_radius))
	_occluder_radius = float(preset.get("occ", _occluder_radius))
	_detail_scale = clampf(float(preset.get("detail_scale", _detail_scale)), 0.45, 2.0)
	_last_scan_msec = 0
	for key in _loaded_chunks:
		var ch: WorldChunk = _loaded_chunks[key] as WorldChunk
		ch.set_detail_scale(_detail_scale)
		if not _occlusion_enabled:
			ch.set_occluder_enabled(false)


func set_occlusion_enabled(enabled: bool) -> bool:
	_occlusion_enabled = enabled
	_last_scan_msec = 0
	if not enabled:
		for key in _loaded_chunks:
			var ch: WorldChunk = _loaded_chunks[key] as WorldChunk
			ch.set_occluder_enabled(false)
	return _occlusion_enabled


func _apply_pedestrian_material(chunk: WorldChunk) -> void:
	chunk.reset_promenade_material()
	if _pereda_turf_mat != null and chunk.chunk_id == "c_29_11":
		chunk.apply_pereda_garden_material(_pereda_turf_mat)
	for rule in zone_interpreter.get_pedestrian_material_rules(chunk):
		if str(rule.get("surface_id", "")).begins_with("plaza_"):
			if chunk.apply_plaza_pavement(rule) > 0:
				break
			continue
		var texture_id := str(rule.get("material", ""))
		var texture := asset_catalog.get_texture_pair(texture_id).get("albedo") as Texture2D
		if chunk.apply_promenade_material(rule, texture, asset_catalog.get_material_tile_m(texture_id)) > 0:
			break # A chunk has one replacement surface; never apply twice to the same mesh.


func _mount_new_chunk(chunk: WorldChunk, key: Vector2i, d_min: float, defer_heavy_pois: bool = false) -> void:
	var near_sq := _near_radius * _near_radius
	var tier := 0 if d_min <= near_sq else 1
	_apply_pedestrian_material(chunk)
	if _pereda_turf_mat != null and chunk.chunk_id == "c_30_12":
		chunk.apply_pereda_terminal_island_material(_pereda_turf_mat)
	chunk.set_hardscape_detail(d_min <= pow(_near_radius + HARDSCAPE_MID_EXTENSION_M, 2.0))
	chunk.apply_lod(tier, _layer_flags, defer_heavy_pois)
	add_child(chunk)
	_loaded_chunks[key] = chunk
	_profile_phase("mount base", key)
	chunk.mount_terrain_canopy(_layer_flags)
	_profile_phase("canopy", key)
	if _overview != null:
		_overview.set_chunk_loaded(key.x, key.y, true)
	if zone_interpreter != null and zone_interpreter.has_entries_for_chunk(chunk):
		if defer_heavy_pois:
			chunk.zone_overlay_pending_build = true
		else:
			_rebuild_chunk_props(chunk)
	_profile_phase("editor props", key)


func _rebuild_chunk_props(chunk: WorldChunk) -> void:
	chunk.rebuild_zone_overlay(
		zone_interpreter, asset_catalog, _get_space_state(), Callable(self, "_sample_world_y"),
		_asset_overlay_vis_m, _asset_lod_near_only, _asset_tier_cfg, _detail_scale
	)
	if not _hidden_story_groups.is_empty():
		chunk.apply_story_visibility(_hidden_story_groups)


# Packed payload is still read by workers. Large visual surfaces are created
# on the main thread one category per frame, without attaching partial chunks.
func _advance_chunk_assembly() -> bool:
	var stage: int = _chunk_assembly["stage"]
	var payload: Dictionary = _chunk_assembly["payload"]
	var meshes: Dictionary = _chunk_assembly["meshes"]
	match stage:
		0:
			var raw: Dictionary = payload.get("terrain", {})
			if not raw.is_empty():
				meshes["terrain"] = WorldDataLoader.build_terrain_pair_from_raw(raw, _shared_terrain_indices, _shared_terrain_indices_mid, _terrain_mat)
		1:
			var raw: Dictionary = payload.get("buildings", {})
			if not raw.is_empty():
				meshes["buildings"] = WorldDataLoader.build_buildings_mesh_from_raw(raw, _bldg_mats)
		2:
			var raw: Dictionary = payload.get("roads", {})
			if not raw.is_empty():
				meshes["roads"] = WorldDataLoader.build_roads_meshes_from_raw(raw, _road_mat, _sidewalk_mat, _markings_mat)
		3:
			var raw: Dictionary = payload.get("pedestrian", {})
			if not raw.is_empty():
				meshes["pedestrian"] = WorldDataLoader.build_pedestrian_mesh_from_raw(raw, _ped_mat)
	_chunk_assembly["stage"] = stage + 1
	return stage >= 3


func _finish_chunk_assembly() -> WorldChunk:
	var chunk := WorldChunk.new()
	chunk.mount_prepared_payload(_chunk_assembly["meta"], _world_dir, _chunk_assembly["meshes"], _poi_mat, _poi_box_mesh, _debug_mat)
	_chunk_assembly.clear()
	return chunk


func _reap_finished_worker_tasks() -> void:
	var done_io: Array[Vector2i] = []
	for k_v in _chunk_io_tasks.keys():
		var tid: int = int(_chunk_io_tasks[k_v])
		if WorkerThreadPool.is_task_completed(tid):
			done_io.append(k_v as Vector2i)
	for k in done_io:
		var tid: int = int(_chunk_io_tasks[k])
		WorkerThreadPool.wait_for_task_completion(tid)
		_chunk_io_tasks.erase(k)

	var done_af: Array[Vector2i] = []
	for k_v in _af_occ_tasks.keys():
		var tid2: int = int(_af_occ_tasks[k_v])
		if WorkerThreadPool.is_task_completed(tid2):
			done_af.append(k_v as Vector2i)
	for k in done_af:
		var tid2: int = int(_af_occ_tasks[k])
		WorkerThreadPool.wait_for_task_completion(tid2)
		_af_occ_tasks.erase(k)


func _bg_read_chunk_task(key: Vector2i, meta: Dictionary, world_dir_s: String) -> void:
	var payload: Dictionary = WorldDataLoader.read_chunk_raw_async_payload(meta, world_dir_s)
	_io_mutex.lock()
	_chunk_io_ready[key] = {"meta": meta, "payload": payload}
	_io_mutex.unlock()


func _bg_af_occ_task(
	key: Vector2i,
	chunk_dir_s: String,
	center_xz: Vector2,
	b_cnt: int,
	p_cnt: int,
	terrain_heights: PackedFloat32Array,
	manual_ids: Dictionary,
	need_af: bool,
	need_occ: bool,
	need_pois: bool,
	need_roofs: bool,
	excluded_refs: Dictionary,
	roof_excluded_refs: Dictionary,
) -> void:
	var b_raw_v: Variant = WorldDataLoader.load_json(chunk_dir_s.path_join("buildings_and_pois.json"))
	var b_raw: Dictionary = (b_raw_v as Dictionary) if (b_raw_v is Dictionary) else {}

	var pois_out: Array[Dictionary] = []
	var has_pois: bool = false
	if need_pois and p_cnt > 0 and not b_raw.is_empty():
		pois_out = WorldDataLoader.extract_pois_from_dict(b_raw, center_xz)
		has_pois = true

	var af_out: Dictionary = {}
	var has_af: bool = false
	if need_af and b_cnt > 0 and not b_raw.is_empty() and auto_facade_system != null:
		af_out = auto_facade_system.compute_chunk_auto_facade_data(
			b_raw, center_xz, terrain_heights, asset_catalog, manual_ids
		)
		has_af = true

	var occ_out: Dictionary = {}
	var has_occ: bool = false
	if need_occ:
		occ_out = WorldChunk.compute_occluder_arrays(b_raw, terrain_heights, excluded_refs)
		has_occ = true

	var roof_out: Dictionary = {}
	var has_roofs: bool = false
	if need_roofs and b_cnt > 0 and not b_raw.is_empty():
		roof_out = AUTO_ROOF_BUILDER.compute_chunk_roof_arrays(b_raw, roof_excluded_refs)
		has_roofs = true

	_io_mutex.lock()
	_af_occ_ready[key] = {
		"has_pois": has_pois,
		"pois": pois_out,
		"has_af": has_af,
		"af": af_out,
		"has_occ": has_occ,
		"occ": occ_out,
		"has_roofs": has_roofs,
		"roofs": roof_out,
	}
	_io_mutex.unlock()


func _pop_ready_chunk_io(key: Vector2i) -> Dictionary:
	_io_mutex.lock()
	var item: Dictionary = {}
	if _chunk_io_ready.has(key):
		item = _chunk_io_ready[key] as Dictionary
		_chunk_io_ready.erase(key)
	_io_mutex.unlock()
	return item


func _score_pos_fwd(
	target_xz: Vector2,
	cam_xz: Vector2,
	predict_xz: Vector2,
	fwd_norm: Vector2,
	has_fwd: bool,
	crit_sq: float
) -> float:
	var d_cam := cam_xz.distance_squared_to(target_xz)
	var d_pred := predict_xz.distance_squared_to(target_xz)
	var score := minf(d_cam, d_pred)
	if has_fwd and d_cam > crit_sq:
		var to_c := target_xz - cam_xz
		var d_len := to_c.length()
		if d_len > 1.0:
			var dot_fwd := (to_c / d_len).dot(fwd_norm)
			if dot_fwd > 0.20:
				score *= 0.55
			elif dot_fwd < -0.10:
				score *= 1.35
	return score


# Start loading before the existing emergency threshold. Looking sideways
# should not deprioritize the tile the vehicle is heading towards.
func _stream_priority(target: Vector2, position: Vector2, prediction: Vector2, travel_dir: Vector2, camera_fwd: Vector2, has_fwd: bool, critical_sq: float) -> float:
	if not travel_dir.is_zero_approx():
		var offset := target - position
		var forward_m := offset.dot(travel_dir)
		var lateral_sq := maxf(0.0, offset.length_squared() - forward_m * forward_m)
		if forward_m > 0.0 and lateral_sq < critical_sq:
			var before_critical := maxf(0.0, forward_m - sqrt(critical_sq - lateral_sq))
			if before_critical <= 360.0:
				return -200000.0 + before_critical * before_critical + lateral_sq * 0.05
	return _score_pos_fwd(target, position, prediction, camera_fwd, has_fwd, critical_sq)


func update_streaming(
	focus_pos: Vector3,
	force_sync_near: bool = false,
	focus_vel: Vector3 = Vector3.ZERO,
	cam_fwd_xz: Vector2 = Vector2.ZERO,
	startup: bool = false,
) -> void:
	if _chunk_metas.is_empty():
		return

	if stream_debug:
		_stream_costs.clear()
		_stream_targets.clear()
		_stream_phase_begin_us = Time.get_ticks_usec()
	_reap_finished_worker_tasks()
	_profile_phase("reap")

	var cam_xz := Vector2(focus_pos.x, focus_pos.z)
	var vel_xz := Vector2(focus_vel.x, focus_vel.z)
	var speed_xz := vel_xz.length()
	var vel_dir := vel_xz / speed_xz if speed_xz > 1.5 else Vector2.ZERO
	var lookahead_m := clampf(speed_xz * 4.5, 0.0, 320.0)
	var predict_xz := cam_xz + vel_dir * lookahead_m
	var predict_safety_xz := cam_xz + vel_dir * minf(lookahead_m, 220.0)
	var has_fwd := cam_fwd_xz.length_squared() > 0.25
	var fwd_norm := cam_fwd_xz.normalized() if has_fwd else Vector2.ZERO

	var cam_cx := int(floor((cam_xz.x - _grid_origin_world_xz.x) / _chunk_size))
	var cam_cy := int(floor((_grid_origin_world_xz.y - cam_xz.y) / _chunk_size))
	_last_cam_chunk = Vector2i(cam_cx, cam_cy)

	var col_radius := 440.0 + clampf(speed_xz * 5.5, 0.0, 340.0)
	var col_sq := col_radius * col_radius
	var col_unload_sq := (col_radius + 160.0) * (col_radius + 160.0)
	var crit_sq := 265.0 * 265.0
	var occ_sq := _occluder_radius * _occluder_radius
	var occ_unload_sq := (_occluder_radius + 180.0) * (_occluder_radius + 180.0)
	var af_rad_sq := _auto_facade_radius * _auto_facade_radius
	var af_unload_sq := _auto_facade_unload_radius * _auto_facade_unload_radius
	var roof_rad_sq := pow(maxf(_near_radius * 1.05, 950.0), 2.0)
	var roof_unload_sq := pow(maxf(_near_radius * 1.25, 1150.0), 2.0)
	var af_enabled := auto_facade_system != null and auto_facade_system.enabled and bool(_layer_flags.get("buildings", true)) and bool(_layer_flags.get("auto_facades", true))

	# 1. Disable distant colliders & unload distant chunks beyond hysteresis radius
	var unload_sq := _unload_radius * _unload_radius
	var to_unload: Array[Vector2i] = []
	for key in _loaded_chunks:
		var ch: WorldChunk = _loaded_chunks[key]
		var d_cam := cam_xz.distance_squared_to(ch.center_xz)
		var d_pred := predict_xz.distance_squared_to(ch.center_xz)
		var min_d := minf(d_cam, d_pred)
		if ch.is_collisions_started() and min_d > col_unload_sq:
			ch.set_collisions_enabled(false)
		if min_d > unload_sq and not ch.is_collisions_started():
			to_unload.append(key)

	if not _chunk_assembly.is_empty():
		var prepared_center: Vector2 = _chunk_centers[_chunk_assembly["key"]]
		if minf(cam_xz.distance_squared_to(prepared_center), predict_xz.distance_squared_to(prepared_center)) > unload_sq:
			_chunk_assembly.clear()
	var unloads := 0
	for key in to_unload:
		if not force_sync_near and unloads >= _max_unloads_per_frame:
			break
		var ch: WorldChunk = _loaded_chunks[key]
		_loaded_chunks.erase(key)
		_auto_facade_queued_set.erase(key)
		_auto_facade_queue.erase(key)
		_io_mutex.lock()
		_chunk_io_ready.erase(key)
		_af_occ_ready.erase(key)
		_io_mutex.unlock()
		ch.queue_free()
		if _overview != null:
			_overview.set_chunk_loaded(key.x, key.y, false)
		unloads += 1

	_profile_phase("unload")

	# 2. Gather candidate unloaded chunks inside mid_radius weighted by camera forward
	var mid_sq := _mid_radius * _mid_radius
	var near_sq := _near_radius * _near_radius
	var now_msec: int = Time.get_ticks_msec()
	var need_full_scan: bool = (
		force_sync_near
		or _pending_loads_count > 0
		or cam_xz.distance_squared_to(_last_scan_pos) >= 144.0
		or (now_msec - _last_scan_msec) >= 120
	)
	var candidates: Array[Dictionary] = []
	if need_full_scan:
		_last_scan_pos = cam_xz
		_last_scan_msec = now_msec
		for key_v in _chunk_metas:
			var key: Vector2i = key_v as Vector2i
			if _loaded_chunks.has(key):
				continue
			var c_vec: Vector2 = _chunk_centers[key] as Vector2
			var d_cam := cam_xz.distance_squared_to(c_vec)
			var d_pred := predict_xz.distance_squared_to(c_vec)
			var d_safety := predict_safety_xz.distance_squared_to(c_vec)
			var d_min := minf(d_cam, d_pred)
			if d_min <= mid_sq:
				var sort_score := _stream_priority(c_vec, cam_xz, predict_xz, vel_dir, fwd_norm, has_fwd, crit_sq)
				candidates.append({
					"key": key,
					"meta": _chunk_metas[key],
					"d2": d_min,
					"sort_score": sort_score,
					"d_cam": d_cam,
					"d_safety": d_safety,
				})
		candidates.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return float(a["sort_score"]) < float(b["sort_score"]))
		_pending_loads_count = candidates.size()

	_profile_phase("scan")

	# 3. Handle emergency / teleport synchronous chunk loads
	var sync_sq := 950.0 * 950.0
	for item in candidates:
		var d_cam := float(item["d_cam"])
		var d_safety := float(item["d_safety"])
		var d_min := float(item["d2"])
		var is_sync_hit := (
			(force_sync_near and not startup and d_cam <= sync_sq)
			or (startup and _intersects_start_area(item["key"], cam_xz))
			or d_cam <= crit_sq
			or d_safety <= crit_sq
		)
		if not is_sync_hit:
			continue
		var key: Vector2i = item["key"] as Vector2i
		var meta: Dictionary = item["meta"] as Dictionary
		if _chunk_io_tasks.has(key):
			var tid: int = int(_chunk_io_tasks[key])
			WorkerThreadPool.wait_for_task_completion(tid)
			_chunk_io_tasks.erase(key)
		var ready_io := _pop_ready_chunk_io(key)
		var chunk: WorldChunk
		if not _chunk_assembly.is_empty() and _chunk_assembly["key"] == key:
			while int(_chunk_assembly["stage"]) < 4:
				_advance_chunk_assembly()
			chunk = _finish_chunk_assembly()
		elif not ready_io.is_empty():
			chunk = WorldChunk.new()
			chunk.build_from_raw_payload(
				meta,
				_world_dir,
				ready_io.get("payload", {}) as Dictionary,
				_shared_terrain_indices,
				_terrain_mat,
				_bldg_mats,
				_road_mat,
				_sidewalk_mat,
				_markings_mat,
				_ped_mat,
				_poi_mat,
				_poi_box_mesh,
				_debug_mat,
				_shared_terrain_indices_mid,
			)
		else:
			chunk = WorldChunk.new()
			chunk.build_from_disk(
				meta,
				_world_dir,
				_shared_terrain_indices,
				_terrain_mat,
				_bldg_mats,
				_road_mat,
				_sidewalk_mat,
				_markings_mat,
				_ped_mat,
				_poi_mat,
				_poi_box_mesh,
				_debug_mat,
				_shared_terrain_indices_mid,
			)
		_profile_phase("sync decode+meshes", key)
		_mount_new_chunk(chunk, key, d_min)
		chunk.set_collisions_enabled(true)
		_profile_phase("sync collision", key)
		# Cosmetic facades are built asynchronously after the teleport.
		if not startup and _occlusion_enabled and d_min <= occ_sq:
			chunk.set_occluder_enabled(true)
		if (not af_enabled or chunk.has_auto_facades()) and (not _occlusion_enabled or d_min > occ_sq or chunk.is_occluder_built()):
			chunk.release_raw_buildings_data()
		_pending_loads_count = maxi(0, _pending_loads_count - 1)

	_profile_phase("sync extras")

	# 4. Lightweight per-frame LOD / visibility / emergency collider catch-up
	var col_stage_best_score: float = 1e18
	var col_stage_best_chunk: WorldChunk = null
	var zone_snap_chunk: WorldChunk = null
	var zone_score := INF

	for key_v in _loaded_chunks:
		var key: Vector2i = key_v as Vector2i
		var ch: WorldChunk = _loaded_chunks[key] as WorldChunk
		var d_cam := cam_xz.distance_squared_to(ch.center_xz)
		var d_pred := predict_xz.distance_squared_to(ch.center_xz)
		var d_safety := predict_safety_xz.distance_squared_to(ch.center_xz)
		var d_min := minf(d_cam, d_pred)

		var wanted_tier := 0 if d_min <= near_sq else 1
		var hardscape_changed := ch.set_hardscape_detail(d_min <= pow(_near_radius + HARDSCAPE_MID_EXTENSION_M, 2.0))
		if ch.lod_tier != wanted_tier or hardscape_changed:
			ch.apply_lod(wanted_tier, _layer_flags, not force_sync_near)

		if af_enabled and ch.building_count > 0 and d_min > af_unload_sq:
			if ch.has_auto_facades():
				ch.clear_auto_facades()
			_auto_facade_queued_set.erase(key)
			_auto_facade_queue.erase(key)
		if ch.has_auto_roofs() and d_min > roof_unload_sq:
			ch.clear_auto_roofs()

		if not _occlusion_enabled or d_min > occ_unload_sq:
			if ch.occluder_enabled:
				ch.set_occluder_enabled(false)
		elif d_min <= occ_sq:
			if ch.is_occluder_built():
				ch.set_occluder_enabled(true)
			elif not startup and (force_sync_near or d_cam <= crit_sq):
				ch.set_occluder_enabled(true)

		if force_sync_near and not startup and d_min <= col_sq:
			if d_cam <= sync_sq:
				if not ch.is_collisions_complete():
					ch.set_collisions_enabled(true)
		elif (d_cam <= crit_sq or d_safety <= crit_sq) and not ch.is_collisions_complete():
			ch.set_collisions_enabled(true)
		elif d_min <= col_sq and not ch.is_collisions_complete():
			if d_pred < col_stage_best_score:
				col_stage_best_score = d_pred
				col_stage_best_chunk = ch

		# Keep local collidable props ready before the player reaches them. For
		# incoming distant chunks, wait for the road physics instead of doing a
		# fallback-height build and then throwing it away to snap a second time.
		var props_wait := ch.zone_overlay_pending_build or (ch.is_collisions_complete() and ch.zone_overlay_pending_physics_snap)
		if props_wait:
			if force_sync_near or (_intersects_start_area(key, cam_xz) and ch.is_collisions_complete()):
				_rebuild_chunk_props(ch)
			elif (ch.is_collisions_complete() or d_min > col_sq) and d_min < zone_score:
				zone_score = d_min
				zone_snap_chunk = ch

	_profile_phase("LOD+critical collision")

	# 5. Smooth driving frame budget: AT MOST ONE heavy main-thread op per frame
	if not force_sync_near:
		var heavy_op_done := false

		# Op 1: Advance 1 collider build stage on closest predicted chunk
		if col_stage_best_chunk != null:
			col_stage_best_chunk.step_collider_build(false)
			_profile_phase("collider", col_stage_best_chunk.chunk_id)
			heavy_op_done = true

		# Op 2: Spend one frame on geometry for one incoming tile.
		if not heavy_op_done and not _chunk_assembly.is_empty():
			var key: Vector2i = _chunk_assembly["key"]
			var center: Vector2 = _chunk_centers[key]
			var d2 := minf(cam_xz.distance_squared_to(center), predict_xz.distance_squared_to(center))
			if int(_chunk_assembly["stage"]) >= 4:
				_mount_new_chunk(_finish_chunk_assembly(), key, d2, true)
				_pending_loads_count = maxi(0, _pending_loads_count - 1)
			else:
				_advance_chunk_assembly()
				_profile_phase("one mesh category", _chunk_assembly["key"])
			heavy_op_done = true
		if not heavy_op_done:
			var best_io_key := Vector2i(-999999, -999999)
			var best_io_score := 1e18
			var best_io_item: Dictionary = {}
			var stale_io: Array[Vector2i] = []
			_io_mutex.lock()
			for k_v in _chunk_io_ready.keys():
				var rk: Vector2i = k_v as Vector2i
				if _loaded_chunks.has(rk):
					stale_io.append(rk)
					continue
				if not _chunk_centers.has(rk):
					stale_io.append(rk)
					continue
				var c_vec: Vector2 = _chunk_centers[rk] as Vector2
				var d_cam := cam_xz.distance_squared_to(c_vec)
				var d_pred := predict_xz.distance_squared_to(c_vec)
				var d_min := minf(d_cam, d_pred)
				if d_min > unload_sq:
					stale_io.append(rk)
					continue
				var sc := _stream_priority(c_vec, cam_xz, predict_xz, vel_dir, fwd_norm, has_fwd, crit_sq)
				if sc < best_io_score:
					best_io_score = sc
					best_io_key = rk
			for sk in stale_io:
				_chunk_io_ready.erase(sk)
			if best_io_key.x != -999999 and _chunk_io_ready.has(best_io_key):
				best_io_item = _chunk_io_ready[best_io_key] as Dictionary
				_chunk_io_ready.erase(best_io_key)
			_io_mutex.unlock()

			if not best_io_item.is_empty():
				_chunk_assembly = {"key": best_io_key, "meta": best_io_item["meta"], "payload": best_io_item["payload"], "meshes": {}, "stage": 0}
				_advance_chunk_assembly()
				_profile_phase("one mesh category", _chunk_assembly["key"])
				heavy_op_done = true

		# Op 3: Apply 1 background auto-facade + occluder + POI payload
		if not heavy_op_done:
			var best_af_key := Vector2i(-999999, -999999)
			var best_af_score := 1e18
			var best_af_dmin := 0.0
			var best_af_item: Dictionary = {}
			var stale_af: Array[Vector2i] = []
			_io_mutex.lock()
			for k_v in _af_occ_ready.keys():
				var rk: Vector2i = k_v as Vector2i
				if not _loaded_chunks.has(rk):
					stale_af.append(rk)
					continue
				var ch_af: WorldChunk = _loaded_chunks[rk] as WorldChunk
				var d_min := minf(cam_xz.distance_squared_to(ch_af.center_xz), predict_xz.distance_squared_to(ch_af.center_xz))
				if d_min > unload_sq:
					stale_af.append(rk)
					continue
				var sc := _score_pos_fwd(ch_af.center_xz, cam_xz, predict_xz, fwd_norm, has_fwd, crit_sq)
				if sc < best_af_score:
					best_af_score = sc
					best_af_key = rk
					best_af_dmin = d_min
			for sk in stale_af:
				_af_occ_ready.erase(sk)
			if best_af_key.x != -999999 and _af_occ_ready.has(best_af_key):
				best_af_item = _af_occ_ready[best_af_key] as Dictionary
				_af_occ_ready.erase(best_af_key)
			_io_mutex.unlock()

			if not best_af_item.is_empty() and _loaded_chunks.has(best_af_key):
				var ch: WorldChunk = _loaded_chunks[best_af_key] as WorldChunk
				if bool(best_af_item.get("has_pois", false)) and not ch.is_pois_loaded():
					var pois_typed: Array[Dictionary] = []
					var raw_pois_v: Variant = best_af_item.get("pois", [])
					if raw_pois_v is Array:
						for pv in (raw_pois_v as Array):
							if pv is Dictionary:
								pois_typed.append(pv as Dictionary)
					ch.apply_precomputed_pois(pois_typed)
				if bool(best_af_item.get("has_af", false)) and af_enabled and best_af_dmin <= af_unload_sq and not ch.has_auto_facades():
					ch.apply_precomputed_auto_facades(
						best_af_item.get("af", {}) as Dictionary,
						auto_facade_system,
						asset_catalog,
						_layer_flags,
						_detail_scale
					)
					_auto_facade_queued_set.erase(best_af_key)
					_auto_facade_queue.erase(best_af_key)
				if bool(best_af_item.get("has_occ", false)):
					var occ_d: Dictionary = best_af_item.get("occ", {}) as Dictionary
					ch.apply_precomputed_occluder(
						occ_d.get("verts", PackedVector3Array()) as PackedVector3Array,
						occ_d.get("indices", PackedInt32Array()) as PackedInt32Array,
						_occlusion_enabled and best_af_dmin <= occ_sq
					)
				if bool(best_af_item.get("has_roofs", false)) and bool(_layer_flags.get("buildings", true)) and best_af_dmin <= roof_unload_sq and not ch.has_auto_roofs():
					ch.apply_precomputed_auto_roofs(
						best_af_item.get("roofs", {}) as Dictionary,
						_bldg_mats,
						_layer_flags
					)
				ch.apply_lod(ch.lod_tier, _layer_flags)
				ch.release_raw_buildings_data()
				_profile_phase("facades+occlusion+POI", best_af_key)
				heavy_op_done = true

		# Op 4: Snap 1 zone overlay once colliders are complete
		if not heavy_op_done and zone_snap_chunk != null:
			_rebuild_chunk_props(zone_snap_chunk)
			_profile_phase("editor prop resnap", zone_snap_chunk.chunk_id)
			heavy_op_done = true

	# 6. Dispatch non-blocking background worker tasks (~0.05 ms)
	if _chunk_io_tasks.size() < MAX_ASYNC_CHUNK_IO and not candidates.is_empty():
		_io_mutex.lock()
		var io_ready_keys: Dictionary = {}
		for rk in _chunk_io_ready.keys():
			io_ready_keys[rk] = true
		_io_mutex.unlock()
		for item in candidates:
			if _chunk_io_tasks.size() + io_ready_keys.size() >= MAX_ASYNC_CHUNK_IO:
				break
			var k: Vector2i = item["key"] as Vector2i
			if _loaded_chunks.has(k) or _chunk_io_tasks.has(k) or io_ready_keys.has(k) or _chunk_assembly.get("key") == k:
				continue
			var meta: Dictionary = item["meta"] as Dictionary
			var tid: int = WorkerThreadPool.add_task(
				Callable(self, "_bg_read_chunk_task").bind(k, meta, _world_dir)
			)
			_chunk_io_tasks[k] = tid

	if _af_occ_tasks.size() < MAX_ASYNC_AF_OCC:
		_io_mutex.lock()
		var af_ready_keys: Dictionary = {}
		for rk in _af_occ_ready.keys():
			af_ready_keys[rk] = true
		_io_mutex.unlock()
		var disp_key := Vector2i(-999999, -999999)
		var disp_score := 1e18
		var disp_af := false
		var disp_occ := false
		var disp_pois := false
		var disp_roofs := false
		var req_rad_sq := maxf(maxf(af_rad_sq, occ_sq), maxf(near_sq, roof_rad_sq))
		for k_v in _loaded_chunks:
			var k: Vector2i = k_v as Vector2i
			if _af_occ_tasks.has(k) or af_ready_keys.has(k):
				continue
			var ch: WorldChunk = _loaded_chunks[k] as WorldChunk
			var d_min := minf(cam_xz.distance_squared_to(ch.center_xz), predict_xz.distance_squared_to(ch.center_xz))
			if d_min > req_rad_sq:
				continue
			var need_af := af_enabled and ch.building_count > 0 and d_min <= af_rad_sq and not ch.has_auto_facades()
			var need_occ := _occlusion_enabled and d_min <= occ_sq and not ch.is_occluder_built()
			var need_pois := ch.poi_count > 0 and d_min <= near_sq and not ch.is_pois_loaded()
			var need_roofs := bool(_layer_flags.get("buildings", true)) and ch.building_count > 0 and d_min <= roof_rad_sq and not ch.has_auto_roofs()
			if not need_af and not need_occ and not need_pois and not need_roofs:
				continue
			var sc := _score_pos_fwd(ch.center_xz, cam_xz, predict_xz, fwd_norm, has_fwd, crit_sq)
			if sc < disp_score:
				disp_score = sc
				disp_key = k
				disp_af = need_af
				disp_occ = need_occ
				disp_pois = need_pois
				disp_roofs = need_roofs
		if disp_key.x != -999999 and _loaded_chunks.has(disp_key):
			var dch: WorldChunk = _loaded_chunks[disp_key] as WorldChunk
			var ex_refs: Dictionary = auto_facade_system.get_excluded_catastro_refs() if auto_facade_system != null else WorldChunk.LANDMARK_EXCLUDED_REFS
			var tid2: int = WorkerThreadPool.add_task(
				Callable(self, "_bg_af_occ_task").bind(
					disp_key,
					dch.get_chunk_dir(),
					dch.center_xz,
					dch.building_count,
					dch.poi_count,
					dch.get_terrain_heights(),
					_manual_ids_snapshot,
					disp_af,
					disp_occ,
					disp_pois,
					disp_roofs,
					WorldChunk.LANDMARK_EXCLUDED_REFS,
					ex_refs,
				)
			)
			_af_occ_tasks[disp_key] = tid2

	if _overview != null:
		_overview.flush_mask_texture()
	_profile_phase("dispatch+overview mask")


func _enqueue_auto_facade(key: Vector2i) -> void:
	if _auto_facade_queued_set.has(key):
		return
	_auto_facade_queued_set[key] = true
	_auto_facade_queue.append(key)


func update_proximity_poi_labels(cam_pos: Vector3) -> void:
	if not bool(_layer_flags.get("pois", true)):
		for lbl in _label_pool:
			lbl.visible = false
		return

	var max_d2 := _poi_label_radius * _poi_label_radius
	var cam_xz := Vector2(cam_pos.x, cam_pos.z)
	var chunk_check_sq := (_poi_label_radius + 360.0) * (_poi_label_radius + 360.0)
	var cands: Array[Dictionary] = []

	for key in _loaded_chunks:
		var ch: WorldChunk = _loaded_chunks[key]
		if ch.lod_tier != 0 or ch.pois.is_empty():
			continue
		if cam_xz.distance_squared_to(ch.center_xz) > chunk_check_sq:
			continue
		for p in ch.pois:
			var pw: Vector3 = p["pos_world"]
			var d2 := cam_pos.distance_squared_to(pw)
			if d2 <= max_d2:
				cands.append({"d2": d2, "name": p["name"], "pos": pw})

	cands.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return float(a["d2"]) < float(b["d2"]))

	for i in range(_label_pool.size()):
		var lbl: Label3D = _label_pool[i]
		if i < cands.size():
			lbl.text = str(cands[i]["name"])
			lbl.global_position = cands[i]["pos"]
			lbl.visible = true
		else:
			lbl.visible = false


func find_current_street(world_pos: Vector3) -> String:
	if _airport != null and _airport.is_on_runway(world_pos):
		return "Pista 11/29 · Aeropuerto de Parayas"

	var pt2 := Vector2(world_pos.x, world_pos.z)
	var base_cx := int(floor((pt2.x - _grid_origin_world_xz.x) / _chunk_size))
	var base_cy := int(floor((_grid_origin_world_xz.y - pt2.y) / _chunk_size))
	var chunk_lim := 0.5 * _chunk_size + 30.0

	var best_score := 1e9
	var best_center_d := 1e9
	var best_seg: Dictionary = {}

	for dx in range(-1, 2):
		for dy in range(-1, 2):
			var key := Vector2i(base_cx + dx, base_cy + dy)
			if not _loaded_chunks.has(key):
				continue
			var ch: WorldChunk = _loaded_chunks[key]
			if absf(pt2.x - ch.center_xz.x) > chunk_lim or absf(pt2.y - ch.center_xz.y) > chunk_lim:
				continue
			for seg in ch.get_road_segments():
				var mn: Vector2 = seg["min_xz"]
				var mx: Vector2 = seg["max_xz"]
				if pt2.x < mn.x - 24.0 or pt2.x > mx.x + 24.0 or pt2.y < mn.y - 24.0 or pt2.y > mx.y + 24.0:
					continue
				var pts: PackedVector3Array = seg["pts"]
				var min_d2 := 1e12
				for i in range(pts.size() - 1):
					var a := Vector2(pts[i].x, pts[i].z)
					var b := Vector2(pts[i + 1].x, pts[i + 1].z)
					var cp := Geometry2D.get_closest_point_to_segment(pt2, a, b)
					var d2 := pt2.distance_squared_to(cp)
					if d2 < min_d2:
						min_d2 = d2
				var dist := sqrt(min_d2)
				var hw_r := 0.5 * float(seg["width_m"])
				if dist > maxf(20.0, hw_r + 11.0):
					continue
				var score := maxf(0.0, dist - hw_r)
				if score < best_score - 0.1 or (absf(score - best_score) <= 0.1 and dist < best_center_d):
					best_score = score
					best_center_d = dist
					best_seg = seg

	if best_seg.is_empty():
		return "Fuera de calzada"
	var st_name: String = str(best_seg.get("name", ""))
	if not st_name.is_empty():
		return st_name
	var ref_code: String = str(best_seg.get("ref", ""))
	if not ref_code.is_empty():
		return ref_code
	return _friendly_highway_label(str(best_seg.get("highway", "")))


## Returns the nearest valid ground spawn point to world_pos (XZ):
## the point itself if it lies on a road/sidewalk, otherwise the closest road point.
## Falls back to the terrain under world_pos if no roads are loaded nearby.
func find_spawn_point(world_pos: Vector3) -> Vector3:
	var pt2 := Vector2(world_pos.x, world_pos.z)
	var base_cx := int(floor((pt2.x - _grid_origin_world_xz.x) / _chunk_size))
	var base_cy := int(floor((_grid_origin_world_xz.y - pt2.y) / _chunk_size))
	var best_d2 := 1e18
	var best_pt := pt2
	var found := false
	for dx in range(-2, 3):
		for dy in range(-2, 3):
			var key := Vector2i(base_cx + dx, base_cy + dy)
			if not _loaded_chunks.has(key):
				continue
			var ch: WorldChunk = _loaded_chunks[key]
			for seg in ch.get_road_segments():
				var pts: PackedVector3Array = seg["pts"]
				var hw_r := 0.5 * float(seg["width_m"])
				for i in range(pts.size() - 1):
					var a := Vector2(pts[i].x, pts[i].z)
					var b := Vector2(pts[i + 1].x, pts[i + 1].z)
					var cp := Geometry2D.get_closest_point_to_segment(pt2, a, b)
					var d2 := pt2.distance_squared_to(cp)
					if d2 <= hw_r * hw_r:
						# Already on the road surface: spawn right here.
						return _ground_at(pt2)
					if d2 < best_d2:
						best_d2 = d2
						best_pt = cp
						found = true
	return _ground_at(best_pt if found else pt2)


func _ground_at(p: Vector2) -> Vector3:
	var ss := _get_space_state()
	var y := _sample_world_y(p.x, p.y, ss)
	if ss != null:
		var q := PhysicsRayQueryParameters3D.create(Vector3(p.x, y + 60.0, p.y), Vector3(p.x, y - 30.0, p.y))
		var hit := ss.intersect_ray(q)
		if not hit.is_empty() and (hit["normal"] as Vector3).y > 0.7:
			y = (hit["position"] as Vector3).y
	return Vector3(p.x, y, p.y)


func _friendly_highway_label(hw: String) -> String:
	match hw:
		"motorway", "motorway_link":
			return "Autovía / Enlace"
		"trunk", "trunk_link":
			return "Vía rápida / Enlace"
		"primary", "primary_link":
			return "Carretera principal"
		"secondary", "secondary_link":
			return "Carretera secundaria"
		"tertiary", "tertiary_link":
			return "Vía terciaria"
		"living_street":
			return "Zona peatonal / Residencial"
		"service":
			return "Vía de servicio"
		"track":
			return "Camino / Pista"
		_:
			return "Calle local"


func find_nearest_poi(world_pos: Vector3, max_dist_m: float = 20.0) -> Dictionary:
	var pt2 := Vector2(world_pos.x, world_pos.z)
	var base_cx := int(floor((pt2.x - _grid_origin_world_xz.x) / _chunk_size))
	var base_cy := int(floor((_grid_origin_world_xz.y - pt2.y) / _chunk_size))
	var chunk_lim := 0.5 * _chunk_size + max_dist_m + 18.0
	var max_d2 := max_dist_m * max_dist_m

	var best_d2 := max_d2 + 1.0
	var best_poi: Dictionary = {}

	for dx in range(-1, 2):
		for dy in range(-1, 2):
			var key := Vector2i(base_cx + dx, base_cy + dy)
			if not _loaded_chunks.has(key):
				continue
			var ch: WorldChunk = _loaded_chunks[key]
			if ch.poi_count <= 0:
				continue
			if absf(pt2.x - ch.center_xz.x) > chunk_lim or absf(pt2.y - ch.center_xz.y) > chunk_lim:
				continue
			ch.ensure_pois_loaded()
			for p in ch.pois:
				var gp: Vector3 = p.get("ground_pos_world", p["pos_world"])
				if absf(gp.y - world_pos.y) > 12.0:
					continue
				var d2 := pt2.distance_squared_to(Vector2(gp.x, gp.z))
				if d2 <= max_d2 and d2 < best_d2:
					best_d2 = d2
					best_poi = {
						"name": str(p.get("name", "Comercio")),
						"category": str(p.get("category", "other")),
						"dist_m": sqrt(d2),
					}
	return best_poi


# Tile-AABB coverage matters here: a spawn near a chunk corner may need
# colliders from several tiles even if their centers are well outside 265 m.
func _intersects_start_area(key: Vector2i, point: Vector2) -> bool:
	var center: Vector2 = _chunk_centers[key]
	var delta := (point - center).abs() - Vector2.ONE * (_chunk_size * 0.5)
	return delta.max(Vector2.ZERO).length_squared() <= STARTUP_COLLISION_MARGIN_M * STARTUP_COLLISION_MARGIN_M


func is_start_area_ready(pos: Vector3) -> bool:
	var point := Vector2(pos.x, pos.z)
	var found := false
	for key: Vector2i in _chunk_centers:
		if not _intersects_start_area(key, point):
			continue
		found = true
		var chunk: WorldChunk = _loaded_chunks.get(key)
		if chunk == null or not chunk.is_collisions_complete():
			return false
	return found


## Number of outstanding streaming jobs (chunk loads, IO, auto-facades). 0 = settled.
func get_pending_work() -> int:
	var pending_props := 0
	for ch: WorldChunk in _loaded_chunks.values():
		if ch.zone_overlay_pending_build:
			pending_props += 1
	_io_mutex.lock()
	var results_on_deck := _chunk_io_ready.size() + _af_occ_ready.size()
	_io_mutex.unlock()
	return _pending_loads_count + _chunk_io_tasks.size() + pending_props \
		+ _auto_facade_queue.size() + _af_occ_tasks.size() + results_on_deck


func get_stats() -> Dictionary:
	var near_cnt := 0
	var mid_cnt := 0
	var col_cnt := 0
	var occ_cnt := 0
	var occ_tris := 0
	var af_cnt := 0
	var b_cnt := 0
	var p_cnt := 0
	var r_cnt := 0
	var l_cnt := 0
	var j_cnt := 0
	var poi_cnt := 0
	var asset_inst_cnt := 0
	var asset_mm_cnt := 0
	var asset_surf_cnt := 0
	for key in _loaded_chunks:
		var ch: WorldChunk = _loaded_chunks[key]
		if ch.lod_tier == 0:
			near_cnt += 1
		else:
			mid_cnt += 1
		if ch.collisions_enabled:
			col_cnt += 1
		if ch.occluder_enabled:
			occ_cnt += 1
			occ_tris += ch.occluder_tri_count
		if ch.has_auto_facades():
			af_cnt += 1
		b_cnt += ch.building_count
		p_cnt += ch.part_count
		r_cnt += ch.road_edge_count
		l_cnt += ch.lane_count
		j_cnt += ch.junction_count
		poi_cnt += ch.poi_count
		var zs := ch.get_zone_stats()
		asset_inst_cnt += int(zs["instances"])
		asset_mm_cnt += int(zs["mm_groups"])
		asset_surf_cnt += int(zs["surface_meshes"])

	return {
		"cam_chunk": _last_cam_chunk,
		"near_chunks": near_cnt,
		"mid_chunks": mid_cnt,
		"collision_chunks": col_cnt,
		"occluder_chunks": occ_cnt,
		"occluder_tris": occ_tris,
		"auto_facade_chunks": af_cnt,
		"occlusion_enabled": _occlusion_enabled,
		"quality_preset": _quality_preset_name,
		"total_active_chunks": near_cnt + mid_cnt,
		"pending_queue": _pending_loads_count,
		"loaded_buildings": b_cnt,
		"loaded_parts": p_cnt,
		"loaded_road_edges": r_cnt,
		"loaded_lanes": l_cnt,
		"loaded_junctions": j_cnt,
		"loaded_pois": poi_cnt,
		"asset_instances": asset_inst_cnt,
		"asset_mm_groups": asset_mm_cnt,
		"asset_surface_meshes": asset_surf_cnt,
		"last_zone_reload_ms": _last_zone_reload_ms,
		"totals": world_index.get("totals", {}),
	}


func is_story_group_visible(group: String) -> bool:
	return not _hidden_story_groups.has(group)


## Switch a story group without moving the camera or remounting the quay.
## Collision follows at the next physics tick; wait one physics tick before walking.
func set_story_group_visible(group: String, present: bool) -> void:
	if group.is_empty():
		return
	if present:
		_hidden_story_groups.erase(group)
	else:
		_hidden_story_groups[group] = true
	for chunk: WorldChunk in _loaded_chunks.values():
		chunk.apply_story_visibility(_hidden_story_groups)


func reload_asset_zones(override_mapa_dir: String = "") -> Dictionary:
	var t0_usec := Time.get_ticks_usec()
	_drain_all_worker_tasks()
	# Paso 1 obligatorio: limpiar por completo todas las instancias/overlays previas (cero duplicados)
	for key in _loaded_chunks:
		var ch_prev: WorldChunk = _loaded_chunks[key]
		ch_prev.clear_zone_overlay()
		ch_prev.clear_auto_facades()
	_auto_facade_queue.clear()
	_auto_facade_queued_set.clear()

	if asset_catalog == null:
		asset_catalog = AssetCatalog.new()
	asset_catalog.reload()
	_init_building_materials()

	if zone_interpreter == null:
		zone_interpreter = ZoneMapInterpreter.new()
	var res := zone_interpreter.reload_all(world_index, override_mapa_dir)
	var manual_ids: Dictionary = zone_interpreter.get_manual_facade_ids()
	_manual_ids_snapshot = manual_ids.duplicate()
	if auto_facade_system == null:
		auto_facade_system = AutoFacadeSystem.new()
	auto_facade_system.reload(asset_catalog)

	var rebuilt := 0
	var auto_rebuilt := 0
	var space_state := _get_space_state()
	var af_enabled: bool = auto_facade_system.enabled and bool(_layer_flags.get("buildings", true)) and bool(_layer_flags.get("auto_facades", true))
	var cam_center := Vector2(
		_grid_origin_world_xz.x + (float(_last_cam_chunk.x) + 0.5) * _chunk_size,
		_grid_origin_world_xz.y - (float(_last_cam_chunk.y) + 0.5) * _chunk_size
	)
	var sync_auto_sq: float = 420.0 * 420.0
	var af_rad_sq: float = _auto_facade_radius * _auto_facade_radius

	for key in _loaded_chunks:
		var ch: WorldChunk = _loaded_chunks[key]
		_apply_pedestrian_material(ch)
		if zone_interpreter.has_entries_for_chunk(ch):
			ch.rebuild_zone_overlay(
				zone_interpreter,
				asset_catalog,
				space_state,
				Callable(self, "_sample_world_y"),
				_asset_overlay_vis_m,
				_asset_lod_near_only,
				_asset_tier_cfg,
				_detail_scale
			)
			if not _hidden_story_groups.is_empty():
				ch.apply_story_visibility(_hidden_story_groups)
			rebuilt += 1
		var d2_c: float = ch.center_xz.distance_squared_to(cam_center)
		if af_enabled and ch.building_count > 0 and d2_c <= af_rad_sq:
			if d2_c <= sync_auto_sq:
				ch.rebuild_auto_facades(auto_facade_system, asset_catalog, manual_ids, _layer_flags, _detail_scale)
				auto_rebuilt += 1
			else:
				_enqueue_auto_facade(key as Vector2i)
		if not _auto_facade_queued_set.has(key) and (not _occlusion_enabled or ch.is_occluder_built()):
			ch.release_raw_buildings_data()
	_last_zone_reload_ms = float(Time.get_ticks_usec() - t0_usec) / 1000.0
	res["chunks_rebuilt"] = rebuilt
	res["auto_chunks_rebuilt"] = auto_rebuilt
	res["auto_presets"] = auto_facade_system.preset_count
	res["reload_ms"] = _last_zone_reload_ms
	return res


func identify_world_hit(hit_pos: Vector3, hit_normal: Vector3, collider_name: String) -> Dictionary:
	var base_cx := int(floor((hit_pos.x - _grid_origin_world_xz.x) / _chunk_size))
	var base_cy := int(floor((_grid_origin_world_xz.y - hit_pos.z) / _chunk_size))
	var chunk_key := Vector2i(base_cx, base_cy)
	var chunk_id := "c_%02d_%02d" % [base_cx, base_cy]
	var ch_center := Vector2(
		_grid_origin_world_xz.x + (float(base_cx) + 0.5) * _chunk_size,
		_grid_origin_world_xz.y - (float(base_cy) + 0.5) * _chunk_size
	)
	if _loaded_chunks.has(chunk_key):
		ch_center = (_loaded_chunks[chunk_key] as WorldChunk).center_xz
	var local_xz := Vector2(hit_pos.x - ch_center.x, hit_pos.z - ch_center.y)

	var nearest_placed: Dictionary = {}
	var best_item_d2 := 2.5 * 2.5
	for dx in range(-1, 2):
		for dy in range(-1, 2):
			var nk := Vector2i(base_cx + dx, base_cy + dy)
			if not _loaded_chunks.has(nk):
				continue
			var nch: WorldChunk = _loaded_chunks[nk]
			for it in nch.get_placed_zone_items():
				var ipos: Vector3 = it.get("pos", Vector3.ZERO)
				var d2 := ipos.distance_squared_to(hit_pos)
				if d2 < best_item_d2:
					best_item_d2 = d2
					nearest_placed = it

	if collider_name == "ColBuildings" or (absf(hit_normal.y) < 0.45 and _loaded_chunks.has(chunk_key)):
		var hit_xz := Vector2(hit_pos.x, hit_pos.z)
		var n2 := Vector2(hit_normal.x, hit_normal.z).normalized()
		var best_face: Dictionary = {}
		var best_score := 1e12
		for dx in range(-1, 2):
			for dy in range(-1, 2):
				var nk := Vector2i(base_cx + dx, base_cy + dy)
				if not _loaded_chunks.has(nk):
					continue
				var nch: WorldChunk = _loaded_chunks[nk]
				if absf(hit_pos.x - nch.center_xz.x) > 270.0 or absf(hit_pos.z - nch.center_xz.y) > 270.0:
					continue
				var fdata := nch.ensure_facades_loaded()
				for f in fdata.get("faces_list", []):
					var f_bot := float(f["foundation_bottom_y"]) - 1.5
					var f_top := float(f["base_y"]) + float(f["height_m"]) + 1.5
					if hit_pos.y < f_bot or hit_pos.y > f_top:
						continue
					var a2: Vector2 = f["a_world"]
					var b2: Vector2 = f["b_world"]
					var d2 := _seg_dist_sq_2d(hit_xz, a2, b2)
					if d2 > 9.0:
						continue
					var fn2: Vector2 = f["normal_xz"]
					var dot_n := fn2.dot(n2)
					var penalty := d2 + (20.0 if dot_n < 0.35 else (1.0 - dot_n) * 1.5)
					if penalty < best_score:
						best_score = penalty
						best_face = f
		if not best_face.is_empty():
			return {
				"kind": "fachada",
				"chunk_id": chunk_id,
				"chunk_local_xz": local_xz,
				"face_id": str(best_face["face_id"]),
				"building_key": str(best_face["building_key"]),
				"width_m": float(best_face["width_m"]),
				"height_m": float(best_face["height_m"]),
				"floors": int(best_face["floors"]),
				"cardinal": str(best_face["cardinal"]),
				"is_commercial": bool(best_face["is_commercial"]),
				"pois": best_face.get("pois", []),
				"placed_item": nearest_placed,
			}

	if collider_name in ["ColPedestrian", "ColSidewalks"]:
		if _loaded_chunks.has(chunk_key):
			var ch_p: WorldChunk = _loaded_chunks[chunk_key]
			var ped := ch_p.ensure_pedestrian_surfaces_loaded()
			var p2 := Vector2(hit_pos.x, hit_pos.z)
			for ar_v in ped.get("areas", []):
				var ar := ar_v as Dictionary
				var ring_v: Variant = ar.get("outer_ring_world_xz", [])
				if ring_v is Array and (ring_v as Array).size() >= 3:
					var ring := PackedVector2Array(ring_v as Array)
					if Geometry2D.is_point_in_polygon(p2, ring):
						return {
							"kind": "plaza",
							"chunk_id": chunk_id,
							"chunk_local_xz": local_xz,
							"surface_id": str(ar["surface_id"]),
							"name": str(ar.get("name", "")),
							"zone_type": str(ar.get("zone_type", "plaza")),
							"area_m2": float(ar.get("area_m2", 0.0)),
							"placed_item": nearest_placed,
						}
			var best_wk: Dictionary = {}
			var best_wd2 := 9.0
			for wk_v in ped.get("walkways", []):
				var wk := wk_v as Dictionary
				var pts: Array = wk.get("points_world_xz", [])
				for i in range(pts.size() - 1):
					var d2 := _seg_dist_sq_2d(p2, pts[i] as Vector2, pts[i + 1] as Vector2)
					if d2 < best_wd2:
						best_wd2 = d2
						best_wk = wk
			if not best_wk.is_empty():
				return {
					"kind": "acera",
					"chunk_id": chunk_id,
					"chunk_local_xz": local_xz,
					"walkway_id": str(best_wk["walkway_id"]),
					"name": str(best_wk.get("name", "")),
					"kind_osm": str(best_wk.get("kind", "footway")),
					"width_m": float(best_wk.get("width_m", 2.0)),
					"placed_item": nearest_placed,
				}

	if collider_name in ["ColRoadsMajor", "ColRoadsMinor"]:
		return {
			"kind": "calzada",
			"chunk_id": chunk_id,
			"chunk_local_xz": local_xz,
			"street": find_current_street(hit_pos),
			"placed_item": nearest_placed,
		}

	return {
		"kind": "terreno",
		"chunk_id": chunk_id,
		"chunk_local_xz": local_xz,
		"street": find_current_street(hit_pos),
		"placed_item": nearest_placed,
	}


func _sample_world_y(wx: float, wz: float, space_state: PhysicsDirectSpaceState3D) -> float:
	var cx := int(floor((wx - _grid_origin_world_xz.x) / _chunk_size))
	var cy := int(floor((_grid_origin_world_xz.y - wz) / _chunk_size))
	var key := Vector2i(cx, cy)
	if _loaded_chunks.has(key):
		return (_loaded_chunks[key] as WorldChunk).sample_surface_y_world(wx, wz, space_state)
	return 0.0


func _get_space_state() -> PhysicsDirectSpaceState3D:
	if not is_inside_tree():
		return null
	var w3d := get_world_3d()
	return w3d.direct_space_state if w3d != null else null


func _seg_dist_sq_2d(p: Vector2, a: Vector2, b: Vector2) -> float:
	var ab := b - a
	var l2 := ab.length_squared()
	if l2 <= 1e-8:
		return p.distance_squared_to(a)
	var t := clampf((p - a).dot(ab) / l2, 0.0, 1.0)
	return p.distance_squared_to(a + ab * t)

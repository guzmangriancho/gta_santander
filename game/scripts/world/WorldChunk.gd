class_name WorldChunk
extends Node3D

## Single 500x500m spatial chunk holding pre-merged terrain, buildings, major/minor roads,
## sidewalks, road markings, pedestrian plazas/walkways, MultiMesh POIs, and lazy GTAD debug mesh.

var cx: int = 0
var cy: int = 0
var chunk_id: String = ""
var center_xz: Vector2 = Vector2.ZERO
var lod_tier: int = 0  # 0 = NEAR, 1 = MID

var building_count: int = 0
var part_count: int = 0
var road_edge_count: int = 0
var lane_count: int = 0
var junction_count: int = 0
var poi_count: int = 0
var pois: Array[Dictionary] = []
var collisions_enabled: bool = false

var _terrain_mi: MeshInstance3D
var _terrain_canopy: Node3D
const Sardinero := preload("res://scripts/world/SardineroStadium.gd")
const LANDMARK_EXCLUDED_REFS: Dictionary = {
	"5226403VP3152E": true,
	"000411700VP41A": true,
	"4929201VP3142H": true,
	"4929401VP3142H": true,
	"4324017VP3142C": true,
	"4324023VP3142C": true,
	"4922300VP3142D": true,
	"5025109VP3152E": true,
	"5542090VP3154D": true,
	"6837001VP3163F": true,
	"6838301VP3163H": true,
	"8034006VP3183C": true,
	"6257001VP3165E": true,
	"000100500VP31F": true, # Café Bar El Faro
	"39052A03500547": true,
	"4627103VP3142F": true,
	"4627501VP3142F": true,
	"4825003VP3142F": true,
	"5228001VP3152G": true,
	"5227302VP3152E": true,
	"5528103VP3152H": true,
	"5528104VP3152H": true,
	"5127301VP3152E": true,
	"5028017VP3152G": true,
	"5028016VP3152G": true,
	"5027401VP3152E": true,
	"5227301VP3152E": true,
	"5009022VP2150N": true,
	"5037078VP3153G": true,
	"5126101VP3152E": true,
	"6327002VP3162E": true,
	"6327001VP3162E": true,
	"6226001VP3162E": true,
	"6427012VP3162E": true,
	"6828001VP3162H": true,
	"4827309VP3142F": true,
	"4827325VP3142F": true,
	"4827315VP3142F": true,
	"4827317VP3142F": true,
	"4827314VP3142F": true,
	"4827308VP3142F": true,
	"5127802VP3152E": true,
	"4826401VP3142F": true,
	"4925701VP3142F": true,
	"3227401VP3132G": true,
}
var _sardinero: Sardinero

var _buildings_mi: MeshInstance3D
var _roads_major_mi: MeshInstance3D
var _roads_minor_mi: MeshInstance3D
var _sidewalks_mi: MeshInstance3D
var _markings_mi: MeshInstance3D
var _pedestrian_mi: MeshInstance3D
var _pedestrian_base_mesh: ArrayMesh
var _poi_mmi: MultiMeshInstance3D
var _debug_logic_mi: MeshInstance3D

var _chunk_dir: String = ""
var _poi_mat: Material
var _poi_box_mesh: BoxMesh
var _pois_loaded: bool = false
var _debug_mat: Material
var _has_debug_mesh: bool = false
var _debug_loaded: bool = false
var _collider_bodies: Array[StaticBody3D] = []
const COLLIDER_STAGE_COUNT := 7
const PROP_GRID_CELL := 32.0
var _collider_stage: int = 0
var _road_prop_grid: Dictionary = {}
var _building_prop_grid: Dictionary = {}
var _road_grid_built := false
var _building_grid_built := false
var _road_segments_loaded: bool = false
var _road_segments: Array[Dictionary] = []

var _terrain_heights_loaded: bool = false
var _terrain_heights: PackedFloat32Array = PackedFloat32Array()
var _facades_loaded: bool = false
var _facades_cache: Dictionary = {}
var _ped_surfaces_loaded: bool = false
var _ped_surfaces_cache: Dictionary = {}
var _zone_overlay: ZoneOverlayRenderer
var _buildings_layer_visible := true
var zone_overlay_pending_physics_snap: bool = false
var zone_overlay_pending_build: bool = false

var _terrain_mesh_near: ArrayMesh
var _terrain_mesh_mid: ArrayMesh
var _keep_hardscape_at_mid: bool = true
var _occluder_inst: OccluderInstance3D
var _occluder_built: bool = false
var occluder_enabled: bool = false
var occluder_tri_count: int = 0
var _raw_buildings_loaded: bool = false
var _raw_buildings_cache: Dictionary = {}
var _auto_facades_built: bool = false
var _auto_roofs_mi: MeshInstance3D
var _auto_roofs_built: bool = false


func _init_chunk_common(
	meta: Dictionary,
	world_dir: String,
	poi_mat: Material,
	poi_box_mesh: BoxMesh,
	debug_mat: Material,
) -> void:
	cx = int(meta["cx"])
	cy = int(meta["cy"])
	chunk_id = str(meta["id"])
	name = "Chunk_" + chunk_id
	var c_arr: Array = meta["center_world_xz"]
	center_xz = Vector2(float(c_arr[0]), float(c_arr[1]))
	position = Vector3(center_xz.x, 0.0, center_xz.y)

	building_count = int(meta.get("building_count", 0))
	part_count = int(meta.get("part_count", 0))
	road_edge_count = int(meta.get("road_edge_count", 0))
	lane_count = int(meta.get("lane_count", 0))
	junction_count = int(meta.get("junction_count", 0))
	poi_count = int(meta.get("poi_count", 0))

	_chunk_dir = world_dir.path_join(str(meta["dir"]))
	_poi_mat = poi_mat
	_poi_box_mesh = poi_box_mesh
	_debug_mat = debug_mat
	_has_debug_mesh = bool(meta.get("has_debug_logic_mesh", false))

	if chunk_id == Sardinero.CHUNK_ID and _sardinero == null:
		_sardinero = Sardinero.new()
		_sardinero.name = "CamposDeSportElSardinero"
		add_child(_sardinero)


func _attach_built_meshes(
	t_pair: Dictionary,
	b_mesh: ArrayMesh,
	r_meshes: Dictionary,
	p_mesh: ArrayMesh,
) -> void:
	if not t_pair.is_empty():
		_terrain_mesh_near = t_pair.get("near") as ArrayMesh
		_terrain_mesh_mid = t_pair.get("mid") as ArrayMesh
		var t_heights: PackedFloat32Array = t_pair.get("heights", PackedFloat32Array()) as PackedFloat32Array
		if t_heights.size() == 101 * 101:
			_terrain_heights = t_heights
			_terrain_heights_loaded = true
		if _terrain_mesh_near != null:
			_terrain_mi = MeshInstance3D.new()
			_terrain_mi.name = "Terrain"
			_terrain_mi.mesh = _terrain_mesh_near
			_terrain_mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
			add_child(_terrain_mi)

	if b_mesh != null:
		_buildings_mi = MeshInstance3D.new()
		_buildings_mi.name = "Buildings"
		_buildings_mi.mesh = b_mesh
		_buildings_mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		add_child(_buildings_mi)

	if not r_meshes.is_empty():
		if r_meshes.get("major") != null:
			_roads_major_mi = MeshInstance3D.new()
			_roads_major_mi.name = "RoadsMajor"
			_roads_major_mi.mesh = r_meshes["major"] as ArrayMesh
			_roads_major_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			_roads_major_mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
			add_child(_roads_major_mi)
		if r_meshes.get("minor") != null:
			_roads_minor_mi = MeshInstance3D.new()
			_roads_minor_mi.name = "RoadsMinor"
			_roads_minor_mi.mesh = r_meshes["minor"] as ArrayMesh
			_roads_minor_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			_roads_minor_mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
			_roads_minor_mi.visibility_range_end = 0.0
			add_child(_roads_minor_mi)
		if r_meshes.get("sidewalks") != null:
			_sidewalks_mi = MeshInstance3D.new()
			_sidewalks_mi.name = "Sidewalks"
			_sidewalks_mi.mesh = r_meshes["sidewalks"] as ArrayMesh
			_sidewalks_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			_sidewalks_mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
			_sidewalks_mi.visibility_range_end = 0.0
			add_child(_sidewalks_mi)
		if r_meshes.get("markings") != null:
			_markings_mi = MeshInstance3D.new()
			_markings_mi.name = "RoadMarkings"
			_markings_mi.mesh = r_meshes["markings"] as ArrayMesh
			_markings_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			_markings_mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
			_markings_mi.visibility_range_end = 380.0
			add_child(_markings_mi)

	if p_mesh != null:
		_pedestrian_mi = MeshInstance3D.new()
		_pedestrian_mi.name = "Pedestrian"
		_pedestrian_base_mesh = p_mesh
		_pedestrian_mi.mesh = p_mesh
		_pedestrian_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_pedestrian_mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		_pedestrian_mi.visibility_range_end = 0.0
		add_child(_pedestrian_mi)


func mount_prepared_payload(meta: Dictionary, world_dir: String, meshes: Dictionary, poi_mat: Material, poi_box_mesh: BoxMesh, debug_mat: Material) -> void:
	_init_chunk_common(meta, world_dir, poi_mat, poi_box_mesh, debug_mat)
	_attach_built_meshes(meshes.get("terrain", {}), meshes.get("buildings"), meshes.get("roads", {}), meshes.get("pedestrian"))


func build_from_disk(
	meta: Dictionary,
	world_dir: String,
	shared_terrain_indices: PackedInt32Array,
	terrain_mat: Material,
	bldg_mats: Array[Material],
	road_mat: Material,
	sidewalk_mat: Material,
	markings_mat: Material,
	ped_mat: Material,
	poi_mat: Material,
	poi_box_mesh: BoxMesh,
	debug_mat: Material,
	shared_terrain_indices_mid: PackedInt32Array = PackedInt32Array(),
) -> void:
	_init_chunk_common(meta, world_dir, poi_mat, poi_box_mesh, debug_mat)
	var t_pair: Dictionary = {}
	if bool(meta.get("has_terrain_mesh", false)):
		t_pair = WorldDataLoader.load_terrain_mesh_lod_pair(
			_chunk_dir.path_join("terrain_mesh.bin"), shared_terrain_indices, shared_terrain_indices_mid, terrain_mat
		)
	var b_mesh: ArrayMesh = null
	if bool(meta.get("has_buildings_mesh", false)):
		b_mesh = WorldDataLoader.load_buildings_mesh(_chunk_dir.path_join("buildings_mesh.bin"), bldg_mats)
	var r_meshes: Dictionary = {}
	if bool(meta.get("has_roads_mesh", false)):
		r_meshes = WorldDataLoader.load_roads_meshes(
			_chunk_dir.path_join("roads_mesh.bin"), road_mat, sidewalk_mat, markings_mat
		)
	var p_mesh: ArrayMesh = null
	if bool(meta.get("has_pedestrian_mesh", false)):
		p_mesh = WorldDataLoader.load_pedestrian_mesh(_chunk_dir.path_join("pedestrian_mesh.bin"), ped_mat)
	_attach_built_meshes(t_pair, b_mesh, r_meshes, p_mesh)


func build_from_raw_payload(
	meta: Dictionary,
	world_dir: String,
	payload: Dictionary,
	shared_terrain_indices: PackedInt32Array,
	terrain_mat: Material,
	bldg_mats: Array[Material],
	road_mat: Material,
	sidewalk_mat: Material,
	markings_mat: Material,
	ped_mat: Material,
	poi_mat: Material,
	poi_box_mesh: BoxMesh,
	debug_mat: Material,
	shared_terrain_indices_mid: PackedInt32Array = PackedInt32Array(),
) -> void:
	_init_chunk_common(meta, world_dir, poi_mat, poi_box_mesh, debug_mat)
	var t_raw: Dictionary = payload.get("terrain", {}) as Dictionary
	var t_pair: Dictionary = {}
	if not t_raw.is_empty():
		t_pair = WorldDataLoader.build_terrain_pair_from_raw(
			t_raw, shared_terrain_indices, shared_terrain_indices_mid, terrain_mat
		)
	var b_raw_bin: Dictionary = payload.get("buildings", {}) as Dictionary
	var b_mesh: ArrayMesh = WorldDataLoader.build_buildings_mesh_from_raw(b_raw_bin, bldg_mats) if not b_raw_bin.is_empty() else null
	var r_raw: Dictionary = payload.get("roads", {}) as Dictionary
	var r_meshes: Dictionary = WorldDataLoader.build_roads_meshes_from_raw(r_raw, road_mat, sidewalk_mat, markings_mat) if not r_raw.is_empty() else {}
	var p_raw: Dictionary = payload.get("pedestrian", {}) as Dictionary
	var p_mesh: ArrayMesh = WorldDataLoader.build_pedestrian_mesh_from_raw(p_raw, ped_mat) if not p_raw.is_empty() else null
	_attach_built_meshes(t_pair, b_mesh, r_meshes, p_mesh)


func get_terrain_heights() -> PackedFloat32Array:
	if not _terrain_heights_loaded:
		_terrain_heights_loaded = true
		if not _chunk_dir.is_empty():
			_terrain_heights = WorldDataLoader.load_terrain_heights(_chunk_dir.path_join("terrain_mesh.bin"))
	return _terrain_heights


func is_pois_loaded() -> bool:
	return _pois_loaded


func get_raw_buildings_data() -> Dictionary:
	if not _raw_buildings_loaded:
		_raw_buildings_loaded = true
		if not _chunk_dir.is_empty() and (building_count > 0 or poi_count > 0):
			var raw_v: Variant = WorldDataLoader.load_json(_chunk_dir.path_join("buildings_and_pois.json"))
			if raw_v is Dictionary:
				_raw_buildings_cache = raw_v as Dictionary
	return _raw_buildings_cache


func release_raw_buildings_data() -> void:
	_raw_buildings_cache = {}
	_raw_buildings_loaded = false


func is_occluder_built() -> bool:
	return _occluder_built


func apply_precomputed_pois(extracted_pois: Array[Dictionary]) -> void:
	_pois_loaded = true
	pois = extracted_pois
	if _poi_mmi != null or pois.is_empty():
		return
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.instance_count = pois.size()
	mm.mesh = _poi_box_mesh
	for i in range(pois.size()):
		var p_loc: Vector3 = pois[i]["pos_local"]
		mm.set_instance_transform(i, Transform3D(Basis(), p_loc))
		mm.set_instance_color(i, _poi_color(str(pois[i]["category"])))
	_poi_mmi = MultiMeshInstance3D.new()
	_poi_mmi.name = "PoiMarkers"
	_poi_mmi.multimesh = mm
	_poi_mmi.material_override = _poi_mat
	_poi_mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_poi_mmi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	_poi_mmi.visibility_range_end = 340.0
	add_child(_poi_mmi)


func _load_pois_lazy() -> void:
	_pois_loaded = true
	if poi_count <= 0 or _chunk_dir.is_empty():
		return
	var raw_d := get_raw_buildings_data()
	if raw_d.is_empty():
		return
	apply_precomputed_pois(WorldDataLoader.extract_pois_from_dict(raw_d, center_xz))


func ensure_pois_loaded() -> void:
	if not _pois_loaded:
		_load_pois_lazy()


func get_road_segments() -> Array[Dictionary]:
	if not _road_segments_loaded:
		_road_segments_loaded = true
		if not _chunk_dir.is_empty() and road_edge_count > 0:
			_road_segments = WorldDataLoader.load_chunk_road_segments(_chunk_dir.path_join("road_graph.json"), center_xz)
	return _road_segments


func is_collisions_complete() -> bool:
	return collisions_enabled and _collider_stage >= COLLIDER_STAGE_COUNT


func is_collisions_started() -> bool:
	return _collider_stage > 0 or collisions_enabled


func step_collider_build(sync_all: bool = false) -> bool:
	if is_collisions_complete():
		return true
	while _collider_stage < COLLIDER_STAGE_COUNT:
		match _collider_stage:
			0:
				_attach_mesh_collider(_terrain_mi, 1, "ColTerrain")
			1:
				_attach_mesh_collider(_roads_major_mi, 1, "ColRoadsMajor")
			2:
				_attach_mesh_collider(_roads_minor_mi, 1, "ColRoadsMinor")
			3:
				_attach_mesh_collider(_sidewalks_mi, 2, "ColSidewalks")
			4:
				_attach_mesh_collider(_pedestrian_mi, 2, "ColPedestrian")
			5:
				_attach_mesh_collider(_buildings_mi, 4, "ColBuildings")
			6:
				if _sardinero != null:
					_sardinero.set_physics_active(true)
				if _zone_overlay != null:
					_zone_overlay.set_collisions_enabled(true)
		_collider_stage += 1
		if not sync_all:
			break
	if _collider_stage >= COLLIDER_STAGE_COUNT:
		collisions_enabled = true
	return _collider_stage >= COLLIDER_STAGE_COUNT

func set_collisions_enabled(enabled: bool) -> void:
	if enabled:
		step_collider_build(true)
		return
	if not collisions_enabled and _collider_stage == 0:
		return
	collisions_enabled = false
	_collider_stage = 0
	if _sardinero != null:
		_sardinero.set_physics_active(false)
	if _zone_overlay != null:
		_zone_overlay.set_collisions_enabled(false)
	for body in _collider_bodies:
		if is_instance_valid(body):
			body.queue_free()
	_collider_bodies.clear()


func _attach_mesh_collider(mi: MeshInstance3D, layer_bits: int, col_name: String) -> void:
	if mi == null or mi.mesh == null or mi.mesh.get_surface_count() == 0:
		return
	var collision_mesh: Mesh = _pedestrian_base_mesh if mi == _pedestrian_mi else (_terrain_mesh_near if mi == _terrain_mi else mi.mesh)
	var shape := collision_mesh.create_trimesh_shape()
	if shape == null:
		return
	var body := StaticBody3D.new()
	body.name = col_name
	body.collision_layer = layer_bits
	body.collision_mask = 0
	var cs := CollisionShape3D.new()
	cs.shape = shape
	body.add_child(cs)
	mi.add_child(body)
	_collider_bodies.append(body)


func _load_debug_logic_lazy() -> void:
	_debug_loaded = true
	if not _has_debug_mesh or _chunk_dir.is_empty():
		return
	var d_mesh := WorldDataLoader.load_debug_logic_mesh(_chunk_dir.path_join("debug_logic_mesh.bin"), _debug_mat)
	if d_mesh != null:
		_debug_logic_mi = MeshInstance3D.new()
		_debug_logic_mi.name = "DebugLogic"
		_debug_logic_mi.mesh = d_mesh
		_debug_logic_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_debug_logic_mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		add_child(_debug_logic_mi)


func mount_terrain_canopy(flags: Dictionary) -> void:
	if _terrain_canopy != null:
		return
	_terrain_canopy = TerrainCanopy.attach(self,_chunk_dir.path_join("terrain_canopy.bin"))
	update_terrain_canopy(flags)


func update_terrain_canopy(flags: Dictionary) -> void:
	if _terrain_canopy == null:
		return
	_terrain_canopy.visible = bool(flags.get("canopy",true))
	for batch: MultiMeshInstance3D in _terrain_canopy.get_children():
		var ground_tier := 0 if _terrain_mi != null and _terrain_mi.mesh == _terrain_mesh_near else lod_tier
		if int(batch.get_meta("lod",-1)) != ground_tier:
			batch.set_meta("lod",ground_tier)
			var near: Array = batch.get_meta("near_transforms")
			var mid: PackedFloat32Array = batch.get_meta("mid_heights")
			for i in range(near.size()):
				var transform_at: Transform3D = near[i]
				if ground_tier!=0:
					var origin_mid := transform_at.origin
					origin_mid.y = mid[i]
					transform_at = Transform3D(transform_at.basis,origin_mid)
				batch.multimesh.set_instance_transform(i,transform_at)
		batch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if lod_tier==0 and not bool(batch.get_meta("forest_proxy", false)) else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func set_hardscape_detail(retain: bool) -> bool:
	if _keep_hardscape_at_mid == retain:
		return false
	_keep_hardscape_at_mid = retain
	return true


func apply_lod(tier: int, flags: Dictionary, defer_heavy_pois: bool = false) -> void:
	lod_tier = tier
	var near := (tier == 0)
	var b_on := bool(flags.get("buildings", true))
	var r_on := bool(flags.get("roads", true))
	var d_on := bool(flags.get("pedestrian", true))
	var p_on := bool(flags.get("pois", true))
	var dbg_on := bool(flags.get("debug_logic", false))
	var street_detail := near or _keep_hardscape_at_mid
	var native_grade := near or (street_detail and ((r_on and (_roads_major_mi != null or _roads_minor_mi != null or _sidewalks_mi != null)) or (d_on and (_pedestrian_mi != null or _sidewalks_mi != null))))

	if near and p_on and poi_count > 0 and not _pois_loaded and not (defer_heavy_pois and building_count > 0):
		_load_pois_lazy()
	if near and dbg_on and _has_debug_mesh and not _debug_loaded:
		_load_debug_logic_lazy()

	if _terrain_mi != null:
		var wanted_t_mesh: ArrayMesh = _terrain_mesh_near if (native_grade or _terrain_mesh_mid == null) else _terrain_mesh_mid
		if _terrain_mi.mesh != wanted_t_mesh and wanted_t_mesh != null:
			_terrain_mi.mesh = wanted_t_mesh
		_terrain_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if near else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

	update_terrain_canopy(flags)
	_buildings_layer_visible = b_on
	if _occluder_inst != null:
		_occluder_inst.visible = occluder_enabled and b_on
	if _buildings_mi != null:
		_buildings_mi.visible = b_on
		_buildings_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if near else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if _auto_roofs_mi != null:
		_auto_roofs_mi.visible = b_on
		_auto_roofs_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if _sardinero != null:
		_sardinero.visible = b_on
		_sardinero.set_near(near)
	if _roads_major_mi != null:
		_roads_major_mi.visible = r_on
	if _roads_minor_mi != null:
		_roads_minor_mi.visible = r_on and street_detail
	if _sidewalks_mi != null:
		_sidewalks_mi.visible = (r_on or d_on) and street_detail
	if _markings_mi != null:
		_markings_mi.visible = r_on and near
	if _pedestrian_mi != null:
		_pedestrian_mi.visible = d_on and street_detail
	if _poi_mmi != null:
		_poi_mmi.visible = p_on and near
	if _debug_logic_mi != null:
		_debug_logic_mi.visible = dbg_on and near
	if _zone_overlay != null:
		_zone_overlay.set_buildings_visible(b_on)
		_zone_overlay.set_auto_facades_visible(bool(flags.get("auto_facades", true)))
		_zone_overlay.set_lod_tier(tier)


func get_chunk_dir() -> String:
	return _chunk_dir


func is_world_xz_inside(wx: float, wz: float) -> bool:
	return absf(wx - center_xz.x) <= 250.5 and absf(wz - center_xz.y) <= 250.5


func sample_terrain_y_local(lx: float, lz: float) -> float:
	if not _terrain_heights_loaded:
		_terrain_heights_loaded = true
		if not _chunk_dir.is_empty():
			_terrain_heights = WorldDataLoader.load_terrain_heights(_chunk_dir.path_join("terrain_mesh.bin"))
	if _terrain_heights.size() != 101 * 101:
		return 0.0
	var gx := clampf((lx + 250.0) / 5.0, 0.0, 100.0)
	var gz := clampf((lz + 250.0) / 5.0, 0.0, 100.0)
	var c0 := mini(99, int(floor(gx)))
	var r0 := mini(99, int(floor(gz)))
	var tx := gx - float(c0)
	var tz := gz - float(r0)
	var y00 := _terrain_heights[r0 * 101 + c0]
	var y10 := _terrain_heights[r0 * 101 + (c0 + 1)]
	var y01 := _terrain_heights[(r0 + 1) * 101 + c0]
	var y11 := _terrain_heights[(r0 + 1) * 101 + (c0 + 1)]
	var ya := lerpf(y00, y10, tx)
	var yb := lerpf(y01, y11, tx)
	return lerpf(ya, yb, tz)


func sample_surface_y_world(wx: float, wz: float, space_state: PhysicsDirectSpaceState3D = null) -> float:
	if collisions_enabled and space_state != null:
		var q := PhysicsRayQueryParameters3D.create(
			Vector3(wx, 350.0, wz),
			Vector3(wx, -30.0, wz),
			3
		)
		q.hit_from_inside = false
		var hit := space_state.intersect_ray(q)
		if not hit.is_empty():
			return float((hit["position"] as Vector3).y)

	# Fallback sin colisionadores activos: usa cota de acera/paseo mas cercana si esta encima (<1.6m) o MDT05
	var ped := ensure_pedestrian_surfaces_loaded()
	var best_y := 0.0
	var found_ped := false
	var best_d2 := 2.6 * 2.6
	for wk in ped.get("walkways", []):
		var pts: Array = wk.get("points_world_xz", [])
		var ys: Array = wk.get("points_y", [])
		for i in range(pts.size() - 1):
			var a: Vector2 = pts[i]
			var b: Vector2 = pts[i + 1]
			var d2 := _pt_seg_dist2_xz(wx, wz, a.x, a.y, b.x, b.y)
			if d2 < best_d2:
				best_d2 = d2
				found_ped = true
				var ab := b - a
				var l2 := ab.length_squared()
				var t := clampf((Vector2(wx - a.x, wz - a.y).dot(ab)) / maxf(l2, 1e-6), 0.0, 1.0)
				best_y = lerpf(float(ys[i]), float(ys[i + 1]), t)
	if found_ped:
		return best_y

	var pt2 := Vector2(wx, wz)
	for ar in ped.get("areas", []):
		var ring: Array = ar.get("outer_ring_world_xz", [])
		if ring.size() >= 3 and Geometry2D.is_point_in_polygon(pt2, PackedVector2Array(ring)):
			return maxf(float(ar.get("avg_y", 0.0)), sample_terrain_y_local(wx - center_xz.x, wz - center_xz.y))

	return sample_terrain_y_local(wx - center_xz.x, wz - center_xz.y)


func ensure_facades_loaded() -> Dictionary:
	if not _facades_loaded:
		_facades_loaded = true
		if not _chunk_dir.is_empty() and building_count > 0:
			var b_raw := get_raw_buildings_data()
			if not b_raw.is_empty():
				_facades_cache = FacadeBuilder.extract_chunk_facades(b_raw, center_xz)
	if _facades_cache.is_empty():
		return {"faces_by_id": {}, "faces_list": [], "building_footprints": []}
	return _facades_cache


# Manual dressing only needs a sparse subset. Keep the full extraction for
# the inspector and geometry queries that genuinely need all buildings.
func get_manual_facade_faces(building_keys: Dictionary) -> Dictionary:
	if building_keys.is_empty() or _chunk_dir.is_empty() or building_count <= 0:
		return {}
	if _facades_loaded:
		return _facades_cache.get("faces_by_id", {})
	var raw := get_raw_buildings_data()
	if raw.is_empty():
		return {}
	return FacadeBuilder.extract_chunk_facades(raw, center_xz, {}, -1.0, building_keys)["faces_by_id"]


func get_narrow_wall_faces(building_keys: Dictionary) -> Dictionary:
	if building_keys.is_empty() or _chunk_dir.is_empty() or building_count <= 0:
		return {}
	var b_raw := get_raw_buildings_data()
	if b_raw.is_empty():
		return {}
	var narrow := FacadeBuilder.extract_chunk_facades(b_raw, center_xz, building_keys)
	return narrow["faces_by_id"] as Dictionary


func ensure_pedestrian_surfaces_loaded() -> Dictionary:
	if not _ped_surfaces_loaded:
		_ped_surfaces_loaded = true
		if not _chunk_dir.is_empty():
			_ped_surfaces_cache = WorldDataLoader.load_chunk_pedestrian_surfaces(
				_chunk_dir.path_join("pedestrian_zones.json"),
				chunk_id,
				center_xz
			)
	if _ped_surfaces_cache.is_empty():
		return {"areas": [], "areas_by_id": {}, "walkways": [], "walkways_by_id": {}}
	return _ped_surfaces_cache


func _prop_cell(p: Vector2) -> Vector2i:
	return Vector2i((p / PROP_GRID_CELL).floor())


func _add_prop_grid_span(grid: Dictionary, low: Vector2, high: Vector2, item: Variant) -> void:
	var lo := _prop_cell(low)
	var hi := _prop_cell(high)
	for x in range(lo.x, hi.x + 1):
		for y in range(lo.y, hi.y + 1):
			var key := Vector2i(x, y)
			if not grid.has(key):
				grid[key] = []
			(grid[key] as Array).append(item)


func is_point_on_road_world(wx: float, wz: float, margin: float = 0.6) -> bool:
	if not _road_grid_built:
		_road_grid_built = true
		for seg in get_road_segments():
			# Right now the default and all zone callers use margins <= 1 m.
			# Query large custom margins using the exact unindexed path below.
			var r := Vector2.ONE * (0.5 * float(seg["width_m"]) + 1.0)
			_add_prop_grid_span(_road_prop_grid, (seg["min_xz"] as Vector2) - r, (seg["max_xz"] as Vector2) + r, seg)
	var items: Array = _road_prop_grid.get(_prop_cell(Vector2(wx, wz)), []) if margin <= 1.0 else get_road_segments()
	for seg in items:
		var min_xz: Vector2 = seg["min_xz"]
		var max_xz: Vector2 = seg["max_xz"]
		var r := 0.5 * float(seg["width_m"]) + margin
		if wx < min_xz.x - r or wx > max_xz.x + r or wz < min_xz.y - r or wz > max_xz.y + r:
			continue
		var pts: PackedVector3Array = seg["pts"]
		var r2 := r * r
		for i in range(pts.size() - 1):
			if _pt_seg_dist2_xz(wx, wz, pts[i].x, pts[i].z, pts[i + 1].x, pts[i + 1].z) <= r2:
				return true
	return false


func is_point_in_building_world(wx: float, wz: float) -> bool:
	if not _building_grid_built:
		_building_grid_built = true
		var fd := ensure_facades_loaded()
		for poly: PackedVector2Array in fd.get("building_footprints", []):
			var lo := poly[0]
			var hi := lo
			for point in poly:
				lo = lo.min(point)
				hi = hi.max(point)
			_add_prop_grid_span(_building_prop_grid, lo, hi, poly)
	var pt := Vector2(wx, wz)
	for poly in _building_prop_grid.get(_prop_cell(pt), []):
		if Geometry2D.is_point_in_polygon(pt, poly):
			return true
	return false

func rebuild_zone_overlay(
	interpreter: ZoneMapInterpreter,
	catalog: AssetCatalog,
	space_state: PhysicsDirectSpaceState3D,
	fallback_sampler: Callable = Callable(),
	vis_range_m: float = 520.0,
	near_only: bool = true,
	tier_cfg: Dictionary = {},
	detail_scale: float = 1.0
) -> void:
	zone_overlay_pending_build = false
	if _zone_overlay != null:
		_zone_overlay.clear_overlay()
	if interpreter == null or catalog == null or not interpreter.has_entries_for_chunk(self):
		zone_overlay_pending_physics_snap = false
		return

	if _zone_overlay == null:
		_zone_overlay = ZoneOverlayRenderer.new()
		add_child(_zone_overlay)
	_zone_overlay.configure(vis_range_m, near_only)
	_zone_overlay.configure_tiers(tier_cfg, detail_scale)

	var res := interpreter.build_chunk_overlay(self, catalog, space_state, fallback_sampler)
	_zone_overlay.set_buildings_visible(_buildings_layer_visible)
	_zone_overlay.apply_build_result(catalog, res, center_xz)
	_zone_overlay.set_lod_tier(lod_tier)
	var col_ready := is_collisions_complete()
	_zone_overlay.set_collisions_enabled(col_ready)
	zone_overlay_pending_physics_snap = not col_ready


func apply_story_visibility(hidden: Dictionary) -> void:
	if _zone_overlay != null:
		_zone_overlay.apply_story_visibility(hidden)


func get_zone_stats() -> Dictionary:
	if _zone_overlay == null:
		return {"instances": 0, "mm_groups": 0, "surface_meshes": 0, "auto_instances": 0, "auto_walls": 0}
	return {
		"instances": _zone_overlay.instance_count,
		"mm_groups": _zone_overlay.multimesh_group_count,
		"surface_meshes": _zone_overlay.surface_mesh_count,
		"auto_instances": _zone_overlay.auto_instance_count,
		"auto_walls": _zone_overlay.auto_wall_count,
	}


func clear_zone_overlay() -> void:
	zone_overlay_pending_build = false
	if _zone_overlay != null:
		_zone_overlay.clear_overlay()
	zone_overlay_pending_physics_snap = false


func has_auto_facades() -> bool:
	return _auto_facades_built


func clear_auto_facades() -> void:
	_auto_facades_built = false
	if _zone_overlay != null:
		_zone_overlay.clear_auto_facades()


func has_auto_roofs() -> bool:
	return _auto_roofs_built


func clear_auto_roofs() -> void:
	_auto_roofs_built = false
	if _auto_roofs_mi != null:
		_auto_roofs_mi.queue_free()
		_auto_roofs_mi = null


func apply_precomputed_auto_roofs(
	roof_data: Dictionary,
	bldg_mats: Array[Material],
	flags: Dictionary
) -> void:
	if _auto_roofs_mi != null:
		_auto_roofs_mi.queue_free()
		_auto_roofs_mi = null
	_auto_roofs_built = true
	if roof_data.is_empty():
		return

	var specs: Array[Array] = [
		["terracotta", 10],
		["slate", 11],
		["trim", 0],
	]
	var mesh := ArrayMesh.new()
	var mats_to_set: Array[Material] = []
	for sp in specs:
		var key: String = str(sp[0])
		var mat_idx: int = int(sp[1])
		var b_v: Variant = roof_data.get(key, {})
		if not (b_v is Dictionary):
			continue
		var bucket: Dictionary = b_v as Dictionary
		var verts: PackedVector3Array = bucket.get("verts", PackedVector3Array()) as PackedVector3Array
		if verts.is_empty():
			continue
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = verts
		arrays[Mesh.ARRAY_NORMAL] = bucket.get("norms", PackedVector3Array())
		arrays[Mesh.ARRAY_TEX_UV] = bucket.get("uvs", PackedVector2Array())
		arrays[Mesh.ARRAY_COLOR] = bucket.get("cols", PackedColorArray())
		var idx: PackedInt32Array = bucket.get("indices", PackedInt32Array()) as PackedInt32Array
		if not idx.is_empty():
			arrays[Mesh.ARRAY_INDEX] = idx
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		var mat: Material = bldg_mats[mat_idx] if mat_idx < bldg_mats.size() else null
		mats_to_set.append(mat)

	if mesh.get_surface_count() == 0:
		return
	for si in range(mesh.get_surface_count()):
		if mats_to_set[si] != null:
			mesh.surface_set_material(si, mats_to_set[si])

	_auto_roofs_mi = MeshInstance3D.new()
	_auto_roofs_mi.name = "AutoRoofs"
	_auto_roofs_mi.mesh = mesh
	_auto_roofs_mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	_auto_roofs_mi.visible = bool(flags.get("buildings", true))
	_auto_roofs_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_auto_roofs_mi)


func set_detail_scale(scale: float) -> void:
	if _zone_overlay != null:
		_zone_overlay.set_detail_scale(scale)


func apply_precomputed_auto_facades(
	res: Dictionary,
	auto_sys: AutoFacadeSystem,
	catalog: AssetCatalog,
	flags: Dictionary,
	detail_scale: float = 1.0
) -> void:
	if auto_sys == null or catalog == null or not auto_sys.enabled or building_count <= 0:
		clear_auto_facades()
		return
	if _zone_overlay == null:
		_zone_overlay = ZoneOverlayRenderer.new()
		add_child(_zone_overlay)
	_zone_overlay.configure_tiers({}, detail_scale)
	_zone_overlay.set_buildings_visible(_buildings_layer_visible)
	_zone_overlay.apply_auto_facade_result(
		catalog,
		res,
		center_xz,
		auto_sys.detail_visibility_range_m,
		auto_sys.wall_visibility_range_m,
		auto_sys.medium_detail_visibility_range_m,
		auto_sys.micro_detail_visibility_range_m
	)
	_zone_overlay.set_auto_facades_visible(bool(flags.get("auto_facades", true)))
	_zone_overlay.set_lod_tier(lod_tier)
	_auto_facades_built = true


func rebuild_auto_facades(
	auto_sys: AutoFacadeSystem,
	catalog: AssetCatalog,
	manual_face_ids: Dictionary,
	flags: Dictionary,
	detail_scale: float = 1.0
) -> void:
	if auto_sys == null or catalog == null or not auto_sys.enabled or building_count <= 0:
		clear_auto_facades()
		return
	var res: Dictionary = auto_sys.build_chunk_auto_facades(self, catalog, manual_face_ids)
	apply_precomputed_auto_facades(res, auto_sys, catalog, flags, detail_scale)


func set_occluder_enabled(enabled: bool) -> void:
	if occluder_enabled == enabled:
		return
	occluder_enabled = enabled
	if enabled:
		if not _occluder_built:
			_build_occluder()
		if _occluder_inst != null:
			_occluder_inst.visible = _buildings_layer_visible
	else:
		if _occluder_inst != null:
			_occluder_inst.visible = false


static func compute_occluder_arrays(
	b_raw: Dictionary,
	terrain_heights: PackedFloat32Array,
	excluded_refs: Dictionary = LANDMARK_EXCLUDED_REFS
) -> Dictionary:
	var occ_verts := PackedVector3Array()
	var occ_indices := PackedInt32Array()

	# 1. Conservative inward-inset building wall occluders (height >= 7 m, footprint >= 45 m2)
	if not b_raw.is_empty():
		var b_list_v: Variant = b_raw.get("buildings", [])
		if b_list_v is Array:
			for bv in (b_list_v as Array):
				if not (bv is Dictionary):
					continue
				var b: Dictionary = bv as Dictionary
				var raw_k: String = str(b.get("ref_catastro", ""))
				if raw_k.is_empty():
					raw_k = str(b.get("id", ""))
				var clean_k: String = FacadeBuilder.clean_key(raw_k)
				if not clean_k.is_empty() and excluded_refs.has(clean_k):
					continue
				var parts_v: Variant = b.get("parts", [])
				if not (parts_v is Array):
					continue
				for pv in (parts_v as Array):
					if not (pv is Dictionary):
						continue
					var part: Dictionary = pv as Dictionary
					if FacadeBuilder.is_custom_landmark_part(part) or bool(part.get("is_ground_or_courtyard", false)):
						continue
					var h_m: float = float(part.get("height_m", 0.0))
					if h_m < 7.0:
						continue
					var ring_v: Variant = part.get("outer_ring_local", [])
					if not (ring_v is Array):
						continue
					var ring: Array[Vector2] = []
					for ptv in (ring_v as Array):
						if ptv is Array and (ptv as Array).size() >= 2:
							var pa: Array = ptv as Array
							ring.append(Vector2(float(pa[0]), float(pa[1])))
					if ring.size() >= 2 and ring[0].is_equal_approx(ring[ring.size() - 1]):
						ring.pop_back()
					var n: int = ring.size()
					if n < 3:
						continue

					var area2: float = 0.0
					var min_x: float = 1e12
					var min_z: float = 1e12
					var max_x: float = -1e12
					var max_z: float = -1e12
					for i in range(n):
						var p0: Vector2 = ring[i]
						var p1: Vector2 = ring[(i + 1) % n]
						area2 += p0.x * p1.y - p1.x * p0.y
						min_x = minf(min_x, p0.x)
						min_z = minf(min_z, p0.y)
						max_x = maxf(max_x, p0.x)
						max_z = maxf(max_z, p0.y)
					if absf(area2) * 0.5 < 45.0 or minf(max_x - min_x, max_z - min_z) < 2.2:
						continue

					var is_cw: bool = area2 > 0.0
					var base_y: float = float(part.get("base_elevation_m", 0.0))
					var found_y: float = float(part.get("foundation_bottom_y_m", base_y - 2.0))
					var y_bot: float = minf(found_y, base_y - 1.5)
					var y_top: float = base_y + h_m - 0.50
					if y_top <= y_bot + 2.0:
						continue

					for i in range(n):
						var a: Vector2 = ring[i]
						var b_pt: Vector2 = ring[(i + 1) % n]
						var d: Vector2 = b_pt - a
						var w: float = d.length()
						if w < 3.5:
							continue
						var nx: float = (d.y / w) if is_cw else (-d.y / w)
						var nz: float = (-d.x / w) if is_cw else (d.x / w)
						var axis_z := Vector3(nx, 0.0, nz)
						var axis_x := Vector3.UP.cross(axis_z).normalized()
						var mid := 0.5 * (a + b_pt)
						var xa: float = Vector3(a.x - mid.x, 0.0, a.y - mid.y).dot(axis_x)
						var xb: float = Vector3(b_pt.x - mid.x, 0.0, b_pt.y - mid.y).dot(axis_x)
						var u0: float = minf(xa, xb) + 0.40
						var u1: float = maxf(xa, xb) - 0.40
						if u1 <= u0 + 1.5:
							continue
						var org := Vector3(mid.x, 0.0, mid.y) - axis_z * 0.50
						var base_i: int = occ_verts.size()
						occ_verts.append(org + axis_x * u0 + Vector3(0.0, y_bot, 0.0))
						occ_verts.append(org + axis_x * u1 + Vector3(0.0, y_bot, 0.0))
						occ_verts.append(org + axis_x * u1 + Vector3(0.0, y_top, 0.0))
						occ_verts.append(org + axis_x * u0 + Vector3(0.0, y_top, 0.0))
						occ_indices.append(base_i)
						occ_indices.append(base_i + 3)
						occ_indices.append(base_i + 2)
						occ_indices.append(base_i)
						occ_indices.append(base_i + 2)
						occ_indices.append(base_i + 1)

	# 2. Conservative lowered terrain hill occluder when chunk has >= 6 m relief
	if terrain_heights.size() == 101 * 101:
		var min_h: float = 1e9
		var max_h: float = -1e9
		for hi in range(terrain_heights.size()):
			var hv: float = terrain_heights[hi]
			min_h = minf(min_h, hv)
			max_h = maxf(max_h, hv)
		if max_h - min_h >= 6.0:
			var t_base: int = occ_verts.size()
			for gr in range(11):
				var r_c: int = gr * 10
				var r0: int = maxi(0, r_c - 10)
				var r1: int = mini(100, r_c + 10)
				var lz: float = -250.0 + float(gr) * 50.0
				for gc in range(11):
					var c_c: int = gc * 10
					var c0: int = maxi(0, c_c - 10)
					var c1: int = mini(100, c_c + 10)
					var lx: float = -250.0 + float(gc) * 50.0
					var h_low: float = terrain_heights[r_c * 101 + c_c]
					var rr: int = r0
					while rr <= r1:
						var row_off: int = rr * 101
						var cc: int = c0
						while cc <= c1:
							h_low = minf(h_low, terrain_heights[row_off + cc])
							cc += 2
						rr += 2
					occ_verts.append(Vector3(lx, h_low - 1.8, lz))
			for gr in range(10):
				var row_a: int = t_base + gr * 11
				var row_b: int = t_base + (gr + 1) * 11
				for gc in range(10):
					var v00: int = row_a + gc
					var v10: int = row_a + gc + 1
					var v01: int = row_b + gc
					var v11: int = row_b + gc + 1
					occ_indices.append(v00)
					occ_indices.append(v10)
					occ_indices.append(v11)
					occ_indices.append(v00)
					occ_indices.append(v11)
					occ_indices.append(v01)

	return {"verts": occ_verts, "indices": occ_indices}


func apply_precomputed_occluder(
	occ_verts: PackedVector3Array,
	occ_indices: PackedInt32Array,
	enable_now: bool
) -> void:
	if _occluder_built:
		occluder_enabled = enable_now
		if _occluder_inst != null:
			_occluder_inst.visible = enable_now and _buildings_layer_visible
		return
	_occluder_built = true
	occluder_enabled = enable_now
	if occ_indices.size() >= 3:
		var occ := ArrayOccluder3D.new()
		occ.set_arrays(occ_verts, occ_indices)
		_occluder_inst = OccluderInstance3D.new()
		_occluder_inst.name = "ChunkOccluder"
		_occluder_inst.occluder = occ
		_occluder_inst.visible = enable_now and _buildings_layer_visible
		add_child(_occluder_inst)
		occluder_tri_count = int(occ_indices.size() / 3)


func _build_occluder() -> void:
	var b_raw: Dictionary = get_raw_buildings_data() if building_count > 0 else {}
	var th := get_terrain_heights()
	var arrs := compute_occluder_arrays(b_raw, th, LANDMARK_EXCLUDED_REFS)
	apply_precomputed_occluder(
		arrs.get("verts", PackedVector3Array()) as PackedVector3Array,
		arrs.get("indices", PackedInt32Array()) as PackedInt32Array,
		occluder_enabled
	)


func get_placed_zone_items() -> Array[Dictionary]:
	if _zone_overlay == null:
		return []
	return _zone_overlay.placed_items


func _pt_seg_dist2_xz(px: float, pz: float, ax: float, az: float, bx: float, bz: float) -> float:
	var vx := bx - ax
	var vz := bz - az
	var l2 := vx * vx + vz * vz
	if l2 <= 1e-8:
		return (px - ax) * (px - ax) + (pz - az) * (pz - az)
	var t := clampf(((px - ax) * vx + (pz - az) * vz) / l2, 0.0, 1.0)
	var qx := ax + t * vx
	var qz := az + t * vz
	return (px - qx) * (px - qx) + (pz - qz) * (pz - qz)


func _poi_color(cat: String) -> Color:
	match cat:
		"shop":
			return Color(1.0, 0.72, 0.16)
		"bar_restaurant":
			return Color(0.95, 0.34, 0.24)
		"hotel":
			return Color(0.24, 0.74, 0.96)
		"culture_landmark", "landmark_feature":
			return Color(0.96, 0.90, 0.24)
		"nightlife":
			return Color(0.84, 0.30, 0.94)
		"service":
			return Color(0.32, 0.88, 0.62)
		_:
			return Color(0.82, 0.82, 0.86)


## Reparte los indices del paseo existente. Misma geometria, colision y cotas;
## solo la cara superior de pavimento, no taludes ni calzada. La regla esta
## ligada al tramo recto de El Camello y al color de cubierta GTAP del pipeline.
func reset_promenade_material() -> void:
	if _pedestrian_mi != null:
		_pedestrian_mi.mesh = _pedestrian_base_mesh


static func _promenade_uv_at(p: Vector2, line: PackedVector2Array, meters: PackedFloat32Array) -> Vector2:
	var best := INF
	var uv := Vector2(INF, INF)
	for k in range(line.size()-1):
		var delta := line[k+1]-line[k]
		var span := delta.length()
		if span < .01:
			continue
		var unit := delta/span
		var rel := p-line[k]
		var u := rel.dot(unit)
		var d2 := rel.distance_squared_to(unit*clampf(u,0.,span))
		if d2 < best:
			best = d2
			if (k>0 and u<0.) or (k<line.size()-2 and u>span):
				u = clampf(u,0.,span)
			uv = Vector2(meters[k]+u,rel.dot(Vector2(-unit.y,unit.x)))
	return uv


func apply_promenade_material(rule: Dictionary, texture: Texture2D, tile_m: Vector2) -> int:
	if _pedestrian_mi == null or texture == null:
		return 0
	var expected_walkway := str(rule.get("walkway_id", ""))
	if expected_walkway.is_empty():
		return 0
	var by_id: Dictionary = ensure_pedestrian_surfaces_loaded().get("walkways_by_id", {})
	if not by_id.has(expected_walkway):
		push_warning("No se encontro el itinerario peatonal " + expected_walkway + " en " + chunk_id)
		return 0
	var base := _pedestrian_base_mesh
	if base == null or base.get_surface_count() != 1:
		return 0
	var line: Array = rule.get("franja_puntos_xz", [])
	if line.size() < 2:
		return 0
	var first: Array = line.front()
	var last: Array = line.back()
	var start := Vector2(float(first[0]), float(first[1])) - center_xz
	var end := Vector2(float(last[0]), float(last[1])) - center_xz
	var direction := start.direction_to(end)
	var across := Vector2(-direction.y, direction.x)
	var length := start.distance_to(end)
	var projected := PackedVector2Array()
	var stations := PackedFloat32Array()
	var lo_xz := start
	var hi_xz := start
	if bool(rule.get("usar_polilinea", false)):
		var dist := 0.0
		for row: Array in line:
			var q := Vector2(float(row[0]),float(row[1]))-center_xz
			if not projected.is_empty():
				dist += projected[-1].distance_to(q)
			projected.append(q)
			stations.append(dist)
			lo_xz = lo_xz.min(q)
			hi_xz = hi_xz.max(q)
		length = dist
	var limits: Array = rule.get("distancia_centro_m", [-0.2, 2.2])
	var low := float(limits[0])
	var high := float(limits[1])
	if length < 0.1 or high - low < 0.01 or tile_m.x < 0.01:
		return 0
	var arrays := base.surface_get_arrays(0)
	var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var norms: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
	var colors: PackedColorArray = arrays[Mesh.ARRAY_COLOR]
	var idx: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
	var original := PackedInt32Array()
	var selected := PackedInt32Array()
	for i in range(0, idx.size(), 3):
		var a := idx[i]
		var b := idx[i + 1]
		var c := idx[i + 2]
		var mid := (verts[a] + verts[b] + verts[c]) / 3.0
		var p := Vector2(mid.x, mid.z) - start
		var u := p.dot(direction)
		var v := p.dot(across)
		var deck := norms[a].y > 0.65 and norms[b].y > 0.65 and norms[c].y > 0.65
		deck = deck and _is_promenade_deck(colors[a]) and _is_promenade_deck(colors[b]) and _is_promenade_deck(colors[c])
		if deck and not projected.is_empty():
			var xz := Vector2(mid.x,mid.z)
			if xz.x < lo_xz.x-4. or xz.y < lo_xz.y-4. or xz.x > hi_xz.x+4. or xz.y > hi_xz.y+4.:
				deck = false
			else:
				var uv_m := _promenade_uv_at(xz, projected, stations)
				u = uv_m.x
				v = uv_m.y
		if deck and u >= 0.0 and u <= length and v >= low and v <= high:
			selected.append(a)
			selected.append(b)
			selected.append(c)
		else:
			original.append(a)
			original.append(b)
			original.append(c)
	if selected.is_empty() or original.is_empty():
		push_warning("No se encontro el pavimento de El Camello en la malla GTAP")
		return 0
	var uv := PackedVector2Array()
	uv.resize(verts.size())
	if projected.is_empty():
		for i in range(verts.size()):
			var p := Vector2(verts[i].x, verts[i].z) - start
			uv[i] = Vector2(p.dot(direction) / tile_m.x, clampf((p.dot(across) - low) / (high - low), 0.002, 0.998))
	else:
		var done := {}
		var phase := float(rule.get("fase_m", 0.0))
		for i in selected:
			if done.has(i):
				continue
			done[i] = true
			var q := _promenade_uv_at(Vector2(verts[i].x,verts[i].z),projected,stations)
			uv[i] = Vector2((q.x - phase) / tile_m.x,clampf((q.y-low)/(high-low),.002,.998))
	var mesh := ArrayMesh.new()
	arrays[Mesh.ARRAY_INDEX] = original
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_material(0, base.surface_get_material(0))
	arrays[Mesh.ARRAY_INDEX] = selected
	arrays[Mesh.ARRAY_TEX_UV] = uv
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var mat := StandardMaterial3D.new()
	mat.resource_name = "camello_cenefa"
	mat.albedo_texture = texture
	mat.roughness = 0.88
	mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	mesh.surface_set_material(1, mat)
	_pedestrian_mi.mesh = mesh
	return selected.size() / 3


static func _is_promenade_deck(color: Color) -> bool:
	return absf(color.r - 0.85) < 0.005 and absf(color.g - 0.77) < 0.005 and absf(color.b - 0.66) < 0.005


## Reasigna únicamente las caras superiores de la plaza cartografiada.
## Las posiciones, normales y el colisionador GTAP original no cambian.
func apply_plaza_pavement(rule: Dictionary) -> int:
	var base := _pedestrian_base_mesh
	if _pedestrian_mi == null or base == null or base.get_surface_count() != 1:
		return 0
	var sid := str(rule.get("surface_id", ""))
	var by_id: Dictionary = ensure_pedestrian_surfaces_loaded().get("areas_by_id", {})
	if not by_id.has(sid):
		push_warning("Plaza no encontrada: %s en %s" % [sid, chunk_id])
		return 0
	var area: Dictionary = by_id[sid]
	var ring := PackedVector2Array(area["outer_ring_world_xz"])
	var arrays := base.surface_get_arrays(0)
	var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
	var colors: PackedColorArray = arrays[Mesh.ARRAY_COLOR]
	var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
	var original := PackedInt32Array()
	var selected := PackedInt32Array()
	for i in range(0, indices.size(), 3):
		var a := indices[i]
		var b := indices[i + 1]
		var c := indices[i + 2]
		var mid := (vertices[a] + vertices[b] + vertices[c]) / 3.0
		var top := normals[a].y > 0.65 and normals[b].y > 0.65 and normals[c].y > 0.65
		var in_plaza := _is_promenade_deck(colors[a]) and _is_promenade_deck(colors[b]) and _is_promenade_deck(colors[c])
		if top and in_plaza and Geometry2D.is_point_in_polygon(Vector2(mid.x, mid.z) + center_xz, ring):
			selected.append(a)
			selected.append(b)
			selected.append(c)
		else:
			original.append(a)
			original.append(b)
			original.append(c)
	if selected.is_empty() or original.is_empty():
		return 0
	var mesh := ArrayMesh.new()
	arrays[Mesh.ARRAY_INDEX] = original
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_material(0, base.surface_get_material(0))
	var uv := PackedVector2Array()
	uv.resize(vertices.size())
	for i in range(vertices.size()):
		uv[i] = Vector2(vertices[i].x, vertices[i].z) + center_xz
	arrays[Mesh.ARRAY_INDEX] = selected
	arrays[Mesh.ARRAY_TEX_UV] = uv
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var mat := ShaderMaterial.new()
	mat.resource_name = str(rule.get("id", "plaza_pavimento"))
	mat.shader = preload("res://shaders/plaza_pavement.gdshader")
	var origin: Array = rule.get("origin_xz", [0.0, 0.0])
	var grid: Array = rule.get("grid_m", [10.0, 7.0])
	mat.set_shader_parameter("origin_xz", Vector2(origin[0], origin[1]))
	mat.set_shader_parameter("grid_m", Vector2(grid[0], grid[1]))
	mat.set_shader_parameter("angle_rad", deg_to_rad(float(rule.get("angle_deg", 0.0))))
	mesh.surface_set_material(1, mat)
	_pedestrian_mi.mesh = mesh
	return selected.size() / 3


# Median between the Palacete roundabout and Puertochico, plus the small
# garden at the ramp. GTAP does not store triangle IDs, so require both a
# mapped garden and the original baked park-deck colour to select a face.
const PEREDA_GARDEN_OSM := {
	"501633216": true, "1126668681": true,
	"1110072008": true, "1110072009": true, "1110072010": true,
	"1110072011": true, "1110072012": true, "1110072013": true,
	"1110072014": true, "1110072015": true, "1110072016": true,
	"1110072017": true, "1110072018": true, "1110072019": true,
}


func apply_pereda_garden_material(turf: Material) -> int:
	var base := _pedestrian_base_mesh
	if _pedestrian_mi == null or base == null or base.get_surface_count() != 1:
		return 0
	var rings: Array[PackedVector2Array] = []
	var bounds: Array[Rect2] = []
	for area: Dictionary in ensure_pedestrian_surfaces_loaded().get("areas", []):
		if str(area.get("zone_type", "")) != "garden" or not PEREDA_GARDEN_OSM.has(area.get("osm_id", "")):
			continue
		var ring := PackedVector2Array(area["outer_ring_world_xz"])
		var rect := Rect2(ring[0], Vector2.ZERO)
		for point in ring:
			rect = rect.expand(point)
		rings.append(ring)
		bounds.append(rect.grow(0.05))
	if rings.is_empty():
		return 0
	return _assign_native_turf(_pedestrian_mi, base, rings, bounds, Color(0.35, 0.65, 0.37), turf)


func apply_pereda_terminal_island_material(turf: Material) -> int:
	if _sidewalks_mi == null or not _sidewalks_mi.mesh is ArrayMesh:
		return 0
	# Native GTAR traffic island at the east end of Pereda. Its sidewalk deck
	# already has the correct height and curb. This window contains only that
	# disconnected deck, never the roundabout or the adjoining footways.
	var bounds: Array[Rect2] = [Rect2(355.55, -79.75, 12.44, 12.70)]
	var no_rings: Array[PackedVector2Array] = []
	return _assign_native_turf(_sidewalks_mi, _sidewalks_mi.mesh as ArrayMesh,
		no_rings, bounds, Color(0.73, 0.71, 0.67), turf)


func _assign_native_turf(target: MeshInstance3D, base: ArrayMesh, rings: Array[PackedVector2Array],
	bounds: Array[Rect2], baked_color: Color, turf: Material) -> int:
	var mesh := ArrayMesh.new()
	var changed := 0
	for surface_id in base.get_surface_count():
		var arrays := base.surface_get_arrays(surface_id)
		var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
		var colors: PackedColorArray = arrays[Mesh.ARRAY_COLOR]
		var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		if indices.is_empty() or normals.is_empty() or colors.is_empty():
			mesh.add_surface_from_arrays(base.surface_get_primitive_type(surface_id), arrays)
			mesh.surface_set_material(mesh.get_surface_count() - 1, base.surface_get_material(surface_id))
			continue
		var original := PackedInt32Array()
		var planted := PackedInt32Array()
		for i in range(0, indices.size(), 3):
			var a := indices[i]
			var b := indices[i + 1]
			var c := indices[i + 2]
			var use_turf := false
			if normals[a].y > 0.65 and normals[b].y > 0.65 and normals[c].y > 0.65:
				if WorldDataLoader._same_bake_color(colors[a], baked_color) and WorldDataLoader._same_bake_color(colors[b], baked_color) and WorldDataLoader._same_bake_color(colors[c], baked_color):
					var mid := (vertices[a] + vertices[b] + vertices[c]) / 3.0
					var point := Vector2(mid.x, mid.z) + center_xz
					for k in bounds.size():
						if bounds[k].has_point(point) and (rings.is_empty() or Geometry2D.is_point_in_polygon(point, rings[k])):
							# For the explicit traffic island, reject any triangle that
							# extends beyond its native footprint bounding box.
							if rings.is_empty() and not (_turf_xz_in(bounds[k], vertices[a]) and _turf_xz_in(bounds[k], vertices[b]) and _turf_xz_in(bounds[k], vertices[c])):
								continue
							use_turf = true
							break
			if use_turf:
				planted.append(a)
				planted.append(b)
				planted.append(c)
			else:
				original.append(a)
				original.append(b)
				original.append(c)
		if not original.is_empty():
			arrays[Mesh.ARRAY_INDEX] = original
			mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
			mesh.surface_set_material(mesh.get_surface_count() - 1, base.surface_get_material(surface_id))
		if planted.is_empty():
			continue
		var uv := PackedVector2Array()
		uv.resize(vertices.size())
		for i in vertices.size():
			var p := Vector2(vertices[i].x, vertices[i].z) + center_xz
			uv[i] = Vector2(p.x, -p.y) / 3.8
		arrays[Mesh.ARRAY_INDEX] = planted
		arrays[Mesh.ARRAY_TEX_UV] = uv
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		mesh.surface_set_material(mesh.get_surface_count() - 1, turf)
		changed += planted.size() / 3
	if changed > 0:
		target.mesh = mesh
	return changed


func _turf_xz_in(rect: Rect2, p: Vector3) -> bool:
	return rect.has_point(Vector2(p.x, p.z) + center_xz)

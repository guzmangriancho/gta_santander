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
const Sardinero := preload("res://scripts/world/SardineroStadium.gd")
var _sardinero: Sardinero

var _buildings_mi: MeshInstance3D
var _roads_major_mi: MeshInstance3D
var _roads_minor_mi: MeshInstance3D
var _sidewalks_mi: MeshInstance3D
var _markings_mi: MeshInstance3D
var _pedestrian_mi: MeshInstance3D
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
var _road_segments_loaded: bool = false
var _road_segments: Array[Dictionary] = []

var _terrain_heights_loaded: bool = false
var _terrain_heights: PackedFloat32Array = PackedFloat32Array()
var _facades_loaded: bool = false
var _facades_cache: Dictionary = {}
var _ped_surfaces_loaded: bool = false
var _ped_surfaces_cache: Dictionary = {}
var _zone_overlay: ZoneOverlayRenderer
var zone_overlay_pending_physics_snap: bool = false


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

	var cdir := world_dir.path_join(str(meta["dir"]))
	_chunk_dir = cdir
	_poi_mat = poi_mat
	_poi_box_mesh = poi_box_mesh
	_debug_mat = debug_mat
	_has_debug_mesh = bool(meta.get("has_debug_logic_mesh", false))

	if chunk_id == Sardinero.CHUNK_ID:
		_sardinero = Sardinero.new()
		_sardinero.name = "CamposDeSportElSardinero"
		add_child(_sardinero)

	if bool(meta.get("has_terrain_mesh", false)):
		var t_mesh := WorldDataLoader.load_terrain_mesh(
			cdir.path_join("terrain_mesh.bin"), shared_terrain_indices, terrain_mat
		)
		if t_mesh != null:
			_terrain_mi = MeshInstance3D.new()
			_terrain_mi.name = "Terrain"
			_terrain_mi.mesh = t_mesh
			add_child(_terrain_mi)

	if bool(meta.get("has_buildings_mesh", false)):
		var b_mesh := WorldDataLoader.load_buildings_mesh(cdir.path_join("buildings_mesh.bin"), bldg_mats)
		if b_mesh != null:
			_buildings_mi = MeshInstance3D.new()
			_buildings_mi.name = "Buildings"
			_buildings_mi.mesh = b_mesh
			add_child(_buildings_mi)

	if bool(meta.get("has_roads_mesh", false)):
		var r_meshes := WorldDataLoader.load_roads_meshes(
			cdir.path_join("roads_mesh.bin"), road_mat, sidewalk_mat, markings_mat
		)
		if r_meshes["major"] != null:
			_roads_major_mi = MeshInstance3D.new()
			_roads_major_mi.name = "RoadsMajor"
			_roads_major_mi.mesh = r_meshes["major"]
			add_child(_roads_major_mi)
		if r_meshes["minor"] != null:
			_roads_minor_mi = MeshInstance3D.new()
			_roads_minor_mi.name = "RoadsMinor"
			_roads_minor_mi.mesh = r_meshes["minor"]
			add_child(_roads_minor_mi)
		if r_meshes["sidewalks"] != null:
			_sidewalks_mi = MeshInstance3D.new()
			_sidewalks_mi.name = "Sidewalks"
			_sidewalks_mi.mesh = r_meshes["sidewalks"]
			add_child(_sidewalks_mi)
		if r_meshes["markings"] != null:
			_markings_mi = MeshInstance3D.new()
			_markings_mi.name = "RoadMarkings"
			_markings_mi.mesh = r_meshes["markings"]
			add_child(_markings_mi)

	if bool(meta.get("has_pedestrian_mesh", false)):
		var p_mesh := WorldDataLoader.load_pedestrian_mesh(cdir.path_join("pedestrian_mesh.bin"), ped_mat)
		if p_mesh != null:
			_pedestrian_mi = MeshInstance3D.new()
			_pedestrian_mi.name = "Pedestrian"
			_pedestrian_mi.mesh = p_mesh
			add_child(_pedestrian_mi)


func _load_pois_lazy() -> void:
	_pois_loaded = true
	if poi_count <= 0 or _chunk_dir.is_empty():
		return
	pois = WorldDataLoader.load_chunk_pois(_chunk_dir.path_join("buildings_and_pois.json"), center_xz)
	if not pois.is_empty():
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
		add_child(_poi_mmi)


func ensure_pois_loaded() -> void:
	if not _pois_loaded:
		_load_pois_lazy()


func get_road_segments() -> Array[Dictionary]:
	if not _road_segments_loaded:
		_road_segments_loaded = true
		if not _chunk_dir.is_empty() and road_edge_count > 0:
			_road_segments = WorldDataLoader.load_chunk_road_segments(_chunk_dir.path_join("road_graph.json"), center_xz)
	return _road_segments


func set_collisions_enabled(enabled: bool) -> void:
	if collisions_enabled == enabled:
		return
	collisions_enabled = enabled
	if _sardinero != null:
		_sardinero.set_physics_active(enabled)
	if _zone_overlay != null:
		_zone_overlay.set_collisions_enabled(enabled)
	if not enabled:
		for body in _collider_bodies:
			if is_instance_valid(body):
				body.queue_free()
		_collider_bodies.clear()
		return

	_attach_mesh_collider(_terrain_mi, 1, "ColTerrain")
	_attach_mesh_collider(_roads_major_mi, 1, "ColRoadsMajor")
	_attach_mesh_collider(_roads_minor_mi, 1, "ColRoadsMinor")
	_attach_mesh_collider(_sidewalks_mi, 2, "ColSidewalks")
	_attach_mesh_collider(_pedestrian_mi, 2, "ColPedestrian")
	_attach_mesh_collider(_buildings_mi, 4, "ColBuildings")


func _attach_mesh_collider(mi: MeshInstance3D, layer_bits: int, col_name: String) -> void:
	if mi == null or mi.mesh == null or mi.mesh.get_surface_count() == 0:
		return
	var shape := mi.mesh.create_trimesh_shape()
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
		add_child(_debug_logic_mi)


func apply_lod(tier: int, flags: Dictionary) -> void:
	lod_tier = tier
	var near := (tier == 0)
	var b_on := bool(flags.get("buildings", true))
	var r_on := bool(flags.get("roads", true))
	var d_on := bool(flags.get("pedestrian", true))
	var p_on := bool(flags.get("pois", true))
	var dbg_on := bool(flags.get("debug_logic", false))

	if near and p_on and poi_count > 0 and not _pois_loaded:
		_load_pois_lazy()
	if near and dbg_on and _has_debug_mesh and not _debug_loaded:
		_load_debug_logic_lazy()

	if _buildings_mi != null:
		_buildings_mi.visible = b_on
	if _sardinero != null:
		_sardinero.visible = b_on
		_sardinero.set_near(near)
	if _roads_major_mi != null:
		_roads_major_mi.visible = r_on
	if _roads_minor_mi != null:
		_roads_minor_mi.visible = r_on and near
	if _sidewalks_mi != null:
		_sidewalks_mi.visible = (r_on or d_on) and near
	if _markings_mi != null:
		_markings_mi.visible = r_on and near
	if _pedestrian_mi != null:
		_pedestrian_mi.visible = d_on and near
	if _poi_mmi != null:
		_poi_mmi.visible = p_on and near
	if _debug_logic_mi != null:
		_debug_logic_mi.visible = dbg_on and near
	if _zone_overlay != null:
		_zone_overlay.set_lod_tier(tier)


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
			var b_raw: Variant = WorldDataLoader.load_json(_chunk_dir.path_join("buildings_and_pois.json"))
			if b_raw is Dictionary:
				_facades_cache = FacadeBuilder.extract_chunk_facades(b_raw as Dictionary, center_xz)
	if _facades_cache.is_empty():
		return {"faces_by_id": {}, "faces_list": [], "building_footprints": []}
	return _facades_cache


func get_narrow_wall_faces(building_keys: Dictionary) -> Dictionary:
	if building_keys.is_empty() or _chunk_dir.is_empty() or building_count <= 0:
		return {}
	var b_raw: Variant = WorldDataLoader.load_json(_chunk_dir.path_join("buildings_and_pois.json"))
	if not (b_raw is Dictionary):
		return {}
	var narrow := FacadeBuilder.extract_chunk_facades(b_raw as Dictionary, center_xz, building_keys)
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


func is_point_on_road_world(wx: float, wz: float, margin: float = 0.6) -> bool:
	for seg in get_road_segments():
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
	var fd := ensure_facades_loaded()
	var pt := Vector2(wx, wz)
	for poly in fd.get("building_footprints", []):
		if Geometry2D.is_point_in_polygon(pt, poly):
			return true
	return false


func rebuild_zone_overlay(
	interpreter: ZoneMapInterpreter,
	catalog: AssetCatalog,
	space_state: PhysicsDirectSpaceState3D,
	fallback_sampler: Callable = Callable(),
	vis_range_m: float = 1500.0,
	near_only: bool = true
) -> void:
	if _zone_overlay != null:
		_zone_overlay.clear_overlay()
	if interpreter == null or catalog == null or not interpreter.has_entries_for_chunk(self):
		zone_overlay_pending_physics_snap = false
		return

	if _zone_overlay == null:
		_zone_overlay = ZoneOverlayRenderer.new()
		add_child(_zone_overlay)
	_zone_overlay.configure(vis_range_m, near_only)

	var res := interpreter.build_chunk_overlay(self, catalog, space_state, fallback_sampler)
	_zone_overlay.apply_build_result(catalog, res, center_xz)
	_zone_overlay.set_lod_tier(lod_tier)
	_zone_overlay.set_collisions_enabled(collisions_enabled)
	zone_overlay_pending_physics_snap = not collisions_enabled


func get_zone_stats() -> Dictionary:
	if _zone_overlay == null:
		return {"instances": 0, "mm_groups": 0, "surface_meshes": 0}
	return {
		"instances": _zone_overlay.instance_count,
		"mm_groups": _zone_overlay.multimesh_group_count,
		"surface_meshes": _zone_overlay.surface_mesh_count,
	}


func clear_zone_overlay() -> void:
	if _zone_overlay != null:
		_zone_overlay.clear_overlay()
	zone_overlay_pending_physics_snap = false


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

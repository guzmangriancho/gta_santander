class_name WorldManager
extends Node3D

## Manages spatial 500x500m chunk streaming, 3-tier LOD/culling, OverviewTerrain handoff,
## Parayas airport rendering, and proximity POI labels around the camera.

var world_index: Dictionary = {}
var _world_dir: String = ""
var _overview: OverviewTerrain
var _airport: AirportGen

var _shared_terrain_indices: PackedInt32Array
var _terrain_mat: ShaderMaterial
var _bldg_mats: Array[Material] = []
var _road_mat: StandardMaterial3D
var _sidewalk_mat: StandardMaterial3D
var _markings_mat: StandardMaterial3D
var _ped_mat: StandardMaterial3D
var _poi_mat: StandardMaterial3D
var _poi_box_mesh: BoxMesh
var _debug_mat: StandardMaterial3D

var _chunk_metas: Dictionary = {}        # Vector2i(cx, cy) -> Dictionary
var _loaded_chunks: Dictionary = {}      # Vector2i(cx, cy) -> WorldChunk
var _grid_origin_world_xz: Vector2 = Vector2.ZERO
var _grid_nx: int = 44
var _grid_ny: int = 20
var _chunk_size: float = 500.0

var _near_radius: float = 1500.0
var _mid_radius: float = 3200.0
var _unload_radius: float = 3600.0
var _poi_label_radius: float = 250.0
var _max_loads_per_frame: int = 3
var _max_unloads_per_frame: int = 6
var _max_collider_builds_per_frame: int = 1

var _layer_flags: Dictionary = {
	"buildings": true,
	"roads": true,
	"pedestrian": true,
	"pois": true,
	"overview": true,
	"debug_logic": false,
}

var _label_pool: Array[Label3D] = []
var _pending_loads_count: int = 0
var _last_cam_chunk: Vector2i = Vector2i(-1, -1)


func initialize(world_dir: String) -> Dictionary:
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

	for ch in world_index.get("chunks", []):
		var key := Vector2i(int(ch["cx"]), int(ch["cy"]))
		_chunk_metas[key] = ch

	_init_shared_resources()

	_overview = OverviewTerrain.new()
	_overview.name = "OverviewAndSea"
	add_child(_overview)
	_terrain_mat = _overview.build(_world_dir, world_index)

	_airport = AirportGen.new()
	_airport.name = "ParayasAirport"
	add_child(_airport)
	_airport.build(_world_dir)

	return world_index


func _init_shared_resources() -> void:
	_shared_terrain_indices = WorldDataLoader.build_grid_indices(101, 101)

	var mat_gen := StandardMaterial3D.new()
	mat_gen.albedo_color = Color(0.82, 0.84, 0.87)
	mat_gen.roughness = 0.85

	var mat_com := StandardMaterial3D.new()
	mat_com.albedo_color = Color(0.92, 0.72, 0.44)
	mat_com.roughness = 0.80

	var mat_skt := StandardMaterial3D.new()
	mat_skt.albedo_color = Color(0.28, 0.30, 0.33)
	mat_skt.roughness = 0.92

	_bldg_mats.clear()
	_bldg_mats.append(mat_gen)
	_bldg_mats.append(mat_com)
	_bldg_mats.append(mat_skt)

	_road_mat = StandardMaterial3D.new()
	_road_mat.vertex_color_use_as_albedo = true
	_road_mat.roughness = 0.84

	_sidewalk_mat = StandardMaterial3D.new()
	_sidewalk_mat.vertex_color_use_as_albedo = true
	_sidewalk_mat.roughness = 0.88

	_markings_mat = StandardMaterial3D.new()
	_markings_mat.vertex_color_use_as_albedo = true
	_markings_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED

	_ped_mat = StandardMaterial3D.new()
	_ped_mat.vertex_color_use_as_albedo = true
	_ped_mat.roughness = 0.88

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
	if key == "overview" and _overview != null:
		_overview.set_overview_visible(new_val)
	else:
		for key_c in _loaded_chunks:
			var ch: WorldChunk = _loaded_chunks[key_c]
			ch.apply_lod(ch.lod_tier, _layer_flags)
	return new_val


func get_layer_flags() -> Dictionary:
	return _layer_flags


func update_streaming(
	focus_pos: Vector3,
	force_sync_near: bool = false,
	focus_vel: Vector3 = Vector3.ZERO,
) -> void:
	if _chunk_metas.is_empty():
		return

	var cam_xz := Vector2(focus_pos.x, focus_pos.z)
	var vel_xz := Vector2(focus_vel.x, focus_vel.z)
	var speed_xz := vel_xz.length()
	var vel_dir := vel_xz / speed_xz if speed_xz > 1.5 else Vector2.ZERO
	var lookahead_m := clampf(speed_xz * 4.5, 0.0, 320.0)
	var predict_xz := cam_xz + vel_dir * lookahead_m
	var predict_safety_xz := cam_xz + vel_dir * minf(lookahead_m, 220.0)

	var cam_cx := int(floor((cam_xz.x - _grid_origin_world_xz.x) / _chunk_size))
	var cam_cy := int(floor((_grid_origin_world_xz.y - cam_xz.y) / _chunk_size))
	_last_cam_chunk = Vector2i(cam_cx, cam_cy)

	var col_radius := 620.0 + clampf(speed_xz * 6.0, 0.0, 380.0)
	var col_sq := col_radius * col_radius
	var col_unload_sq := (col_radius + 260.0) * (col_radius + 260.0)
	var crit_sq := 480.0 * 480.0

	# 1. Disable distant colliders & unload distant chunks beyond hysteresis radius
	var unload_sq := _unload_radius * _unload_radius
	var to_unload: Array[Vector2i] = []
	for key in _loaded_chunks:
		var ch: WorldChunk = _loaded_chunks[key]
		var d_cam := cam_xz.distance_squared_to(ch.center_xz)
		var d_pred := predict_xz.distance_squared_to(ch.center_xz)
		var min_d := minf(d_cam, d_pred)
		if ch.collisions_enabled and min_d > col_unload_sq:
			ch.set_collisions_enabled(false)
		if min_d > unload_sq and not ch.collisions_enabled:
			to_unload.append(key)

	var unloads := 0
	for key in to_unload:
		if not force_sync_near and unloads >= _max_unloads_per_frame:
			break
		var ch: WorldChunk = _loaded_chunks[key]
		_loaded_chunks.erase(key)
		ch.queue_free()
		if _overview != null:
			_overview.set_chunk_loaded(key.x, key.y, false)
		unloads += 1

	# 2. Gather candidate chunks inside mid_radius not yet loaded, sorted nearest-first
	var mid_sq := _mid_radius * _mid_radius
	var near_sq := _near_radius * _near_radius
	var candidates: Array[Dictionary] = []

	for key in _chunk_metas:
		if _loaded_chunks.has(key):
			continue
		var meta: Dictionary = _chunk_metas[key]
		var ca: Array = meta["center_world_xz"]
		var c_vec := Vector2(float(ca[0]), float(ca[1]))
		var d_cam := cam_xz.distance_squared_to(c_vec)
		var d_pred := predict_xz.distance_squared_to(c_vec)
		var d_safety := predict_safety_xz.distance_squared_to(c_vec)
		var d_min := minf(d_cam, d_pred)
		if d_min <= mid_sq:
			candidates.append({
				"key": key,
				"meta": meta,
				"d2": d_min,
				"d_cam": d_cam,
				"d_safety": d_safety,
			})

	candidates.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return float(a["d2"]) < float(b["d2"]))
	_pending_loads_count = candidates.size()

	var sync_sq := 950.0 * 950.0
	var loads_done := 0
	for item in candidates:
		var d_cam := float(item["d_cam"])
		var d_safety := float(item["d_safety"])
		var is_sync_hit := (
			(force_sync_near and d_cam <= sync_sq)
			or d_cam <= crit_sq
			or d_safety <= crit_sq
		)
		if not is_sync_hit and loads_done >= _max_loads_per_frame:
			break
		var key: Vector2i = item["key"]
		var meta: Dictionary = item["meta"]
		var chunk := WorldChunk.new()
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
		)
		var tier := 0 if float(item["d2"]) <= near_sq else 1
		chunk.apply_lod(tier, _layer_flags)
		add_child(chunk)
		_loaded_chunks[key] = chunk
		if _overview != null:
			_overview.set_chunk_loaded(key.x, key.y, true)
		if is_sync_hit:
			chunk.set_collisions_enabled(true)
		loads_done += 1
		_pending_loads_count = maxi(0, _pending_loads_count - 1)

	# 3. Refresh LOD tier and stream physics colliders with velocity lookahead
	var col_cands: Array[Dictionary] = []
	for key in _loaded_chunks:
		var ch: WorldChunk = _loaded_chunks[key]
		var d_cam := cam_xz.distance_squared_to(ch.center_xz)
		var d_pred := predict_xz.distance_squared_to(ch.center_xz)
		var d_safety := predict_safety_xz.distance_squared_to(ch.center_xz)
		var d_min := minf(d_cam, d_pred)

		var wanted_tier := 0 if d_min <= near_sq else 1
		if ch.lod_tier != wanted_tier:
			ch.apply_lod(wanted_tier, _layer_flags)

		if not ch.collisions_enabled and d_min <= col_sq:
			var must_sync := (
				(force_sync_near and d_cam <= sync_sq)
				or d_cam <= crit_sq
				or d_safety <= crit_sq
			)
			if must_sync:
				ch.set_collisions_enabled(true)
			else:
				col_cands.append({"ch": ch, "d_pred": d_pred})

	if not col_cands.is_empty():
		col_cands.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return float(a["d_pred"]) < float(b["d_pred"]))
		var built := 0
		for cc in col_cands:
			if built >= _max_collider_builds_per_frame:
				break
			(cc["ch"] as WorldChunk).set_collisions_enabled(true)
			built += 1

	if _overview != null:
		_overview.flush_mask_texture()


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
		var lbl := _label_pool[i]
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


func get_stats() -> Dictionary:
	var near_cnt := 0
	var mid_cnt := 0
	var col_cnt := 0
	var b_cnt := 0
	var p_cnt := 0
	var r_cnt := 0
	var l_cnt := 0
	var j_cnt := 0
	var poi_cnt := 0
	for key in _loaded_chunks:
		var ch: WorldChunk = _loaded_chunks[key]
		if ch.lod_tier == 0:
			near_cnt += 1
		else:
			mid_cnt += 1
		if ch.collisions_enabled:
			col_cnt += 1
		b_cnt += ch.building_count
		p_cnt += ch.part_count
		r_cnt += ch.road_edge_count
		l_cnt += ch.lane_count
		j_cnt += ch.junction_count
		poi_cnt += ch.poi_count

	return {
		"cam_chunk": _last_cam_chunk,
		"near_chunks": near_cnt,
		"mid_chunks": mid_cnt,
		"collision_chunks": col_cnt,
		"total_active_chunks": near_cnt + mid_cnt,
		"pending_queue": _pending_loads_count,
		"loaded_buildings": b_cnt,
		"loaded_parts": p_cnt,
		"loaded_road_edges": r_cnt,
		"loaded_lanes": l_cnt,
		"loaded_junctions": j_cnt,
		"loaded_pois": poi_cnt,
		"totals": world_index.get("totals", {}),
	}

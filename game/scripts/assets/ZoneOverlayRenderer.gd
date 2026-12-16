class_name ZoneOverlayRenderer
extends Node3D

## Renderizador GPU-Instanced configurable por chunk para piezas GLB repetidas
## (MultiMeshInstance3D) y mallas de revestimiento/superficies locales.

var instance_count: int = 0
var multimesh_group_count: int = 0
var surface_mesh_count: int = 0
var placed_items: Array[Dictionary] = []

var visibility_range_m: float = 520.0
var near_only: bool = true
var small_asset_vis_m: float = 125.0
var medium_asset_vis_m: float = 240.0
var large_asset_vis_m: float = 520.0
var landmark_asset_vis_m: float = 2000.0
var surface_overlay_vis_m: float = 550.0
var auto_detail_range_m: float = 260.0
var auto_medium_detail_range_m: float = 185.0
var auto_micro_detail_range_m: float = 110.0
var auto_wall_range_m: float = 900.0
var auto_instance_count: int = 0
var auto_wall_count: int = 0

var _mm_root: Node3D
var _landmark_mm_root: Node3D
var _surf_root: Node3D
var _building_root: Node3D
var _manual_facade_root: Node3D
var _buildings_visible := true
var _auto_mm_root: Node3D
var _auto_surf_root: Node3D
var _collision_root: Node3D
var _hidden_story_groups: Dictionary = {}
var _story_visuals: Dictionary = {}
var _story_colliders: Dictionary = {}
var _collision_specs: Array[Dictionary] = []
var _collisions_enabled := false
var _collision_shapes: Dictionary = {}
var _auto_visible: bool = true
var _last_lod_tier: int = 0
var _detail_scale: float = 1.0
var _facade_catalog: AssetCatalog
var _manual_cells: Array[Dictionary] = []
var _auto_cells: Array[Dictionary] = []
var _stream_elapsed := 0.0
const FACADE_CELL_M := 40.0
const LOAD_MARGIN_M := 12.0
const RELEASE_MARGIN_M := 24.0
const MOUNTS_PER_PASS := 6


func _init() -> void:
	name = "ZoneOverlay"
	_mm_root = Node3D.new()
	_mm_root.name = "InstancedModels"
	add_child(_mm_root)
	_landmark_mm_root = Node3D.new()
	_landmark_mm_root.name = "LandmarkModels"
	add_child(_landmark_mm_root)
	_surf_root = Node3D.new()
	_surf_root.name = "SurfaceOverlays"
	add_child(_surf_root)
	_building_root = Node3D.new()
	_building_root.name = "CustomBuildings"
	add_child(_building_root)
	_manual_facade_root = Node3D.new()
	_manual_facade_root.name = "ManualFacades"
	add_child(_manual_facade_root)
	_auto_mm_root = Node3D.new()
	_auto_mm_root.name = "AutoFacadeModels"
	add_child(_auto_mm_root)
	_auto_surf_root = Node3D.new()
	_auto_surf_root.name = "AutoFacadeWalls"
	add_child(_auto_surf_root)
	_collision_root = Node3D.new()
	_collision_root.name = "ZoneStaticColliders"
	add_child(_collision_root)


func configure(vis_range_m: float, p_near_only: bool) -> void:
	visibility_range_m = maxf(vis_range_m, 100.0)
	near_only = p_near_only


func configure_tiers(tier_cfg: Dictionary, detail_scale: float = 1.0) -> void:
	_detail_scale = clampf(detail_scale, 0.45, 2.0)
	if tier_cfg.has("small"):
		small_asset_vis_m = maxf(60.0, float(tier_cfg["small"]))
	if tier_cfg.has("medium"):
		medium_asset_vis_m = maxf(small_asset_vis_m, float(tier_cfg["medium"]))
	if tier_cfg.has("large"):
		large_asset_vis_m = maxf(medium_asset_vis_m, float(tier_cfg["large"]))
	if tier_cfg.has("landmark"):
		landmark_asset_vis_m = maxf(large_asset_vis_m, float(tier_cfg["landmark"]))
	if tier_cfg.has("surface"):
		surface_overlay_vis_m = maxf(100.0, float(tier_cfg["surface"]))


func clear_overlay() -> void:
	_manual_cells.clear()
	for root_node: Node3D in [_mm_root, _landmark_mm_root, _surf_root, _building_root, _manual_facade_root]:
		for c in root_node.get_children():
			root_node.remove_child(c)
			c.queue_free()
	_clear_colliders()
	_collision_specs.clear()
	_story_visuals.clear()
	instance_count = 0
	multimesh_group_count = 0
	surface_mesh_count = 0
	placed_items.clear()


func clear_auto_facades() -> void:
	_auto_cells.clear()
	for c in _auto_mm_root.get_children():
		_auto_mm_root.remove_child(c)
		c.queue_free()
	for c in _auto_surf_root.get_children():
		_auto_surf_root.remove_child(c)
		c.queue_free()
	auto_instance_count = 0
	auto_wall_count = 0


func has_auto_facades() -> bool:
	return not _auto_cells.is_empty() or _auto_surf_root.get_child_count() > 0


func apply_build_result(
	catalog: AssetCatalog,
	build_res: Dictionary,
	chunk_center_world_xz: Vector2
) -> void:
	clear_overlay()
	var chunk_origin := Vector3(chunk_center_world_xz.x, 0.0, chunk_center_world_xz.y)

	var landmark_models: Dictionary = {}
	var building_models: Dictionary = {}
	var placed_pre_v: Variant = build_res.get("placed_items", [])
	if placed_pre_v is Array:
		for it_pre in (placed_pre_v as Array):
			if it_pre is Dictionary:
				var item_pre: Dictionary = it_pre as Dictionary
				var aid: String = str(item_pre.get("asset_id", ""))
				if not aid.is_empty():
					if bool(item_pre.get("is_building", false)):
						building_models[aid] = true
					if not str(item_pre.get("collision_asset_id", "")).is_empty():
						landmark_models[aid] = true

	var instances_v: Variant = build_res.get("instances", {})
	var instances_by_model: Dictionary = (instances_v as Dictionary) if (instances_v is Dictionary) else {}
	var model_keys: Array = instances_by_model.keys()
	model_keys.sort()

	for mid_v in model_keys:
		var mid: String = str(mid_v)
		var xf_list_v: Variant = instances_by_model[mid]
		if not (xf_list_v is Array):
			continue
		var xf_list: Array = xf_list_v as Array
		if xf_list.is_empty():
			continue
		var mesh: ArrayMesh = catalog.get_model_mesh(mid)
		if mesh == null:
			continue
		var aabb: AABB = catalog.get_model_aabb(mid)
		var cls := _classify_zone_model(mid, aabb, landmark_models.has(mid))
		var is_lm: bool = bool(cls["is_landmark"])
		var target_parent: Node3D = _building_root if building_models.has(mid) else (_landmark_mm_root if is_lm else _mm_root)
		_spawn_partitioned_multimeshes(
			xf_list,
			chunk_origin,
			mesh,
			mid,
			"MM_",
			float(cls["cell_m"]),
			float(cls["vis_m"]),
			bool(cls["cast_shadow"]),
			is_lm,
			target_parent
		)
		instance_count += xf_list.size()

	_facade_catalog = catalog
	var facade_instances: Dictionary = build_res.get("facade_instances", {})
	for mid: String in facade_instances:
		var tier := _facade_model_tier(mid)
		var distance := 115.0 if tier == 0 else (195.0 if tier == 1 else 260.0)
		var parts: Array = facade_instances[mid]
		_stage_detail_cells(_manual_cells, mid, parts, chunk_origin, distance)
		instance_count += parts.size()
	_add_overlay_meshes(build_res.get("overlay_meshes", []), chunk_origin, _surf_root)
	_add_overlay_meshes(build_res.get("facade_meshes", []), chunk_origin, _manual_facade_root)

	var placed_v: Variant = build_res.get("placed_items", [])
	if placed_v is Array:
		for it in (placed_v as Array):
			if it is Dictionary:
				var item: Dictionary = it as Dictionary
				placed_items.append(item)
				var story_group := str(item.get("story_group", ""))
				if not story_group.is_empty():
					_add_story_item(catalog, item, story_group, chunk_origin)
				var collider_id: String = str(item.get("collision_asset_id", ""))
				if collider_id.is_empty() or not catalog.has_model(collider_id):
					continue
				if not _collision_shapes.has(collider_id):
					var collision_mesh: ArrayMesh = catalog.get_model_mesh(collider_id)
					if collision_mesh != null:
						_collision_shapes[collider_id] = collision_mesh.create_trimesh_shape()
				var shape: ConcavePolygonShape3D = _collision_shapes.get(collider_id) as ConcavePolygonShape3D
				if shape == null:
					continue
				var xf: Transform3D = item["transform_world"] as Transform3D
				xf.origin -= chunk_origin
				_collision_specs.append({"shape": shape, "transform": xf, "layer": int(item["collision_layer"]), "placed_item": item})
	_refresh_colliders()
	_apply_lod_visibility()


# Story props do not batch with ordinary furniture, even if an asset ID is reused.
func _add_story_item(catalog: AssetCatalog, item: Dictionary, group: String, origin: Vector3) -> void:
	var mesh := catalog.get_model_mesh(str(item["asset_id"]))
	if mesh == null:
		return
	var node := MeshInstance3D.new()
	node.name = "Story_" + str(item["id"])
	node.mesh = mesh
	var xf: Transform3D = item["transform_world"] as Transform3D
	xf.origin -= origin
	node.transform = xf
	node.visibility_range_end = maxf(landmark_asset_vis_m, visibility_range_m) + 0.5 * mesh.get_aabb().size.length()
	node.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	node.visible = not _hidden_story_groups.has(group)
	_landmark_mm_root.add_child(node)
	if not _story_visuals.has(group):
		_story_visuals[group] = []
	(_story_visuals[group] as Array).append(node)
	instance_count += 1


func apply_story_visibility(hidden: Dictionary) -> void:
	_hidden_story_groups = hidden
	for group: String in _story_visuals:
		for node: MeshInstance3D in _story_visuals[group]:
			node.visible = not hidden.has(group)
	for group: String in _story_colliders:
		for body: StaticBody3D in _story_colliders[group]:
			var original := int(body.get_meta("placed_item")["collision_layer"])
			body.set_deferred("collision_layer", 0 if hidden.has(group) else original)


func _add_overlay_meshes(overlay_meshes: Array, chunk_origin: Vector3, parent_node: Node3D) -> void:
	for idx in range(overlay_meshes.size()):
		var ov_mesh: Mesh = overlay_meshes[idx] as Mesh
		if ov_mesh == null or ov_mesh.get_surface_count() == 0:
			continue
		var mi := MeshInstance3D.new()
		mi.name = "OverlayMesh_%d" % idx
		mi.mesh = ov_mesh
		mi.position = -chunk_origin
		var ov_aabb := ov_mesh.get_aabb()
		var aabb_r: float = clampf(0.5 * ov_aabb.size.length(), 0.0, 360.0)
		var base_vis: float = maxf(surface_overlay_vis_m, auto_wall_range_m) if ov_aabb.size.y > 1.8 else surface_overlay_vis_m
		mi.visibility_range_end = base_vis * _detail_scale + aabb_r
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		mi.set_meta("base_vis_m", base_vis)
		mi.set_meta("aabb_r", aabb_r)
		parent_node.add_child(mi)
		surface_mesh_count += 1



func apply_auto_facade_result(
	catalog: AssetCatalog,
	build_res: Dictionary,
	chunk_center_world_xz: Vector2,
	detail_range_m: float = 260.0,
	wall_range_m: float = 900.0,
	medium_range_m: float = 185.0,
	micro_range_m: float = 110.0
) -> void:
	clear_auto_facades()
	auto_detail_range_m = maxf(60.0, detail_range_m)
	auto_medium_detail_range_m = clampf(medium_range_m, 60.0, auto_detail_range_m)
	auto_micro_detail_range_m = clampf(micro_range_m, 40.0, auto_medium_detail_range_m)
	auto_wall_range_m = maxf(auto_detail_range_m, wall_range_m)
	var chunk_origin := Vector3(chunk_center_world_xz.x, 0.0, chunk_center_world_xz.y)

	_facade_catalog = catalog
	var by_model: Dictionary = build_res.get("instances", {})
	for mid: String in by_model:
		var xfs: Array = by_model[mid]
		_stage_detail_cells(_auto_cells, mid, xfs, chunk_origin, float(_classify_auto_facade_model(mid)["vis_m"]))
		auto_instance_count += xfs.size()

	var overlay_v: Variant = build_res.get("overlay_meshes", [])
	var overlay_meshes: Array = (overlay_v as Array) if (overlay_v is Array) else []
	for idx in range(overlay_meshes.size()):
		var ov_mesh: Mesh = overlay_meshes[idx] as Mesh
		if ov_mesh == null or ov_mesh.get_surface_count() == 0:
			continue
		var mi := MeshInstance3D.new()
		mi.name = "AutoWall_%d" % idx
		mi.mesh = ov_mesh
		mi.position = -chunk_origin
		var aabb_r: float = clampf(0.5 * ov_mesh.get_aabb().size.length(), 0.0, 360.0)
		mi.visibility_range_end = auto_wall_range_m * _detail_scale + aabb_r
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		mi.set_meta("base_vis_m", auto_wall_range_m)
		mi.set_meta("aabb_r", aabb_r)
		_auto_surf_root.add_child(mi)
		auto_wall_count += 1

	_apply_lod_visibility()


func _stage_detail_cells(cells: Array[Dictionary], mid: String, xfs: Array, origin: Vector3, reach: float) -> void:
	var bins: Dictionary = {}
	for xf: Transform3D in xfs:
		var q := xf.origin - origin
		var key := Vector2i(floori(q.x / FACADE_CELL_M), floori(q.z / FACADE_CELL_M))
		if not bins.has(key):
			bins[key] = []
		bins[key].append(Transform3D(xf.basis, q))
	for key: Vector2i in bins:
		var transforms: Array = bins[key]
		var bounds := AABB(transforms[0].origin, Vector3.ZERO)
		for xf: Transform3D in transforms:
			bounds = bounds.expand(xf.origin)
		cells.append({"id": mid, "xfs": transforms, "bounds": bounds.grow(2.0), "reach": reach, "node": null})


func _process(delta: float) -> void:
	if (_manual_cells.is_empty() and _auto_cells.is_empty()) or _facade_catalog == null:
		return
	_stream_elapsed += delta
	if _stream_elapsed < 0.08:
		return
	_stream_elapsed = 0.0
	var camera := get_viewport().get_camera_3d()
	if camera != null:
		update_facade_cells(camera.global_position, camera.get_frustum())


func update_facade_cells(camera_position: Vector3, frustum: Array[Plane] = [], budget: int = MOUNTS_PER_PASS) -> void:
	if _facade_catalog == null:
		return
	var pos := to_local(camera_position)
	var candidates: Array[Dictionary] = []
	_collect_detail_cells(_manual_cells, _manual_facade_root, pos, frustum, candidates)
	_collect_detail_cells(_auto_cells, _auto_mm_root, pos, frustum, candidates)
	candidates.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a["d2"] < b["d2"])
	for i in range(mini(budget, candidates.size())):
		var entry := candidates[i]
		var cell: Dictionary = entry["cell"]
		var mesh := _facade_catalog.get_facade_model_mesh(cell["id"])
		if mesh == null:
			cell["missing"] = true
			continue
		var target: Node3D = entry["root"]
		var xfs: Array = cell["xfs"]
		_spawn_partitioned_multimeshes(xfs, Vector3.ZERO, mesh, cell["id"], ("AutoMM_" if target == _auto_mm_root else "MM_"), 0.0, cell["reach"], false, false, target)
		cell["node"] = target.get_child(target.get_child_count() - 1)


func _collect_detail_cells(cells: Array[Dictionary], target: Node3D, pos: Vector3, frustum: Array[Plane], candidates: Array[Dictionary]) -> void:
	for cell in cells:
		var node: MultiMeshInstance3D = cell["node"]
		if not target.visible or _last_lod_tier > 0:
			_release_detail_cell(cell, node)
			continue
		var bounds: AABB = cell["bounds"]
		var center := bounds.get_center()
		var radius := bounds.size.length() * 0.5
		var reach := float(cell["reach"]) * _detail_scale + radius
		var slack := RELEASE_MARGIN_M if node != null else LOAD_MARGIN_M
		var d2 := pos.distance_squared_to(center)
		var wanted := d2 <= (reach + slack) * (reach + slack)
		if wanted and not frustum.is_empty():
			var world_center := to_global(center)
			for plane in frustum:
				if plane.distance_to(world_center) > radius + slack:
					wanted = false
					break
		if not wanted:
			_release_detail_cell(cell, node)
		elif node == null and not bool(cell.get("missing", false)):
			candidates.append({"cell": cell, "root": target, "d2": d2})


func _release_detail_cell(cell: Dictionary, node: MultiMeshInstance3D) -> void:
	if node == null:
		return
	if node.get_parent() == _manual_facade_root:
		multimesh_group_count -= 1
	node.get_parent().remove_child(node)
	node.queue_free()
	cell["node"] = null


func set_collisions_enabled(enabled: bool) -> void:
	if _collisions_enabled == enabled:
		return
	_collisions_enabled = enabled
	_refresh_colliders()


func _clear_colliders() -> void:
	_story_colliders.clear()
	for child in _collision_root.get_children():
		_collision_root.remove_child(child)
		child.queue_free()


func _refresh_colliders() -> void:
	_clear_colliders()
	if not _collisions_enabled:
		return
	for spec_v in _collision_specs:
		var spec: Dictionary = spec_v as Dictionary
		var body := StaticBody3D.new()
		var group := str(spec["placed_item"].get("story_group", ""))
		body.collision_layer = 0 if _hidden_story_groups.has(group) else int(spec["layer"])
		body.collision_mask = 0
		body.set_meta("placed_item", spec["placed_item"])
		body.transform = spec["transform"] as Transform3D
		var slot := CollisionShape3D.new()
		slot.shape = spec["shape"] as Shape3D
		body.add_child(slot)
		_collision_root.add_child(body)
		if not group.is_empty():
			if not _story_colliders.has(group):
				_story_colliders[group] = []
			(_story_colliders[group] as Array).append(body)


func set_buildings_visible(enabled: bool) -> void:
	if _buildings_visible == enabled:
		return
	_buildings_visible = enabled
	if not enabled:
		for cell in _manual_cells:
			_release_detail_cell(cell, cell["node"])
		for cell in _auto_cells:
			_release_detail_cell(cell, cell["node"])
	_apply_lod_visibility()


func set_auto_facades_visible(enabled: bool) -> void:
	if _auto_visible == enabled:
		return
	_auto_visible = enabled
	if not enabled:
		for cell in _auto_cells:
			_release_detail_cell(cell, cell["node"])
	_apply_lod_visibility()


func set_lod_tier(tier: int) -> void:
	_last_lod_tier = tier
	_apply_lod_visibility()


func set_detail_scale(scale: float) -> void:
	_detail_scale = clampf(scale, 0.45, 2.0)
	_refresh_root_detail_scale(_mm_root)
	_refresh_root_detail_scale(_surf_root)
	_refresh_root_detail_scale(_building_root)
	_refresh_root_detail_scale(_manual_facade_root)
	_refresh_root_detail_scale(_auto_mm_root)
	_refresh_root_detail_scale(_auto_surf_root)


func _refresh_root_detail_scale(root_node: Node3D) -> void:
	if root_node == null:
		return
	for ch in root_node.get_children():
		if ch is GeometryInstance3D:
			var gi := ch as GeometryInstance3D
			if gi.has_meta("base_vis_m") and not bool(gi.get_meta("is_landmark", false)):
				var base_vis: float = float(gi.get_meta("base_vis_m"))
				var aabb_r: float = float(gi.get_meta("aabb_r", 0.0))
				gi.visibility_range_end = base_vis * _detail_scale + aabb_r


func _facade_model_tier(mid: String) -> int:
	for p in ["alfeizar_", "aplique_", "canalon_", "placa_calle_", "numero_portal_", "rejilla_muro_", "macetero_"]:
		if mid.begins_with(p):
			return 0
	for p in ["barandilla_balcon_", "solana_", "contraventanas_", "reja_", "cornisa_"]:
		if mid.begins_with(p):
			return 1
	for p in ["marco_vano_", "vidrio_vano_", "puerta_", "porton_", "toldo_", "rotulo_", "galeria_", "bajo_mod_", "bajo_comercial_"]:
		if mid.begins_with(p):
			return 2
	return -1


func _classify_zone_model(mid: String, aabb: AABB, explicit_landmark: bool) -> Dictionary:
	var aabb_len: float = aabb.size.length()
	if explicit_landmark or aabb_len >= 22.0:
		return {
			"vis_m": maxf(landmark_asset_vis_m, visibility_range_m),
			"cell_m": 0.0,
			"cast_shadow": true,
			"is_landmark": true,
		}
	var f_tier := _facade_model_tier(mid)
	if f_tier >= 0:
		var f_vis: float = 115.0 if f_tier == 0 else (195.0 if f_tier == 1 else 260.0)
		return {
			"vis_m": f_vis,
			"cell_m": 100.0,
			"cast_shadow": false,
			"is_landmark": false,
		}
	if aabb_len >= 5.0 or aabb.size.y >= 4.2:
		return {
			"vis_m": large_asset_vis_m,
			"cell_m": 125.0,
			"cast_shadow": true,
			"is_landmark": false,
		}
	if aabb_len >= 1.5 or aabb.size.y >= 1.4:
		return {
			"vis_m": medium_asset_vis_m,
			"cell_m": 100.0,
			"cast_shadow": true,
			"is_landmark": false,
		}
	return {
		"vis_m": small_asset_vis_m,
		"cell_m": 100.0,
		"cast_shadow": false,
		"is_landmark": false,
	}


func _classify_auto_facade_model(mid: String) -> Dictionary:
	var f_tier := _facade_model_tier(mid)
	if f_tier == 0:
		return {"vis_m": auto_micro_detail_range_m, "cell_m": 100.0}
	if f_tier == 1:
		return {"vis_m": auto_medium_detail_range_m, "cell_m": 100.0}
	return {"vis_m": auto_detail_range_m, "cell_m": 125.0}


func _spawn_partitioned_multimeshes(
	xf_list: Array,
	chunk_origin: Vector3,
	mesh: ArrayMesh,
	mid: String,
	name_prefix: String,
	cell_m: float,
	base_vis_m: float,
	cast_shadow: bool,
	is_landmark: bool,
	target_parent: Node3D
) -> void:
	var buckets: Dictionary = {}
	var bucket_keys: Array[Vector2i] = []
	var split_enabled := (cell_m > 0.0 and xf_list.size() > 4)

	if not split_enabled:
		var single_list: Array[Transform3D] = []
		single_list.resize(xf_list.size())
		for i in range(xf_list.size()):
			var wxf: Transform3D = xf_list[i] as Transform3D
			single_list[i] = Transform3D(wxf.basis, wxf.origin - chunk_origin)
		buckets[Vector2i.ZERO] = single_list
		bucket_keys.append(Vector2i.ZERO)
	else:
		for i in range(xf_list.size()):
			var wxf: Transform3D = xf_list[i] as Transform3D
			var lxf := Transform3D(wxf.basis, wxf.origin - chunk_origin)
			var ck := Vector2i(int(floor(lxf.origin.x / cell_m)), int(floor(lxf.origin.z / cell_m)))
			if not buckets.has(ck):
				buckets[ck] = []
				bucket_keys.append(ck)
			(buckets[ck] as Array).append(lxf)

	var single_bucket := (bucket_keys.size() == 1)
	for ck in bucket_keys:
		var cell_xfs: Array = buckets[ck] as Array
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = mesh
		mm.instance_count = cell_xfs.size()
		for i in range(cell_xfs.size()):
			mm.set_instance_transform(i, cell_xfs[i] as Transform3D)

		var mmi := MultiMeshInstance3D.new()
		mmi.name = (name_prefix + mid) if single_bucket else ("%s%s_c%d_%d" % [name_prefix, mid, ck.x, ck.y])
		mmi.multimesh = mm
		var aabb_r: float = clampf(0.5 * mm.get_aabb().size.length(), 0.0, 360.0)
		mmi.visibility_range_end = (base_vis_m + aabb_r) if is_landmark else (base_vis_m * _detail_scale + aabb_r)
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if cast_shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mmi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		mmi.set_meta("base_vis_m", base_vis_m)
		mmi.set_meta("aabb_r", aabb_r)
		mmi.set_meta("is_landmark", is_landmark)
		target_parent.add_child(mmi)
		if name_prefix == "MM_":
			multimesh_group_count += 1


func _apply_lod_visibility() -> void:
	visible = (_last_lod_tier <= 1)
	_mm_root.visible = (_last_lod_tier == 0) if near_only else (_last_lod_tier <= 1)
	_surf_root.visible = (_last_lod_tier == 0) if near_only else (_last_lod_tier <= 1)
	_landmark_mm_root.visible = (_last_lod_tier <= 1)
	_building_root.visible = _buildings_visible and (_last_lod_tier <= 1)
	_manual_facade_root.visible = _buildings_visible and _surf_root.visible
	_auto_mm_root.visible = _buildings_visible and _auto_visible and (_last_lod_tier == 0)
	_auto_surf_root.visible = _buildings_visible and _auto_visible and (_last_lod_tier <= 1)

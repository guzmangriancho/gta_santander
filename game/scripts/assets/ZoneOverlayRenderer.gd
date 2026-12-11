class_name ZoneOverlayRenderer
extends Node3D

## Renderizador GPU-Instanced configurable por chunk para piezas GLB repetidas
## (MultiMeshInstance3D) y mallas de revestimiento/superficies locales.

var instance_count: int = 0
var multimesh_group_count: int = 0
var surface_mesh_count: int = 0
var placed_items: Array[Dictionary] = []

var visibility_range_m: float = 1500.0
var near_only: bool = true

var _mm_root: Node3D
var _surf_root: Node3D
var _collision_root: Node3D
var _collision_specs: Array[Dictionary] = []
var _collisions_enabled := false
var _collision_shapes: Dictionary = {}


func _init() -> void:
	name = "ZoneOverlay"
	_mm_root = Node3D.new()
	_mm_root.name = "InstancedModels"
	add_child(_mm_root)
	_surf_root = Node3D.new()
	_surf_root.name = "SurfaceOverlays"
	add_child(_surf_root)
	_collision_root = Node3D.new()
	_collision_root.name = "ZoneStaticColliders"
	add_child(_collision_root)


func configure(vis_range_m: float, p_near_only: bool) -> void:
	visibility_range_m = maxf(vis_range_m, 100.0)
	near_only = p_near_only


func clear_overlay() -> void:
	for c in _mm_root.get_children():
		_mm_root.remove_child(c)
		c.queue_free()
	for c in _surf_root.get_children():
		_surf_root.remove_child(c)
		c.queue_free()
	_clear_colliders()
	_collision_specs.clear()
	instance_count = 0
	multimesh_group_count = 0
	surface_mesh_count = 0
	placed_items.clear()


func apply_build_result(
	catalog: AssetCatalog,
	build_res: Dictionary,
	chunk_center_world_xz: Vector2
) -> void:
	clear_overlay()
	var chunk_origin := Vector3(chunk_center_world_xz.x, 0.0, chunk_center_world_xz.y)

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
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = mesh
		mm.instance_count = xf_list.size()
		for i in range(xf_list.size()):
			var wxf: Transform3D = xf_list[i] as Transform3D
			var lxf := Transform3D(wxf.basis, wxf.origin - chunk_origin)
			mm.set_instance_transform(i, lxf)

		var mmi := MultiMeshInstance3D.new()
		mmi.name = "MM_" + mid
		mmi.multimesh = mm
		mmi.visibility_range_end = visibility_range_m
		mmi.gi_mode = GeometryInstance3D.GI_MODE_STATIC
		_mm_root.add_child(mmi)

		multimesh_group_count += 1
		instance_count += xf_list.size()

	var overlay_v: Variant = build_res.get("overlay_meshes", [])
	var overlay_meshes: Array = (overlay_v as Array) if (overlay_v is Array) else []
	for idx in range(overlay_meshes.size()):
		var ov_mesh: Mesh = overlay_meshes[idx] as Mesh
		if ov_mesh == null or ov_mesh.get_surface_count() == 0:
			continue
		var mi := MeshInstance3D.new()
		mi.name = "OverlayMesh_%d" % idx
		mi.mesh = ov_mesh
		mi.position = -chunk_origin
		mi.visibility_range_end = visibility_range_m
		mi.gi_mode = GeometryInstance3D.GI_MODE_STATIC
		_surf_root.add_child(mi)
		surface_mesh_count += 1

	var placed_v: Variant = build_res.get("placed_items", [])
	if placed_v is Array:
		for it in (placed_v as Array):
			if it is Dictionary:
				var item: Dictionary = it as Dictionary
				placed_items.append(item)
				var collider_id := str(item.get("collision_asset_id", ""))
				if collider_id.is_empty() or not catalog.has_model(collider_id):
					continue
				if not _collision_shapes.has(collider_id):
					var collision_mesh := catalog.get_model_mesh(collider_id)
					if collision_mesh != null:
						_collision_shapes[collider_id] = collision_mesh.create_trimesh_shape()
				var shape := _collision_shapes.get(collider_id) as ConcavePolygonShape3D
				if shape == null:
					continue
				var xf: Transform3D = item["transform_world"]
				xf.origin -= chunk_origin
				_collision_specs.append({"shape": shape, "transform": xf, "layer": item["collision_layer"]})
	_refresh_colliders()


func set_collisions_enabled(enabled: bool) -> void:
	if _collisions_enabled == enabled:
		return
	_collisions_enabled = enabled
	_refresh_colliders()


func _clear_colliders() -> void:
	for child in _collision_root.get_children():
		_collision_root.remove_child(child)
		child.queue_free()


func _refresh_colliders() -> void:
	_clear_colliders()
	if not _collisions_enabled:
		return
	for spec in _collision_specs:
		var body := StaticBody3D.new()
		body.collision_layer = spec["layer"]
		body.collision_mask = 0
		body.transform = spec["transform"]
		var slot := CollisionShape3D.new()
		slot.shape = spec["shape"]
		body.add_child(slot)
		_collision_root.add_child(body)


func set_lod_tier(tier: int) -> void:
	visible = (tier <= 1)
	_mm_root.visible = (tier == 0) if near_only else (tier <= 1)

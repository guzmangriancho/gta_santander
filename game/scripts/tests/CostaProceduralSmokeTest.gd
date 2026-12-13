extends SceneTree
## Checks the actual streamed GLBs, physics and shared terrain/foam masks.
const ZONE := "costa_quebrada/costa_procedural"
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func _check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	if not ok:
		failures += 1

func _bodies(wm: WorldManager) -> Dictionary:
	var found := {}
	for chunk: WorldChunk in wm._loaded_chunks.values():
		var colliders := chunk.get_node_or_null("ZoneOverlay/ZoneStaticColliders")
		if colliders == null:
			continue
		for body: StaticBody3D in colliders.get_children():
			var info: Dictionary = body.get_meta("placed_item", {})
			if info.get("zone") != ZONE:
				continue
			var id := str(info.get("id"))
			if found.has(id):
				_check(false, "duplicated collider " + id)
			found[id] = body
	return found

func _run() -> void:
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	var rows: Dictionary = WorldDataLoader.load_json(WorldDataLoader.resolve_repo_path("assets/mapa/zonas/" + ZONE + "/objetos.json"))
	var ids := {}
	for item: Dictionary in rows["items"]:
		ids[item["id"]] = true
	var indexed := 0
	var by_chunk: Dictionary = wm.zone_interpreter._objetos_by_chunk
	for group: Array in by_chunk.values():
		for obj: Dictionary in group:
			if obj.get("_zone") == ZONE:
				indexed += 1
				_check(ids.has(obj.get("id")), "indexed " + str(obj.get("id")))
	_check(indexed == 163 and ids.size() == indexed, "163 unique groups indexed")
	var water := wm._overview._sea_mi.material_override as ShaderMaterial
	var masks := water.get_shader_parameter("coast_page_masks") as Texture2DArray
	_check(masks != null and masks.get_width() == 274 and masks.get_layers() == 161, "644 packed 1 m samples in 161 atlas layers")
	_check(wm._terrain_mat.get_shader_parameter("coast_page_masks") == masks, "detail terrain and water share one mask")
	var mid := wm._overview._overview_mi.mesh.surface_get_material(0) as ShaderMaterial
	_check(mid.get_shader_parameter("coast_page_masks") == masks, "overview also uses the same mask")
	wm._near_radius = 610.0
	wm._mid_radius = 675.0
	wm._unload_radius = 840.0
	var coast := Vector3(-11790,15,-915)
	wm.update_streaming(coast,true)
	await physics_frame
	await physics_frame
	var first := _bodies(wm)
	_check(first.size() >= 10, "west coast has streamed physics")
	var space := wm.get_world_3d().direct_space_state
	var substantial := 0
	for body: StaticBody3D in first.values():
		var shape_node := body.get_child(0) as CollisionShape3D
		var shape := shape_node.shape as ConcavePolygonShape3D
		var faces := shape.get_faces()
		var blocking := false
		for i in range(0,faces.size(),3):
			var p := shape_node.to_global((faces[i]+faces[i+1]+faces[i+2])/3.)
			if p.y < .12:
				continue
			var top := p + Vector3.UP * 4.
			var bottom := p - Vector3.UP * 8.
			var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(top,bottom,1|2|4))
			var terrain := space.intersect_ray(PhysicsRayQueryParameters3D.create(top,bottom,1))
			if hit.get("collider") == body and not terrain.is_empty() and p.y > (terrain.position as Vector3).y + .18:
				blocking = true
				break
		substantial += int(blocking)
	_check(substantial >= 8, "%d exposed physical benches" % substantial)
	wm.reload_asset_zones()
	await physics_frame
	var refreshed := _bodies(wm)
	_check(refreshed.size() == first.size() and refreshed.keys().all(func(k): return first.has(k)), "reload does not duplicate or drop benches")
	wm.update_streaming(Vector3(5000,5,460),true)
	await physics_frame
	await physics_frame
	_check(_bodies(wm).is_empty(), "no rock props on the Somo sand sector")
	wm.update_streaming(Vector3(-1170,8,2640),true)
	await physics_frame
	await physics_frame
	_check(_bodies(wm).is_empty(), "no rock props in the industrial basin")
	wm.update_streaming(coast,true)
	await physics_frame
	await physics_frame
	_check(_bodies(wm).size() == first.size(), "benches stream back on return")
	print("COSTA_PROCEDURAL failures=", failures)
	quit(0 if failures == 0 else 1)

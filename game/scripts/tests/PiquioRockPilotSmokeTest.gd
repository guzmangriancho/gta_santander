extends SceneTree
## Stream the pilot, raycast every model and check reload does not duplicate colliders.
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func _check(ok: bool, what: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", what)

func _rocks(wm: WorldManager) -> Array[StaticBody3D]:
	var bodies: Array[StaticBody3D] = []
	for chunk in wm._loaded_chunks.values():
		var colliders := (chunk as Node3D).get_node_or_null("ZoneOverlay/ZoneStaticColliders")
		if colliders != null:
			for obj in colliders.get_children():
				if str(obj.get_meta("placed_item", {}).get("zone", "")) == "sardinero/rocas_piloto":
					bodies.append(obj as StaticBody3D)
	return bodies

func _run() -> void:
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	var site := Vector3(1469, 5, -1331)
	wm.update_streaming(site, true)
	await physics_frame
	await physics_frame
	var bodies := _rocks(wm)
	_check(bodies.size() == 8, "seven fallen rocks and one cliff collider streamed")
	var space := wm.get_world_3d().direct_space_state
	var wall: StaticBody3D = null
	for body in bodies:
		if str(body.get_meta("placed_item").get("id")) == "roca_piloto_piquio_estratos":
			wall = body
			continue
		var p := body.global_position
		var query := PhysicsRayQueryParameters3D.create(p + Vector3.UP * 4.0, p - Vector3.UP * 2.0, 4)
		var hit := space.intersect_ray(query)
		_check(hit.get("collider") == body and (hit.get("position", p) as Vector3).y > p.y, "ray hits fallen rock %s" % str(p))
	_check(wall != null, "wall collision mesh loaded")
	for q: Vector3 in [Vector3(1455.771,5.062,-1342.027), Vector3(1454.905,8.463,-1334.653),
			Vector3(1456.891,9.559,-1325.555), Vector3(1456.229,6.830,-1315.752)]:
		var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(q + Vector3.UP*.28, q - Vector3.UP*.28, 1|2|4))
		_check(not hit.is_empty() and hit.get("collider") == wall and absf(float(hit["position"].y) - q.y) < .07, "collision matches cliff surface %s" % str(q))
	wm.reload_asset_zones()
	await physics_frame
	_check(_rocks(wm).size() == 8, "zone reload restores eight colliders without duplicates")
	wm.update_streaming(Vector3(-11582, 100, 1139), true)
	await process_frame
	_check(_rocks(wm).is_empty(), "rocks and wall unload when leaving Piquío")
	wm.update_streaming(site, true)
	await physics_frame
	await physics_frame
	_check(_rocks(wm).size() == 8, "rocks and wall stream back into Piquío")
	print("PIQUIO_ROCK_PILOT failures=", failures)
	quit(0 if failures == 0 else 1)

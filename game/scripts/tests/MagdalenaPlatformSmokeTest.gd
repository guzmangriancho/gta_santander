extends SceneTree
## Rays see the actual low geometry, not just an altered material.

func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm.update_streaming(Vector3(2600,10,-965),true)
	await physics_frame
	await physics_frame
	var space := wm.get_world_3d().direct_space_state
	var failures := 0
	for p in [Vector3(2638,5.9902,-965), Vector3(2508,7.6790,-965)]:
		var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(p+Vector3.UP*9,p-Vector3.UP*9,1))
		var same := not hit.is_empty() and absf((hit["position"] as Vector3).y-p.y)<.035
		if not same:
			failures += 1
		print("platform expected ",p," actual ",hit.get("position"))
	print("MAGDALENA_PLATFORM failures=",failures)
	quit(0 if failures==0 else 1)

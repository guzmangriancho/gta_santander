extends SceneTree
func _initialize() -> void: call_deferred("run")
func run() -> void:
	var w := WorldManager.new()
	root.add_child(w)
	w.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	w._near_radius = 650.
	w._mid_radius = 675.
	w._occlusion_enabled = false
	w._auto_facade_radius = 0.
	w.update_streaming(Vector3(-3255,25,-320),true)
	for i in range(12): await physics_frame
	var sites := {"Ignacio Aguilera":[Vector2(-3331.1384,-283.6843),Vector2(-3334.9296,-296.4854)],"La Gloria":[Vector2(-3271.9154,-306.7590),Vector2(-3281.4003,-317.1230)],"Foramontanos":[Vector2(-3225.9358,-324.6734),Vector2(-3229.8503,-336.9976)],"Mateo Escagedo Salmón":[Vector2(-3166.2848,-347.9148),Vector2(-3166.6318,-361.3705)]}
	var failures := 0
	for street in sites:
		for p: Vector2 in sites[street]:
			var ray := PhysicsRayQueryParameters3D.create(Vector3(p.x,60.,p.y),Vector3(p.x,5.,p.y),1|2)
			var hit := root.world_3d.direct_space_state.intersect_ray(ray)
			if hit.is_empty() or not str(hit.collider.name).begins_with("ColRoads"):
				failures += 1
				print("SURFACE FAIL ",street," ",p," ",hit)
			else:
				print("SURFACE ",street," ",p," ",hit.collider.name," y=",snappedf(hit.position.y,.0001))
	print("SURFACE failures=",failures)
	quit(1 if failures else 0)

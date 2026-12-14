extends SceneTree
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ",label)
	failures += int(not ok)

func hit(world: WorldManager, x: float, z: float, mask: int = 3) -> float:
	var q := PhysicsRayQueryParameters3D.create(Vector3(x,16,z),Vector3(x,-12,z),mask)
	var r := world.get_world_3d().direct_space_state.intersect_ray(q)
	return -999. if r.is_empty() else float((r.position as Vector3).y)

func _run() -> void:
	var world := WorldManager.new()
	root.add_child(world)
	world.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	world._near_radius = 725.
	world._mid_radius = 780.
	world._unload_radius = 900.
	var site := Vector3(-6106,7,-1760)
	world.update_streaming(site,true)
	await physics_frame
	await physics_frame
	var route := PackedVector2Array([Vector2(-6124,-1713),Vector2(-6117.429,-1718.6),Vector2(-6115.578,-1721.535),Vector2(-6111.101,-1726.475),Vector2(-6103.296,-1733.379),Vector2(-6105.64,-1778.854),Vector2(-6107.79,-1785.174),Vector2(-6108.70,-1790.05)])
	var heights: Array[float] = []
	for i in range(route.size()-1):
		for j in range(1,ceili(route[i].distance_to(route[i+1])*2.)):
			var p := route[i].lerp(route[i+1],j/(route[i].distance_to(route[i+1])*2.))
			heights.push_back(hit(world,p.x,p.y,2))
	check(heights.size()>150 and heights.min()>6.34 and heights.max()<7.12,"%d uninterrupted half-metre deck raycasts (%.2f to %.2f m)" % [heights.size(),heights.min(),heights.max()])
	var rise := 0.
	for i in range(1,heights.size()):
		rise=maxf(rise,absf(heights[i]-heights[i-1]))
	check(rise < .21,"continuous deck grade, max adjacent rise %.3f m" % rise)
	var south := hit(world,-6124.4,-1712.7)
	var north := hit(world,-6108.8,-1790.5)
	check(south>6.1 and south<7.1 and north>6.3 and north<7.3,"sensible steps between landings and terrain: %.2f / %.2f m" % [south,north])
	check(hit(world,-6104.55,-1758.,1)<-1.,"water remains beneath the central span")
	world.update_streaming(Vector3(0,8,0),true)
	await physics_frame
	check(hit(world,-6104.55,-1758.,2)<-900.,"bridge collision streams out")
	world.update_streaming(site,true)
	await physics_frame
	await physics_frame
	check(hit(world,-6104.55,-1758.,2)>6.45,"bridge collision returns on revisit")
	quit(0 if failures==0 else 1)

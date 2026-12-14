extends SceneTree
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	failures += int(not ok)

func ground(world: WorldManager, x: float, z: float) -> float:
	var query := PhysicsRayQueryParameters3D.create(Vector3(x,35,z),Vector3(x,-15,z),1)
	var hit := world.get_world_3d().direct_space_state.intersect_ray(query)
	return -999. if hit.is_empty() else float((hit.position as Vector3).y)

func _run() -> void:
	var world := WorldManager.new()
	root.add_child(world)
	world.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	world._near_radius = 650.
	world._mid_radius = 720.
	world._unload_radius = 790.
	world.update_streaming(Vector3(2170,7,462),true)
	await physics_frame
	await physics_frame
	var h := ground(world,2120.,445.)
	check(h > 6. and h < 8.,"native dune retained near Punta Rabiosa: %.2f m" % h)
	check(ground(world,2100.,535.)>0.35,"bay-side walkable beach")
	check(ground(world,2110.,370.)<-.2,"water stays outside emergent bank")
	check(is_zero_approx(world._overview._sea_mi.position.y),"sea datum is unchanged")
	check(world._terrain_mat.get_shader_parameter("puntal_sand_enabled")==true,"detail terrain samples sand atlas")
	check(world._overview._overview_mi.get_active_material(0).get_shader_parameter("puntal_sand_enabled")==true,"overview samples same sand atlas")
	var scatter := world.get_node("PuntalDryGrass")
	var n := 0
	for c: MultiMeshInstance3D in scatter.get_children():
		n += c.multimesh.instance_count
	check(scatter.get_child_count()==35 and n==11082,"dune-only vegetation batches: %d" % n)
	var file := FileAccess.open("res://pilot_coastal_materials/puntal-dry-grass.bin",FileAccess.READ)
	file.seek(4)
	var regions := file.get_32()
	var checked := 0
	var valid := true
	for region: int in range(regions):
		var count := file.get_32()
		var raw := file.get_buffer(count*24).to_float32_array()
		for i: int in range(0,count,31):
			var p := Vector3(raw[i*6],raw[i*6+1],raw[i*6+2])
			if p.x > 2490.:
				continue
			var y := ground(world,p.x,p.z)
			valid = valid and absf(y-p.y)<.13
			if absf(y-p.y)>=.13:
				print("native root mismatch: ",p," vs ",y)
			checked+=1
	check(valid and checked>=20,"%d sampled tussock roots follow native collision triangles" % checked)
	world.update_streaming(Vector3(3690.,8.,770.),true)
	await physics_frame
	await physics_frame
	check(ground(world,3690.,775.)>3. and ground(world,3690.,914.)>0.1,"central dune and bay-side beach collision")
	check(ground(world,2120.,445.)<-900.,"western terrain streams out")
	world.update_streaming(Vector3(2170.,7.,462.),true)
	await physics_frame
	await physics_frame
	check(absf(ground(world,2120.,445.)-h)<.03,"same collision after revisiting Punta Rabiosa")
	quit(0 if failures == 0 else 1)

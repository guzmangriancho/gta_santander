extends SceneTree
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ",label)
	failures += int(not ok)

func ground(world: WorldManager, x: float, z: float) -> float:
	var query := PhysicsRayQueryParameters3D.create(Vector3(x,60,z),Vector3(x,-15,z),1)
	var hit := world.get_world_3d().direct_space_state.intersect_ray(query)
	return -999. if hit.is_empty() else float((hit.position as Vector3).y)

func _run() -> void:
	var world := WorldManager.new()
	root.add_child(world)
	world.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	world._near_radius = 715.
	world._mid_radius = 790.
	world._unload_radius = 840.
	var site := Vector3(-6130.,10.,-1850.)
	world.update_streaming(site,true)
	await physics_frame
	await physics_frame
	check(world._loaded_chunks.has(Vector2i(16,16)) and world._loaded_chunks.has(Vector2i(17,16)),"two new northern parcels stream in")
	var top := ground(world,-6150.,-1915.)
	check(top>14. and top<29.,"emergent island hillside: %.2f m" % top)
	var rock := ground(world,-6050.,-2090.)
	check(rock>0. and rock<16.,"northeastern limestone shelf: %.2f m" % rock)
	var sand := ground(world,-6030.,-1746.)
	check(sand>0. and sand<2.1,"east tidal beach where prior terrain was submerged: %.2f m" % sand)
	check(ground(world,-6112.,-1760.)<-.25 and ground(world,-6215.,-1765.)<-.25,"channel stays open at both transverse probes")
	check(ground(world,-6095.,-1825.)>0. and ground(world,-5945.,-1830.)<-.25,"shore and open sea remain distinct")
	check(is_zero_approx(world._overview._sea_mi.position.y),"sea datum is unchanged")
	check(world._terrain_mat.get_shader_parameter("virgen_rock_enabled")==true,"retail terrain material samples both new masks")
	var atlas := world._terrain_mat.get_shader_parameter("virgen_rock") as Texture2D
	var pixels := atlas.get_image()
	var inland := Vector2(-6088.,-2002.)
	var bottom := Vector2(-6059.,-2004.)
	var flank := Vector2(-6060.,-1987.)
	var datum_limit := Vector2(-6044.,-2006.)
	check(mask_green(pixels,inland)>.40 and mask_green(pixels,bottom)>.90,"unnamed pocket receives sand inside both reaches")
	check(mask_green(pixels,flank)<.01 and mask_green(pixels,datum_limit)<.01,"adjacent outcrop and seaward toe are not painted")
	var dry := true
	for i in range(9):
		var p := inland.lerp(bottom,float(i)/8.)
		var h := ground(world,p.x,p.y)
		dry = dry and h>.20 and h<13.
	check(dry,"nine probes follow existing dry collision down the pocket")
	world.update_streaming(Vector3(-200.,8.,80.),true)
	await physics_frame
	check(ground(world,-6150.,-1915.)<-900.,"island collision streams out")
	world.update_streaming(site,true)
	await physics_frame
	await physics_frame
	check(absf(ground(world,-6150.,-1915.)-top)<.03,"same collision after return")
	quit(0 if failures==0 else 1)

func mask_green(img: Image, p: Vector2) -> float:
	var uv := (p - Vector2(-6542.,-2250.)) / 800.
	return img.get_pixelv(Vector2i(uv * Vector2(img.get_size()))).g

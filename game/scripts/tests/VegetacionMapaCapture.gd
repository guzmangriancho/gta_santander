extends SceneTree
## Real in-engine placement, same view with and without the new canopy.
func _initialize() -> void: call_deferred("_run")

func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var site := args[0]
	var views := {
		"llamas":[Vector2i(31,3),Vector2(12.,0.),Vector3(-175.,135.,-170.)],
		"somo":[Vector2i(40,10),Vector2(0.,0.),Vector3(160.,172.,-185.)],
		"pielagos":[Vector2i(11,8),Vector2(0.,0.),Vector3(180.,125.,-180.)],
		"mortera":[Vector2i(8,11),Vector2(51.,25.),Vector3(160.,140.,-180.)],
	}
	var row: Array=views[site]
	var world:=WorldManager.new()
	root.add_child(world)
	world.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	world._near_radius=505.
	world._mid_radius=775.
	world._unload_radius=990.
	world._auto_facade_radius=0.
	world._occlusion_enabled=false
	root.use_occlusion_culling=false
	world._layer_flags["pois"]=false
	root.size=Vector2i(850,640)
	var sun:=DirectionalLight3D.new()
	sun.rotation_degrees=Vector3(-49.,136.,0.)
	sun.light_energy=.83
	sun.shadow_enabled=false
	root.add_child(sun)
	var env:=WorldEnvironment.new()
	env.environment=Environment.new()
	env.environment.background_mode=Environment.BG_COLOR
	env.environment.background_color=Color(.47,.67,.82)
	env.environment.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color=Color(.83,.91,1.)
	env.environment.ambient_light_energy=.70
	root.add_child(env)
	var key: Vector2i=row[0]
	var focus_xz:=Vector2(-14692.,-4060.)+Vector2(key)*500.+Vector2(250.,250.)+Vector2(row[1])
	var focus:=Vector3(focus_xz.x,35.,focus_xz.y)
	world.update_streaming(focus,true)
	var chunk: WorldChunk=world._loaded_chunks[Vector2i(key.x,19-key.y)]
	focus.y=chunk.sample_terrain_y_local(row[1].x,row[1].y)+8.
	assert(chunk._terrain_canopy != null)
	var camera:=Camera3D.new()
	root.add_child(camera)
	camera.position=focus+Vector3(row[2])
	camera.far=3300.
	camera.fov=57.
	camera.look_at(focus)
	camera.make_current()
	var count:=0
	for child: MultiMeshInstance3D in chunk._terrain_canopy.get_children(): count+=child.multimesh.instance_count
	assert(count>0)
	print("CANOPY_TILE ",site," ",count)
	var dir:=OS.get_environment("CAPTURE_DIR")
	var on := args[1] == "canopy"
	for loaded: WorldChunk in world._loaded_chunks.values():
		loaded.update_terrain_canopy({"canopy":on})
	root.msaa_3d=Viewport.MSAA_DISABLED
	for i in range(2):
		await process_frame
		await RenderingServer.frame_post_draw
	var path:=dir.path_join("%s-%s.png" % [site,"canopy" if on else "control"])
	assert(root.get_texture().get_image().save_png(path)==OK)
	print("saved ",path)
	quit()

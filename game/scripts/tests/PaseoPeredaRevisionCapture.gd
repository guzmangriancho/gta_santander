extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/PaseoPeredaRevisionCapture.gd -- pie -305 48
func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var arg := OS.get_cmdline_user_args()
	if arg.size() != 3:
		printerr("Esperaba modo, X y Z después de --")
		quit(2)
		return
	var out_dir := OS.get_environment("CAPTURE_DIR")
	if out_dir.is_empty():
		out_dir = OS.get_user_data_dir().path_join("capturas")
	DirAccess.make_dir_recursive_absolute(out_dir)
	var wm := WorldManager.new()
	var stage := Node3D.new()
	root.add_child(stage)
	stage.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._occlusion_enabled = false
	root.use_occlusion_culling = false
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-56.0, 135.0, 0.0)
	sun.light_energy = 0.84
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 380.0
	stage.add_child(sun)
	var lighting := WorldEnvironment.new()
	var env := Environment.new()
	var sky := Sky.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sun_angle_max = 0.0
	sky_mat.sky_top_color = Color(0.28, 0.52, 0.82)
	sky_mat.sky_horizon_color = Color(0.68, 0.80, 0.90)
	sky.sky_material = sky_mat
	env.sky = sky
	env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.7, 0.76, 0.82)
	env.ambient_light_energy = 0.77
	lighting.environment = env
	stage.add_child(lighting)
	var camera := Camera3D.new()
	camera.far = 240.0
	camera.fov = 93.0
	root.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.make_current()
	var target_x := arg[1].to_float()
	var target_z := arg[2].to_float()
	var look := Vector3(target_x,4.6,target_z)
	wm._mid_radius = 490.
	wm._near_radius = 490.
	wm._auto_facade_radius = 0.
	wm._layer_flags["pois"] = false
	root.size = Vector2i(1100,680)
	camera.position = look + Vector3(-15,22,-14) if arg[0] == "oblicua" else (look + Vector3(-1.6,1.55,3.5) if arg[0]=="pie" else look + Vector3(0,430,0))
	if arg[0] in ["oblicua", "pie"]:
		camera.set_perspective(60.,.1,1200.)
	else:
		camera.set_orthogonal(145.,.1,1200.)
	camera.look_at(look,Vector3.FORWARD if arg[0] == "cenital" else Vector3.UP)
	wm.update_streaming(look,true)
	for i in range(3):
		await process_frame
		await RenderingServer.frame_post_draw
	var path := out_dir.path_join("%s-%s-%s.png" % [arg[0],arg[1],arg[2]])
	var image := root.get_texture().get_image()
	assert(image.save_png(path)==OK)
	print("saved ",path)
	quit()

extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/PavimentoPielagosCapture.gd -- liencres
func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var arg := OS.get_cmdline_user_args()
	if arg.is_empty():
		printerr("Falta el prefijo de captura despues de --")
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
	var mortera := arg[0].contains("mortera")
	var focus := Vector3(-10372,45,15) if not mortera else Vector3(-10112,70,1880)
	camera.far = 3000.0
	wm._mid_radius = 955.0
	wm._near_radius = 945.0
	wm._unload_radius = 1300.0
	wm._layer_flags["pois"] = false
	wm._auto_facade_radius = 0.0
	root.size = Vector2i(730, 645) if not mortera else Vector2i(720, 640)
	sun.shadow_enabled = false
	var mats: Array[ShaderMaterial] = [wm._terrain_mat]
	if wm._overview._overview_mi != null:
		mats.append(wm._overview._overview_mi.mesh.surface_get_material(0) as ShaderMaterial)
	for mat in mats:
		assert(mat.get_shader_parameter("paving_pages_enabled"), "No paging mask available")
	camera.position = focus + Vector3.UP*1480.0
	camera.set_orthogonal(1290.0 if not mortera else 1280.0, .1, 2800)
	camera.look_at(focus, Vector3.FORWARD)
	wm.update_streaming(focus, true)
	await process_frame
	print("loaded ", wm._loaded_chunks.keys())
	var modes: Array[bool] = [false, true]
	if arg.has("new"):
		modes = [true]
	elif arg.has("old"):
		modes = [false]
	for enabled: bool in modes:
		for mat in mats:
			mat.set_shader_parameter("paving_pages_enabled", enabled)
		await process_frame
		await RenderingServer.frame_post_draw
		var img := root.get_texture().get_image()
		var dest := out_dir.path_join(arg[0] + ("-new" if enabled else "-old") + ".png")
		var result := img.save_png(dest)
		print("saved ", dest, ", ", img.get_size(), ", status ", result)
	quit()

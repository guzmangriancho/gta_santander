extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/PeredaGrassCapture.gd -- matalenas matalenas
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
	sun.shadow_enabled = false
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
	root.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.make_current()
	var focus := Vector3(-280, 10, 130)
	var views := [["pereda",Vector3(-298,7.5,142),Vector3(-270,5.4,132)]]
	if arg.has("matalenas"):
		focus=Vector3(1130,30,-2331)
		views=[["ladera",Vector3(1141,31.8,-2358),Vector3(1170,27,-2320)], ["aerea",Vector3(1120,204,-2420),Vector3(1170,18,-2300)]]
	if arg.has("magdalena"):
		focus=Vector3(2320,11,-680)
		views=[["aerea",Vector3(2130,210,-520),Vector3(2380,12,-725)], ["paseo",Vector3(2298,9.1,-660),Vector3(2352,7.6,-707)]]
	if arg.has("vaca"):
		focus=Vector3(-3475,27,650)
		views=[["senda",Vector3(-3460,35.2,629),Vector3(-3440,28.2,680)]]
	camera.far=1600
	camera.fov=65
	wm._mid_radius=500
	wm._near_radius=500
	wm._unload_radius=530
	wm._layer_flags["pois"]=false
	wm._auto_facade_radius=0
	root.size = Vector2i(1100, 675)
	var mats: Array[ShaderMaterial]=[wm._terrain_mat]
	if wm._overview._overview_mi != null:
		mats.append(wm._overview._overview_mi.mesh.surface_get_material(0) as ShaderMaterial)
	for mat in mats:
		assert(mat.get_shader_parameter("pereda_grass_enabled"),"Pereda lawn texture not bound")
	wm.update_streaming(focus, true)
	await process_frame
	for i in range(2):
		await physics_frame
	if arg.has("f1"):
		wm.toggle_layer("buildings")
	for view: Array in views:
		var name := str(view[0])
		camera.position = view[1]
		camera.look_at(view[2])
		for enabled: bool in [false, true]:
			for mat in mats:
				mat.set_shader_parameter("pereda_grass_enabled",enabled)
			await process_frame
			await RenderingServer.frame_post_draw
			var image := root.get_texture().get_image()
			image.save_png(out_dir.path_join(arg[0] + "-" + name + ("-new" if enabled else "-old") + ".png"))
			print("saved ", name, ": ", image.get_width(), "x", image.get_height())
	quit()

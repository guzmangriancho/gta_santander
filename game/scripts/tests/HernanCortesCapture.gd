extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/HernanCortesCapture.gd -- hernan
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
	sun.rotation_degrees = Vector3(-54.0, -51.0, 0.0)
	sun.light_energy = 0.84
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 850.0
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
	env.ambient_light_energy = 0.68
	lighting.environment = env
	stage.add_child(lighting)
	var camera := Camera3D.new()
	camera.far = 900.0
	camera.fov = 74.0
	root.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.make_current()
	var focus := Vector3(25.0, 6.0, -92.5)
	wm._mid_radius = 770.0
	wm._near_radius = 770.0
	wm._unload_radius = 850.0
	wm._layer_flags["pois"] = false
	wm._auto_facade_radius = 160.0
	root.size = Vector2i(1100, 675)
	var views := [
		["sanjose", Vector3(-329, 8.5, -48), Vector3(-312, 9.0, -52)],
		["sautuola", Vector3(-192, 8.2, -65), Vector3(-157, 8.3, -73)],
		["pombo", Vector3(-110, 8.0, -76), Vector3(-66, 8.0, -82)],
		["pancho", Vector3(-14, 8.2, -88), Vector3(24, 8.2, -92)],
		["lope", Vector3(126, 8.2, -104), Vector3(176, 8.2, -110)],
		["gandara", Vector3(226, 8.2, -116), Vector3(275, 8.2, -121)],
		["aerea", Vector3(17.5, 325, -92.5), Vector3(17.5, 6, -92.5)],
		["oeste", Vector3(-323, 7.55, -49.78), Vector3(-275, 9.0, -55.2)],
		["bailen", Vector3(-243.9, 7.12, -59.48), Vector3(-208, 8, -63.9)],
		["medio", Vector3(55, 7.8, -95.9), Vector3(110, 9.5, -102.2)],
		["este", Vector3(356, 8.0, -132.9), Vector3(307, 10.0, -126.3)],
	]
	wm.update_streaming(focus, true)
	await process_frame
	for i in range(2):
		await physics_frame
	if arg.has("f1"):
		wm.toggle_layer("buildings")
	for view: Array in views:
		var name := str(view[0])
		camera.position = view[1]
		if name == "aerea":
			root.size = Vector2i(1470, 330)
			camera.projection = Camera3D.PROJECTION_ORTHOGONAL
			camera.size = 165.0
			camera.look_at(view[2], Vector3.FORWARD)
			sun.shadow_enabled = false
		else:
			root.size = Vector2i(1100, 675)
			camera.projection = Camera3D.PROJECTION_PERSPECTIVE
			camera.look_at(view[2])
			sun.shadow_enabled = false
		await process_frame
		await RenderingServer.frame_post_draw
		var image := root.get_texture().get_image()
		image.save_png(out_dir.path_join(arg[0] + "-" + name + ".png"))
		print("saved ", name, ": ", image.get_width(), "x", image.get_height())
	quit()

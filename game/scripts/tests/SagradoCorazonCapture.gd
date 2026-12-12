extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/SagradoCorazonCapture.gd -- sagrado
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
	env.ambient_light_energy = 0.68
	lighting.environment = env
	stage.add_child(lighting)
	var camera := Camera3D.new()
	camera.far = 240.0
	camera.fov = 74.0
	root.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.make_current()
	var focus := Vector3(-327.0, 13.0, -145.0)
	wm._mid_radius = 300.0
	wm._near_radius = 300.0
	wm._unload_radius = 380.0
	wm._layer_flags["pois"] = false
	wm._auto_facade_radius = 160.0
	root.size = Vector2i(1100, 675)
	var views := [
		["aerea", Vector3(-325, 150, -135), Vector3(-325, 6, -135)],
		["sanjose", Vector3(-362, 15.8, -114), Vector3(-338, 28.5, -142)],
		["rualasal", Vector3(-353, 13.3, -109), Vector3(-338, 26, -140)],
		["detalle", Vector3(-356, 16.2, -147), Vector3(-338.7, 20.1, -138)],
		["flanco", Vector3(-360.2, 15.7, -152.5), Vector3(-336.0, 22.7, -138.4)],
		["flanco2", Vector3(-349.9, 16.6, -156.0), Vector3(-332.0, 21.8, -141.0)],
		["trasera", Vector3(-296, 45, -141), Vector3(-326, 16, -140)],
		["norte", Vector3(-339, 45, -185), Vector3(-339, 16, -145)],
	]
	wm.update_streaming(focus, true)
	await process_frame
	for i in range(2):
		await physics_frame
	for view: Array in views:
		var name := str(view[0])
		camera.position = view[1]
		if name == "aerea":
			root.size = Vector2i(900, 900)
			camera.projection = Camera3D.PROJECTION_ORTHOGONAL
			camera.size = 90.0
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

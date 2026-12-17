extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/CasaPomboCapture.gd -- casa-pombo
func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var arg := OS.get_cmdline_user_args()
	if arg.is_empty():
		printerr("Falta el prefijo de captura después de --")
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
	if arg[0] == "epoca":
		assert(preload("res://scripts/filming/TetuanPeriodTrack.gd").mount(stage) != null)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-51.0, 73.0, 0.0)
	sun.light_energy = 0.7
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
	env.ambient_light_energy = 0.55
	lighting.environment = env
	stage.add_child(lighting)
	var camera := Camera3D.new()
	camera.far = 900.0
	camera.fov = 61.0
	root.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.make_current()
	var focus := Vector3(1160, 30, -560)
	wm._mid_radius = 380.0
	wm._near_radius = 380.0
	wm._unload_radius = 430.0
	wm._layer_flags["pois"] = false
	wm._auto_facade_radius = 120.0
	root.size = Vector2i(1100, 675)
	# Vista aérea alineada con PNOA: norte arriba, 420 m de lado.
	var views := [
		["aerea", Vector3(1148, 470, -575), Vector3(1148, 5, -575)],
		["oeste", Vector3(1004, 34.8, -509.7), Vector3(1015, 34.3, -512.1)],
		["oeste_cerca", Vector3(1008.81, 34.72, -511.35), Vector3(1015, 34.8, -512.1)],
		["este", Vector3(1268.8, 31.15, -590.5), Vector3(1262.8, 31.55, -585.4)],
		["salida", Vector3(1303.4, 31.0, -660.2), Vector3(1298, 30.2, -641.8)],
		["interior", Vector3(1125.4, 33.0, -534.5), Vector3(1145, 32.7, -538.5)],
		["detalle", Vector3(1137.664, 32.754, -537.708), Vector3(1139.8, 31.994, -535.467)],
	]
	if arg.size() > 1:
		views = views.filter(func(v): return v[0] == arg[1])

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
			camera.size = 420.0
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

extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/MupacCapture.gd -- mupac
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
	sun.light_energy = 0.67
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
	env.ambient_light_energy = 0.49
	lighting.environment = env
	stage.add_child(lighting)
	var camera := Camera3D.new()
	camera.far = 920.0
	camera.fov = 74.0
	root.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.make_current()
	var focus := Vector3(400.0, 9.0, -205.0)
	wm._mid_radius = 320.0
	wm._near_radius = 320.0
	wm._unload_radius = 400.0
	wm._layer_flags["pois"] = false
	wm._auto_facade_radius = 160.0
	root.size = Vector2i(1100, 675)
	var views := [
		["aerea", Vector3(400, 170, -205), Vector3(400, 8, -205)],
		["volumen", Vector3(351, 72, -256), Vector3(400, 16, -205)],
		["casimiro", Vector3(359, 10.45, -199), Vector3(388, 17, -204)],
		["acceso", Vector3(370.6, 9.85, -199.5), Vector3(381, 12.15, -202)],
		["casimiro_s", Vector3(365, 8.85, -169), Vector3(405, 17, -212)],
		["juancosa", Vector3(420, 9.0, -161.0), Vector3(393, 14, -184)],
		["canalejas", Vector3(425, 15.2, -253), Vector3(392, 22, -238)],
		["sanvicente", Vector3(439, 17.2, -237), Vector3(421, 20, -205)],
		["estanco", Vector3(366, 12.3, -254), Vector3(405, 12, -200)],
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
			camera.size = 115.0
			camera.look_at(view[2], Vector3.FORWARD)
			sun.shadow_enabled = false
		else:
			root.size = Vector2i(1100, 675)
			camera.projection = Camera3D.PROJECTION_PERSPECTIVE
			camera.look_at(view[2])
			sun.shadow_enabled = true
		await process_frame
		await RenderingServer.frame_post_draw
		var image := root.get_texture().get_image()
		image.save_png(out_dir.path_join(arg[0] + "-" + name + ".png"))
		print("saved ", name, ": ", image.get_width(), "x", image.get_height())
	quit()

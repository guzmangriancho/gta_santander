extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/MurallaCapture.gd -- fundacion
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
	camera.fov = 74.0
	root.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.make_current()
	var focus := Vector3(-419, 5, -23)
	wm._mid_radius = 365.0
	wm._near_radius = 365.0
	wm._unload_radius = 380.0
	wm._layer_flags["pois"] = false
	wm._auto_facade_radius = 160.0
	root.size = Vector2i(1100, 675)
	var views := [
		["aerea", Vector3(-419, 150, -23), Vector3(-419, 5, -23)],
		["sur", Vector3(-417, 7.3, 8), Vector3(-419, 8.6, -30)],
		["norte", Vector3(-419, 7.4, -33), Vector3(-417, 9.2, 8)],
		["oeste", Vector3(-429, 7.1, -24.6), Vector3(-449, 9.2, -22.6)],
		["oeste_arcos", Vector3(-441.5, 6.8, -19), Vector3(-437.5, 7.0, -31)],
		["galeria_derecha", Vector3(-441.2, 7.1, -36.4), Vector3(-439.8, 7.0, -28.0)],
		["galeria", Vector3(-440.4, 6.9, -17.2), Vector3(-438.4, 7.05, 1.3)],
		["este", Vector3(-396, 7.1, -28), Vector3(-377, 9.2, -30)],
		["zoom_este", Vector3(-398, 11.5, -42), Vector3(-384, 11.2, -28)],
		["zoom_este2", Vector3(-397.4, 11.9, -41.2), Vector3(-384.3, 11.1, -28.4)],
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
			root.size = Vector2i(800, 800)
			camera.projection = Camera3D.PROJECTION_ORTHOGONAL
			camera.size = 80.0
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

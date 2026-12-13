extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/BancoEspanaCapture.gd -- correos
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
	var focus := Vector3(-437, 5, 134)
	wm._mid_radius = 365.0
	wm._near_radius = 365.0
	wm._unload_radius = 380.0
	wm._layer_flags["pois"] = false
	wm._auto_facade_radius = 160.0
	root.size = Vector2i(1100, 675)
	var views := [
		["aerea", Vector3(-437, 137, 134), Vector3(-437, 5, 134)],
		["fachada", Vector3(-413.3, 6.6, 129.7), Vector3(-426, 10.5, 132.4)],
		["esquina", Vector3(-413.0, 6.5, 105.3), Vector3(-434, 11.5, 132)],
		["paseo", Vector3(-406, 8.0, 148.3), Vector3(-425, 6.0, 122)],
	]
	if arg.has("paving-control"):
		wm._terrain_mat.set_shader_parameter("centro_paving", false)
		if wm._overview._overview_mi != null:
			var ov := wm._overview._overview_mi.mesh.surface_get_material(0) as ShaderMaterial
			ov.set_shader_parameter("centro_paving", false)
	if arg.has("district"):
		focus = Vector3(-180,15,-12)
		camera.far = 1900
		wm._near_radius = 650.0
		wm._mid_radius = 650.0
		wm._unload_radius = 680.0
		views = [["distrito",Vector3(-180,720,-12),Vector3(-180,0,-12)]]
	wm.update_streaming(focus, true)
	await process_frame
	for i in range(2):
		await physics_frame
	if arg.has("f1"):
		wm.toggle_layer("buildings")
	for view: Array in views:
		var name := str(view[0])
		camera.position = view[1]
		if name in ["aerea","distrito"]:
			root.size = Vector2i(800, 800)
			camera.projection = Camera3D.PROJECTION_ORTHOGONAL
			camera.size = 80.0 if name=="aerea" else 860.0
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

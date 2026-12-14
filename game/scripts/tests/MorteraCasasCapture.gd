extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/MorteraCasasCapture.gd -- sitio normal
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
	var shot := SubViewport.new()
	shot.size = Vector2i(1000, 944)
	shot.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	shot.own_world_3d = true
	root.add_child(shot)
	shot.add_child(stage)
	stage.add_child(wm)
	var world := OS.get_environment("CAPTURE_WORLD")
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world") if world.is_empty() else world)
	wm._occlusion_enabled = false
	shot.use_occlusion_culling = false
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-48.0, -39.0, 0.0) if not arg[0].contains("f1") else Vector3(-47.0, 133.0, 0.0)
	sun.light_energy = 0.72
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 128.0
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
	env.ambient_light_color = Color(0.79, 0.79, 0.77)
	env.ambient_light_energy = 0.54
	lighting.environment = env
	stage.add_child(lighting)
	var camera := Camera3D.new()
	camera.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	camera.far = 680.0
	camera.fov = 70.0
	shot.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.position = Vector3(-10505,150,1951)
	camera.keep_aspect = Camera3D.KEEP_HEIGHT
	camera.set_orthogonal(78.0, 25.0, 650.0)
	camera.look_at(Vector3(-10505,66,1951), Vector3.FORWARD)
	camera.make_current()
	var focus := Vector3(-10505,66,1951)
	wm._auto_facade_radius = 0.0
	wm._mid_radius = 380.0
	wm._near_radius = 270.0
	wm._unload_radius = 440.0
	wm._layer_flags["pois"] = false
	var views := [
		["aerea", Vector3(-10505,150,1951), Vector3(-10505,66,1951)],
		["frente", Vector3(-10491,68.8,1915), Vector3(-10505,69,1952)],
		["lateral", Vector3(-10523,76,1938), Vector3(-10505,68.8,1950)],
	]
	if arg[0].begins_with("1-porche"):
		views.append(["porche", Vector3(-10505.0,68.15,1925.5), Vector3(-10506.6,68.65,1942.0)])

	if arg[0].begins_with("2-"):
		focus = Vector3(-10805,84,1733)
		views = [
			["aerea", Vector3(-10805,155,1733), Vector3(-10805,84,1733)],
			["frente", Vector3(-10782,87.2,1727), Vector3(-10805,85.9,1733)],
			["lateral", Vector3(-10824,83.7,1751), Vector3(-10805,84.8,1733)],
		]

	if arg[0].begins_with("3-"):
		focus = Vector3(-10654,85,1742)
		views = [
			["aerea", Vector3(-10654,220,1742), Vector3(-10654,85,1742)],
			["frente", Vector3(-10653,88.1,1724.8), Vector3(-10674,88.9,1738)],
			["lateral", Vector3(-10649,81.9,1766.4), Vector3(-10665,84.8,1752)],
		]

	if arg[0].begins_with("4-"):
		focus = Vector3(-10428,93,1516)
		views = [
			["aerea", Vector3(-10428,160,1516), Vector3(-10428,93,1516)],
			["frente", Vector3(-10443,95.6,1505), Vector3(-10428,94.8,1516)],
			["lateral", Vector3(-10415,96.2,1506), Vector3(-10428,94.9,1516)],
		]

	if arg[0].begins_with("5-"):
		focus = Vector3(-10520,70,1852)
		views = [
			["aerea", Vector3(-10500,174,1851), Vector3(-10500,70,1851)],
			["frente", Vector3(-10519,72.05,1844), Vector3(-10534,72.4,1852)],
			["lateral", Vector3(-10513,77.8,1867), Vector3(-10530,71.4,1856)],
		]


	shot.render_target_update_mode = SubViewport.UPDATE_DISABLED
	wm.update_streaming(focus, true)
	await process_frame
	for i in range(10):
		wm.update_streaming(focus, false, Vector3.ZERO, Vector2(0.44, -0.90))
		await process_frame
	shot.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	var only := ""
	if arg.size() > 2:
		only = arg[2]
	print("Streamed chunks ",wm._loaded_chunks.size())
	var sea := wm._overview._sea_mi.material_override as ShaderMaterial
	sea.set_shader_parameter("frozen_phase", 2.4)
	if arg[0].contains("f1"):
		wm.toggle_layer("buildings")
	elif only.contains("edificio"):
		sun.rotation_degrees = Vector3(-38.0, 146.0, 0.0)
	for view: Array in views:
		var name := str(view[0])
		if only != "" and not ("," + only + ",").contains("," + name + ","):
			continue
		camera.position = view[1]
		if name == "aerea":
			camera.keep_aspect = Camera3D.KEEP_HEIGHT
			camera.set_orthogonal(171.0 if arg[0].begins_with("3-") else (108.0 if arg[0].begins_with("5-") else 78.0), 25.0, 650.0)
			camera.look_at(view[2], Vector3.FORWARD)
			sun.shadow_enabled = false
		else:
			camera.projection = Camera3D.PROJECTION_PERSPECTIVE
			camera.fov = 68.0
			camera.near = 0.3
			if arg[0].begins_with("3-"):
				camera.far = 270.0
			camera.look_at(view[2])
			sun.shadow_enabled = false
		camera.reset_physics_interpolation()
		for k in range(1):
			await process_frame
			await RenderingServer.frame_post_draw
		var image := shot.get_texture().get_image()
		if name != "aerea":
			image = image.get_region(Rect2i(0, 165, 1000, 615))
		image.save_png(out_dir.path_join(arg[0] + "-" + name + ".png"))
		print("saved ", name, ": ", image.get_width(), "x", image.get_height())
	quit()

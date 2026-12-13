extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/CaboMayorCoastCapture.gd -- cabo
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
	var focus := Vector3(555, 18, -3310)
	camera.far = 4000.0
	camera.fov = 57.0
	wm._mid_radius = 705.0
	wm._near_radius = 660.0
	wm._unload_radius = 1100.0
	wm._layer_flags["pois"] = false
	wm._auto_facade_radius = 0.0
	root.size = Vector2i(1100, 675)
	var views := [
		["top", Vector3(560, 720, -3290), Vector3(560, 0, -3290)],
		["wall", Vector3(620, 29, -3610), Vector3(539, 15, -3320)],
		["water", Vector3(553, 3.5, -3403), Vector3(557, 4.5, -3344)],
		["faro", Vector3(842, 68, -3065), Vector3(876, 41, -3147)],
	]
	var sea := wm._overview._sea_mi.material_override as ShaderMaterial
	sea.set_shader_parameter("frozen_phase", 2.4)
	if arg.has("control"):
		wm._terrain_mat.set_shader_parameter("coast_rollout_enabled", false)
		if wm._overview._overview_mi != null:
			var ov := wm._overview._overview_mi.mesh.surface_get_material(0) as ShaderMaterial
			ov.set_shader_parameter("coast_rollout_enabled", false)
		sea.set_shader_parameter("coast_rollout_enabled", false)
	camera.position = views[0][1]
	wm.update_streaming(focus, true)
	await process_frame
	print("loaded: ", wm._loaded_chunks.keys())
	if arg.has("f1"):
		wm.toggle_layer("buildings")
	for view: Array in views:
		var name := str(view[0])
		if arg.size()>1 and arg[1]!=name:
			continue
		camera.position = view[1]
		if name == "top":
			root.size = Vector2i(1100, 680)
			camera.projection = Camera3D.PROJECTION_ORTHOGONAL
			camera.size = 683.0
			camera.look_at(view[2], Vector3.FORWARD)
			sun.shadow_enabled = false
		else:
			root.size = Vector2i(1100, 675)
			camera.projection = Camera3D.PROJECTION_PERSPECTIVE
			camera.look_at(view[2])
			sun.shadow_enabled = false
		for i in range(3):
			await process_frame
			await RenderingServer.frame_post_draw
		var image := root.get_texture().get_image()
		image.save_png(out_dir.path_join(arg[0] + "-" + name + ".png"))
		print("saved ", name, ": ", image.get_width(), "x", image.get_height())
	quit()

extends SceneTree
## CAPTURE_DIR=/tmp/pereda godot --path game --rendering-method gl_compatibility --script res://scripts/tests/PeredaCompletoCapture.gd

func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var out_dir := OS.get_environment("CAPTURE_DIR")
	if out_dir.is_empty():
		out_dir = OS.get_user_data_dir().path_join("pereda")
	DirAccess.make_dir_recursive_absolute(out_dir)
	var wm := WorldManager.new()
	var stage := Node3D.new()
	var shot := SubViewport.new()
	shot.size = Vector2i(1250, 500)
	shot.render_target_update_mode = SubViewport.UPDATE_DISABLED
	shot.own_world_3d = true
	root.add_child(shot)
	shot.add_child(stage)
	stage.add_child(wm)
	var world := OS.get_environment("CAPTURE_WORLD")
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world") if world.is_empty() else world)
	var overrides := OS.get_environment("PEREDA_PREVIEW_BASE_MAPA")
	if not overrides.is_empty():
		wm._pereda_turf_mat = null
		wm.zone_interpreter.reload_all(wm.world_index, overrides)
	wm._occlusion_enabled = false
	shot.use_occlusion_culling = false
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-47.0, 135.0, 0.0)
	sun.light_energy = 0.74
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 215.0
	stage.add_child(sun)
	var lighting := WorldEnvironment.new()
	var env := Environment.new()
	var sky := Sky.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sun_angle_max = 0.0
	sky_mat.sky_top_color = Color(0.26, 0.49, 0.76)
	sky_mat.sky_horizon_color = Color(0.67, 0.80, 0.9)
	sky.sky_material = sky_mat
	env.sky = sky
	env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.72, 0.77, 0.84)
	env.ambient_light_energy = 0.60
	lighting.environment = env
	stage.add_child(lighting)
	var camera := Camera3D.new()
	camera.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	camera.keep_aspect = Camera3D.KEEP_HEIGHT
	stage.add_child(camera)
	camera.make_current()
	wm._near_radius = 780.0
	wm._mid_radius = 850.0
	wm._unload_radius = 1020.0
	wm._auto_facade_radius = 0.0
	wm._layer_flags["pois"] = false
	var view_c := Vector3(-7,4,22)
	wm.update_streaming(view_c, true)
	for i in range(4): await physics_frame
	var sea := wm._overview._sea_mi.material_override as ShaderMaterial
	sea.set_shader_parameter("frozen_phase", 2.4)
	var views := [
		["aerea", Vector3(-7,510,22), view_c, 320.0],
		["mediana", Vector3(85,14,23), Vector3(113,3,-3), 0.0],
		["paseo_oeste", Vector3(29,5.65,39), Vector3(90,5.0,29), 0.0],
		["paseo_este", Vector3(219,5.7,18.8), Vector3(144,5.25,25), 0.0],
		["rampa", Vector3(-157,5.75,118), Vector3(-101,5.0,68), 0.0],
		["glorieta", Vector3(-107,12,63), Vector3(-85,3.5,26), 0.0],
		["remate", Vector3(338,13,-47), Vector3(363,4.5,-73), 0.0],
	]
	shot.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	var args := OS.get_cmdline_user_args()
	for view: Array in views:
		var name := str(view[0])
		if not args.is_empty() and not name in args[0].split(","):
			continue
		camera.position = view[1]
		if view[3] > 0.0:
			camera.set_orthogonal(view[3], 0.1, 1200.0)
			camera.look_at(view[2], Vector3.FORWARD)
			sun.shadow_enabled = false
		else:
			camera.set_perspective(59., 0.12, 850.0)
			camera.look_at(view[2])
			sun.shadow_enabled = true
		camera.reset_physics_interpolation()
		for i in range(2):
			await process_frame
			await RenderingServer.frame_post_draw
		var img := shot.get_texture().get_image()
		assert(img.save_png(out_dir.path_join(name + ".png")) == OK)
		print("captura: ", name)
	quit()

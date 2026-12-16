extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/LosRaquerosCapture.gd -- sitio normal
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
	shot.size = Vector2i(1320, 570)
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
	camera.far = 12000.0
	camera.fov = 70.0
	shot.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.position = Vector3(235,50,20)
	camera.keep_aspect = Camera3D.KEEP_HEIGHT
	camera.set_orthogonal(17.9, 0.05, 12000.0)
	camera.look_at(Vector3(235,4,20), Vector3.FORWARD)
	camera.make_current()
	var focus := Vector3(235,4,20)
	wm._auto_facade_radius = 0.0
	wm._mid_radius = 650.0
	wm._near_radius = 600.0
	wm._unload_radius = 750.0
	wm._layer_flags["pois"] = false
	var views := [
		["tramo", Vector3(232, 110, 18), Vector3(232, 4, 18)],
		["oeste", Vector3(188, 5.65, 19.5), Vector3(208, 4.85, 19)],
		["este", Vector3(279, 5.65, 13.7), Vector3(259, 4.64, 14.7)],
		["aerea", Vector3(235,50,20), Vector3(235,4,20)],
		["paseo", Vector3(227,5.65,17.8), Vector3(234,4.55,22.35)],
		["muelle", Vector3(240.7,5.55,19.5), Vector3(235,4.54,22.05)],
		["agua", Vector3(228.6,5.75,30.0), Vector3(234.6,4.35,22.3)],
		["bancos", Vector3(235.,6.30,16.5), Vector3(214.0,5.0,10.9)],
		["planta", Vector3(235.0,65.0,12.0), Vector3(235.0,3.9,12.0)],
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
	for view: Array in views:
		var name := str(view[0])
		if only != "" and not ("," + only + ",").contains("," + name + ","):
			continue
		camera.position = view[1]
		if name in ["aerea", "planta", "tramo"]:
			camera.keep_aspect = Camera3D.KEEP_HEIGHT
			var shot_height := {"aerea": 17.9, "planta": 33.4, "tramo": 66.0}
			camera.set_orthogonal(shot_height[name], 0.05, 12000.0)
			camera.look_at(view[2], Vector3.FORWARD)
			sun.shadow_enabled = false
		else:
			camera.projection = Camera3D.PROJECTION_PERSPECTIVE
			camera.fov = 68.0
			camera.near = 0.3
			camera.look_at(view[2])
			sun.shadow_enabled = not arg[0].contains("f1") and name not in ["oeste", "este"]
		camera.reset_physics_interpolation()
		for k in range(1):
			await process_frame
			await RenderingServer.frame_post_draw
		var image := shot.get_texture().get_image()
		image.save_png(out_dir.path_join(arg[0] + "-" + name + ".png"))
		print("saved ", name, ": ", image.get_width(), "x", image.get_height())
	if arg.has("story_pair"):
		camera.position = Vector3(228.0,5.62,18.9)
		camera.projection = Camera3D.PROJECTION_PERSPECTIVE
		camera.fov = 64.0
		camera.near = .3
		camera.look_at(Vector3(236.,4.5,22.5))
		camera.reset_physics_interpolation()
		sun.shadow_enabled = true
		for present: bool in [false,true]:
			wm.set_story_group_visible("raqueros_bronces",present)
			for i in range(2):
				await process_frame
				await RenderingServer.frame_post_draw
			var state := "actualidad" if present else "sin-bronces"
			var err := shot.get_texture().get_image().save_png(out_dir.path_join(arg[0]+"-"+state+".png"))
			print("story pair ",state," result=",err)
	quit()

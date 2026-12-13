extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/SomoDetalleCapture.gd -- somo-detalle draft top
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
	sun.light_specular = 0.0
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
	var options := {
		"somo-detalle": [Vector2(5320,420), Vector3(5215,32,275), Vector3(5400,4,490), 1450.0],
		"roca": [Vector2(-11790,-915), Vector3(-11790,14,-1140), Vector3(-11786,7,-953), 730.0],
		"playa": [Vector2(5000,460), Vector3(5090,18,230), Vector3(5110,5,535), 850.0],
		"puerto": [Vector2(-1170,2640), Vector3(-1150,27,2425), Vector3(-1150,3,2660), 620.0],
		"cerrias": [Vector2(-10932,-885), Vector3(-10970,16,-1110), Vector3(-10932,7,-885), 740.0],
		"mouro": [Vector2(3685,-1182), Vector3(3685,30,-1450), Vector3(3685,8,-1182), 360.0],
		"ria": [Vector2(-14300,1880), Vector3(-14450,51,1770), Vector3(-14160,5,2170), 950.0],
	}
	assert(arg.size()>=3 and options.has(arg[0]))
	var data: Array = options[arg[0]]
	var xy: Vector2 = data[0]
	var focus := Vector3(xy.x,11,xy.y)
	camera.far = 3500.0
	camera.fov = 54.0
	wm._mid_radius = 1020.0
	wm._near_radius = 820.0
	wm._unload_radius = 1300.0
	wm._layer_flags["pois"] = false
	wm._auto_facade_radius = 0.0
	sun.shadow_enabled = false
	root.size = Vector2i(600,600) if arg[2]=="top" else Vector2i(900,540)
	var sea := wm._overview._sea_mi.material_override as ShaderMaterial
	sea.set_shader_parameter("frozen_phase",2.4)
	camera.position = focus+Vector3.UP*800.0
	camera.set_orthogonal(data[3],.1,1800.0)
	camera.look_at(focus,Vector3.FORWARD)
	wm.update_streaming(focus,true)
	await process_frame
	if arg[2] != "top":
		camera.position = data[1]
		camera.set_perspective(54.0,.1,3500.0)
		camera.look_at(data[2])
		for i in range(3):
			await process_frame
			await RenderingServer.frame_post_draw
	var output := out_dir.path_join("%s-%s-%s.png" % [arg[0],arg[1],arg[2]])
	var im := root.get_texture().get_image()
	im.save_png(output)
	print("saved ",output)
	quit()

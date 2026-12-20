extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/NativeParkTurfCapture.gd -- prueba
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
	var isolated := arg.has("isolated")
	var wm := WorldManager.new()
	var stage := Node3D.new()
	root.add_child(stage)
	var wd := WorldDataLoader.resolve_repo_path("data/processed/world")
	var ped_material: ShaderMaterial
	if isolated:
		wm.free()
		ped_material = ShaderMaterial.new()
		ped_material.shader = preload("res://shaders/physical_pedestrian.gdshader")
		var grass := OverviewTerrain._load_pereda_grass()
		assert(grass != null)
		ped_material.set_shader_parameter("turf",grass)
		ped_material.set_shader_parameter("turf_enabled",true)
		var chunk := "c_33_13" if (arg.has("hotel") or arg.has("camello")) else "c_34_13"
		var data := wd.path_join("chunks").path_join(chunk)
		var sidecar: Dictionary = WorldDataLoader.load_json(data.path_join("pedestrian_zones.json"))
		var xz: Array = sidecar["chunk_center_world_xz"]
		var part := MeshInstance3D.new();stage.add_child(part)
		part.position = Vector3(float(xz[0]),0,float(xz[1]))
		part.mesh = WorldDataLoader.load_pedestrian_mesh(data.path_join("pedestrian_mesh.bin"),ped_material)
		part.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	else:
		stage.add_child(wm)
		wm.initialize(wd)
		wm._occlusion_enabled = false
		ped_material = wm._ped_mat
	root.use_occlusion_culling = false
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-56.0, 135.0, 0.0)
	sun.light_energy = 0.84
	sun.shadow_enabled = false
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
	root.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.make_current()
	var focus := Vector3(2380,13,-711)
	var views := [["campa",Vector3(2494,14,-735),Vector3(2510,7.5,-710)],
		["aerea",Vector3(2465,56,-772),Vector3(2510,7.5,-710)]]
	if arg.has("camello"):
		focus=Vector3(2050,14,-732)
		views=[["camello",Vector3(2124,116,-733),Vector3(1988,16,-809)]]
	if arg.has("hotel"):
		focus=Vector3(1848,31,-591)
		views=[["hotel",Vector3(1841,36,-566),Vector3(1850,32,-588)]]
	camera.far=1600
	camera.fov=61
	root.size = Vector2i(780,490) if isolated else Vector2i(960,590)
	if not isolated:
		wm._mid_radius=330
		wm._near_radius=300
		wm._unload_radius=475
		wm._layer_flags["pois"]=false
		wm._auto_facade_radius=0
		assert(wm._terrain_mat.get_shader_parameter("pereda_grass_enabled"),"Terrain grass missing")
		wm.update_streaming(focus, true)
		await process_frame
		for i in range(2): await physics_frame
	assert(ped_material.get_shader_parameter("turf_enabled"),"GTAP grass missing")
	print("NATIVE_TURF renderer=", RenderingServer.get_current_rendering_method(), " isolated=", isolated)
	for view: Array in views:
		var name := str(view[0])
		camera.position = view[1]
		camera.look_at(view[2])
		for enabled: bool in [false, true]:
			ped_material.set_shader_parameter("turf_enabled",enabled)
			await process_frame
			await RenderingServer.frame_post_draw
			await process_frame
			await RenderingServer.frame_post_draw
			var image := root.get_texture().get_image()
			var path := out_dir.path_join(arg[0] + "-" + name + ("-new" if enabled else "-old") + ".png")
			var err := image.save_png(path)
			if err != OK:
				printerr("No se pudo guardar la captura: ", path, " (", error_string(err), ")")
				quit(1)
				return
			print("saved ", name, ": ", image.get_width(), "x", image.get_height())
	quit()

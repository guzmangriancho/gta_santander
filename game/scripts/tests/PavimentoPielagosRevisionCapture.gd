extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/PavimentoPielagosRevisionCapture.gd -- liencres new top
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
	assert(arg.size()>=3)
	var mortera := arg[0] == "mortera"
	var focus := Vector3(-10372,45,15) if not mortera else Vector3(-10112,70,1880)
	var position: Vector3
	var look: Vector3
	wm._mid_radius = 955.
	wm._near_radius = 945.
	wm._unload_radius = 1550.
	wm._layer_flags["pois"] = false
	wm._auto_facade_radius = 0.
	sun.shadow_enabled = false
	root.size = Vector2i(730,645) if not mortera else Vector2i(720,640)
	if arg[2] == "top" and arg[0] in ["santander", "bezanilla", "radio", "somo", "sardinero"]:
		var locations := {
			"santander": Vector2(-1420,-190), "radio": Vector2(-720,-1170),
			"bezanilla": Vector2(-6155,1410), "somo": Vector2(4430,1820),
			"sardinero": Vector2(1450,-1050),
		}
		var center: Vector2 = locations[arg[0]]
		focus = Vector3(center.x,65.,center.y)
		root.size = Vector2i(800,640)
	if arg[2] == "top":
		position = focus + Vector3.UP * 1475.
		look = focus
		camera.set_orthogonal(640. if root.size.x == 800 else (1290. if not mortera else 1280.), .1, 2800.)
	else:
		root.size = Vector2i(1040,640)
		# Identical cameras at a given position, with streaming driven separately
		# for near and unloaded overview comparison. No hidden material toggles.
		if arg[2] == "street":
			position = Vector3(-10368,71,132)
			look = Vector3(-10392,70,119)
		else:
			var distant := arg[2] == "far" or arg[2] == "mid"
			position = Vector3(-10538,83,1840)
			look = Vector3(-10496,69.5,1814.0)
			if distant:
				position = Vector3(-11615,630,2160) if arg[2] == "mid" else Vector3(-13020,1250,2380)
				focus = position
				wm._mid_radius = 1850.
				wm._near_radius = 900.
				wm._unload_radius = 2200.
				# A long lens lets this test inspect the real streaming distance.
				# Frame the square, not the nearby object under the camera.
				wm._asset_lod_near_only = true
			else:
				focus = look
		camera.set_perspective(4.3 if arg[2] == "mid" else (1.9 if arg[2] == "far" else 46.), .1, 4500.)
	camera.position = position
	camera.look_at(look,Vector3.FORWARD if arg[2] == "top" else Vector3.UP)
	var plaza_chunk := Vector2i(8, 8)
	if arg[2] == "mid":
		# Load the plaza at ground level before retreating to the middle tier.
		wm.update_streaming(look,true)
	wm.update_streaming(focus,true)
	if arg[2] == "far":
		assert(not wm._loaded_chunks.has(plaza_chunk))
	elif arg[2] == "mid":
		assert(wm._loaded_chunks.has(plaza_chunk))
		assert(wm._loaded_chunks[plaza_chunk].lod_tier == 1)
	for i in range(3):
		await process_frame
		await RenderingServer.frame_post_draw
	var path := out_dir.path_join("%s-%s-%s.png" % [arg[0],arg[1],arg[2]])
	var image := root.get_texture().get_image()
	assert(image.save_png(path)==OK)
	print("saved ",path)
	quit()

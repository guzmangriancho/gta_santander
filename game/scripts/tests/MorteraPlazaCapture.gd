extends SceneTree

## Run from repo root after importing assets, e.g.:
## godot --path game --script res://scripts/tests/MorteraPlazaCapture.gd -- prueba
## Set CAPTURE_DIR to choose the output directory.
func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var arg := OS.get_cmdline_user_args()
	if arg.is_empty():
		printerr("Falta el prefijo de captura después de --")
		quit(2)
		return
	var out_dir := OS.get_environment("CAPTURE_DIR")
	if out_dir.is_empty():
		out_dir = OS.get_user_data_dir().path_join("capturas_materiales")
	DirAccess.make_dir_recursive_absolute(out_dir)
	var wm := WorldManager.new()
	var stage := Node3D.new()
	root.add_child(stage)
	stage.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius = 850.0
	wm._mid_radius = 1250.0
	wm._unload_radius = 1450.0
	wm._auto_facade_radius = 600.0
	wm._occlusion_enabled = false
	root.use_occlusion_culling = false
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-54.0, -57.0, 0.0)
	sun.light_energy = 0.92
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 100.0
	stage.add_child(sun)
	var lighting := WorldEnvironment.new()
	var env := Environment.new()
	var sky := Sky.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.28, 0.52, 0.82)
	sky_mat.sky_horizon_color = Color(0.68, 0.80, 0.90)
	sky.sky_material = sky_mat
	env.sky = sky
	env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.7, 0.76, 0.82)
	env.ambient_light_energy = 0.58
	lighting.environment = env
	stage.add_child(lighting)
	var camera := Camera3D.new()
	camera.far = 275.0
	camera.fov = 64.0
	root.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.make_current()
	var focus := Vector3(-10462, 69, 1780)
	wm._mid_radius = 420.0
	wm._near_radius = 420.0
	wm._layer_flags["pois"] = false
	wm._auto_facade_radius = 0.0
	root.size = Vector2i(1120, 800)
	var views := [
		["aerea", Vector3(-10462, 218, 1775), Vector3(-10462, 65, 1775)],
		["iglesia", Vector3(-10479.0, 71.05, 1815.27), Vector3(-10449.0, 72.25, 1798.8)],
		["bulevar", Vector3(-10510.6, 71.05, 1826.3), Vector3(-10489.3, 71.35, 1813.2)],
		["costura", Vector3(-10499.5, 70.6, 1807.6), Vector3(-10495.5, 69.7, 1805.7)],
		["cruce", Vector3(-10500.5, 70.3, 1812.5), Vector3(-10494.0, 69.9, 1805.5)],
	]
	wm.update_streaming(focus, true)
	await process_frame
	for i in range(2):
		await physics_frame
	var ch: WorldChunk = wm._loaded_chunks.get(Vector2i(8, 8))
	if ch == null:
		printerr("No MorteraPlaza chunk: ", wm._loaded_chunks.keys())
		quit(1)
		return
	for view: Array in views:
		camera.position = view[1]
		var name := str(view[0])
		if name != "aerea" and arg.has("solo-aerea"):
			continue
		if name == "aerea":
			# Real ortho uses the same north-up 210 x 150 m extent. Native buildings only.
			root.size = Vector2i(1120, 800)
			camera.projection = Camera3D.PROJECTION_ORTHOGONAL
			camera.size = 150.0
			camera.look_at(view[2], Vector3.FORWARD)
			sun.shadow_enabled = false
		else:
			root.size = Vector2i(1100, 675)
			camera.projection = Camera3D.PROJECTION_PERSPECTIVE
			camera.look_at(view[2])
			sun.shadow_enabled = false
			if name == "iglesia":
				sun.rotation_degrees = Vector3(-51.0, 121.0, 0.0)
			else:
				sun.rotation_degrees = Vector3(-54.0, -57.0, 0.0)
		await process_frame
		await RenderingServer.frame_post_draw
		var result := root.get_texture().get_image().save_png(out_dir.path_join(arg[0] + "-" + name + ".png"))
		print("saved ", name, ": ", result)
		if result != OK:
			quit(1)
			return
	quit()

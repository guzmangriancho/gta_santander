extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/HotelRealCapture.gd -- sitio normal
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
	sun.rotation_degrees = Vector3(-52.0, 325.0, 0.0)
	sun.light_energy = 1.16
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 118.0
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
	env.ambient_light_energy = 0.68
	lighting.environment = env
	stage.add_child(lighting)
	var camera := Camera3D.new()
	camera.far = 12000.0
	camera.fov = 70.0
	root.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.make_current()
	var focus := Vector3(1536,66,-420)
	wm._auto_facade_radius = 0.0
	wm._mid_radius = 1150.0
	wm._near_radius = 750.0
	wm._unload_radius = 1290.0
	wm._layer_flags["pois"] = false
	root.size = Vector2i(1072, 1072)
	var views := [
		["calentamiento", Vector3(1492,65,-421), Vector3(1533,73,-422)],
		["aerea", Vector3(1544,310,-402), Vector3(1544,58,-402)],
		["exterior", Vector3(1481,66.6,-454), Vector3(1529,73,-415)],
		["terraza", Vector3(1564.0,70.3,-357), Vector3(1533,73.8,-414)],
		["bahia", Vector3(1860,30,28), Vector3(1532,70,-419)],
	]
	wm.update_streaming(focus, true)
	await process_frame
	for i in range(115 if not arg[0].contains("f1") else 0):
		wm.update_streaming(focus, false, Vector3.ZERO, Vector2(0.92, -0.39))
		await process_frame
	print("Streamed chunks ",wm._loaded_chunks.size())
	var ch: WorldChunk = wm._loaded_chunks.get(Vector2i(32, 12))
	if ch == null:
		printerr("Falta c_32_12")
		quit(1)
		return
	ch.rebuild_auto_facades(wm.auto_facade_system, wm.asset_catalog, {}, wm.get_layer_flags())
	print("Hotel Real auto facades built: ", ch.has_auto_facades())
	if arg[0].contains("f1"):
		wm.toggle_layer("buildings")
	for view: Array in views:
		var name := str(view[0])
		camera.position = view[1]
		if name == "aerea":
			root.size = Vector2i(1072, 1072)
			camera.keep_aspect = Camera3D.KEEP_HEIGHT
			camera.set_orthogonal(224.0, 0.05, 12000.0)
			camera.look_at(view[2], Vector3.FORWARD)
			sun.shadow_enabled = false
		else:
			root.size = Vector2i(1100, 675)
			camera.projection = Camera3D.PROJECTION_PERSPECTIVE
			camera.fov = 10.0 if name == "bahia" else 61.0
			camera.near = 8.0 if name == "bahia" else 0.45
			camera.look_at(view[2])
			sun.shadow_enabled = false
		for k in range(6):
			await process_frame
			await RenderingServer.frame_post_draw
		var image := root.get_texture().get_image()
		image.save_png(out_dir.path_join(arg[0] + "-" + name + ".png"))
		print("saved ", name, ": ", image.get_width(), "x", image.get_height())
	quit()

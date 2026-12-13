extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/AlamedaCapture.gd -- alameda normal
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
	camera.far = 1350.0
	camera.fov = 70.0
	root.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.make_current()
	var focus := Vector3(-1690,25,245)
	wm._mid_radius = 570.0
	wm._near_radius = 570.0
	wm._unload_radius = 650.0
	wm._layer_flags["pois"] = false
	wm._auto_facade_radius = 160.0
	root.size = Vector2i(1100, 675)
	var views := [
		["aerea", Vector3(-1680,780,245), Vector3(-1680,25,245)],
		["numancia", Vector3(-1430,18.9,164.0), Vector3(-1480,21.0,181.7)],
		["central", Vector3(-1622,24.0,233.0), Vector3(-1570,22.1,212.8)],
		["oeste", Vector3(-1867.9,31.3,322.5), Vector3(-1827,30.4,305.7)],
		["cuatro", Vector3(-1989,35.6,365), Vector3(-1944,34.6,350)],
	]
	wm.update_streaming(focus, true)
	await process_frame
	for i in range(12):
		await physics_frame
	if arg.has("base"):
		for active_chunk: WorldChunk in wm._loaded_chunks.values():
			var overlay: ZoneOverlayRenderer = active_chunk.get_node_or_null("ZoneOverlay")
			if overlay == null: continue
			for n: Node3D in overlay._building_root.get_children():
				if str(n.name).begins_with("MM_alameda_"): n.visible = false
	var ch: WorldChunk = wm._loaded_chunks.get(Vector2i(26, 11))
	if ch == null:
		printerr("Falta c_26_11")
		quit(1)
		return
	ch.rebuild_auto_facades(wm.auto_facade_system, wm.asset_catalog, {}, wm.get_layer_flags())
	var front_chunk: WorldChunk = wm._loaded_chunks.get(Vector2i(25, 11))
	if front_chunk != null:
		front_chunk.rebuild_auto_facades(wm.auto_facade_system, wm.asset_catalog, {}, wm.get_layer_flags())
	print("Alameda auto facades built: ", ch.has_auto_facades())
	if arg.has("f1"):
		wm.toggle_layer("buildings")
	for view: Array in views:
		var name := str(view[0])
		camera.position = view[1]
		if name == "aerea":
			root.size = Vector2i(1480, 740)
			camera.projection = Camera3D.PROJECTION_ORTHOGONAL
			camera.size = 370.0
			camera.keep_aspect = Camera3D.KEEP_HEIGHT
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

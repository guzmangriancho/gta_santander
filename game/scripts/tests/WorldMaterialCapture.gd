extends SceneTree

## Run from repo root after importing assets, e.g.:
## godot --path game --script res://scripts/tests/WorldMaterialCapture.gd -- prueba centro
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
	sun.rotation_degrees = Vector3(-48.0, -35.0, 0.0)
	sun.light_energy = 1.3
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 260.0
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
	env.ambient_light_energy = 0.55
	lighting.environment = env
	stage.add_child(lighting)
	var camera := Camera3D.new()
	camera.fov = 62.0
	camera.far = 3500.0
	if arg.has("centro"):
		camera.far = 260.0
		root.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.make_current()
	var focus := Vector3(2016, 8, -824)
	var views := [
		["aerea", Vector3(1920, 225, -915), Vector3(2016, 7, -824)],
		["paseo-sur", Vector3(1982.9, 8.67, -894.2), Vector3(2003.5, 7.0, -850.8)],
		["paseo-norte", Vector3(2043.04, 9.25, -769.7), Vector3(2018.7, 7.25, -815.4)],
		["borde", Vector3(2003.2, 10.55, -849.1), Vector3(2008.6, 7.0, -839.4)],
	]
	if arg.size() >= 2 and arg[1] == "centro":
		focus = Vector3(-27.7, 6.15, -158.1)
		# Densidad del centro: conserva los cuatro chunks contiguos al cruce.
		wm._mid_radius = 570.0
		wm._near_radius = 570.0
		sun.shadow_enabled = false
		wm._layer_flags["pois"] = false
		views = [
			["centro-aerea", Vector3(14, 155, -98), Vector3(-39, 12, -175)],
			["centro-calle", Vector3(-24, 8.8, -158), Vector3(-53, 14, -166)],
			["centro-segunda-calle", Vector3(-35, 9.8, -150), Vector3(-10, 17, -155)],
			["centro-cubierta-cerca", Vector3(-35, 46, -152), Vector3(-16, 28, -166)],
			["centro-cubierta-teja", Vector3(-41, 36, -163), Vector3(-30, 24.4, -179)],
		]
	var first_view: Array = views[0]
	if arg.size() >= 3:
		for view: Array in views:
			if str(view[0]) == arg[2]:
				first_view = view
	camera.position = first_view[1]
	camera.look_at(first_view[2])
	wm.update_streaming(focus, true)
	print("loaded=", wm._loaded_chunks.keys())
	# The first pass loads all close chunks and their normal overlays.
	var ids := wm.zone_interpreter.get_manual_facade_ids()
	for key: Vector2i in wm._loaded_chunks:
		var chunk: WorldChunk = wm._loaded_chunks[key]
		if arg.size() >= 2 and arg[1] == "centro" and key == Vector2i(29, 12):
			chunk.rebuild_auto_facades(wm.auto_facade_system, wm.asset_catalog, ids, wm._layer_flags, wm._detail_scale)
			var overlay := chunk.get_node_or_null("ZoneOverlay") as ZoneOverlayRenderer
			if overlay != null:
				overlay.update_facade_cells(focus, [], 200)
	await process_frame
	for view: Array in views:
		if arg.size() >= 3 and str(view[0]) != arg[2]:
			continue
		camera.position = view[1]
		camera.look_at(view[2])
		await process_frame
		await RenderingServer.frame_post_draw
		var result := root.get_texture().get_image().save_png(out_dir.path_join(arg[0] + "-" + str(view[0]) + ".png"))
		print("saved ", view[0], ": ", result)
	quit()

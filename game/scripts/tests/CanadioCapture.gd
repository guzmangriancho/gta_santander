extends SceneTree

## Run from repo root after importing assets, e.g.:
## godot --path game --script res://scripts/tests/CanadioCapture.gd -- prueba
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
	camera.far = 185.0
	camera.fov = 62.0
	root.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.make_current()
	var focus := Vector3(-52.5, 8.0, -146.5)
	wm._mid_radius = 248.0
	wm._near_radius = 248.0
	wm._layer_flags["pois"] = false
	wm._auto_facade_radius = 0.0
	root.size = Vector2i(800, 800)
	var views := [
		["aerea", Vector3(-52.5, 145.0, -146.5), Vector3(-52.5, 6.0, -146.5)],
		["desde-el-este", Vector3(-26.2, 8.02, -147.9), Vector3(-68.5, 8.45, -160.7)],
		["desde-la-iglesia", Vector3(-70.2, 11.1, -163.45), Vector3(-41.0, 7.9, -152.1)],
		["escalinata", Vector3(-64.5, 9.8, -150.5), Vector3(-59.0, 8.9, -165.8)],
	]
	if arg.has("noche"):
		views.append(["noche", Vector3(-42.5, 8.0, -141.1), Vector3(-64.0, 8.35, -157.6)])
	wm.update_streaming(focus, true)
	await process_frame
	for i in range(2):
		await physics_frame
	var ch: WorldChunk = wm._loaded_chunks[Vector2i(29, 12)]
	for view: Array in views:
		camera.position = view[1]
		var name := str(view[0])
		if name != "aerea" and arg.has("solo-aerea"):
			continue
		if name == "aerea":
			# Real ortho uses the same north-up 89 m square. Native buildings only.
			root.size = Vector2i(800, 800)
			camera.projection = Camera3D.PROJECTION_ORTHOGONAL
			camera.size = 89.0
			camera.look_at(view[2], Vector3.FORWARD)
			sun.shadow_enabled = false
		else:
			if name == "desde-el-este" and not arg.has("sin-fachadas"):
				ch.rebuild_auto_facades(wm.auto_facade_system, wm.asset_catalog, wm.zone_interpreter.get_manual_facade_ids(), wm._layer_flags)
				var overlay := ch.get_node("ZoneOverlay") as ZoneOverlayRenderer
				for i in range(7):
					overlay.update_facade_cells(focus, [], 80)
			root.size = Vector2i(1100, 675)
			camera.projection = Camera3D.PROJECTION_PERSPECTIVE
			camera.look_at(view[2])
			sun.shadow_enabled = false
		if name == "noche":
			sun.light_color = Color(0.56, 0.69, 1.0)
			sun.light_energy = 0.12
			sky_mat.sky_top_color = Color(0.025, 0.040, 0.13)
			sky_mat.sky_horizon_color = Color(0.16, 0.20, 0.34)
			env.ambient_light_color = Color(0.51, 0.65, 0.92)
			env.ambient_light_energy = 0.27
			# Capture-only night light, keyed to the in-game lamp instances.
			for item: Dictionary in ch.get_placed_zone_items():
				var id := str(item.get("id", ""))
				if not id.begins_with("canadio_farola_"):
					continue
				var lamp := OmniLight3D.new()
				var is_double := id.begins_with("canadio_farola_arboles_")
				lamp.position = item.pos + Vector3(0, 3.45 if is_double else 4.2, 0)
				lamp.light_energy = 1.7 if is_double else 2.4
				lamp.light_color = Color(1.0, 0.73, 0.43)
				lamp.omni_range = 10.5 if is_double else 14.0
				stage.add_child(lamp)
		await process_frame
		await RenderingServer.frame_post_draw
		var result := root.get_texture().get_image().save_png(out_dir.path_join(arg[0] + "-" + name + ".png"))
		print("saved ", name, ": ", result)
		if result != OK:
			quit(1)
			return
	quit()

extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/MatalenasPlayaCapture.gd -- sitio normal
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
	shot.size = Vector2i(960, 960)
	shot.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	shot.own_world_3d = true
	root.add_child(shot)
	shot.add_child(stage)
	stage.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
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
	camera.position = Vector3(1058,370,-2568)
	camera.keep_aspect = Camera3D.KEEP_HEIGHT
	camera.set_orthogonal(80.0, 0.05, 12000.0)
	camera.look_at(Vector3(1058,8,-2568), Vector3.FORWARD)
	camera.make_current()
	var focus := Vector3(1058,8,-2568)
	wm._auto_facade_radius = 0.0
	wm._mid_radius = 850.0
	wm._near_radius = 610.0
	wm._unload_radius = 950.0
	wm._layer_flags["pois"] = false
	var views := [
		["aerea", Vector3(1058,370,-2568), Vector3(1058,8,-2568)],
		["bajada", Vector3(1067.4,33.4,-2549.0), Vector3(1077,29,-2557)],
		["concha", Vector3(1068,8.5,-2606), Vector3(1063,9,-2590)],
		["ladera", Vector3(1035,25,-2590), Vector3(1066,18,-2571)],
		["cala", Vector3(1119,370,-2680), Vector3(1119,8,-2680)],
		["f1-calle", Vector3(1024,25,-2618), Vector3(1090,9,-2575)],
	]
	wm.update_streaming(focus, true)
	await process_frame
	for i in range(16):
		wm.update_streaming(focus, false, Vector3.ZERO, Vector2(0.44, -0.90))
		await process_frame
	print("Streamed chunks ",wm._loaded_chunks.size())
	var ch: WorldChunk = wm._loaded_chunks.get(Vector2i(31, 17))
	if ch == null:
		printerr("Falta c_31_17")
		quit(1)
		return
	for key in [Vector2i(31,17),Vector2i(31,16),Vector2i(32,17),Vector2i(32,16)]:
		if wm._loaded_chunks.has(key):
			var surrounding:WorldChunk=wm._loaded_chunks[key]
			surrounding.rebuild_auto_facades(wm.auto_facade_system, wm.asset_catalog, {}, wm.get_layer_flags())
	print("MatalenasPlaya auto facades built: ", ch.has_auto_facades())
	if arg[0].contains("f1"):
		wm.toggle_layer("buildings")
	for view: Array in views:
		var name := str(view[0])
		if name == "f1-calle" and not arg[0].contains("f1"):
			continue
		camera.position = view[1]
		if name == "aerea" or name == "cala":
			camera.keep_aspect = Camera3D.KEEP_HEIGHT
			camera.set_orthogonal(80.0 if name == "aerea" else 320.0, 0.05, 12000.0)
			camera.look_at(view[2], Vector3.FORWARD)
			sun.shadow_enabled = false
		else:
			camera.projection = Camera3D.PROJECTION_PERSPECTIVE
			camera.fov = 68.0
			camera.near = 0.3
			camera.look_at(view[2])
			sun.shadow_enabled = not arg[0].contains("f1")
		camera.reset_physics_interpolation()
		for k in range(6):
			await process_frame
			await RenderingServer.frame_post_draw
		var image := shot.get_texture().get_image()
		if name != "aerea" and name != "cala":
			image = image.get_region(Rect2i(0, 185, 960, 590))
		image.save_png(out_dir.path_join(arg[0] + "-" + name + ".png"))
		print("saved ", name, ": ", image.get_width(), "x", image.get_height())
	quit()

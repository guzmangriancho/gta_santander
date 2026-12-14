extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/ReinaVictoria127Capture.gd -- sitio normal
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
	shot.size = Vector2i(1000, 944)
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
	camera.far = 680.0
	camera.fov = 70.0
	shot.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.position = Vector3(1866,360,-1010)
	camera.keep_aspect = Camera3D.KEEP_HEIGHT
	camera.set_orthogonal(224.0, 75.0, 650.0)
	camera.look_at(Vector3(1866,12,-1010), Vector3.FORWARD)
	camera.make_current()
	var focus := Vector3(1866,12,-1010)
	wm._auto_facade_radius = 0.0
	wm._mid_radius = 380.0
	wm._near_radius = 270.0
	wm._unload_radius = 440.0
	wm._layer_flags["pois"] = false
	var views := [
		["aerea", Vector3(1866,360,-1010), Vector3(1866,12,-1010)],
		["tus_129", Vector3(1830.9,17.58,-982.35), Vector3(1827.49,17.28,-974.31)],
		["tus_22", Vector3(1834.1,17.62,-978.8), Vector3(1836.4,17.28,-986.4)],
		["parada", Vector3(1830,17.4,-982.3), Vector3(1840.3,17.2,-990.6)],
		["paseo", Vector3(1859,17.2,-989.15), Vector3(1841,16.55,-993)],
		["volumen", Vector3(1808,56,-984), Vector3(1843,23,-951)],
		["edificio", Vector3(1843,18.35,-983), Vector3(1842.2,26.25,-952.6)],
		["pareja", Vector3(1823,21,-1005.3), Vector3(1824,25,-950)],
		["pareja_alta", Vector3(1823,50,-1013), Vector3(1822,25,-954)],
	]

	if arg[0].begins_with("tus-extension"):
		views.clear()
		var path := WorldDataLoader.resolve_repo_path("assets/mapa/zonas/sardinero/marquesinas_tus/objetos.json")
		var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path))
		for d: Dictionary in data.items:
			if int(d.stop_num) not in [66,130]: continue
			var rad := deg_to_rad(float(d.rot_deg))
			var q := Vector3(d.pos_xz[0],d.y_offset,d.pos_xz[1])
			var forward := Vector3(sin(rad),0,cos(rad))
			var along := Vector3(cos(rad),0,-sin(rad))
			views.append([str(int(d.stop_num)),q+forward*7.4+along*1.15+Vector3.UP*1.75,q+Vector3.UP*1.44,q])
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
	elif only.contains("edificio") or only.contains("pareja"):
		sun.rotation_degrees = Vector3(-38.0, 146.0, 0.0)
	for view: Array in views:
		var name := str(view[0])
		if only != "" and not ("," + only + ",").contains("," + name + ","):
			continue
		if view.size()==4:
			wm.update_streaming(view[3], true)
			for _i in range(4): await process_frame
			var front: Vector3=(view[1]-view[3]).normalized()
			sun.rotation_degrees = Vector3(-46.0,rad_to_deg(atan2(front.x,front.z))-20.0,0)
		camera.position = view[1]
		if name == "aerea":
			camera.keep_aspect = Camera3D.KEEP_HEIGHT
			camera.set_orthogonal(224.0, 75.0, 650.0)
			camera.look_at(view[2], Vector3.FORWARD)
			sun.shadow_enabled = false
		else:
			camera.projection = Camera3D.PROJECTION_PERSPECTIVE
			camera.fov = 68.0
			camera.near = 0.3
			camera.look_at(view[2])
			sun.shadow_enabled = false
		camera.reset_physics_interpolation()
		for k in range(1):
			await process_frame
			await RenderingServer.frame_post_draw
		var image := shot.get_texture().get_image()
		if name != "aerea":
			image = image.get_region(Rect2i(0, 165, 1000, 615))
		image.save_png(out_dir.path_join(arg[0] + "-" + name + ".png"))
		print("saved ", name, ": ", image.get_width(), "x", image.get_height())
	quit()

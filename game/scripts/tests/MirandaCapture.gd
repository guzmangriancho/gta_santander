extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/MirandaCapture.gd -- sitio aerea,frontal,plaza,contexto,detalle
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
	shot.size = Vector2i(1152, 576)
	shot.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	shot.own_world_3d = true
	root.add_child(shot)
	shot.add_child(stage)
	stage.add_child(wm)
	var world := OS.get_environment("CAPTURE_WORLD")
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world") if world.is_empty() else world)
	var override_zones := OS.get_environment("CAPTURE_MAPA")
	if not override_zones.is_empty():
		wm.reload_asset_zones(override_zones)
	wm._occlusion_enabled = false
	shot.use_occlusion_culling = false
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-40.0, 121.0, 0.0) if not arg[0].contains("f1") else Vector3(-47.0, 133.0, 0.0)
	sun.light_energy = 0.79
	sun.shadow_enabled = false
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
	env.ambient_light_color = Color(0.83, 0.83, 0.80)
	env.ambient_light_energy = 0.61
	lighting.environment = env
	stage.add_child(lighting)
	var camera := Camera3D.new()
	camera.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	camera.far = 480.0
	camera.fov = 70.0
	shot.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.position = Vector3(1125.6,150,-466.8)
	camera.keep_aspect = Camera3D.KEEP_HEIGHT
	camera.set_orthogonal(36.0, 1.0, 300.0)
	camera.look_at(Vector3(1125.6,55,-466.8), Vector3.FORWARD)
	camera.make_current()
	var focus := Vector3(1126,55.1,-467.5)
	wm._auto_facade_radius = 130.0
	wm._mid_radius = 420.0
	wm._near_radius = 310.0
	wm._unload_radius = 475.0
	wm._layer_flags["pois"] = false
	var views := [
		["aerea", Vector3(1125.6,150,-466.8), Vector3(1125.6,55,-466.8)],
		["frontal",Vector3(1127.0,57.8,-446.3),Vector3(1126.1,58.0,-459.4)],
		["plaza",Vector3(1134.6,58.1,-450.0),Vector3(1126.3,57.8,-464.2)],
		["contexto",Vector3(1141,65,-449),Vector3(1126,58,-466)],
		["detalle",Vector3(1127.15,57.0,-451.2),Vector3(1126.0,58.3,-460.1)],
		["trasera",Vector3(1115.5,62.1,-483.8),Vector3(1125,58.0,-466.8)],
	]
	shot.render_target_update_mode = SubViewport.UPDATE_DISABLED
	wm.update_streaming(focus, true)
	await process_frame
	for i in range(10):
		wm.update_streaming(focus, false, Vector3.ZERO, Vector2(0.44, -0.90))
		await process_frame
	shot.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	var only := ""
	if arg.size() > 1:
		only = arg[1]
	var active := wm.zone_interpreter.active_zones.has("centro/mercado_miranda")
	print("MIRANDA overlay active: ",active," / alternate map: ",not override_zones.is_empty())
	if (arg[0].begins_with("antes") and active) or (not arg[0].begins_with("antes") and not active):
		printerr("Estado de la zona MIRANDA incompatible con esta captura")
		quit(3)
		return
	print("Streamed chunks ",wm._loaded_chunks.size())
	var sea := wm._overview._sea_mi.material_override as ShaderMaterial
	sea.set_shader_parameter("frozen_phase", 2.4)
	if arg[0].contains("f1"):
		wm.toggle_layer("buildings")
	for view: Array in views:
		var name := str(view[0])
		if only != "" and not ("," + only + ",").contains("," + name + ","):
			continue
		camera.position = view[1]
		if name == "aerea":
			camera.keep_aspect = Camera3D.KEEP_HEIGHT
			camera.set_orthogonal(36.0, 1.0, 300.0)
			camera.look_at(view[2], Vector3.FORWARD)
			sun.shadow_enabled = false
		else:
			camera.set_perspective(61.0, 0.3, 480.0)
			camera.look_at(view[2])
			sun.shadow_enabled = false
		camera.reset_physics_interpolation()
		await process_frame
		await RenderingServer.frame_post_draw
		var image := shot.get_texture().get_image()
		image.save_png(out_dir.path_join(arg[0] + "-" + name + ".png"))
		print("saved ", name, ": ", image.get_width(), "x", image.get_height())
	quit()

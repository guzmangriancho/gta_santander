extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --script res://scripts/tests/GruaDePiedraCapture.gd -- santander normal postal
const DAYLIGHT := preload("res://scripts/world/SantanderDaylight.gd")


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
	var postcard := arg.size() > 2 and arg[2] == "postal"
	shot.size = Vector2i(1600, 900) if postcard else Vector2i(960, 960)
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
	if postcard:
		sun.rotation_degrees = DAYLIGHT.SUN_ROTATION
		sun.light_energy = DAYLIGHT.SUN_ENERGY
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 320.0 if postcard else 128.0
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
	lighting.environment = DAYLIGHT.make_environment() if postcard else env
	stage.add_child(lighting)
	var camera := Camera3D.new()
	camera.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	camera.far = 12000.0
	camera.fov = 70.0
	shot.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.position = Vector3(-152,200,142)
	camera.keep_aspect = Camera3D.KEEP_HEIGHT
	camera.set_orthogonal(90.0, 0.05, 12000.0)
	camera.look_at(Vector3(-152,3,142), Vector3.FORWARD)
	camera.make_current()
	var focus := Vector3(-152,3,142)
	wm._auto_facade_radius = 0.0
	wm._mid_radius = 850.0
	wm._near_radius = 610.0
	wm._unload_radius = 90.0
	wm._layer_flags["pois"] = false
	var views := [
		["postal", Vector3(-164,10.6,116), Vector3(1360,235,5600)],
		["aerea", Vector3(-152,200,142), Vector3(-152,3,142)],
		["paseo", Vector3(-180,6.3,111), Vector3(-152,9.2,140)],
		["muelle", Vector3(-132,6.0,111), Vector3(-151,9.4,138)],
		["agua", Vector3(-145,4.5,182), Vector3(-152,8,141)],
	]
	shot.render_target_update_mode = SubViewport.UPDATE_DISABLED
	wm.update_streaming(focus, true)
	await process_frame
	for i in range(10):
		wm.update_streaming(focus, false, Vector3.ZERO, Vector2(0.44, -0.90))
		await process_frame
	shot.render_target_update_mode = SubViewport.UPDATE_DISABLED if postcard else SubViewport.UPDATE_ALWAYS
	var only := ""
	if arg.size() > 2:
		only = arg[2]
	print("Streamed chunks ",wm._loaded_chunks.size())
	var sea := wm._overview._sea_mi.material_override as ShaderMaterial
	sea.set_shader_parameter("frozen_phase", 2.4)
	if arg[0].contains("f1"):
		wm.toggle_layer("buildings")
	for view: Array in views:
		var name := str(view[0])
		if name == "postal" and not postcard:
			continue
		if only != "" and not ("," + only + ",").contains("," + name + ","):
			continue
		camera.position = view[1]
		if name == "aerea":
			camera.keep_aspect = Camera3D.KEEP_HEIGHT
			camera.set_orthogonal(90.0, 0.05, 12000.0)
			camera.look_at(view[2], Vector3.FORWARD)
			sun.shadow_enabled = false
		else:
			camera.projection = Camera3D.PROJECTION_PERSPECTIVE
			camera.fov = 55.0 if name == "postal" else 68.0
			camera.near = 0.3
			camera.look_at(view[2])
			sun.shadow_enabled = not arg[0].contains("f1")
		camera.reset_physics_interpolation()
		if postcard:
			shot.render_target_update_mode = SubViewport.UPDATE_ONCE
		await process_frame
		await process_frame
		var image := shot.get_texture().get_image()
		if not name in ["aerea", "postal"]:
			image = image.get_region(Rect2i(0, 185, 960, 590))
		image.save_png(out_dir.path_join(arg[0] + "-" + name + ".png"))
		print("saved ", name, ": ", image.get_width(), "x", image.get_height())
	quit()

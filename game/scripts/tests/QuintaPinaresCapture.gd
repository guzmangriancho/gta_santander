extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/QuintaPinaresCapture.gd -- sitio normal
func _initialize() -> void:
	call_deferred("_run")

func villa(x:float,y:float,z:float) -> Vector3:
	return Vector3(1560+.897*x-.442*z,y,-961+.442*x+.897*z)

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
	sun.rotation_degrees = Vector3(-47.0, 133.0, 0.0)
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
	var focus := Vector3(1565,16,-971)
	wm._auto_facade_radius = 0.0
	wm._mid_radius = 1150.0
	wm._near_radius = 750.0
	wm._unload_radius = 1290.0
	wm._layer_flags["pois"] = false
	root.size = Vector2i(960, 960)
	var views := [
		["calentamiento", villa(6,17.7,-34), villa(0,21.7,-5)],
		["aerea", Vector3(1565,242,-970), Vector3(1565,16,-970)],
		["exterior", villa(6,17.7,-34), villa(0,21.7,-5)],
		["terraza", villa(-21,20.6,16), villa(-1,23.7,-.5)],
		["verja", villa(-8,13,-53), villa(-3,17,-22)],
	]
	wm.update_streaming(focus, true)
	await process_frame
	for i in range(115 if not arg[0].contains("f1") else 0):
		wm.update_streaming(focus, false, Vector3.ZERO, Vector2(0.92, -0.39))
		await process_frame
	print("Streamed chunks ",wm._loaded_chunks.size())
	var ch: WorldChunk = wm._loaded_chunks.get(Vector2i(32, 13))
	if ch == null:
		printerr("Falta c_32_13")
		quit(1)
		return
	ch.rebuild_auto_facades(wm.auto_facade_system, wm.asset_catalog, {}, wm.get_layer_flags())
	print("Quinta de los Pinares auto facades built: ", ch.has_auto_facades())
	if arg[0].contains("f1"):
		wm.toggle_layer("buildings")
	for view: Array in views:
		var name := str(view[0])
		camera.position = view[1]
		if name == "aerea":
			root.size = Vector2i(960, 960)
			camera.keep_aspect = Camera3D.KEEP_HEIGHT
			camera.set_orthogonal(150.0, 0.05, 12000.0)
			camera.look_at(view[2], Vector3.FORWARD)
			sun.shadow_enabled = false
		else:
			root.size = Vector2i(1100, 675)
			camera.projection = Camera3D.PROJECTION_PERSPECTIVE
			camera.fov = 53.0 if name != "terraza" else 66.0
			camera.near = 0.3
			camera.look_at(view[2])
			sun.shadow_enabled = false
		for k in range(6):
			await process_frame
			await RenderingServer.frame_post_draw
		var image := root.get_texture().get_image()
		image.save_png(out_dir.path_join(arg[0] + "-" + name + ".png"))
		print("saved ", name, ": ", image.get_width(), "x", image.get_height())
	quit()

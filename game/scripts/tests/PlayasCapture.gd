extends SceneTree
## CAPTURE_DIR=/downloads godot --path game --rendering-method gl_compatibility --script res://scripts/tests/CerriasCapture.gd -- cerrias top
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
	sun.rotation_degrees = Vector3(-56.0, 135.0, 0.0)
	sun.light_energy = 0.84
	sun.light_specular = 0.0
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 380.0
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
	env.ambient_light_color = Color(0.7, 0.76, 0.82)
	env.ambient_light_energy = 0.77
	lighting.environment = env
	stage.add_child(lighting)
	var camera := Camera3D.new()
	camera.far = 240.0
	camera.fov = 93.0
	root.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.make_current()
	var profiles := {
		"valdearenas": [Vector2(-13742,1790),1800.0,Vector3(-13946,5.7,1682),Vector3(-13639,9.,1502),Vector3(-13610,5.8,1442),Vector3(-13946,4.8,1682)],
		"canallave": [Vector2(-12967,860),950.0,Vector3(-13209,2.25,1026),Vector3(-12961,3.5,979),Vector3(-12857,4.87,861),Vector3(-13209,2.4,1026)],
		"virgen": [Vector2(-6142,-1850),800.0,Vector3(-6060,8,-1650),Vector3(-6180,10,-1920),Vector3(-6265,13,-1680),Vector3(-6130,9,-2020)],
		"puntal": [Vector2(4108,870),2300.0,Vector3(3610,4,790),Vector3(4210,4,950),Vector3(4330,7,820),Vector3(3960,4,1000)],
	}
	if not profiles.has(arg[0]):
		quit(2)
		return
	var p: Array = profiles[arg[0]]
	var focus := Vector3(p[0].x, 12, p[0].y)
	camera.far = 4200.0
	camera.fov = 58.0
	wm._mid_radius = maxf(700.0,float(p[1])*.63)
	wm._near_radius = wm._mid_radius - 15.0
	wm._unload_radius = wm._mid_radius + 100.0
	wm._layer_flags["pois"] = false
	wm._auto_facade_radius = 0.0
	root.size = Vector2i(700, 700)
	var views := [
		["top", focus + Vector3.UP*800.0, focus],
		["west", p[2], p[3]],
		["east", p[4], p[5]],
	]
	var sea := wm._overview._sea_mi.material_override as ShaderMaterial
	sea.set_shader_parameter("frozen_phase", 2.4)
	camera.position = views[0][1]
	camera.set_orthogonal(float(p[1]), 0.1, 1900.0)
	camera.look_at(focus, Vector3.FORWARD)
	wm.update_streaming(focus, true)
	await process_frame
	print("loaded: ", wm._loaded_chunks.keys())
	if arg.has("f1"):
		wm.toggle_layer("buildings")
	for view: Array in views:
		var name := str(view[0])
		if arg.size()>1 and arg[1]!=name:
			continue
		camera.position = view[1]
		if name == "top":
			root.size = Vector2i(700, 700)
			camera.set_orthogonal(float(p[1]), 0.1, 1900.0)
			camera.look_at(view[2], Vector3.FORWARD)
			sun.shadow_enabled = false
		else:
			root.size = Vector2i(700, 700)
			camera.set_perspective(58.0, .1, 4200.0)
			camera.look_at(view[2])
			sun.shadow_enabled = false
		await process_frame
		await RenderingServer.frame_post_draw
		var image := root.get_texture().get_image()
		image.save_png(out_dir.path_join(arg[0] + "-" + name + ".png"))
		print("saved ", name, ": ", image.get_width(), "x", image.get_height())
	quit()

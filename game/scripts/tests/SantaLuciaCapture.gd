extends SceneTree

## Run from repo root after importing assets, e.g.:
## godot --path game --script res://scripts/tests/SantaLuciaCapture.gd -- prueba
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
	sun.rotation_degrees = Vector3(-50.0, 146.0, 0.0)
	sun.light_energy = 1.3
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 260.0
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
	env.ambient_light_energy = 0.55
	lighting.environment = env
	stage.add_child(lighting)
	var camera := Camera3D.new()
	camera.far = 185.0
	camera.fov = 77.0
	root.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.make_current()
	var focus := Vector3(-89, 8, -137)
	wm._mid_radius = 248.0
	wm._near_radius = 248.0
	wm._layer_flags["pois"] = false
	wm._auto_facade_radius = 0.0
	root.size = Vector2i(1080, 900)
	var views := [
		["aerea", Vector3(-88, 155, -135), Vector3(-88, 5, -135)],
		["portico", Vector3(-84.0, 7.8, -106.8), Vector3(-87.0, 14.55, -121)],
		["canadio", Vector3(-60.5, 9.2, -113.5), Vector3(-88, 15.3, -127)],
		["cabecera", Vector3(-103, 12.3, -164.3), Vector3(-91, 16, -143)],
		["suroeste", Vector3(-111, 8.5, -103), Vector3(-90, 13, -126)],
		["oeste", Vector3(-118, 12, -145), Vector3(-89, 16, -139)],
	]
	wm.update_streaming(focus, true)
	await process_frame
	for i in range(2):
		await physics_frame
	if arg.has("cotas"):
		for z: float in [-7.0, -4.0, -1.0, 0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 8.0]:
			var result := []
			for x: float in [-11.0, -9.0, -5.0, 0.0, 5.0, 9.0, 11.0]:
				var p := Vector3(-87.55 + .9936*x + .1135*z, 20, -117.292 - .1135*x + .9936*z)
				var hit := root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(p, p-Vector3(0, 24, 0), 3))
				result.append(snappedf(hit.position.y, .001) if not hit.is_empty() else -999.0)
			print("COTA ", z, " ", result)
	if arg.has("solo-cotas"):
		quit()
		return
	for view: Array in views:
		camera.position = view[1]
		var name := str(view[0])
		if name != "aerea" and arg.has("solo-aerea"):
			continue
		if name == "aerea":
			# Real ortho uses the same north-up 108 x 90 m rectangle. Native buildings only.
			root.size = Vector2i(1080, 900)
			camera.projection = Camera3D.PROJECTION_ORTHOGONAL
			camera.size = 90.0
			camera.look_at(view[2], Vector3.FORWARD)
			sun.shadow_enabled = false
		else:

			root.size = Vector2i(1100, 675)
			camera.projection = Camera3D.PROJECTION_PERSPECTIVE
			camera.look_at(view[2])
			sun.shadow_enabled = false

		await process_frame
		await RenderingServer.frame_post_draw
		var result := root.get_texture().get_image().save_png(out_dir.path_join(arg[0] + "-" + name + ".png"))
		print("saved ", name, ": ", result)
		if result != OK:
			quit(1)
			return
	quit()

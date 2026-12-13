extends SceneTree
## CAPTURE_DIR=/tmp/shots godot --path game --rendering-method gl_compatibility
##   --script res://scripts/tests/CoastMaterialPilotCapture.gd -- mat [coast] [oblique]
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
	camera.fov = 63.0
	shot.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	var site := arg[0]
	var focus := Vector3(1250, 8, -2600)
	if site == "piq-rock":
		shot.size = Vector2i(1200, 760)
		focus = Vector3(1465, 3, -1332)
		camera.position = Vector3(1511, 10, -1358)
		camera.set_perspective(48.0, 0.2, 5000.0)
		camera.look_at(focus + Vector3(0, 1, 0))
	elif site == "mag-east":
		shot.size = Vector2i(1320, 790)
		focus = Vector3(2945, 6, -703)
		camera.position = Vector3(3165, 46, -650)
		camera.set_perspective(56.0, 0.2, 5000.0)
		camera.look_at(focus)
	elif site == "mag-rock":
		shot.size = Vector2i(1320, 790)
		focus = Vector3(2657, 5, -969)
		camera.position = Vector3(2560, 17, -1115)
		camera.set_perspective(55.0, 0.2, 5000.0)
		camera.look_at(focus + Vector3(0, 4, 0))
	elif site == "piq-top" or site == "mag-top":
		shot.size = Vector2i(1330, 1030) if site == "mag-top" else Vector2i(1220, 1130)
		focus = Vector3(2575, 0, -828) if site == "mag-top" else Vector3(1410, 0, -1485)
		camera.position = focus + Vector3(0, 820, 0)
		camera.set_orthogonal(910.0 if site == "mag-top" else 1245.0, 0.2, 5000.0)
		camera.look_at(focus, Vector3.FORWARD)
	elif site == "mat":
		shot.size = Vector2i(1140, 765)
		camera.position = Vector3(1140,700,-2680)
		camera.keep_aspect = Camera3D.KEEP_HEIGHT
		camera.set_orthogonal(865.0, 0.1, 12000.0)
		camera.look_at(Vector3(1140,0,-2680), Vector3(-0.95,0,0.31))
		if arg.has("oblique"):
			shot.size = Vector2i(1140, 690)
			camera.position = Vector3(1515,64,-2790)
			camera.set_perspective(53.0, 0.2, 5000.0)
			camera.look_at(Vector3(1290,12,-2775))
	else:
		shot.size = Vector2i(1200, 592)
		focus = Vector3(930, 8, -1160)
		camera.position = Vector3(1900,665,-1330)
		camera.look_at(Vector3(1070,6,-1250))
		camera.rotate_object_local(Vector3.BACK, -0.18)
	camera.make_current()
	wm._auto_facade_radius = 0.0
	if arg.has("grain-close"):
		shot.size = Vector2i(1140, 700)
	wm._mid_radius = (640.0 if site == "piq-rock" else (1250.0 if site.ends_with("-top") else (1010.0 if site == "piq" else 930.0)))
	wm._near_radius = 520.0 if site == "piq-rock" else (990.0 if site == "piq-top" or site == "mag-top" else 710.0)
	wm._unload_radius = (760.0 if site == "piq-rock" else (1350.0 if site.ends_with("-top") else 950.0))
	wm._layer_flags["pois"] = false
	wm.update_streaming(focus, true)
	await process_frame
	for i in range(7):
		wm.update_streaming(focus, false, Vector3.ZERO, Vector2.ZERO)
		await process_frame
	print("Streamed chunks ",wm._loaded_chunks.size())
	var materials: Array[ShaderMaterial] = [wm._terrain_mat]
	var sea := wm._overview._sea_mi.material_override as ShaderMaterial
	if sea != null:
		sea.set_shader_parameter("foam_enabled", not arg.has("foam-control"))
		sea.set_shader_parameter("frozen_phase", 5.1 if arg.has("foam-second") else 2.4)
	var om := wm._overview._overview_mi
	if om != null:
		materials.append(om.mesh.surface_get_material(0) as ShaderMaterial)
	var magdalena := site in ["mag-top", "mag-rock", "mag-east"]
	if magdalena:
		for mat in materials:
			mat.set_shader_parameter("magdalena_cliffs", false)
			mat.set_shader_parameter("magdalena_wet_toe", not arg.has("dry-control"))
			mat.set_shader_parameter("magdalena_grain", not arg.has("grain-control"))
	for k in range(2):
		await process_frame
		await RenderingServer.frame_post_draw
	shot.get_texture().get_image().save_png(out_dir.path_join(site + "-antes.png"))
	if not arg.has("baseline"):
		var bump := arg.has("coast") and site == "mat"
		var coast_top := site.ends_with("-top") or site == "piq-rock" or site == "mag-rock" or site == "mag-east"
		var atlas_name := "mag-shore" if site == "mag-rock" or site == "mag-east" else ("piq-shore" if site == "piq-rock" else ((site.trim_suffix("-top") + "-shore") if coast_top else ("mat-coast" if bump else site)))
		var mask_atlas := ImageTexture.create_from_image(Image.load_from_file("res://pilot_coastal_materials/atlas-"+atlas_name+".png"))
		var grains := Image.load_from_file("res://pilot_coastal_materials/pilot-grains.png")
		grains.generate_mipmaps()
		var tex := ImageTexture.create_from_image(grains)
		for mat in materials:
			mat.set_shader_parameter("pilot_enabled", not magdalena)
			if magdalena:
				mat.set_shader_parameter("magdalena_cliffs", true)
			mat.set_shader_parameter("pilot_atlas", mask_atlas)
			mat.set_shader_parameter("pilot_coast", bump or coast_top)
			mat.set_shader_parameter("pilot_beach", bump and not arg.has("beach-control"))
			mat.set_shader_parameter("pilot_grains", tex)
			if site == "mat":
				mat.set_shader_parameter("pilot_bounds", Vector4(563,-3260,1380,1180))
			elif site == "piq-top" or site == "piq-rock":
				mat.set_shader_parameter("pilot_bounds", Vector4(928,-2175,1072,1310))
			elif site == "mag-top" or site == "mag-rock" or site == "mag-east":
				mat.set_shader_parameter("pilot_bounds", Vector4(2100,-1280,990,950))
			else:
				mat.set_shader_parameter("pilot_bounds", Vector4(1013,-2075,730,1120))
		for k in range(2):
			await process_frame
			await RenderingServer.frame_post_draw
		shot.get_texture().get_image().save_png(out_dir.path_join(site + "-despues.png"))
		if site == "mag-rock":
			camera.position = Vector3(2590, 7.5, -1028)
			camera.look_at(Vector3(2640, 0.8, -989))
			await _save_view(shot, out_dir.path_join("mag-rock-orilla.png"))
			if arg.has("platform-detail"):
				camera.position = Vector3(2658, 10.2, -981)
				camera.look_at(Vector3(2643, 6.1, -966))
				await _save_view(shot, out_dir.path_join("mag-platform-detail.png"))
			if arg.has("grain-close"):
				camera.position = Vector3(2615, 3.0, -1017)
				camera.look_at(Vector3(2615, 0.9, -1002))
				await _save_view(shot, out_dir.path_join("mag-rock-grain.png"))
		if site == "mag-east":
			camera.position = Vector3(3076, 19, -672)
			camera.look_at(Vector3(3006, 4.5, -666))
			await _save_view(shot, out_dir.path_join("mag-east-detail.png"))
			if arg.has("grain-close"):
				camera.position = Vector3(3032, 5.0, -671)
				camera.look_at(Vector3(3017, 2.7, -664))
				await _save_view(shot, out_dir.path_join("mag-east-grain.png"))
		if site == "piq-rock":
			camera.position = Vector3(1486, 14, -1380)
			camera.look_at(Vector3(1468.5, 1.5, -1331))
			await _save_view(shot, out_dir.path_join("piq-rock-cerca.png"))
		if arg.has("wide") and site == "mat":
			shot.size = Vector2i(1220, 880)
			camera.position = Vector3(1435, 900, -2640)
			camera.set_orthogonal(1020.0, 0.2, 5000.0)
			camera.look_at(Vector3(1435, 0, -2640), Vector3.FORWARD)
			await _save_view(shot, out_dir.path_join("mat-general.png"))
			shot.size = Vector2i(1280, 760)
			camera.position = Vector3(1790, 100, -3060)
			camera.set_perspective(53.0, 0.2, 5000.0)
			camera.look_at(Vector3(1300, 2, -2890))
			await _save_view(shot, out_dir.path_join("mat-norte.png"))
			camera.position = Vector3(2075, 92, -2480)
			camera.look_at(Vector3(1420, 1, -2520))
			await _save_view(shot, out_dir.path_join("mat-sur.png"))
			camera.position = Vector3(1940, 49, -2450)
			camera.look_at(Vector3(1690, 3, -2585))
			await _save_view(shot, out_dir.path_join("mat-punta.png"))
		if arg.has("beach") and site == "mat":
			shot.size = Vector2i(1180, 900)
			camera.position = Vector3(1160, 350, -2680)
			camera.set_orthogonal(360.0, 0.2, 5000.0)
			camera.look_at(Vector3(1160, 0, -2680), Vector3.FORWARD)
			await _save_view(shot, out_dir.path_join("mat-arena.png"))
			camera.position = Vector3(1400, 32, -2730)
			camera.set_perspective(53.0, 0.2, 5000.0)
			camera.look_at(Vector3(1135, 3, -2690))
			await _save_view(shot, out_dir.path_join("mat-orilla.png"))
			camera.position = Vector3(1412, 360, -2315)
			camera.set_orthogonal(375.0, 0.2, 5000.0)
			camera.look_at(Vector3(1412, 0, -2315), Vector3.FORWARD)
			await _save_view(shot, out_dir.path_join("mat-sur-playa.png"))
			camera.position = Vector3(1495, 36, -2910)
			camera.set_perspective(50.0, 0.2, 5000.0)
			camera.look_at(Vector3(1230, 15, -2945))
			await _save_view(shot, out_dir.path_join("mat-cabo.png"))
	quit()

func _save_view(shot: SubViewport, path: String) -> void:
	for k in range(3):
		await process_frame
		await RenderingServer.frame_post_draw
	if shot.get_texture().get_image().save_png(path) != OK:
		push_error("No se pudo guardar " + path)

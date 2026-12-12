extends SceneTree

## Run from repo root after importing assets, e.g.:
## godot --path game --script res://scripts/tests/BancoCapture.gd -- prueba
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
	camera.fov = 70.0
	root.msaa_3d = Viewport.MSAA_DISABLED
	stage.add_child(camera)
	camera.make_current()
	var focus := Vector3(-186.5, 15, -3.5)
	wm._mid_radius = 420.0
	wm._near_radius = 420.0
	wm._layer_flags["pois"] = false
	wm._auto_facade_radius = 0.0
	root.size = Vector2i(800, 800)
	var views := [
		["aerea", Vector3(-186.5, 100, -3.5), Vector3(-186.5, 4, -3.5)],
		["calle-sur", Vector3(-176.0, 6.4, 28.0), Vector3(-186.5, 16.0, -3.5)],
		["calle-oblicua", Vector3(-229.0, 6.9, 28.0), Vector3(-191.5, 18.0, -3.5)],
		["tejado-sur", Vector3(-186.5, 40, 40), Vector3(-186.5, 25, -3.5)],
		["tejado-norte", Vector3(-186.5, 40, -45), Vector3(-186.5, 25, -3.5)],
		["tejado-este", Vector3(-130, 40, -3.5), Vector3(-186.5, 25, -3.5)],
		["tejado-oeste", Vector3(-245, 40, -3.5), Vector3(-186.5, 25, -3.5)]
	]
	wm.update_streaming(focus, true)
	await process_frame
	for i in range(2):
		await physics_frame
	var ch: WorldChunk = wm._loaded_chunks.get(Vector2i(29, 11))
	if ch == null:
		printerr("No banco chunk: ", wm._loaded_chunks.keys())
		quit(1)
		return
	# The custom roof collider must track both hips and the lower link.
	var state := root.world_3d.direct_space_state
	var samples := [
		[Vector2(-206.900, -1.369), 27.010],
		[Vector2(-207.643, -7.449), 25.351],
		[Vector2(-189.033, -3.553), 24.660],
		[Vector2(-173.151, -5.494), 27.010],
		[Vector2(-173.894, -11.574), 25.351],
		[Vector2(-187.919, 5.554), 26.850],
	]
	for sample in samples:
		var p: Vector2 = sample[0]
		var hit := state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(p.x, 36.0, p.y), Vector3(p.x, 19.0, p.y), 4))
		if hit.is_empty() or absf(hit.position.y - float(sample[1])) > 0.06:
			printerr("Cubierta: colisión inesperada en ", p, ": ", hit.get("position"))
			quit(1)
			return
	print("PASS roof collision: both ridges, both slopes, central link and crown")
	for view: Array in views:
		camera.position = view[1]
		var name := str(view[0])
		if name != "aerea" and arg.has("solo-aerea"):
			continue
		if name == "aerea":
			# Real ortho uses the same north-up 95 m square. Native buildings only.
			root.size = Vector2i(800, 800)
			camera.projection = Camera3D.PROJECTION_ORTHOGONAL
			camera.size = 95.0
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

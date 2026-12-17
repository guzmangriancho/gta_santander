extends SceneTree
## Captura fija de comparacion para fachadas, bajos, tejados y luz en Santander.
## Uso:
##   CAPTURE_DIR=... godot --path game --script res://scripts/tests/SantanderBuildingsCapture.gd -- --graphics=balanced

const DAYLIGHT := preload("res://scripts/world/SantanderDaylight.gd")

func _initialize() -> void:
	call_deferred("_run")


func _wait_chunks_ready(wm: WorldManager, shot: SubViewport, focus: Vector3, max_ms: int = 120000) -> bool:
	shot.render_target_update_mode = SubViewport.UPDATE_DISABLED
	var deadline := Time.get_ticks_msec() + max_ms
	wm.update_streaming(focus, true)
	await process_frame
	var ready_ok := false
	while Time.get_ticks_msec() < deadline:
		wm.update_streaming(focus, false)
		var pending := wm.get_pending_work()
		var missing_auto := false
		for k_v in wm._loaded_chunks:
			var ch: WorldChunk = wm._loaded_chunks[k_v] as WorldChunk
			if ch != null and ch.lod_tier == 0 and ch.building_count > 0:
				if not ch.has_auto_facades():
					missing_auto = true
					break
				if ch.has_method("has_auto_roofs") and not bool(ch.call("has_auto_roofs")):
					missing_auto = true
					break
		if pending == 0 and not missing_auto:
			ready_ok = true
			break
		await process_frame
	shot.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	return ready_ok


func _mount_visible_facades(wm: WorldManager, cam: Camera3D) -> void:
	var cam_pos := cam.global_position
	var frustum := cam.get_frustum()
	for k_v in wm._loaded_chunks:
		var ch: WorldChunk = wm._loaded_chunks[k_v] as WorldChunk
		if ch == null:
			continue
		var ov := ch.get_node_or_null("ZoneOverlay") as ZoneOverlayRenderer
		if ov != null:
			ov.update_facade_cells(cam_pos, frustum, 5000)


func _run() -> void:
	var out_dir := OS.get_environment("CAPTURE_DIR")
	if out_dir.is_empty():
		out_dir = OS.get_user_data_dir().path_join("capturas_santander_edificios")
	if DirAccess.make_dir_recursive_absolute(out_dir) != OK:
		printerr("No se pudo crear CAPTURE_DIR: ", out_dir)
		quit(2)
		return

	var wm := WorldManager.new()
	var stage := Node3D.new()
	var shot := SubViewport.new()
	shot.size = Vector2i(1280, 720)
	shot.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	shot.own_world_3d = true
	shot.msaa_3d = Viewport.MSAA_2X
	if RenderingServer.get_current_rendering_method() != "gl_compatibility":
		shot.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA
	root.add_child(shot)
	shot.add_child(stage)
	stage.add_child(wm)

	var gs := GraphicsSettings.load_saved()
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"), gs.texture_max_size(), gs.values[4] == 1)
	wm.apply_quality_preset(WorldRoot.QUALITY_PRESETS[0])
	wm._occlusion_enabled = false
	wm._layer_flags["pois"] = false
	wm._auto_facade_radius = 1200.0
	wm._auto_facade_unload_radius = 1400.0

	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = DAYLIGHT.SUN_ROTATION
	sun.light_energy = DAYLIGHT.SUN_ENERGY
	var daylight_script: Script = DAYLIGHT
	var const_map := daylight_script.get_script_constant_map()
	if const_map.has("SUN_COLOR"):
		sun.light_color = const_map["SUN_COLOR"] as Color
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.directional_shadow_split_1 = 0.08
	sun.directional_shadow_split_2 = 0.22
	sun.directional_shadow_split_3 = 0.50
	sun.directional_shadow_fade_start = 0.78
	sun.directional_shadow_blend_splits = false
	sun.directional_shadow_max_distance = 360.0
	stage.add_child(sun)

	var lighting := WorldEnvironment.new()
	lighting.environment = DAYLIGHT.make_environment()
	stage.add_child(lighting)

	var cam := Camera3D.new()
	cam.far = 12000.0
	cam.near = 0.25
	cam.fov = 60.0
	stage.add_child(cam)
	cam.make_current()

	var sea := wm._overview._sea_mi.material_override as ShaderMaterial
	if sea != null:
		sea.set_shader_parameter("frozen_phase", 2.4)

	var centro_focus := Vector3(-120.0, 12.0, -165.0)
	var views: Array[Dictionary] = [
		{
			"name": "estrecha",
			"focus": Vector3(-97.0, 18.0, -240.0),
			"eye": Vector3(-103.0, 20.5, -234.5),
			"target": Vector3(-95.0, 24.5, -242.0),
			"shadow_dist": 260.0,
		},
		{
			"name": "esquina",
			"focus": Vector3(-280.0, 6.0, -2.0),
			"eye": Vector3(-261.5, 8.5, -9.5),
			"target": Vector3(-281.0, 13.0, 1.0),
			"shadow_dist": 260.0,
		},
		{
			"name": "manzana",
			"focus": Vector3(-55.0, 8.0, -155.0),
			"eye": Vector3(-33.5, 13.5, -162.0),
			"target": Vector3(-70.0, 15.0, -148.0),
			"shadow_dist": 360.0,
		},
		{
			"name": "hito_manual",
			"focus": Vector3(-171.5, 6.0, -44.6),
			"eye": Vector3(-148.0, 14.5, -20.0),
			"target": Vector3(-171.5, 11.0, -44.6),
			"shadow_dist": 280.0,
		},
		{
			"name": "aerea_k1",
			"focus": centro_focus,
			"eye": centro_focus + Vector3(-60.0, 520.0, -230.0),
			"target": centro_focus,
			"shadow_dist": 850.0,
		},
		{
			"name": "aerea_k2",
			"focus": centro_focus,
			"eye": centro_focus + Vector3(-34.0, 230.0, -110.0),
			"target": centro_focus,
			"shadow_dist": 650.0,
		},
		{
			"name": "aerea_k3",
			"focus": centro_focus,
			"eye": centro_focus + Vector3(-18.0, 80.0, -42.0),
			"target": centro_focus,
			"shadow_dist": 450.0,
		},
		{
			"name": "aerea_k4",
			"focus": centro_focus,
			"eye": centro_focus + Vector3(-9.0, 26.0, -16.0),
			"target": centro_focus + Vector3(0.0, 8.0, 0.0),
			"shadow_dist": 320.0,
		},
	]

	var only_env := OS.get_environment("ONLY")
	var only_list := only_env.split(",", false)
	for v in views:
		if not only_list.is_empty() and not (str(v["name"]) in only_list):
			continue
		var focus: Vector3 = v["focus"]
		var chunks_ok := await _wait_chunks_ready(wm, shot, focus)
		if not chunks_ok:
			printerr("Timeout esperando chunks para ", v["name"])
		cam.position = v["eye"]
		cam.look_at(v["target"])
		sun.directional_shadow_max_distance = float(v["shadow_dist"])
		cam.reset_physics_interpolation()
		await process_frame
		_mount_visible_facades(wm, cam)
		for _f in range(3):
			await process_frame
		var img := shot.get_texture().get_image()
		var out_path := out_dir.path_join(str(v["name"]) + ".png")
		if img == null or img.is_empty() or img.save_png(out_path) != OK:
			printerr("Error guardando captura: ", out_path)
			quit(2)
			return
		print("SAVED ", out_path)

	# Medicion de bajada continua k1 -> k4 para detectar tirones
	await _wait_chunks_ready(wm, shot, centro_focus)
	var k_pts: Array[Vector3] = [
		centro_focus + Vector3(-60.0, 520.0, -230.0),
		centro_focus + Vector3(-34.0, 230.0, -110.0),
		centro_focus + Vector3(-18.0, 80.0, -42.0),
		centro_focus + Vector3(-9.0, 26.0, -16.0),
	]
	var k_tgts: Array[Vector3] = [
		centro_focus,
		centro_focus,
		centro_focus,
		centro_focus + Vector3(0.0, 8.0, 0.0),
	]
	var step_ms: Array[float] = []
	for seg in range(k_pts.size() - 1):
		for s in range(15):
			var t := float(s) / 14.0
			var t0 := Time.get_ticks_usec()
			cam.position = k_pts[seg].lerp(k_pts[seg + 1], t)
			cam.look_at(k_tgts[seg].lerp(k_tgts[seg + 1], t))
			wm.update_streaming(cam.position, false)
			_mount_visible_facades(wm, cam)
			await process_frame
			step_ms.append((Time.get_ticks_usec() - t0) / 1000.0)
	step_ms.sort()
	var p50 := step_ms[ceili(step_ms.size() * 0.50) - 1]
	var p95 := step_ms[ceili(step_ms.size() * 0.95) - 1]
	var mx := step_ms[-1]
	var over33 := 0
	for ms in step_ms:
		if ms > 33.33:
			over33 += 1
	print("DESCENT_PERF ", JSON.stringify({"frames": step_ms.size(), "p50": p50, "p95": p95, "max": mx, "over33": over33}))
	quit(0)

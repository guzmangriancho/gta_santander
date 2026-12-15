extends SceneTree
## Run with an isolated user-data directory: this test saves graphics settings.

func _initialize() -> void:
	call_deferred("_run")


func _check(ok: bool, message: String) -> bool:
	if not ok:
		push_error(message)
		quit(1)
	return ok


func _press(key: Key) -> void:
	var event := InputEventKey.new()
	event.keycode = key
	event.physical_keycode = key
	event.pressed = true
	Input.parse_input_event(event)
	await process_frame
	event.pressed = false
	Input.parse_input_event(event)
	await process_frame


func _shot(suffix: String) -> void:
	if DisplayServer.get_name() == "headless":
		return
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--capture-prefix="):
			await RenderingServer.frame_post_draw
			var path := "%s-%s.png" % [arg.trim_prefix("--capture-prefix="), suffix]
			var err := root.get_texture().get_image().save_png(path)
			if err != OK:
				push_error("Could not capture %s: %s" % [path, err])


func _run() -> void:
	if not _check("--test-temp-user-data" in OS.get_cmdline_user_args() and not FileAccess.file_exists(GraphicsSettings.SAVE_PATH), "Use an empty user-data directory; test writes graphics.cfg"):
		return
	var menu := (load("res://scenes/ui/MainMenu.tscn") as PackedScene).instantiate()
	root.add_child(menu)
	current_scene = menu
	await process_frame
	menu._open_graphics()
	menu._choose_profile(1)
	menu._save_graphics()
	menu._on_play()
	var t0 := Time.get_ticks_msec()
	while current_scene == menu and Time.get_ticks_msec() - t0 < 42000:
		await process_frame
	var world := current_scene as WorldRoot
	if not _check(world != null and world.is_spawn_ready(), "Safe spawn failed"):
		return
	# Finish the main menu's existing transition before sending keys/screenshots.
	while is_instance_valid(menu) and Time.get_ticks_msec() - t0 < 48000:
		await process_frame
	var pause := world.get_node("PauseMenu") as PauseMenu
	var mgr := world.get_node("WorldManager") as WorldManager
	var car := world.get_node("PlayerCar") as CarController
	if not _check(not world.is_performance_debug_enabled() and not mgr.stream_debug and not world.hud.debug_visible, "Debug is not off by default"):
		return
	await _press(KEY_M)
	if not _check(paused and world.is_game_map_open() and not pause._open, "M must open only the map"):
		return
	await _press(KEY_ESCAPE)
	if not _check(not paused and not world.is_game_map_open() and not pause._open, "Esc must dismiss the map first"):
		return
	if DisplayServer.get_name() != "headless":
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	var cursor := Input.mouse_mode
	await _press(KEY_ESCAPE)
	if not _check(paused and pause._open and Input.mouse_mode == Input.MOUSE_MODE_VISIBLE, "Esc did not pause and free mouse"):
		return
	await _press(KEY_M)
	if not _check(paused and not world.is_game_map_open(), "Map accepted M through pause"):
		return
	await _shot("pausa")
	var before := car.global_position
	await _press(KEY_W)
	if not _check(car.global_position.is_equal_approx(before), "Car moved while paused"):
		return
	pause._open_graphics()
	await process_frame
	await _shot("graficos")
	pause._graphics.select_profile(0)
	await _press(KEY_ESCAPE)
	if not _check(paused and not pause._graphics.visible and GraphicsSettings.load_saved().values == [1, 2, 1, 1, 1] and is_equal_approx(root.scaling_3d_scale, 0.7), "Esc did not cancel changes without resuming"):
		return
	pause._open_graphics()
	pause._graphics._options[0].select(0)
	pause._graphics._options[1].select(1)
	pause._graphics._options[2].select(2)
	pause._graphics._options[3].select(0)
	pause._graphics._options[4].select(0)
	pause._graphics.submit()
	if not _check(paused and is_equal_approx(root.scaling_3d_scale, 0.85) and is_equal_approx(mgr._mid_radius, 1850.0) and not world.get_node("SunLight").shadow_enabled, "Resolution, shadows and distance did not apply live"):
		return
	if not _check(GraphicsSettings.load_saved().values == [0, 1, 2, 0, 0] and world.has_pending_graphics_reload() and mgr.asset_catalog.texture_max_size == 512 and mgr._terrain_mat.shader.resource_path.ends_with("terrain_lite.gdshader"), "Deferred asset choice was not stored or incorrectly applied live"):
		return
	pause._open_graphics()
	pause._graphics.select_profile(1)
	pause._graphics.submit()
	if not _check(not world.has_pending_graphics_reload(), "Selecting the in-use assets must clear the deferred notice"):
		return
	pause._debug.button_pressed = true
	if not _check(mgr.stream_debug and world.hud.debug_visible, "Pause diagnostics toggle failed"):
		return
	await _press(KEY_ESCAPE)
	if not _check(not paused and not pause._open and Input.mouse_mode == cursor, "Resume did not restore the previous mouse mode"):
		return
	var hud_until := Time.get_ticks_msec() + 10000
	while not world.hud.info_label.text.contains("Cuadro real") and Time.get_ticks_msec() < hud_until:
		await process_frame
	if not _check(world.hud.info_label.text.contains("Cuadro real") and world.hud.info_label.text.contains("RAM del motor") and world.hud.info_label.text.contains("Pico desde activar"), "Diagnostics did not publish timing, memory and peak data"):
		return
	await _shot("debug")
	await _press(KEY_H)
	if not _check(not mgr.stream_debug and not world.hud.debug_visible and not world.is_performance_debug_enabled(), "H did not stop sampling"):
		return
	if DisplayServer.get_name() == "headless":
		before = car.global_position
		var drive := InputEventKey.new()
		drive.keycode = KEY_W
		drive.physical_keycode = KEY_W
		drive.pressed = true
		Input.parse_input_event(drive)
		for i in 200:
			await physics_frame
		drive.pressed = false
		Input.parse_input_event(drive)
		var point := car.global_position + Vector3.UP * 2.0
		var q := PhysicsRayQueryParameters3D.create(point, point - Vector3.UP * 6.0, 3, [car.get_rid()])
		if not _check(car.global_position.distance_to(before) > 6.0 and not car.get_world_3d().direct_space_state.intersect_ray(q).is_empty(), "Driving or road collision failed after resume"):
			return
	print("PASS pause, map interaction, cancel, save, live and next-run settings, diagnostics, mouse and controls")
	quit()

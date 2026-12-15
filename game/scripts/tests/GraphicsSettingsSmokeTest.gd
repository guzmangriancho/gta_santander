extends SceneTree
## Run with a temporary user data directory to isolate the save test.

func _initialize() -> void:
	call_deferred("_run")


func _require(condition: bool, message: String) -> bool:
	if not condition:
		push_error(message)
		quit(1)
	return condition


func _run() -> void:
	if "--test-temp-user-data" not in OS.get_cmdline_user_args():
		push_error("Run in an isolated temporary profile with --test-temp-user-data.")
		quit(2)
		return
	if FileAccess.file_exists(GraphicsSettings.SAVE_PATH):
		push_error("Refusing to replace existing graphics.cfg; use a clean temporary profile.")
		quit(2)
		return
	var check_default := "--check-default" in OS.get_cmdline_user_args()
	var menu := (load("res://scenes/ui/MainMenu.tscn") as PackedScene).instantiate()
	root.add_child(menu)
	current_scene = menu
	await process_frame
	if not check_default:
		menu._open_graphics()
		menu._choose_profile(1)
		menu._close_graphics()
		if not _require(menu._graphics.values == [0, 0, 0, 0, 0], "Cancel changed choices"):
			return
		menu._open_graphics()
		menu._choose_profile(1)
		menu._save_graphics()
		if not _require(GraphicsSettings.load_saved().values == [1, 2, 1, 1, 1], "Preset not persisted"):
			return
	menu._on_play()
	var t0 := Time.get_ticks_msec()
	while current_scene == menu and Time.get_ticks_msec() - t0 < 60000:
		await process_frame
	var world := current_scene as WorldRoot
	if not _require(world != null and world.is_spawn_ready(), "No safe player handoff"):
		return
	var mgr := world.get_node("WorldManager") as WorldManager
	var sun := world.get_node("SunLight") as DirectionalLight3D
	var car := world.get_node("PlayerCar") as CarController
	if check_default:
		var window := root
		if not _require(world.graphics_settings.values == [0, 0, 0, 0, 0] and is_equal_approx(window.scaling_3d_scale, 1.0) and window.msaa_3d == Viewport.MSAA_2X, "Default quality or viewport changed"):
			return
		if not _require(sun.shadow_enabled and sun.directional_shadow_mode == DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS and is_equal_approx(sun.directional_shadow_max_distance, 320.0), "Default shadows changed"):
			return
		if not _require(is_equal_approx(mgr._mid_radius, 1850.0) and mgr.asset_catalog.texture_max_size == 0 and mgr._terrain_mat.shader.code == OverviewTerrain.TERRAIN_SHADER_SRC, "Default distance, textures or terrain changed"):
			return
		await physics_frame
		if not _check_ground(car):
			return
		print("PASS default quality: native 3D, 2x MSAA, 4 shadow splits at 320 m, 1850 m detail, original textures and full terrain shader; ground handoff verified")
		quit()
		return

	var tex: Texture2D = mgr.asset_catalog.get_texture_pair("tex_asfalto").get("albedo")
	var original := mgr.asset_catalog.get_texture_dimensions("tex_asfalto")
	if not _require(tex != null and original == Vector2i(1024, 1024) and tex.get_size() == Vector2(512, 512), "Texture cap was not applied"):
		return
	var normal: Texture2D = mgr.asset_catalog.get_texture_pair("tex_asfalto").get("normal")
	if not _require(normal != null and normal.get_size() == Vector2(512, 512), "Normal texture cap was not applied"):
		return
	if not _require(sun.shadow_enabled and sun.directional_shadow_mode == DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS, "Low shadows not applied"):
		return
	if not _require(is_equal_approx(root.scaling_3d_scale, 0.70) and not root.disable_3d, "3D scale or viewport state incorrect"):
		return
	if not _require(is_equal_approx(mgr._mid_radius, 900.0) and mgr._terrain_mat.shader.resource_path == "res://shaders/terrain_lite.gdshader", "Short range or terrain shader not applied"):
		return
	await physics_frame
	if not _check_ground(car):
		return
	var start := car.global_position
	var down := InputEventKey.new()
	down.physical_keycode = KEY_W
	down.keycode = KEY_W
	down.pressed = true
	Input.parse_input_event(down)
	for i in 240:
		await physics_frame
	down.pressed = false
	Input.parse_input_event(down)
	var driven := start.distance_to(car.global_position)
	if not _require(driven > 8.0, "Car could not drive on the spawn road") or not _check_ground(car):
		return
	print("DRIVE grounded for %.2f m from Pereda spawn" % driven)
	for spot in [1, 2]:
		world.jump_to_spot(spot)
		for i in 25:
			await physics_frame
		if not _check_ground(car):
			return
		print("TELEPORT [%d] ground confirmed at %s" % [spot + 1, car.global_position])
	print("PASS graphics persistence, measured texture cap, viewport, shadows, stream radius, shader, drive and both teleports")
	quit()


func _check_ground(car: CarController) -> bool:
	var point := car.global_position + Vector3.UP * 2.0
	var query := PhysicsRayQueryParameters3D.create(point, point - Vector3.UP * 6.0, 3, [car.get_rid()])
	var hit := car.get_world_3d().direct_space_state.intersect_ray(query)
	return _require(not hit.is_empty() and absf(car.global_position.y - float(hit["position"].y)) < 2.0, "No compatible collision geometry under car")

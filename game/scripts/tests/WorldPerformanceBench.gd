extends SceneTree

# Drives the real menu and game scene; compatible with the baseline checkout.
# No fixed timestep: all measurements use the monotonic real clock.
func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var menu := (load("res://scenes/ui/MainMenu.tscn") as PackedScene).instantiate()
	root.add_child(menu)
	current_scene = menu
	await process_frame
	var capture: String = ""
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--capture="):
			capture = arg.trim_prefix("--capture=")
		if arg.begins_with("--capture-menu="):
			menu._open_graphics()
			menu._choose_profile(1)
			await process_frame
			if "--scroll-menu" in OS.get_cmdline_user_args():
				menu._graphics_panel.scroll_vertical = int(menu._graphics_panel.get_v_scroll_bar().max_value)
				await process_frame
			await RenderingServer.frame_post_draw
			quit(root.get_texture().get_image().save_png(arg.trim_prefix("--capture-menu=")))
			return
	var t0 := Time.get_ticks_usec()
	menu._on_play()
	var play_ms := -1.0
	var world: Node
	var settled_ms := -1.0
	while Time.get_ticks_usec() - t0 < 110000000:
		await process_frame
		world = root.get_node_or_null("WorldRoot")
		if not is_instance_valid(world):
			continue
		var elapsed := (Time.get_ticks_usec() - t0) / 1000.0
		if play_ms < 0.0 and current_scene == world:
			play_ms = elapsed
			await physics_frame
			var car: Node3D = world.get_node("PlayerCar")
			var physics := car.get_world_3d().direct_space_state
			var from := car.global_position + Vector3.UP * 3.0
			var hit := physics.intersect_ray(PhysicsRayQueryParameters3D.create(from, from - Vector3.UP * 16.0, 3))
			print("BENCH_PLAY ", JSON.stringify({"ms":play_ms,"road_hit":not hit.is_empty(),"car_y":car.global_position.y}))
			if hit.is_empty():
				quit(3)
				return
		if play_ms >= 0.0 and world.get_pending_work() == 0:
			settled_ms = elapsed
			break
	if settled_ms < 0.0:
		print("BENCH_UNSETTLED ", JSON.stringify({"play_ms":play_ms,"pending":world.get_pending_work() if is_instance_valid(world) else -1}))
		quit(2)
		return
	print("BENCH_SETTLED ", JSON.stringify({"ms":settled_ms,"stats":world.get_node("WorldManager").get_stats()}))
	if DisplayServer.get_name() != "headless":
		# Let the menu fade finish before counting frames over the stationary game camera.
		await create_timer(1.5).timeout
		if not capture.is_empty():
			await RenderingServer.frame_post_draw
			var err := root.get_texture().get_image().save_png(capture)
			if err != OK:
				push_error("Capture failed: %s" % error_string(err))
			if "--capture-only" in OS.get_cmdline_user_args():
				quit(err)
				return
		var sweep := "--render-sweep" in OS.get_cmdline_user_args()
		if sweep:
			var light := world.get_node("SunLight") as DirectionalLight3D
			# All four samples have the same camera, chunks, terrain, textures and shadow mode.
			# The repeated native sample checks for shader warm-up/order effects.
			for mode in [[1.0, true], [0.70, true], [0.70, false], [1.0, true]]:
				root.scaling_3d_scale = mode[0]
				light.shadow_enabled = mode[1]
				for i in 4:
					await process_frame
				await _measure_frames(world, 12)
		else:
			await _measure_frames(world, 12)
	quit()


func _measure_frames(world: Node, count: int) -> void:
	var marker := Time.get_ticks_usec()
	var cursor := marker
	var frames: Array[float] = []
	while frames.size() < count or cursor - marker < 4000000:
		await process_frame
		var now := Time.get_ticks_usec()
		frames.push_back((now - cursor) / 1000.0)
		cursor = now
	frames.sort()
	var meta := {"scale":root.scaling_3d_scale, "shadows":world.get_node("SunLight").shadow_enabled}
	if "graphics_settings" in world:
		meta["boot_profile_values"] = world.graphics_settings.values
	print("BENCH_RENDER ", JSON.stringify({"config":meta,"driver":RenderingServer.get_video_adapter_name(), "method":RenderingServer.get_current_rendering_method(),"viewport":str(root.size),"samples":frames.size(),"avg_fps":1000000.0 * frames.size() / (cursor-marker),"p50_ms":frames[frames.size()/2],"p95_ms":frames[ceili(frames.size()*0.95)-1],"msaa":root.msaa_3d}))

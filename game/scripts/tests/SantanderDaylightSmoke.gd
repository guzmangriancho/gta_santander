extends SceneTree
## Render the actual gameplay sky at three bearings, without streaming the map.
## Run with a rendering display, not --headless; SKY_OUT is optional.

const DAYLIGHT := preload("res://scripts/world/SantanderDaylight.gd")

func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var view := SubViewport.new()
	view.size = Vector2i(640, 360)
	view.own_world_3d = true
	view.render_target_update_mode = SubViewport.UPDATE_DISABLED
	root.add_child(view)

	var light := WorldEnvironment.new()
	light.environment = DAYLIGHT.make_environment()
	view.add_child(light)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = DAYLIGHT.SUN_ROTATION
	sun.light_energy = DAYLIGHT.SUN_ENERGY
	view.add_child(sun)
	var camera := Camera3D.new()
	camera.fov = 63.0
	view.add_child(camera)
	camera.make_current()

	var ok := true
	var out := OS.get_environment("SKY_OUT")
	var headings := {
		"bay": Vector3(0.27, 0.15, 1.0),
		"west": Vector3(-0.98, 0.45, -0.1),
		"zenith": Vector3(-0.3, 0.88, -0.1),
	}
	for key: String in headings:
		camera.look_at(headings[key])
		view.render_target_update_mode = SubViewport.UPDATE_ONCE
		for frame in range(3):
			await process_frame
		var image := view.get_texture().get_image()
		if image.is_empty():
			printerr("Missing sky frame at ", key)
			ok = false
			continue
		var a := image.get_pixel(15, 15)
		var b := image.get_pixel(620, 335)
		var nonflat := not a.is_equal_approx(b) and maxf(a.get_luminance(), b.get_luminance()) > 0.1
		print("Sky ", key, " nonflat=", nonflat)
		ok = ok and nonflat
		if not out.is_empty():
			ok = image.save_png(out.path_join(key + ".png")) == OK and ok
	quit(0 if ok else 1)

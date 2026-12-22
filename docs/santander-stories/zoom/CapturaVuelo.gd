extends SceneTree
## Optional aerial flight between episode locations using the shared city depot.
const HORIZON := preload("res://scripts/world/StoriesZoomHorizon.gd")
const DAYLIGHT := preload("res://scripts/world/SantanderDaylight.gd")

func _initialize() -> void:
	call_deferred("_capture")

func _point(value: Variant) -> bool:
	if not value is Array or value.size() != 3:
		return false
	for axis: Variant in value:
		if not (axis is float or axis is int) or not is_finite(float(axis)):
			return false
	return true

func _vector(value: Array) -> Vector3:
	return Vector3(float(value[0]), float(value[1]), float(value[2]))

func _error(message: String, status: int) -> void:
	printerr(message)
	quit(status)

func _capture() -> void:
	var output := OS.get_environment("CAPTURE_DIR")
	var coords_path := OS.get_environment("ZOOM_COORDS")
	if output.is_empty() or not FileAccess.file_exists(coords_path):
		_error("Indica CAPTURE_DIR y el JSON ZOOM_COORDS.", 2)
		return
	var coords: Variant = JSON.parse_string(FileAccess.get_file_as_string(coords_path))
	if not coords is Dictionary or not _point(coords.get("origin")) or not _point(coords.get("end")) or (coords.has("wide") and not _point(coords["wide"])):
		_error("ZOOM_COORDS: origin y end son obligatorios; cada foco usa [x, y, z].", 2)
		return
	var from := _vector(coords["origin"])
	var to := _vector(coords["end"])
	var middle := _vector(coords["wide"]) if coords.has("wide") else from.lerp(to, .5)
	var n := 62
	var count_string := OS.get_environment("AERIAL_FRAMES")
	if not count_string.is_empty():
		if not count_string.is_valid_int() or int(count_string) < 2:
			_error("AERIAL_FRAMES debe ser un entero igual o superior a 2.", 2)
			return
		n = int(count_string)
	var requested := OS.get_environment("AERIAL_KEYS")
	var keys: Array[int] = []
	if not requested.is_empty():
		for k in requested.split(","):
			if not k.is_valid_int() or int(k) < 0 or int(k) >= n:
				_error("AERIAL_KEYS contiene un fotograma fuera de rango: " + k, 2)
				return
			if not keys.has(int(k)):
				keys.append(int(k))
	elif OS.get_environment("AERIAL_SCOUT") == "1":
		for part in [0., .25, .5, .75, 1.]:
			var i := roundi((n-1) * part)
			if not keys.has(i):
				keys.append(i)
	else:
		for i in range(n):
			keys.append(i)
	if DirAccess.make_dir_recursive_absolute(output) != OK:
		_error("No se pudo crear CAPTURE_DIR.", 2)
		return
	for i in keys:
		if FileAccess.file_exists(output.path_join("ciudad%03d.png" % i)):
			_error("CAPTURE_DIR ya contiene un PNG de la toma; usa otra carpeta.", 2)
			return

	var viewport := SubViewport.new()
	viewport.size = Vector2i(1080, 1920)
	viewport.own_world_3d = true
	viewport.msaa_3d = Viewport.MSAA_DISABLED
	viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED
	root.add_child(viewport)
	var stage := Node3D.new()
	viewport.add_child(stage)
	var wm := WorldManager.new()
	stage.add_child(wm)
	var world := OS.get_environment("CAPTURE_WORLD")
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world") if world.is_empty() else world)
	var env := WorldEnvironment.new()
	env.environment = DAYLIGHT.make_environment()
	env.environment.ambient_light_energy = .74
	env.environment.fog_density = .000014
	stage.add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = DAYLIGHT.SUN_ROTATION
	sun.light_energy = .50
	sun.shadow_enabled = false
	stage.add_child(sun)
	var cam := Camera3D.new()
	cam.near = 4.
	cam.fov = 59.
	stage.add_child(cam)
	cam.make_current()
	if not HORIZON.mount(wm, stage, cam, OS.get_environment("ZOOM_CITY_DIR")):
		quit(5)
		return
	var water := wm._overview._sea_mi.material_override as ShaderMaterial
	if water != null:
		water.set_shader_parameter("frozen_phase", 2.4)
	for k in keys:
		var t := float(k) / float(n - 1)
		var target := from.lerp(middle, smoothstep(0., .5, t)) if t < .5 else middle.lerp(to, smoothstep(.5, 1., t))
		var arc := clampf(sin(PI * t), 0., 1.)
		var height := 1880. + 5660. * pow(arc, 1.35)
		var angle := lerpf(.24, -1.40, arc)
		var tilt := lerpf(760., 1830., arc)
		cam.position = target + Vector3(-sin(angle) * tilt, height, cos(angle) * tilt)
		cam.look_at(target)
		cam.reset_physics_interpolation()
		cam.force_update_transform()
		viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		await process_frame
		await RenderingServer.frame_post_draw
		await RenderingServer.frame_post_draw
		viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED
		var label := "ciudad%03d.png" % k
		if viewport.get_texture().get_image().save_png(output.path_join(label)) != OK:
			_error("No se pudo guardar " + label, 3)
			return
		print("saved ", label)
	quit()

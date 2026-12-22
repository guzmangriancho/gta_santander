extends SceneTree
## Genera los siete encuadres editables de la prueba de la Grúa.
const FULL_HORIZON := preload("res://scripts/world/StoriesZoomHorizon.gd")
const DAYLIGHT := preload("res://scripts/world/SantanderDaylight.gd")
const K1_MUNDIAL_EYE := Vector3(750, 2100, 800)
const K1_MUNDIAL_TARGET := Vector3(-525, 4, -1450)
const K1_MUNDIAL_FOV := 56.0
const DEFAULT_FOCUS := Vector3(-156.0, 4.14, 133.0)

func _initialize() -> void:
	call_deferred("_run")

func make_character(at: Vector3) -> Node3D:
	var n := Node3D.new()
	n.name = "Personaje"
	var mk := func(mesh: Mesh, col: Color, pos: Vector3) -> MeshInstance3D:
		var m := MeshInstance3D.new()
		m.mesh = mesh
		var mat := StandardMaterial3D.new()
		mat.albedo_color = col
		mat.roughness = 0.9
		m.material_override = mat
		m.position = pos
		n.add_child(m)
		return m
	var leg := BoxMesh.new(); leg.size = Vector3(0.22, 0.85, 0.26)
	mk.call(leg, Color(0.16, 0.2, 0.34), Vector3(-0.13, 0.425, 0))
	mk.call(leg, Color(0.16, 0.2, 0.34), Vector3(0.13, 0.425, 0))
	var torso := BoxMesh.new(); torso.size = Vector3(0.58, 0.72, 0.32)
	mk.call(torso, Color(0.86, 0.34, 0.12), Vector3(0, 1.21, 0))
	var arm := BoxMesh.new(); arm.size = Vector3(0.16, 0.66, 0.18)
	mk.call(arm, Color(0.86, 0.34, 0.12), Vector3(-0.38, 1.2, 0))
	mk.call(arm, Color(0.86, 0.34, 0.12), Vector3(0.38, 1.2, 0))
	var head := SphereMesh.new(); head.radius = 0.2; head.height = 0.4
	mk.call(head, Color(0.93, 0.74, 0.6), Vector3(0, 1.78, 0))
	var hair := SphereMesh.new(); hair.radius = 0.21; hair.height = 0.2
	mk.call(hair, Color(0.2, 0.12, 0.08), Vector3(0, 1.9, -0.02))
	n.position = at
	return n

func _run() -> void:
	var out_dir := OS.get_environment("CAPTURE_DIR")
	if out_dir.is_empty():
		printerr("Indica CAPTURE_DIR para guardar las imágenes.")
		quit(2)
		return
	var focus := DEFAULT_FOCUS
	var orientation := 0.0
	var character_yaw := 200.0
	var preset := OS.get_environment("STORIES_PRESET")
	if not preset.is_empty():
		var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(preset))
		if not parsed is Dictionary or not parsed.get("foco_xyz") is Array or parsed["foco_xyz"].size() != 3:
			printerr("STORIES_PRESET requiere foco_xyz: [x, y, z].")
			quit(2)
			return
		var p: Array = parsed["foco_xyz"]
		focus = Vector3(float(p[0]),float(p[1]),float(p[2]))
		orientation = deg_to_rad(float(parsed.get("giro_camara_grados", 0.0)))
		character_yaw = float(parsed.get("giro_personaje_grados", 200.0))
	if DirAccess.make_dir_recursive_absolute(out_dir) != OK:
		printerr("No se pudo crear CAPTURE_DIR.")
		quit(2)
		return
	var wm := WorldManager.new()
	var stage := Node3D.new()
	var shot := SubViewport.new()
	shot.size = Vector2i(1080, 1920) if OS.get_environment("VERTICAL") == "1" else Vector2i(1280, 720)
	shot.render_target_update_mode = SubViewport.UPDATE_DISABLED
	shot.own_world_3d = true
	shot.msaa_3d = Viewport.MSAA_DISABLED
	root.add_child(shot); shot.add_child(stage); stage.add_child(wm)
	var world := OS.get_environment("CAPTURE_WORLD")
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world") if world.is_empty() else world)
	wm._occlusion_enabled = false
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = DAYLIGHT.SUN_ROTATION; sun.light_energy = DAYLIGHT.SUN_ENERGY
	sun.shadow_enabled = true; sun.directional_shadow_max_distance = 400.0
	stage.add_child(sun)
	var lighting := WorldEnvironment.new(); lighting.environment = DAYLIGHT.make_environment(); stage.add_child(lighting)
	var cam := Camera3D.new(); cam.far = 12000.0; cam.near = 0.2; cam.fov = 62.0
	stage.add_child(cam); cam.make_current()
	wm._auto_facade_radius = 0.0; wm._mid_radius = 515.0; wm._near_radius = 245.0; wm._unload_radius = 625.0
	wm._layer_flags["pois"] = false
	var guy := make_character(focus); stage.add_child(guy)
	guy.rotation.y = deg_to_rad(character_yaw)
	wm.update_streaming(focus, false)
	var settled := 0
	for i in range(85):
		wm.update_streaming(focus, false, Vector3.ZERO, Vector2(0.44, -0.9))
		await process_frame
		var jobs := wm.get_stream_debug()
		if int(jobs["io_running"])==0 and int(jobs["io_ready"])==0 and int(jobs["candidates"])==0:
			settled+=1
		else:
			settled=0
		if settled>8 and i>15:
			break
	if not FULL_HORIZON.mount(wm,stage,cam,OS.get_environment("ZOOM_CITY_DIR")):
		quit(5)
		return
	var sea := wm._overview._sea_mi.material_override as ShaderMaterial
	sea.set_shader_parameter("frozen_phase", 2.4)
	var F := focus + Vector3(0, 1.1, 0)
	var views := {
		"k1": [focus + Vector3(-60, 520, -230), focus, false],
		"k2": [focus + Vector3(-34, 230, -110), focus, false],
		"k3": [focus + Vector3(-18, 80, -42), focus, false],
		"k4": [focus + Vector3(-9, 26, -16), F, true],
	}
	for i in [0,3,6]:
		var u := float(i) / 7.0
		var swing := sin(u * TAU * 1.5)
		views["L%d" % i] = [focus + Vector3(-2.4 - 1.6 * u, 1.45 + 0.1 * u, -5.4 + 1.4 * u), F + Vector3(0.2 * u, 0.15, 0), true, swing]
	var use_mundial := OS.get_environment("STORIES_ZOOM_PRESET") == "mundial"
	if use_mundial:
		views["k2"] = [focus + Vector3(245, 615, 335), focus + Vector3(-125, 0, -420), false]
	var use_k1_mundial := use_mundial or OS.get_environment("STORIES_K1_MUNDIAL") == "1"
	var only := OS.get_environment("ONLY").split(",")
	for name in views.keys():
		if only[0] != "" and not name in only:
			continue
		var path := out_dir.path_join(name + ".png")
		if FileAccess.file_exists(path):
			continue
		var v: Array = views[name]
		var eye: Vector3 = v[0]
		var target: Vector3 = v[1]
		cam.position = focus + (eye - focus).rotated(Vector3.UP, orientation)
		cam.look_at(focus + (target - focus).rotated(Vector3.UP, orientation))
		cam.fov = 62.0
		if name == "k1" and use_k1_mundial:
			cam.position = K1_MUNDIAL_EYE
			cam.look_at(K1_MUNDIAL_TARGET)
			cam.fov = K1_MUNDIAL_FOV
		sun.shadow_enabled = v[2]
		sun.directional_shadow_max_distance = 45.0
		if v.size() > 3:
			guy.get_child(2).position.y = 1.21
			guy.get_child(3).rotation.x = 0.6 * v[3]
			guy.get_child(4).rotation.x = -0.6 * v[3]
		cam.reset_physics_interpolation()
		cam.force_update_transform()
		shot.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		await process_frame
		await RenderingServer.frame_post_draw
		await RenderingServer.frame_post_draw
		shot.render_target_update_mode = SubViewport.UPDATE_DISABLED
		if shot.get_texture().get_image().save_png(path) != OK:
			printerr("No se pudo guardar ", path)
			quit(2)
			return
		print("saved ", name)
	print("FRAMES DONE")
	quit()

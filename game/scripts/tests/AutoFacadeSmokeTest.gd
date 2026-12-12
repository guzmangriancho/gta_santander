extends SceneTree
## Open the real world and let its streaming queue build the restored facades.
var failures := 0

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	if not ok:
		failures += 1

func _test() -> void:
	var w: WorldRoot = load("res://scenes/world/WorldRoot.tscn").instantiate()
	root.add_child(w)
	var wm := w._world_mgr
	w.set_process(false)
	w.set_physics_process(false)
	w._apply_mode(WorldRoot.ControlMode.MODE_FREEFLY)
	wm._near_radius = 560.0
	wm._mid_radius = 660.0
	wm._unload_radius = 720.0
	var p := Vector3(1440, 16, -1108)
	w.camera.focus_on(Vector3(1454, 22, -1139), p)
	wm.update_streaming(p, true)
	var ch: WorldChunk = wm._loaded_chunks.get(wm._last_cam_chunk)
	_check(wm.auto_facade_system.enabled and wm.auto_facade_system.preset_count > 0, "automatic facade styles enabled by default")
	_check(ch != null and ch.building_count > 0, "Sardinero legacy Catastro chunk streams")
	_check(wm._bldg_mats[0].get_shader_parameter("albedo_tex").get_width() >= 512, "revoco texture is bound to native building material")
	var styles := ["tex_revoco_arena", "tex_silleria_crema", "tex_ladrillo_apagado", "tex_teja_atlantica", "tex_pizarra_grafito"]
	for i in range(styles.size()):
		var id := str(styles[i])
		var material_index: int = [0, 4, 7, 10, 11][i]
		var pair := wm.asset_catalog.get_texture_pair(id)
		var native := wm._bldg_mats[material_index] as ShaderMaterial
		_check(pair.get("albedo") != null and pair.get("normal") != null and native.get_shader_parameter("albedo_tex") == pair["albedo"], "native material %s uses its authored texture pair" % id)
	var until := Time.get_ticks_msec() + 25000
	while ch != null and not ch.has_auto_facades() and Time.get_ticks_msec() < until:
		wm.update_streaming(p)
		await create_timer(0.035).timeout
	var overlay: ZoneOverlayRenderer = ch.get_node_or_null("ZoneOverlay") if ch != null else null
	_check(ch != null and ch.has_auto_facades() and overlay != null and overlay.auto_instance_count > 200, "normal streaming stages window and trim data, without manual rebuild")
	_check(overlay != null and overlay.auto_wall_count == 0, "automatic dressing does not add floating wall quads")
	if overlay != null:
		overlay.update_facade_cells(p + Vector3(0, 0, 600), [], 1000)
		var windows := overlay.get_node("AutoFacadeModels") as Node3D
		_check(windows.get_child_count() == 0, "camera outside range does not mount dressing")
		overlay.update_facade_cells(p, [], 1000)
		var nearby := windows.get_child_count()
		_check(nearby > 0 and nearby < overlay._auto_cells.size(), "only nearby facade cells mount (%d / %d)" % [nearby, overlay._auto_cells.size()])
		wm.toggle_layer("buildings")
		_check(windows.get_child_count() == 0 and not windows.visible, "F1 releases facade meshes immediately")
		wm.toggle_layer("buildings")
		overlay.update_facade_cells(p, [], 1000)
		_check(windows.get_child_count() == nearby, "F1 restores nearby dressing without duplicates")
		wm.toggle_layer("auto_facades")
		_check(windows.get_child_count() == 0, "F7 still disables automatic dressing independently")
		wm.toggle_layer("auto_facades")

	var building: MeshInstance3D = ch.get_node_or_null("Buildings") if ch != null else null
	var roofs := 0
	if building != null:
		for i in range(building.mesh.get_surface_count()):
			var m := building.mesh.surface_get_material(i)
			if m == wm._bldg_mats[10] or m == wm._bldg_mats[11]:
				roofs += 1
	_check(roofs > 0, "legacy geometry uses a separate textured roof surface")
	print("AutoFacade failures: ", failures)
	quit(1 if failures else 0)

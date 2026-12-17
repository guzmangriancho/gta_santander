extends "res://scripts/tests/LosRaquerosSmokeTest.gd"
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/PeredaCompletoSmokeTest.gd

const PEREDA := Vector2i(29, 11)
const PUERTO := Vector2i(30, 12)
const MID := Vector3(85, 4, 22)
const EAST := Vector3(361, 4.5, -74)


func _face_keys(mesh: Mesh) -> Array[int]:
	var fs := mesh.get_faces()
	var keys: Array[int] = []
	for i in range(0, fs.size(), 3):
		keys.append(hash([fs[i], fs[i + 1], fs[i + 2]]))
	keys.sort()
	return keys


func _turf_surface(mesh: Mesh) -> int:
	for i in mesh.get_surface_count():
		var mat := mesh.surface_get_material(i)
		if mat != null and mat.resource_name == "cesped_pereda_nativo":
			return i
	return -1


func _new_props(ch: WorldChunk) -> Dictionary:
	var ids := {}
	for item: Dictionary in ch.get_placed_zone_items():
		var id := str(item.get("id", ""))
		if id.begins_with("pereda_paseo_") or id.begins_with("pereda_mediana_"):
			ids[id] = item["pos"]
	return ids


func _run() -> void:
	wm = WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._occlusion_enabled = false
	wm._auto_facade_radius = 0.0
	await _load(MID)
	var mid: WorldChunk = wm._loaded_chunks[PEREDA]
	var lawn := mid._pedestrian_mi.mesh
	_check(_turf_surface(lawn) >= 0, "GTAP césped sobre los parterres")
	_check(_face_keys(lawn) == _face_keys(mid._pedestrian_base_mesh), "GTAP conserva posiciones, winding y todas las caras")
	var native := wm._terrain_mat.get_shader_parameter("pereda_grass") as Texture2D
	_check(native == wm._pereda_turf_mat.albedo_texture, "la textura de césped es la misma instancia del terreno")
	var placed := _new_props(mid)
	var off_grade: Array[String] = []
	for id: String in placed:
		var at: Vector3 = placed[id]
		var hit := item_at(at + Vector3.UP * 0.5, at - Vector3.UP * 0.5, 3)
		if hit.is_empty() or absf(hit.position.y - at.y) >= 0.055:
			off_grade.append(id)
	_check(placed.size() == 147, "147 elementos del paseo y mediana central")
	_check(off_grade.is_empty(), "todos al firme: " + str(off_grade))
	var protected := _new_props(mid)
	wm.toggle_layer("buildings")
	await physics_frame
	_check(_new_props(mid) == protected and mid._pedestrian_mi.is_visible_in_tree(), "F1 no apaga paseo ni césped")
	wm.toggle_layer("buildings")
	wm.reload_asset_zones()
	await _load(MID)
	_check(_turf_surface(mid._pedestrian_mi.mesh) >= 0 and _new_props(mid) == protected, "F5 mantiene césped y anclas sin duplicados")
	await pair(PackedVector3Array([Vector3(33,4,43.9),Vector3(48,4,42.3),Vector3(62,4,40.8),Vector3(78,4,38.8),Vector3(98,4,36.4)]), "franja libre al agua")
	await _load(EAST)
	var east: WorldChunk = wm._loaded_chunks[PUERTO]
	var remate := east._sidewalks_mi.mesh
	var base: Mesh = WorldDataLoader.load_roads_meshes(east._chunk_dir.path_join("roads_mesh.bin"), wm._road_mat, wm._sidewalk_mat, wm._markings_mat)["sidewalks"]
	_check(_turf_surface(remate) >= 0 and _face_keys(remate) == _face_keys(base), "GTAR isleta del este conserva toda la geometría y sus cotas")
	var terminal := _new_props(east)
	_check(terminal.size() == 3, "tres plantaciones en la isleta de Puertochico")
	for id: String in terminal:
		var at: Vector3 = terminal[id]
		var hit := item_at(at + Vector3.UP * .5, at - Vector3.UP * .5, 3)
		_check(not hit.is_empty() and str(hit.collider.name) == "ColSidewalks" and absf(hit.position.y - at.y) < .055, "apoyo " + id)
	await _load(Vector3(-1600, 20, 500))
	_check(not wm._loaded_chunks.has(PUERTO), "descarga del extremo este")
	await _load(EAST)
	east = wm._loaded_chunks[PUERTO]
	_check(_turf_surface(east._sidewalks_mi.mesh) >= 0 and _new_props(east) == terminal, "recarga sin duplicados de la isleta y su vegetación")
	print("PEREDA_COMPLETO_RESULT failures=", fails)
	quit(1 if fails else 0)

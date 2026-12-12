extends SceneTree

## godot --headless --path game --script res://scripts/tests/CamelloSurfaceSmokeTest.gd
const CAMELLO := Vector2i(33, 13)
const FOCUS := Vector3(2016, 8, -824)

var failures := 0

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, what: String) -> void:
	print("PASS " if ok else "FAIL ", what)
	if not ok:
		failures += 1

func _triangles(mesh: ArrayMesh) -> Dictionary:
	var result := {}
	for surface in range(mesh.get_surface_count()):
		var arrays := mesh.surface_get_arrays(surface)
		var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		for i in range(0, indices.size(), 3):
			var triple := Vector3i(indices[i], indices[i + 1], indices[i + 2])
			result[triple] = int(result.get(triple, 0)) + 1
	return result

func _check_gtar(chunk: WorldChunk) -> void:
	var raw := WorldDataLoader._read_roads_raw(chunk._chunk_dir.path_join("roads_mesh.bin"))
	for row: Array in [["RoadsMajor", "major", 0], ["RoadsMinor", "minor", 1], ["Sidewalks", "sidewalks", 2]]:
		var mi := chunk.get_node_or_null(row[0]) as MeshInstance3D
		if mi == null:
			continue
		var mesh := mi.mesh as ArrayMesh
		var g: Dictionary = raw[row[1]]
		var source := ArrayMesh.new()
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = g["verts"]
		arrays[Mesh.ARRAY_NORMAL] = g["norms"]
		arrays[Mesh.ARRAY_COLOR] = g["cols"]
		arrays[Mesh.ARRAY_INDEX] = g["indices"]
		source.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		_check(_triangles(mesh) == _triangles(source), "%s keeps all original triangles and winding" % [row[0]])
		var mismatch := 0
		for surface in range(mesh.get_surface_count()):
			var a := mesh.surface_get_arrays(surface)
			var colors: PackedColorArray = a[Mesh.ARRAY_COLOR]
			var indices: PackedInt32Array = a[Mesh.ARRAY_INDEX]
			var mat := mesh.surface_get_material(surface) as StandardMaterial3D
			var has_texture := mat.albedo_texture != null
			for i in range(0, indices.size(), 3):
				var deck := true
				for k in range(3):
					deck = deck and WorldDataLoader._is_finished_road_deck(colors[indices[i + k]], row[2])
				if deck != has_texture:
					mismatch += 1
		_check(mismatch == 0, "%s textures deck only, not dirt/curbs/junction details" % [row[0]])


func _test() -> void:
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._mid_radius = 850.0
	wm._unload_radius = 1000.0
	wm.update_streaming(FOCUS, true)
	await physics_frame
	await physics_frame
	var chunk: WorldChunk = wm._loaded_chunks[CAMELLO]
	_check_gtar(chunk)
	var ped: MeshInstance3D = chunk.get_node("Pedestrian")
	var mesh := ped.mesh as ArrayMesh
	var base := chunk._pedestrian_base_mesh
	var shape: ConcavePolygonShape3D = ped.get_node("ColPedestrian").get_child(0).shape
	_check(mesh.get_surface_count() == 2 and mesh.surface_get_material(1).resource_name == "camello_cenefa", "initial load assigns the special material exactly once")
	_check(_triangles(mesh) == _triangles(base) and mesh.get_faces().size() == base.get_faces().size(), "exact triangle multiset and winding")
	for i in range(mesh.get_surface_count()):
		_check(mesh.surface_get_arrays(i)[Mesh.ARRAY_VERTEX] == base.surface_get_arrays(0)[Mesh.ARRAY_VERTEX], "unchanged vertices on surface %d" % i)
	var ray := PhysicsRayQueryParameters3D.create(FOCUS + Vector3(0, 4, 0), FOCUS - Vector3(0, 8, 0), 2)
	var space := wm.get_world_3d().direct_space_state
	var hit := space.intersect_ray(ray)
	_check(not hit.is_empty() and hit.collider.name == "ColPedestrian", "pedestrian collision at the promenade")
	wm.reload_asset_zones()
	wm.reload_asset_zones()
	_check(ped.mesh.get_surface_count() == 2 and _triangles(ped.mesh as ArrayMesh) == _triangles(mesh), "two F5 reloads preserve the same material partition")
	_check(ped.get_child_count() == 1 and ped.get_node("ColPedestrian").get_child(0).shape == shape, "two F5 reloads leave collision resource and count unchanged")
	_check(space.intersect_ray(ray).get("position", Vector3.ZERO) == hit.get("position", Vector3.INF), "same collision height after reload")
	for key: Vector2i in wm._loaded_chunks:
		if key != CAMELLO:
			var neighbor: WorldChunk = wm._loaded_chunks[key]
			var n := neighbor.get_node_or_null("Pedestrian") as MeshInstance3D
			if n != null:
				_check(n.mesh.get_surface_count() == 1, "neighbor %s has no El Camello override" % str(key))
	wm.update_streaming(FOCUS + Vector3(0, 0, 1800), true)
	await process_frame
	_check(not wm._loaded_chunks.has(CAMELLO), "chunk unloads")
	wm.update_streaming(FOCUS, true)
	await physics_frame
	var restored: WorldChunk = wm._loaded_chunks[CAMELLO]
	_check(restored != chunk and restored._pedestrian_mi.mesh.get_surface_count() == 2, "restream restores single override")
	print("Camello failures: ", failures)
	quit(failures)

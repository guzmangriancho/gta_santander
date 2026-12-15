extends SceneTree

func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var dir := WorldDataLoader.resolve_repo_path("data/processed/world")
	var catalog := AssetCatalog.new()
	var road := catalog.make_ground_material("tex_asfalto", 0.84, Color.WHITE)
	var sidewalk := catalog.get_sidewalk_material()
	var mark := StandardMaterial3D.new()
	var checked_surfaces := 0
	var checked_faces := 0
	for tile: String in ["c_25_11", "c_29_11", "c_33_13"]:
		var rel := "chunks/" + tile
		var sync := WorldDataLoader.load_roads_meshes(dir.path_join(rel).path_join("roads_mesh.bin"), road, sidewalk, mark)
		# Same PackedArrays the streaming worker produces, without pulling terrain or buildings.
		var data := WorldDataLoader.read_chunk_raw_async_payload({"dir": rel, "has_roads_mesh": true}, dir)
		var staged := WorldDataLoader.build_roads_meshes_from_raw(data["roads"], road, sidewalk, mark)
		for key in sync:
			var a: ArrayMesh = sync[key]
			var b: ArrayMesh = staged[key]
			if a == null and b == null:
				continue
			if a == null or b == null or a.get_surface_count() != b.get_surface_count():
				push_error("Missing/different surfaces at %s %s" % [tile, key])
				quit(1)
				return
			for i in a.get_surface_count():
				if a.surface_get_arrays(i) != b.surface_get_arrays(i):
					push_error("Vertex/color/index arrays differ at %s %s surface %d" % [tile, key, i])
					quit(1)
					return
				checked_surfaces += 1
		var buildings: Dictionary = WorldDataLoader.load_json(dir.path_join(rel).path_join("buildings_and_pois.json"))
		var center_vals: Array = buildings["chunk_center_world_xz"]
		var center := Vector2(center_vals[0], center_vals[1])
		var full: Dictionary = FacadeBuilder.extract_chunk_facades(buildings, center)["faces_by_id"]
		if not full.is_empty():
			var pick := {}
			var n := 0
			for face: Dictionary in full.values():
				n += 1
				if n % 13 == 0:
					pick[face["building_key"]] = true
			if pick.is_empty():
				pick[full.values()[0]["building_key"]] = true
			var expected := {}
			for id in full:
				if pick.has(full[id]["building_key"]):
					expected[id] = full[id]
			var filtered: Dictionary = FacadeBuilder.extract_chunk_facades(buildings, center, {}, -1.0, pick)["faces_by_id"]
			if filtered != expected:
				push_error("Filtered manual facades differ at " + tile)
				quit(1)
				return
			checked_faces += filtered.size()
	print("PASS identical mesh input for %d surfaces and %d unchanged selected facades" % [checked_surfaces, checked_faces])
	quit()

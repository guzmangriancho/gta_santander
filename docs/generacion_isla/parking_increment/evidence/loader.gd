extends SceneTree
func _initialize() -> void:
	call_deferred("check_world")
func check_world() -> void:
	var root_path := WorldDataLoader.resolve_repo_path("data/processed/world")
	var args := OS.get_cmdline_user_args()
	var spec: Array = WorldDataLoader.load_json(args[0])
	var errors := 0
	for entry: Dictionary in spec:
		var a := WorldDataLoader._read_roads_raw(root_path.path_join("chunks").path_join(entry.chunk).path_join("roads_mesh.bin"))
		var g: Variant = a.get("markings")
		if g is not Dictionary or g.verts.size() != entry.verts or g.indices.size() != entry.indices:
			print("FAIL ",entry.chunk)
			errors += 1
		else:
			print("PASS ",entry.chunk," ",g.verts.size(),"v ",g.indices.size(),"i")
		await process_frame
	print("LOADER ",spec.size()," failed=",errors)
	quit(1 if errors else 0)

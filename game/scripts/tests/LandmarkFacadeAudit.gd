extends SceneTree
## godot --headless --path game --script res://scripts/tests/LandmarkFacadeAudit.gd

func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var fixture := "res://scripts/tests/landmark_facade_audit.json" if args.is_empty() else args[0]
	var audit: Variant = WorldDataLoader.load_json(fixture)
	if not (audit is Array) or audit.is_empty():
		printerr("No hay casos en ", fixture)
		quit(1)
		return
	var failures := 0
	var path := WorldDataLoader.resolve_repo_path("data/processed/world")
	var cat := AssetCatalog.new()
	cat.ensure_loaded()
	var zones := ZoneMapInterpreter.new()
	zones.reload_all(WorldDataLoader.load_json(path.path_join("world_index.json")))
	var manual := zones.get_manual_facade_ids()
	var auto := AutoFacadeSystem.new()
	auto.reload(cat)
	var all_db := {}
	var all_faces := {}
	for row: Dictionary in audit:
		var chunk: String = row["chunk"]
		if not all_db.has(chunk):
			all_db[chunk] = WorldDataLoader.load_json(path.path_join("chunks").path_join(chunk).path_join("buildings_and_pois.json"))
			var crop: Dictionary = all_db[chunk]
			var c: Array = crop["chunk_center_world_xz"]
			all_faces[chunk] = FacadeBuilder.extract_chunk_facades(crop,Vector2(float(c[0]),float(c[1])),{},auto.min_wall_face_width_m)["faces_list"]
		var raw: Dictionary = all_db[chunk]
		var center: Array = raw["chunk_center_world_xz"]
		var ref := FacadeBuilder.clean_key(row["ref"])
		var target: Dictionary = {}
		for b: Dictionary in raw["buildings"]:
			if b["ref_catastro"] == row["ref"]:
				for i in range(b["parts"].size()):
					var part_id: String = b["parts"][i]["part_id"]
					var part_num := part_id.get_slice("_part", 1)
					if not row.has("parts") or part_num in row["parts"]:
						target[i] = true
		var muted := manual.duplicate()
		var candidate := 0
		var explicit := 0
		for f: Dictionary in all_faces[chunk]:
			var fid: String = f["face_id"]
			if f["building_key"] == ref and target.has(f["part_index"]):
				candidate += 1
				if manual.has(fid):
					explicit += 1
			else:
				muted[fid] = true
		var output: Dictionary = auto.compute_chunk_auto_facade_data(raw,Vector2(float(center[0]),float(center[1])),PackedFloat32Array(),cat,muted)
		print("AUDIT ",JSON.stringify({"label":row["label"],"ref":row["ref"],"chunk":chunk,"parts":target.size(),"candidates":candidate,"manual_rules":explicit,"auto_faces":output["face_count"],"whole_ref_exclusion":auto._excluded_catastro_refs.has(ref)}))
		var enabled_faces: int = output["face_count"]
		var expect_control: bool = row.get("control", false)
		if target.is_empty() or not auto.enabled or explicit > 0 and not expect_control or (enabled_faces == 0) == expect_control:
			failures += 1
	print("Fallos de exclusión: ", failures)
	quit(0 if failures == 0 else 1)

extends SceneTree
## godot --headless --path game --script res://scripts/tests/CamelloPaseoNorteSmokeTest.gd
const CHUNK := Vector2i(33, 13)
const FOCUS := Vector3(1950, 8, -972)
const JOIN := Vector2(1978.76, -904.34)
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	if not ok:
		failures += 1

func _counts(wm: WorldManager, ch: WorldChunk) -> Vector3i:
	var built: Dictionary = wm.zone_interpreter.build_chunk_overlay(ch, wm.asset_catalog, wm.get_world_3d().direct_space_state)
	var post_id := "camello_barandilla_poste"
	var posts: Array = built["instances"].get(post_id, [])
	var seen := {}
	var seam := 0
	for t: Transform3D in posts:
		var q := Vector2(t.origin.x, t.origin.z)
		seen[Vector2i(roundi(q.x*100.0),roundi(q.y*100.0))] = true
		if q.distance_to(JOIN)<.07:
			seam += 1
	var wall: Array = built["instances"].get("camello_muro_paseo_norte", [])
	check(posts.size() == seen.size() and posts.size() > 40 and seam == 1, "sucesión de postes única y un solo poste en el empalme")
	check(wall.size() == 1, "un único modelo de muro en el chunk")
	return Vector3i(posts.size(), seam, wall.size())

func _run() -> void:
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius = 305.
	wm._mid_radius = 355.
	wm._unload_radius = 450.
	wm.update_streaming(FOCUS, true)
	await physics_frame
	await physics_frame
	var ch: WorldChunk = wm._loaded_chunks[CHUNK]
	var original := _counts(wm, ch)
	var raw: Variant = WorldDataLoader.load_json(WorldDataLoader.resolve_repo_path("data/processed/world/chunks/c_33_13/pedestrian_zones.json"))
	var cz: Array = raw["chunk_center_world_xz"]
	var pts: Array = []
	for w: Dictionary in raw["walkways"]:
		if w["osm_id"] == "724749833":
			pts = w["points_local"]
			break
	var good := 0
	var attempted := 0
	var prev_y := -999.0
	for pt: Array in pts:
		var pos := Vector3(float(cz[0])+float(pt[0]), 12.0, float(cz[1])+float(pt[2]))
		if pos.x < 1867.0:
			continue
		attempted += 1
		var hit := wm.get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(pos,pos-Vector3.UP*14.0,7))
		if hit.is_empty():continue
		var h := (hit["position"] as Vector3).y
		if h>5.6 and h<7.6 and (prev_y < 0.0 or absf(h-prev_y) < .55):
			good += 1
		prev_y = h
	check(attempted > 20 and attempted == good, "muestras de superficie nativa continuas: %d/%d" % [good,attempted])
	wm.reload_asset_zones()
	wm.reload_asset_zones()
	await physics_frame
	check(_counts(wm, ch) == original, "F5 dos veces no duplica muro ni postes")
	wm.update_streaming(FOCUS + Vector3(0,0,1800), true)
	await process_frame
	check(not wm._loaded_chunks.has(CHUNK), "descarga el chunk")
	wm.update_streaming(FOCUS, true)
	await physics_frame
	await physics_frame
	var restored: WorldChunk = wm._loaded_chunks[CHUNK]
	check(ch != restored and _counts(wm,restored) == original, "vuelve a cargar un solo muro y una sola barandilla")
	print("CAMELLO_PASEO_NORTE_FAILURES=", failures)
	quit(failures)

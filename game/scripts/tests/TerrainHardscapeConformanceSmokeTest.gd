extends SceneTree
## Terrain must never render above surface roads or sidewalks.
## Ray grid over the Jardines de Piquio entrance, the historical failure.
## godot --headless --path game --disable-render-loop --script res://scripts/tests/TerrainHardscapeConformanceSmokeTest.gd

var failures := 0

func check(ok: bool, text: String) -> void:
	if not ok: failures += 1
	print("PASS " if ok else "FAIL ", text)

func _initialize() -> void:
	call_deferred("run")

func run() -> void:
	var w := WorldManager.new()
	root.add_child(w)
	w.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	w._near_radius = 390.; w._mid_radius = 500.; w._unload_radius = 660.; w._occlusion_enabled = false; w._auto_facade_radius = 0.
	var c := Vector3(1394., 20., -1252.)
	w.update_streaming(c, true)
	for i in range(6): await physics_frame
	var space := w.get_world_3d().direct_space_state
	var q := PhysicsRayQueryParameters3D.create(Vector3.ZERO, Vector3.ZERO, 1 | 2 | 4)
	var over := 0
	for z in range(-1262, -1240):
		for x in range(1384, 1412):
			q.from = Vector3(x, 30., z); q.to = Vector3(x, 5., z); q.exclude = []
			var first := true
			var terrain_y := 0.0
			for k in range(3):
				var hit := space.intersect_ray(q)
				if hit.is_empty(): break
				if first and hit.collider.name == "ColTerrain":
					terrain_y = hit.position.y
				elif terrain_y > 0.0 and hit.collider.name in ["ColPedestrian", "ColSidewalks", "ColRoadsMajor", "ColRoadsMinor"]:
					if terrain_y > hit.position.y + 0.15:
						over += 1
						print("OVER ", x, " ", z, " terrain=", terrain_y, " hardscape=", hit.position.y)
					break
				q.exclude = [hit.rid]
			first = false
	check(over == 0, "no terrain above sidewalk or road at the Piquio entrance (%d cells)" % over)
	# East bank of the Piquio gardens: the localized piquio_paseo_bajo pass keeps
	# the walkable lower-walk stretch clear along the wall (z -1246..-1265.5).
	var over_bank := 0
	for z in range(-1265, -1245):
		for x in range(1407, 1432):
			q.from = Vector3(x, 30., z); q.to = Vector3(x, 5., z); q.exclude = []
			var first_b := true
			var terrain_b := 0.0
			for k in range(3):
				var hit := space.intersect_ray(q)
				if hit.is_empty(): break
				if first_b and hit.collider.name == "ColTerrain":
					terrain_b = hit.position.y
				elif terrain_b > 0.0 and hit.collider.name in ["ColPedestrian", "ColSidewalks", "ColRoadsMajor", "ColRoadsMinor"]:
					if terrain_b > hit.position.y + 0.15:
						over_bank += 1
						print("OVER_BANK ", x, " ", z, " terrain=", terrain_b, " hardscape=", hit.position.y)
					break
				q.exclude = [hit.rid]
			first_b = false
	check(over_bank == 0, "no terrain above the lower walk along the Piquio east wall (%d cells)" % over_bank)
	print("TerrainHardscapeConformance failures=", failures)
	quit(1 if failures else 0)

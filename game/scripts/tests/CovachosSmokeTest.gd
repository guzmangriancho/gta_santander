extends SceneTree
## Verify the additional coastal relief through the game's real physics.
const ZONE := "costa_quebrada/covachos_lastras"
const COUNT := 31
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func _check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	if not ok:
		failures += 1

func _bodies(wm: WorldManager) -> Dictionary:
	var result := {}
	for ch: WorldChunk in wm._loaded_chunks.values():
		var overlay := ch.get_node_or_null("ZoneOverlay/ZoneStaticColliders")
		if overlay == null:
			continue
		for body: StaticBody3D in overlay.get_children():
			var info: Dictionary = body.get_meta("placed_item", {})
			if info.get("zone") == ZONE:
				var id := str(info.get("id"))
				_check(not result.has(id), "unique " + id)
				result[id] = body
	return result

func _run() -> void:
	var atlas_file := "res://pilot_coastal_materials/atlas-costa-covachos.png"
	var raw := Image.load_from_file(atlas_file)
	var texture := load(atlas_file) as Texture2D
	var imported := texture.get_image()
	_check(raw.get_size() == Vector2i(1000,1000) and imported.get_data() == raw.get_data(),
			"lossless RGBA masks including pixels with zero alpha")
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	var site := Vector3(-8807,12,-1560)
	wm._near_radius = 750.0
	wm._mid_radius = 950.0
	wm.update_streaming(site,true)
	await physics_frame
	await physics_frame
	var bodies := _bodies(wm)
	_check(bodies.size() == COUNT, "bench count")
	var space := wm.get_world_3d().direct_space_state
	# The restored island uses native collision. Check the low-water connector
	# along multiple cross-chunk points, plus water on both sides.
	for row: Array in [[620,250,39.0,45.0],[550,423,0.18,6.0],[571,453,0.18,2.5],
			[573,481,0.18,2.5],[604,526,0.18,2.5],[635,570,0.18,2.5],[658,614,0.18,2.5],
			[668,665,0.18,5.0],[480,558,-8.0,-0.6],[745,421,-8.0,-0.6]]:
		var x: float = -9157.0 + float(row[0])*700.0/900.0
		var z: float = -1910.0 + float(row[1])*700.0/900.0
		var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(x,70,z),Vector3(x,-9,z),1))
		var y: float = -999.0 if hit.is_empty() else (hit.position as Vector3).y
		_check(y >= float(row[2]) and y <= float(row[3]), "native terrain at %s,%s: %.2f m" % [row[0],row[1],y])
	var route := PackedVector2Array([Vector2(551,427),Vector2(571,453),Vector2(573,481),
			Vector2(604,526),Vector2(635,570),Vector2(658,614),Vector2(668,665)])
	var low := INF
	var samples := 0
	var samples_valid := 0
	for segment in range(route.size()-1):
		var steps := int(ceil(route[segment].distance_to(route[segment+1])*700.0/900.0))
		for i in range(steps+1):
			var pixel := route[segment].lerp(route[segment+1],float(i)/float(steps))
			var pos := Vector3(-9157.0+pixel.x*700.0/900.0, 30.0, -1910.0+pixel.y*700.0/900.0)
			var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(pos,pos-Vector3.UP*38.0,1))
			samples += 1
			if not hit.is_empty():
				var ground_y: float = (hit.position as Vector3).y
				low = minf(low,ground_y)
				if ground_y>.15:
					samples_valid += 1
	_check(samples_valid == samples, "tombolo centreline: %d/%d above 0.15 m, low %.2f" % [samples_valid,samples,low])
	var highest := 0.0
	var substantial := 0
	for id: String in bodies:
		var body: StaticBody3D = bodies[id]
		var surface: CollisionShape3D = body.get_child(0)
		var shape: ConcavePolygonShape3D = surface.shape
		var faces := shape.get_faces()
		var rise := 0.0
		var seen := false
		for i in range(0,faces.size(),3):
			var p := surface.to_global((faces[i]+faces[i+1]+faces[i+2])/3.0)
			if p.y < 0.12:
				continue
			var upper := p + Vector3.UP*4.0
			var lower := p - Vector3.UP*6.0
			var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(upper,lower,1|2|4))
			if hit.get("collider") != body:
				continue
			seen = true
			var ground := space.intersect_ray(PhysicsRayQueryParameters3D.create(upper,lower,1))
			if not ground.is_empty():
				rise = maxf(rise, p.y - (ground["position"] as Vector3).y)
		highest = maxf(highest,rise)
		if rise >= .35:
			substantial += 1
		_check(seen,"visible collider " + id)
	_check(substantial >= 12 and highest >= .7, "surface relief over base: %d sections, max %.2f m" % [substantial,highest])
	wm.reload_asset_zones()
	await physics_frame
	_check(_bodies(wm).size() == COUNT,"refresh count")
	wm.update_streaming(Vector3(-11582,100,1139),true)
	await process_frame
	_check(_bodies(wm).is_empty(),"unloaded")
	wm.update_streaming(site,true)
	await physics_frame
	await physics_frame
	_check(_bodies(wm).size() == COUNT,"reloaded")
	print("COVACHOS_COAST failures=",failures)
	quit(0 if failures == 0 else 1)

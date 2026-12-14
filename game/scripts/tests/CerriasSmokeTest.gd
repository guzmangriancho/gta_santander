extends SceneTree
## Verify the additional coastal relief through the game's real physics.
const ZONE := "costa_quebrada/cerrias_lastras"
const COUNT := 27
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
	for path: String in ["06_05.png", "07_05.png", "06_06.png", "07_06.png", "08_06.png"]:
		var source := "res://pilot_coastal_materials/costa-mapa/"+path
		var raw := Image.load_from_file(source)
		var imported := (load(source) as Texture2D).get_image()
		_check(raw.get_size() == Vector2i(512,512) and imported.get_data() == raw.get_data(), "packed mask channels: " + path)
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	var site := Vector3(-10932,12,-885)
	wm._near_radius = 750.0
	wm._mid_radius = 950.0
	wm.update_streaming(site,true)
	await physics_frame
	await physics_frame
	var bodies := _bodies(wm)
	_check(bodies.size() == COUNT, "bench count")
	var space := wm.get_world_3d().direct_space_state
	# Existing sand and the east-west rock rims, plus water in the bay.
	for row: Array in [[435,512,1.,7.],[467,511,.2,5.],[495,523,2.,8.],[397,527,3.,10.],
			[453,540,5.,14.],[452,473,.2,5.],[431,449,1.,7.],[567,573,.2,6.],[540,415,-7.,-.25], [151,13,2.,11.], [234,109,2.,9.], [187,87,-8.,-.8]]:
		var x: float = -11302.0 + float(row[0])*740.0/900.0
		var z: float = -1255.0 + float(row[1])*740.0/900.0
		var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(x,60,z),Vector3(x,-9,z),1))
		var y: float = -999.0 if hit.is_empty() else (hit.position as Vector3).y
		_check(y >= float(row[2]) and y <= float(row[3]), "native terrain at %s,%s: %.2f m" % [row[0],row[1],y])
	var water := wm._overview._sea_mi.material_override as ShaderMaterial
	var pages := water.get_shader_parameter("coast_page_masks") as Texture2DArray
	_check(pages != null and pages.get_layers() >= 3 and pages.get_width() == 274, "sparse atlas retains 1 m Cerrías mask samples")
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
	wm.update_streaming(Vector3(-1500,100,-1300),true)
	await process_frame
	_check(_bodies(wm).is_empty(),"unloaded")
	wm.update_streaming(site,true)
	await physics_frame
	await physics_frame
	_check(_bodies(wm).size() == COUNT,"reloaded")
	print("CERRIAS_COAST failures=",failures)
	quit(0 if failures == 0 else 1)

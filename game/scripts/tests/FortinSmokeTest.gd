extends SceneTree
## Verify El Fortín: restored intertidal flat, preserved knoll, beach and open water.
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func _check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	if not ok:
		failures += 1

func _ray(space: PhysicsDirectSpaceState3D, u: float, v: float) -> float:
	var x := -7894.0 + u*900.0/700.0
	var z := -1835.0 + v*900.0/700.0
	var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(x,60,z),Vector3(x,-12,z),1))
	return -999.0 if hit.is_empty() else (hit.position as Vector3).y

func _run() -> void:
	var source := "res://pilot_coastal_materials/costa-mapa/14_05.png"
	var raw := Image.load_from_file(source)
	var imported := (load(source) as Texture2D).get_image()
	_check(raw.get_size() == Vector2i(512,512) and imported.get_data() == raw.get_data(), "packed mask channels: 14_05.png")
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius = 800.0
	wm._mid_radius = 1000.0
	var site := Vector3(-7310,10,-1420)
	wm.update_streaming(site,true)
	await physics_frame
	await physics_frame
	var space := wm.get_world_3d().direct_space_state
	for row: Array in [[460,320,-4.,3.],[478,340,-4.,3.],[465,325,-7.,.5],[460,385,-1.,3.],[400,320,-1.,3.],[505,295,-9.,-.5]]:
		var y := _ray(space,float(row[0]),float(row[1]))
		_check(y >= float(row[2]) and y <= float(row[3]), "native terrain at %s,%s: %.2f m" % [row[0],row[1],y])
	var top := -99.0
	var emerged := 0
	for u in range(445,491,5):
		for v in range(295,366,5):
			var y := _ray(space,float(u),float(v))
			top = maxf(top,y)
			if y > 0.:
				emerged += 1
	_check(top >= 1. and emerged >= 3 and emerged <= 60, "patchy intertidal flat: max %.2f m, %d emerged rays" % [top,emerged])
	wm.update_streaming(Vector3(-1500,100,-1300),true)
	await process_frame
	wm.update_streaming(site,true)
	await physics_frame
	await physics_frame
	var again := _ray(space,460,320)
	_check(again >= -4. and again <= 3., "flat after reload: %.2f m" % again)
	print("FORTIN_COAST failures=",failures)
	quit(0 if failures == 0 else 1)

extends SceneTree
## Verify La Maruca: restored rock reef off the point, beach strip preserved, bay water open.
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func _check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	if not ok:
		failures += 1

func _ray(space: PhysicsDirectSpaceState3D, u: float, v: float) -> float:
	var x := -3200.0 + u
	var z := -2180.0 + v
	var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(x,60,z),Vector3(x,-12,z),1))
	return -999.0 if hit.is_empty() else (hit.position as Vector3).y

func _run() -> void:
	var source := "res://pilot_coastal_materials/costa-mapa/23_03.png"
	var raw := Image.load_from_file(source)
	var imported := (load(source) as Texture2D).get_image()
	_check(raw.get_size() == Vector2i(512,512) and imported.get_data() == raw.get_data(), "packed mask channels: 23_03.png")
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius = 800.0
	wm._mid_radius = 1000.0
	var site := Vector3(-2870,10,-2110)
	wm.update_streaming(site,true)
	await physics_frame
	await physics_frame
	var space := wm.get_world_3d().direct_space_state
	for row: Array in [[398,20,.5,2.5],[433,45,.5,2.5],[448,40,1.,3.],[428,50,-3.,-.2],[300,150,-9.,-.2],[350,240,3.,6.]]:
		var y := _ray(space,float(row[0]),float(row[1]))
		_check(y >= float(row[2]) and y <= float(row[3]), "native terrain at %s,%s: %.2f m" % [row[0],row[1],y])
	var top := -99.0
	var emerged := 0
	for u in range(408,444,5):
		for v in range(35,66,5):
			var y := _ray(space,float(u),float(v))
			top = maxf(top,y)
			if y > 0.:
				emerged += 1
	_check(top >= 1. and top <= 3.5 and emerged >= 3 and emerged <= 39, "patchy reef: max %.2f m, %d emerged rays" % [top,emerged])
	wm.update_streaming(Vector3(-1500,100,-1300),true)
	await process_frame
	wm.update_streaming(site,true)
	await physics_frame
	await physics_frame
	var again := _ray(space,433,45)
	_check(again >= .5 and again <= 2.5, "reef after reload: %.2f m" % again)
	print("MARUCA_COAST failures=",failures)
	quit(0 if failures == 0 else 1)

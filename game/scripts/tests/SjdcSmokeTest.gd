extends SceneTree
## Verify San Juan de la Canal: restored sand apron texture, terrain untouched.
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
	# The OSM beach apron spans world x -7534..-7354, z -1465..-1306 inside
	# page 14_05 (page origin x -7692, z -1560; 512 texels per 500 m).
	var sand := 0
	for tz in range(90,270):
		for tx in range(150,360):
			var wx := -7692.0 + (float(tx)+.5)*500.0/512.0
			var wz := -1560.0 + (float(tz)+.5)*500.0/512.0
			var u := (wx+7894.0)*700.0/900.0
			var v := (wz+1835.0)*700.0/900.0
			if u > 285. and u < 415. and v > 290. and v < 410. and raw.get_pixel(tx,tz).a8 > 100:
				sand += 1
	_check(sand > 8000, "sand apron texels: %d" % sand)
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius = 800.0
	wm._mid_radius = 1000.0
	var site := Vector3(-7444,10,-1600)
	wm.update_streaming(site,true)
	await physics_frame
	await physics_frame
	var space := wm.get_world_3d().direct_space_state
	# Beach, reef rim and backing terrace keep their accepted heights.
	for row: Array in [[350,350,0.,5.],[320,330,1.,7.],[390,395,0.,5.],[200,100,0.,4.],[300,160,35.,52.],[520,300,-9.,-.5]]:
		var y := _ray(space,float(row[0]),float(row[1]))
		_check(y >= float(row[2]) and y <= float(row[3]), "native terrain at %s,%s: %.2f m" % [row[0],row[1],y])
	print("SJDC_COAST failures=",failures)
	quit(0 if failures == 0 else 1)

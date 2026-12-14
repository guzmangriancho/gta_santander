extends SceneTree

var fail := 0

func _initialize() -> void:
	call_deferred("_run")

func _check(ok: bool, msg: String) -> void:
	print("PASS " if ok else "FAIL ", msg)
	if not ok:
		fail += 1

func _run() -> void:
	for page in ["23_03", "24_03", "25_02"]:
		var path := "res://pilot_coastal_materials/costa-mapa/%s.png" % page
		var raw := Image.load_from_file(path)
		var imported := (load(path) as Texture2D).get_image()
		_check(raw.get_size() == Vector2i(512, 512) and raw.get_data() == imported.get_data(), "atlas " + page)
	for row in [["23_03",430,305,225,1],["23_03",476,357,190,1],["23_03",420,326,200,3],["24_03",175,140,210,1],["24_03",209,121,220,3],["25_02",203,164,150,1],["25_02",162,218,210,1]]:
		var im := Image.load_from_file("res://pilot_coastal_materials/costa-mapa/%s.png" % row[0])
		var col := im.get_pixel(row[1],row[2]); var actual := col.g8 if row[4] == 1 else col.a8
		_check(actual >= row[3], "atlas sample %s: %d" % [str(row), actual])
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._mid_radius = 1350.
	wm._near_radius = 1250.
	wm.update_streaming(Vector3(-2410,10,-2480), true)
	await physics_frame
	await physics_frame
	var state := wm.get_world_3d().direct_space_state
	for row in [[-2767.23,-2260.11,.3,3.],[-2777.29,-2240.0,.8,4.],[-2749.86,-2290.29,-8.,-2.],[-2721.29,-2208.29,.15,2.],[-2517.11,-2435.34,.1,3.],[-2522.31,-2425.31,.4,3.],[-2488.14,-2445.0,1.,4.],[-1994.86,-2901.5,.1,3.]]:
		var hit := state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(row[0],60,row[1]),Vector3(row[0],-12,row[1]),1))
		var y := -99. if hit.is_empty() else (hit.position as Vector3).y
		_check(y >= row[2] and y <= row[3], "collision at %.2f, %.2f: %.2f m" % [row[0],row[1],y])
	print("MONTE_COAST failures=", fail)
	quit(0 if fail == 0 else 1)

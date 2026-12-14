extends SceneTree
## Verify the restored Urros de Liencres and the preserved Portío beach through real physics.
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func _check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	if not ok:
		failures += 1

func _ray(space: PhysicsDirectSpaceState3D, u: float, v: float) -> float:
	var x := -10769.0 + u*760.0/700.0
	var z := -1500.0 + v*760.0/700.0
	var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(x,60,z),Vector3(x,-12,z),1))
	return -999.0 if hit.is_empty() else (hit.position as Vector3).y

func _run() -> void:
	for path: String in ["07_05.png", "08_05.png", "09_05.png"]:
		var source := "res://pilot_coastal_materials/costa-mapa/"+path
		var raw := Image.load_from_file(source)
		var imported := (load(source) as Texture2D).get_image()
		_check(raw.get_size() == Vector2i(512,512) and imported.get_data() == raw.get_data(), "packed mask channels: " + path)
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius = 900.0
	wm._mid_radius = 1100.0
	var site := Vector3(-10389,12,-1200)
	wm.update_streaming(site,true)
	await physics_frame
	await physics_frame
	var space := wm.get_world_3d().direct_space_state
	# Restored rock groups, the open channels, the untouched bay and beach.
	for row: Array in [[65,150,18.,35.],[100,170,5.,25.],[170,148,3.,12.],[120,160,-7.,0.],
			[594,65,10.,22.],[620,150,-7.,0.],[300,460,-.5,3.],[330,500,0.,5.],
			[420,300,-7.,0.],[655,250,5.,25.]]:
		var y := _ray(space,float(row[0]),float(row[1]))
		_check(y >= float(row[2]) and y <= float(row[3]), "native terrain at %s,%s: %.2f m" % [row[0],row[1],y])
	var water := wm._overview._sea_mi.material_override as ShaderMaterial
	var pages := water.get_shader_parameter("coast_page_masks") as Texture2DArray
	_check(pages != null and pages.get_layers() >= 3 and pages.get_width() == 274, "sparse atlas retains 1 m Portío mask samples")
	wm.update_streaming(Vector3(-1500,100,-1300),true)
	await process_frame
	wm.update_streaming(site,true)
	await physics_frame
	await physics_frame
	var again := _ray(space,65,150)
	_check(again >= 18. and again <= 35., "Urro Mayor after reload: %.2f m" % again)
	print("PORTIO_COAST failures=",failures)
	quit(0 if failures == 0 else 1)

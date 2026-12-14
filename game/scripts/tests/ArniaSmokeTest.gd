extends SceneTree
## Verify the restored Arnía island and abrasion platform, and the preserved beach, through real physics.
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func _check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	if not ok:
		failures += 1

func _ray(space: PhysicsDirectSpaceState3D, u: float, v: float) -> float:
	var x := -9873.0 + u*1000.0/700.0
	var z := -2055.0 + v*1000.0/700.0
	var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(x,60,z),Vector3(x,-12,z),1))
	return -999.0 if hit.is_empty() else (hit.position as Vector3).y

func _run() -> void:
	for path: String in ["10_04.png", "10_05.png", "11_04.png", "11_05.png"]:
		var source := "res://pilot_coastal_materials/costa-mapa/"+path
		var raw := Image.load_from_file(source)
		var imported := (load(source) as Texture2D).get_image()
		_check(raw.get_size() == Vector2i(512,512) and imported.get_data() == raw.get_data(), "packed mask channels: " + path)
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius = 900.0
	wm._mid_radius = 1100.0
	var site := Vector3(-9373,15,-1600)
	wm.update_streaming(site,true)
	await physics_frame
	await physics_frame
	var space := wm.get_world_3d().direct_space_state
	# Restored island, platform and rock knoll; open water; untouched beach and cliff.
	for row: Array in [[327,215,3.,9.],[400,220,-7.,0.],[250,445,1.,6.],[145,480,4.,12.],
			[370,435,8.,20.],[430,420,-.5,3.],[470,480,0.,4.],[600,540,35.,50.],[240,452,-7.,.5],[310,440,-2.,1.],[180,472,-7.,.5]]:
		var y := _ray(space,float(row[0]),float(row[1]))
		_check(y >= float(row[2]) and y <= float(row[3]), "native terrain at %s,%s: %.2f m" % [row[0],row[1],y])
	var water := wm._overview._sea_mi.material_override as ShaderMaterial
	var pages := water.get_shader_parameter("coast_page_masks") as Texture2DArray
	_check(pages != null and pages.get_layers() >= 3 and pages.get_width() == 274, "sparse atlas retains 1 m Arnía mask samples")
	wm.update_streaming(Vector3(-1500,100,-1300),true)
	await process_frame
	wm.update_streaming(site,true)
	await physics_frame
	await physics_frame
	var again := _ray(space,327,215)
	_check(again >= 3. and again <= 9., "island after reload: %.2f m" % again)
	print("ARNIA_COAST failures=",failures)
	quit(0 if failures == 0 else 1)

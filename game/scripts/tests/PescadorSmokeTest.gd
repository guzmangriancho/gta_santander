extends SceneTree
## Verify El Pescador: restored rocky NW edge, cove sand, cliff flank and open water.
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
	var source := "res://pilot_coastal_materials/costa-mapa/23_04.png"
	var raw := Image.load_from_file(source)
	var imported := (load(source) as Texture2D).get_image()
	_check(raw.get_size() == Vector2i(512,512) and imported.get_data() == raw.get_data(), "packed mask channels: 23_04.png")
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius = 800.0
	wm._mid_radius = 1000.0
	var site := Vector3(-3038,10,-1924)
	wm.update_streaming(site,true)
	await physics_frame
	await physics_frame
	var space := wm.get_world_3d().direct_space_state
	for row: Array in [[165,215,.3,3.],[185,210,.3,3.],[188,215,.5,2.],[178,245,.5,2.],[173,200,.5,2.],[162,256,.5,4.],[170,242,.3,3.5],[150,235,4.,8.],[225,280,-9.,-.2],[100,250,8.,16.]]:
		var y := _ray(space,float(row[0]),float(row[1]))
		_check(y >= float(row[2]) and y <= float(row[3]), "native terrain at %s,%s: %.2f m" % [row[0],row[1],y])
	wm.update_streaming(Vector3(-1500,100,-1300),true)
	await process_frame
	wm.update_streaming(site,true)
	await physics_frame
	await physics_frame
	var again := _ray(space,165,215)
	_check(again >= .3 and again <= 3., "rock edge after reload: %.2f m" % again)
	print("PESCADOR_COAST failures=",failures)
	quit(0 if failures == 0 else 1)

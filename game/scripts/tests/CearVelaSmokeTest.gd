extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/CearVelaSmokeTest.gd
const HOME := Vector2i(31,11)
const FOCUS := Vector3(835,8,19)
var wm: WorldManager
var fails := 0

func _initialize() -> void:
	call_deferred("_run")

func _check(ok: bool, label: String) -> void:
	if not ok: fails += 1
	print("PASS " if ok else "FAIL ", label)

func _load(where: Vector3) -> void:
	wm.update_streaming(where,true)
	for i in range(10): await physics_frame

func _route(points: PackedVector3Array, label: String) -> Vector4:
	var player := PedestrianController.new()
	root.add_child(player)
	player.set_active(true)
	player._walk_toggled = true
	var first := points[0]
	var state := root.world_3d.direct_space_state
	var hit := state.intersect_ray(PhysicsRayQueryParameters3D.create(first + Vector3.UP*1.5,first - Vector3.UP*3,7))
	if hit.is_empty():
		player.queue_free()
		print("MISS starting surface: ", first)
		return Vector4.ZERO
	player.position = (hit.position as Vector3) + Vector3.UP*.043
	for k in range(10): await physics_frame
	var key := InputEventKey.new()
	key.physical_keycode = KEY_W
	key.pressed = true
	Input.parse_input_event(key)
	Input.flush_buffered_events()
	var reached := 0
	var stalled := 0
	var last := player.position
	var frames := 0
	for i in range(1, points.size()):
		var dest := Vector2(points[i].x,points[i].z)
		var limit := ceili(Vector2(points[i-1].x,points[i-1].z).distance_to(dest)*190)+180
		for k in range(limit):
			var delta := dest-Vector2(player.position.x,player.position.z)
			if delta.length() < .23:
				reached = i
				break
			player._cam_yaw = atan2(-delta.x,-delta.y)
			frames += 1
			await physics_frame
			if Vector2(player.position.x-last.x,player.position.z-last.z).length() < .008 and player.is_on_floor():
				stalled += 1
			else:
				stalled = 0
			last = player.position
			if stalled > 40:
				break
		if reached != i:
			print("BLOCK ", label, " target ", i, " ", points[i], " actor ", player.position, " v ", player.velocity)
			for j in range(player.get_slide_collision_count()):
				var col := player.get_slide_collision(j)
				print("  obstacle ",col.get_collider(), " ",col.get_position(), " ",col.get_normal())
			break
	key = InputEventKey.new()
	key.physical_keycode = KEY_W
	Input.parse_input_event(key)
	Input.flush_buffered_events()
	for j in range(125): await physics_frame
	var on_floor := player.is_on_floor()
	print("ROUTE ",label, " ",reached,"/",points.size()-1," floor=",on_floor," frames=",frames)
	player.queue_free()
	await physics_frame
	return Vector4(reached,1 if on_floor else 0,frames,0)

func item_at(p:Vector3,v:Vector3,mask:int) -> Dictionary:
	return root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(p,v,mask))

func site_id(hit:Dictionary) -> String:
	if hit.is_empty():return ""
	return str(hit.collider.get_meta("placed_item",{}).get("id",""))

func pair(points:PackedVector3Array, label:String) -> void:
	var r:=await _route(points,label)
	_check(r.x==points.size()-1 and r.y==1,label)
	points.reverse()
	r=await _route(points,label+" reverse")
	_check(r.x==points.size()-1 and r.y==1,label+" reverse")

func item_count(ch:WorldChunk, prefix:String) -> int:
	return ch.get_placed_zone_items().filter(func(a:Dictionary)->bool:return str(a.get("id","")).begins_with(prefix)).size()

const ASSET: String = "cear_vela"
const ORIGIN := Vector3(828,0,-34)
const YAW := deg_to_rad(-9.974)

func at(x:float,y:float,z:float) -> Vector3:
	return ORIGIN+Vector3(x,y,z).rotated(Vector3.UP,YAW)

func down(x:float,z:float,y:float,low:float,mask:int=7)->Dictionary:
	return item_at(at(x,y,z),at(x,low,z),mask)

func placed(prefix:String)->int:
	var count:=0
	for ch:WorldChunk in wm._loaded_chunks.values():
		count+=item_count(ch,prefix)
	return count

func ours(h:Dictionary)->bool:
	return site_id(h)==ASSET

func mark(h:Dictionary,y:float,eps:float)->bool:
	return not h.is_empty() and absf(h.position.y-y)<eps

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=309; wm._mid_radius=420; wm._unload_radius=476; wm._auto_facade_radius=120
	await _load(FOCUS)
	_check(placed(ASSET)==1,"una sede colocada, sin vehículos")
	_check(placed("darsena_molnedo_c_31_11")==1 and placed("palacio_festivales")==1 and placed("nautica_planetario")==5,"dársena, Palacio y Escuela conservados")
	var h:=down(13,11,18,11.5,4)
	_check(ours(h) and mark(h,14.75,.12),"centro de la bóveda norte")
	h=down(9,3,18,11.,4)
	_check(ours(h) and mark(h,12.54,.34),"la bóveda baja hacia la calle")
	for z in [32.,54.]:
		h=down(19.75,z,18,11.,4)
		_check(ours(h) and mark(h,13.58,.10),"cresta y lucernario z=%s"%z)
	_check(not ours(down(36.2,40.,15.,4.4,4)),"sin cubierta fuera del perímetro este")
	_check(ours(item_at(at(2.,6.5,46.),at(9.,6.5,46.),4)),"cristalera oeste cerrada")
	_check(ours(item_at(at(37.,7.5,42.),at(31.,7.5,42.),4)),"fachada este cerrada")
	_check(ours(item_at(at(22.,9.0,75.),at(22.,9.0,70.),4)),"testero sur cerrado")
	_check(ours(item_at(at(-12.,3.55,45.),at(-7.5,3.55,45.),4)),"muro de la rampa con colisión")
	for p in [Vector3(-13,3.87,16),Vector3(-13,3.31,30),Vector3(-13,2.71,44),Vector3(-13,2.24,54),Vector3(-13,1.88,61)]:
		h=down(p.x,p.z,5.,.7)
		_check(ours(h) and mark(h,p.y,.18),"pendiente continua %s"%p.z)
	_check(not ours(down(42.,35.,9.,1.)),"el paseo este conserva suelo nativo")
	_check(not ours(down(21.,-9.,9.,1.)),"Germán Gamazo conserva suelo nativo")
	await pair(PackedVector3Array([at(-4.0,4.0,11.5),at(-8.8,3.90,13.1),at(-12.75,3.85,15.25),at(-13,3.59,23.0)]),"conexión desde el muelle al comienzo de la rampa")
	await pair(PackedVector3Array([at(-13,3.87,15.7),at(-13,3.55,24.),at(-13,3.22,32.),at(-13,2.7,44.),at(-13,2.24,54.),at(-13,1.9,61.)]),"rampa de Prácticos de extremo a extremo")
	await pair(PackedVector3Array([at(-6.2,4.12,19.9),at(-6.2,4.12,27.5),at(1.5,4.12,29.2),at(2.,4.12,43.),at(2.,4.12,60.),at(2.,4.12,74.),at(11.,4.1,77.8),at(32.,4.1,77.8)]),"patio y frente del CEAR")
	await pair(PackedVector3Array([at(38.,4.23,13.),at(38.,4.23,25.),at(38.,4.23,47.),at(38.,4.23,64.),at(37.,4.24,76.)]),"paseo público hacia Gamazo")
	wm.toggle_layer("buildings"); await physics_frame
	var ch:WorldChunk=wm._loaded_chunks[HOME]
	_check(not ch._buildings_mi.visible and ours(down(-13.,39.,7.,1.)),"F1 mantiene colisión de la rampa")
	wm.toggle_layer("buildings"); wm.reload_asset_zones(); await _load(FOCUS)
	_check(placed(ASSET)==1 and placed("darsena_molnedo_c_31_11")==1,"F5 sin duplicados")
	await _load(Vector3(-1600,20,500));_check(not wm._loaded_chunks.has(HOME),"descarga del chunk")
	await _load(FOCUS);_check(placed(ASSET)==1,"recarga de la ubicación")
	print("CEAR_RESULT failures=",fails)
	quit(1 if fails else 0)

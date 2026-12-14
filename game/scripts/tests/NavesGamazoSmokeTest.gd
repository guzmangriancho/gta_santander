extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/NavesGamazoSmokeTest.gd
const HOME := Vector2i(31,11)
const FOCUS := Vector3(1072,9,-22)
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

const ASSET: String = "naves_gamazo"
const ORIGIN := Vector3(1057.14,0,-39.80)
const YAW := deg_to_rad(-10.52)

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
	_check(placed("palacio_festivales")==1 and placed("cear_vela")==1 and placed("darsena_molnedo_c_31_11")==1,"Palacio, CEAR y muelle conservados")
	for p in [Vector3(19,12.98,4.33),Vector3(19,13.81,14.205),Vector3(35,11.60,19.)]:
		var h:=down(p.x,p.z,17.,10.8,4)
		_check(ours(h) and mark(h,p.y,.09),"dos cubiertas de distinta altura y lucernario %s"%p)
	_check(not ours(down(19,22,17,8.8,4)),"sin cubierta fuera de la nave")
	_check(ours(down(-1.6,6,14,8,4)),"marquesina en voladizo")
	_check(ours(item_at(at(-2,6.9,5.5),at(1,6.9,5.5),4)),"puerta oeste cerrada")
	_check(ours(item_at(at(24.5,6.9,22.),at(24.5,6.9,19.),4)),"vano sur cerrado")
	_check(ours(item_at(at(43.8,6.9,3.2),at(41,6.9,3.2),4)),"vano este cerrado")
	_check(ours(item_at(at(-3,6.2,1.8),at(-3,6.2,-.6),4)),"muro de contención oeste")
	for p in [Vector3(-1,5.42,5.5),Vector3(-2,5.42,15),Vector3(22.6,5.22,26.6),Vector3(25.6,5.42,21.05),Vector3(42.5,5.42,13)]:
		var h:=down(p.x,p.z,7.9,3.8)
		_check(ours(h) and mark(h,p.y,.40),"cota de paso %s"%p)
	_check(not ours(down(-13.,15.,8.,2.)),"calzada oeste no tapada")
	_check(not ours(down(49.,13.,8.,2.)),"calzada este no tapada")
	await pair(PackedVector3Array([at(-12.,5.9,6.1),at(-9,5.7,6.1),at(-5.1,5.4,6.1),at(-.65,5.42,5.5)]),"acceso principal desde la acera oeste")
	await pair(PackedVector3Array([at(-.65,5.42,5.5),at(-2.,5.42,14),at(-2.1,5.42,21.1),at(6,5.42,21.1),at(17.2,5.42,21.1),at(24.4,5.42,20.32)]),"vuelta de la plaza y paso junto al banco")
	await pair(PackedVector3Array([at(22.52,4.76,34.4),at(22.65,5.21,27),at(22.7,5.42,21.1),at(24.4,5.42,20.29)]),"acceso desde Ballesteros entre los dos parterres")
	await pair(PackedVector3Array([at(37.8,4.99,25.2),at(39.3,5.28,22.1),at(42.7,5.4,18.7),at(42.8,5.4,10),at(42.58,5.42,3.1)]),"esquina este y segundo testero")
	wm.toggle_layer("buildings"); await physics_frame
	var ch:WorldChunk=wm._loaded_chunks[HOME]
	_check(not ch._buildings_mi.visible and ours(down(-1.,5.5,7.,3.)),"F1 mantiene el paso peatonal")
	wm.toggle_layer("buildings"); wm.reload_asset_zones(); await _load(FOCUS)
	_check(placed(ASSET)==1 and placed("cear_vela")==1,"F5 sin duplicados")
	await _load(Vector3(-1600,20,500));_check(not wm._loaded_chunks.has(HOME),"descarga del chunk")
	await _load(FOCUS);_check(placed(ASSET)==1,"recarga de la ubicación")
	print("ENAIRE_RESULT failures=",fails)
	quit(1 if fails else 0)

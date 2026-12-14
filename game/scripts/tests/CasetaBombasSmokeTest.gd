extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/CasetaBombasSmokeTest.gd
const HOME := Vector2i(31,11)
const FOCUS := Vector3(1005,6,13)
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

const ASSET: String = "caseta_bombas"
const ORIGIN := Vector3(994.819,0,5.409)
const YAW := deg_to_rad(-10.0018473)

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

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=309; wm._mid_radius=420; wm._unload_radius=476
	await _load(FOCUS)
	_check(placed(ASSET)==1,"una sola caseta exterior")
	_check(placed("duna_zaera")==1 and placed("cear_vela")==1,"Duna, dique y CEAR conservados")
	_check(ours(down(10,5.55,15.,5.)),"cubierta con colisión")
	_check(ours(item_at(at(-2,5.4,5.55),at(.4,5.4,5.55),4)),"la arquería acristalada no deja entrar")
	_check(ours(item_at(at(10,5.4,12.3),at(10,5.4,10.6),4)),"la fachada del foso no deja entrar")
	_check(ours(item_at(at(23.1,5.4,5.55),at(21.2,5.4,5.55),4)),"el hastial este no deja entrar")
	_check(site_id(down(10,17.1,8.,0.))=="duna_zaera","vaso de Gamazo conservado")
	for z in [-2.4, 12.18, 13.0]:
		var healthy:=true
		for x in [-2., 2., 10., 17., 23.]:
			var h:=down(x,z,8.,0.)
			healthy=healthy and not h.is_empty() and not ours(h) and h.position.y>2.25 and h.position.y<4.7
		_check(healthy,"suelo accesible en la banda %.2f"%z)
	await pair(PackedVector3Array([at(-11,4.,5.8),at(-7,4.,5.8),at(-2,4.,5.8)]),"acceso al hastial de tres arcos")
	await pair(PackedVector3Array([at(-3,4.,-2.4),at(2,4.,-2.4),at(9,4.,-2.4),at(16,4.,-2.4),at(23,4.,-2.4)]),"paseo del lado de la calle")
	await pair(PackedVector3Array([at(-2,4.,12.18),at(2,4.,12.18),at(9,4.,12.18),at(16,4.,12.18),at(23,4.,12.18)]),"paso entre la caseta y el foso")
	wm.reload_asset_zones(); await _load(FOCUS)
	_check(placed(ASSET)==1 and placed("duna_zaera")==1,"F5 sin duplicados")
	await _load(Vector3(-1600,20,500));_check(not wm._loaded_chunks.has(HOME),"descarga del chunk")
	await _load(FOCUS);_check(placed(ASSET)==1,"recarga de la ubicación")
	print("CASETA_RESULT failures=",fails)
	quit(1 if fails else 0)

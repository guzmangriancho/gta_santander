extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MadrazoSmokeTest.gd
const HOME := Vector2i(30,12)
const FOCUS := Vector3(368.012,18,-314.673)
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
		var limit := ceili(Vector2(points[i-1].x,points[i-1].z).distance_to(dest)*350)+180
		for k in range(limit):
			var delta := dest-Vector2(player.position.x,player.position.z)
			if delta.length() < .23:
				reached = i
				break
			player._cam_yaw = atan2(-delta.x,-delta.y)
			frames += 1
			await physics_frame
			if Vector2(player.position.x-last.x,player.position.z-last.z).length() < .0015 and player.is_on_floor():
				stalled += 1
			else:
				stalled = 0
			last = player.position
			if stalled > 80:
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

const ASSET: String = "centro_madrazo"
const ORIGIN := Vector3(368.012,0,-314.673)
const YAW := 0.109618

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
	wm=WorldManager.new();root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=309;wm._mid_radius=420;wm._unload_radius=476
	await _load(FOCUS)
	_check(wm._loaded_chunks.has(HOME),"c_30_12 cargado")
	_check(placed(ASSET)==1,"un solo edificio colocado")
	for i in [-19.,-16.4,-12.1,-8.2]:
		var st:=down(-7.2,i,25.,13.,7)
		_check(ours(st) and st.position.y>16.3 and st.position.y<17.6,"rampa continua sin cubierta genérica en z=%s (%s)"%[i,st.get("position")])
	var market:=down(4.2,-19.,29.,12.)
	_check(not market.is_empty() and not ours(market) and absf(market.position.y-18.234)<.025,"cubierta nativa del mercado conservada")
	var deck:=down(-3.65,-15.,21.,13.)
	_check(ours(deck) and absf(deck.position.y-18.259)<.024,"desembarco enrasado con la plaza")
	var portal:=down(1.65,4.25,20.,13.)
	_check(ours(portal) and absf(portal.position.y-18.278)<.025,"suelo transitable bajo el pórtico")
	_check(ours(item_at(at(3.8,19.2,4.25),at(6.1,19.2,4.25),4)),"puerta sólida al final del acceso")
	_check(item_at(at(-1.25,19.58,4.25),at(3.8,19.58,4.25),4).is_empty(),"arcada central realmente abierta")
	await pair(PackedVector3Array([at(-10.5,15.6,-19.),at(-9.3,15.7,-19.),at(-3.56,18.27,-19.),at(-3.05,18.26,-6.8),at(-2.13,18.26,.2),at(-1.34,18.26,4.25),at(3.40,18.28,4.25)]),"acera por escalera y al pórtico")
	await pair(PackedVector3Array([at(-10.6,15.3,-9.2),at(-9.04,15.45,-9.2),at(-4.0,18.26,-9.2),at(-3.11,18.26,-6.9),at(-2.02,18.26,1.3),at(-1.11,18.26,4.25),at(3.32,18.28,4.25)]),"subida por el otro tramo de la escalera")
	await pair(PackedVector3Array([at(-2.10,18.26,-3.5),at(-2.1,18.26,5.6),at(-1.45,18.26,9.5),at(3.5,18.26,11.0),at(4.52,18.26,16.80),at(8.3,18.26,16.80)]),"bordear el pórtico hacia el ala sur")
	wm.reload_asset_zones();await _load(FOCUS)
	_check(placed(ASSET)==1,"F5 sin duplicados")
	await _load(Vector3(-1600,20,500));_check(not wm._loaded_chunks.has(HOME),"descarga del chunk")
	await _load(FOCUS);_check(placed(ASSET)==1,"recarga de la ubicación")
	print("MADRAZO_RESULT failures=",fails)
	quit(1 if fails else 0)

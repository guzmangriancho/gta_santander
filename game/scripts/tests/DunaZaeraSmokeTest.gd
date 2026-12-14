extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/DunaZaeraSmokeTest.gd
const HOME := Vector2i(31,11)
const FOCUS := Vector3(920,8,39)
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

const ASSET: String = "duna_zaera"
const ORIGIN := Vector3(846,0,60)
const YAW := deg_to_rad(-10.8)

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
	wm._near_radius=309; wm._mid_radius=420; wm._unload_radius=476
	await _load(FOCUS)
	_check(placed(ASSET)==1,"una Duna colocada, sin vehículos")
	_check(placed("palacio_festivales")==1 and placed("cear_vela")==1,"Palacio y CEAR conservados")
	for p in [Vector3(6.,4.14,23.5),Vector3(46.,6.02,7.5),Vector3(61.,5.87,5.),Vector3(95.,3.32,10.8),Vector3(116.,3.27,-2.)]:
		var h:=down(p.x,p.z,13.,-.5)
		_check(ours(h) and mark(h,p.y,.20),"cota de terraza o paseo %s: %s"%[p,h.get("position")])
	_check(not ours(down(60,-13.,9.,-3.)),"varadero y rampa nativa fuera de la actuación")
	_check(down(54,30,7,-.3).is_empty(),"sin terreno emergente después del cantil")
	_check(ours(item_at(at(61,4.28,24),at(61,4.28,18.5),4)),"barandilla de mar con colisión")
	await pair(PackedVector3Array([at(-4,4.15,21.),at(2,4.14,21.),at(5.6,4.14,25.0),at(18,4.10,24.7),at(38,3.90,21.77),at(59,3.68,19.0),at(77,3.51,15.7),at(96,3.32,9.8),at(108,3.27,5.45),at(116,3.27,-.2)]),"paseo al pie de las gradas hasta la proa")
	await pair(PackedVector3Array([at(-3,4.14,-2.75),at(3.7,4.19,-2.75),at(5.4,4.70,1.30),at(5.45,5.12,5.0),at(5.8,5.74,10.),at(5.8,6.29,13.6),at(7.55,6.34,13.65),at(9.7,6.30,12.95),at(14.6,6.26,11.64),at(21,6.24,11.1)]),"rampa oeste a la terraza")
	await pair(PackedVector3Array([at(48.48,3.80,20.8),at(48.48,3.80,19.85),at(48.43,4.94,13.8),at(48.43,5.99,8.),at(48.48,6.0,5.9)]),"escalera central")
	await pair(PackedVector3Array([at(90.76,3.36,11.35),at(90.75,3.36,10.62),at(90.76,4.46,5.75),at(90.75,5.56,.5),at(90.75,5.56,-1.25)]),"escalera este")
	var rim := down(75,-45.05,8.,.10)
	var middle := down(75,-55.0,8.,.10)
	_check(ours(rim) and ours(middle) and rim.position.y-middle.position.y>2.6,"vaso y gradas de sillería del dique")
	_check(ours(item_at(at(65,4.36,-43),at(65,4.36,-47),4)),"el remate del dique protege al peatón")
	await pair(PackedVector3Array([at(35,4.,-37),at(70,4.,-37),at(100,4.,-37),at(135,4.,-37)]),"explanada junto al dique")
	wm.reload_asset_zones(); await _load(FOCUS)
	_check(placed(ASSET)==1 and placed("cear_vela")==1,"F5 sin duplicados")
	await _load(Vector3(-1600,20,500));_check(not wm._loaded_chunks.has(HOME),"descarga del chunk")
	await _load(FOCUS);_check(placed(ASSET)==1,"recarga de la ubicación")
	print("DUNA_RESULT failures=",fails)
	quit(1 if fails else 0)

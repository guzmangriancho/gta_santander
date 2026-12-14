extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/PuntalReginasSmokeTest.gd
const HOME := Vector2i(34,10)
const FOCUS := Vector3(2311,2,550)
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

const ENTRY := Vector3(2334.2,0,505.0)
const DIRECTION := Vector3(-.535,0,.844863895)
const CROSS := Vector3(-.844863895,0,-.535)

func at(x:float,y:float,z:float) -> Vector3:
	return ENTRY+DIRECTION*x+Vector3.UP*y+CROSS*z

const ID := "puntal_los_reginas_embarcadero"

func deck(x:float,z:float,h:float,label:String) -> void:
	var r:=item_at(at(x,h+.56,z),at(x,h-.19,z),7)
	_check(site_id(r)==ID and absf(r.position.y-h)<.026,label)

func barrier(x:float,h:float,s:float) -> bool:
	return site_id(item_at(at(x,h,0),at(x,h,s*1.6),7))==ID

func _run() -> void:
	wm=WorldManager.new(); root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=350; wm._mid_radius=420; wm._unload_radius=475; wm._auto_facade_radius=0
	await _load(FOCUS)
	_check(item_count(wm._loaded_chunks[HOME],ID)==1,"un solo embarcadero y ningún vehículo")
	_check(item_count(wm._loaded_chunks[HOME],"puntal_tricio")==1,"Tricio se conserva")
	var sand:=item_at(at(-2.25,5,0),at(-2.25,-1,0),1)
	_check(not sand.is_empty() and absf(sand.position.y-1.828)<.07,"arena original antes de la pasarela")
	for z:float in [-.41,0.,.41]:
		deck(-1.3,z,1.759,"entronque en la arena, lateral "+str(z))
	for x:float in [1.,6.,10.,13.,25.,40.,55.,63.,71.,78.,80.6,83.,86.15]:
		var heights:=[Vector2(-1.55,1.774),Vector2(0,1.685),Vector2(13,1.86),Vector2(46,1.88),Vector2(63,1.68),Vector2(72,1.39),Vector2(80.3,.67),Vector2(87,.67)]
		var y:=0.
		for i in range(heights.size()-1):
			if x<=heights[i+1].x:
				y=lerpf(heights[i].y,heights[i+1].y,inverse_lerp(heights[i].x,heights[i+1].x,x));break
		deck(x,.24,y,"tablero y suelo en progresiva "+str(x))
	for x:float in [1.8,28.,67.,79.3,83.5]:
		_check(barrier(x,2. if x<75 else 1.33,-1.) and barrier(x,2. if x<75 else 1.33,1.),"cierre lateral doble "+str(x))
	_check(site_id(item_at(at(86.0,1.2,0),at(88.5,1.2,0),7))==ID,"límite frontal sin barco")
	for z:float in [-6.,6.]:
		_check(item_at(at(78,3,z),at(78,.05,z),7).is_empty(),"lámina de agua libre al lado "+str(z))
	await pair(PackedVector3Array([at(-6,2.12,0),at(-2,1.81,0),at(2,1.71,.05),at(11,1.83,.02),at(24,1.87,.07),at(42,1.87,-.17),at(63,1.68,.22),at(73,1.31,-.15),at(81,.67,.12),at(86.2,.67,0)]),"arena–pasarela–embarque")
	wm.toggle_layer("buildings"); await physics_frame
	deck(55,.55,1.774,"F1 conserva colisión")
	wm.toggle_layer("buildings"); wm.reload_asset_zones(); await _load(FOCUS)
	_check(item_count(wm._loaded_chunks[HOME],ID)==1,"F5 sin duplicados")
	await _load(Vector3(-1600,20,500));_check(not wm._loaded_chunks.has(HOME),"descarga del chunk")
	await _load(FOCUS);_check(item_count(wm._loaded_chunks[HOME],ID)==1,"recarga del embarcadero")
	print("PUNTAL_REGINAS_RESULT failures=",fails)
	quit(1 if fails else 0)

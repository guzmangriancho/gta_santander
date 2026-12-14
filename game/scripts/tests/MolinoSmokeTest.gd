extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MolinoSmokeTest.gd
const HOME := Vector2i(23,15)
const FOCUS := Vector3(-3164,5,-1687.7)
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

const WEST := Vector2i(22,15)
const ASSET := "molino_aldama"
const L := 60.274355
func at(t:float,y:float,n:float=0.) -> Vector3:
	return Vector3(-3144.65-t*.993291-n*.115639,y,-1688.43-t*.115639+n*.993291)
func grade(t:float)->float:return 4.39-.016*t
func ours(d:Dictionary)->bool:return site_id(d)==ASSET
func placed()->int:
	var count:=0
	for ch:WorldChunk in wm._loaded_chunks.values(): count+=item_count(ch,ASSET)
	return count
func closure(t:float,from_t:float,to_t:float,label:String) -> void:
	var y:=grade(t)+.9
	_check(ours(item_at(at(from_t,y),at(to_t,y),4)),label+" cierra el centro")
	for n in [-1.1,1.1]:
		_check(ours(item_at(at(from_t,y+0.21,n),at(to_t,y+0.21,n),4)),label+" cierra el lateral "+str(n))
	var r:=await _route(PackedVector3Array([at(from_t,grade(t)),at(to_t,grade(t))]),label)
	_check(r.x==0 and r.y==1,label+" no deja pasar al peatón")
func _run() -> void:
	wm=WorldManager.new();root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=310;wm._mid_radius=420;wm._unload_radius=476
	await _load(FOCUS)
	_check(wm._loaded_chunks.has(HOME) and wm._loaded_chunks.has(WEST),"ambos chunks cargados")
	_check(placed()==1,"un solo dique")
	for t in [5.,16.,32.,49.,58.]:
		var d:=item_at(at(t,14),at(t,-1),7)
		_check(ours(d) and absf(d.position.y-grade(t))<.05,"tablero nuevo sin cruce genérico encima, m="+str(t))
	for t in [6.9,11.7,16.8,21.8]:
		_check(item_at(at(t,2.05,-1.9),at(t,2.05,1.9),4).is_empty(),"hueco de agua en m="+str(t))
	_check(ours(item_at(at(30,2.55,-1.9),at(30,2.55,1.9),4)),"muro sólido fuera de huecos")
	await pair(PackedVector3Array([at(-10.7,4.3),at(-6.,4.36),at(-1.0,4.39)]),"desembarco este")
	await pair(PackedVector3Array([at(64.,3.58),at(62.,3.49),at(60.9,3.51)]),"senda de la orilla oeste")
	await closure(.48,-1.2,2.4,"barrera este")
	await closure(L-.48,L+1.5,L-2.1,"barrera oeste")
	wm.reload_asset_zones();await _load(FOCUS)
	_check(placed()==1,"F5 sin duplicados")
	await _load(Vector3(-1650,20,500));_check(not wm._loaded_chunks.has(HOME),"descarga del chunk")
	await _load(FOCUS);_check(placed()==1,"recarga de la ubicación")
	print("MOLINO_RESULT failures=",fails)
	quit(1 if fails else 0)

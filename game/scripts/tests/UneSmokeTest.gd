extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/UneSmokeTest.gd
const HOME := Vector2i(17,9)
const FOCUS := Vector3(-6048,38,1111)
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

const ASSET := "universidad_europea_atlantico"
func at(u:float,v:float,h:float=37.6)->Vector3:
	return Vector3(-6048+.840161*u+.542337*v,h,1111-.542337*u+.840161*v)
func placed()->int:
	var n:=0
	for ch:WorldChunk in wm._loaded_chunks.values():n+=item_count(ch,ASSET)
	return n
func _run()->void:
	wm=WorldManager.new();root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=310;wm._mid_radius=420;wm._unload_radius=476
	await _load(FOCUS)
	_check(wm._loaded_chunks.has(HOME),"chunk del campus cargado")
	_check(placed()==1,"un edificio principal")
	for t in [Vector3(-23,48.60,0),Vector3(24,48.60,0),Vector3(0,51.10,3),Vector3(0,48.55,-10)]:
		var p:=at(t.x,t.z,t.y)
		var h:=item_at(p+Vector3.UP*5,p-Vector3.UP*.4,7)
		_check(site_id(h)==ASSET and absf((h.get("position",p-Vector3.UP) as Vector3).y-t.y)<.11,"cubierta y cuerpo superior "+str(t))
	for t in [Vector2(-30,-28),Vector2(1,-28),Vector2(17,29),Vector2(0,23)]:
		var p:=at(t.x,t.y)
		var h:=item_at(p+Vector3.UP*4,p-Vector3.UP*6,7)
		_check(not h.is_empty() and site_id(h)!=ASSET,"exterior nativo conservado "+str(t))
	_check(site_id(item_at(at(-.5,-3.9,39.1),at(-.5,.2,39.1),4))==ASSET,"frente del atrio sólido")
	await pair(PackedVector3Array([at(-.2,-24.72),at(-.2,-18.4),at(-.2,-11.0),at(-.2,-4.4),at(-.2,-2.55)]),"rampa y vestíbulo exterior")
	await pair(PackedVector3Array([at(-4.3,-20.2),at(-4.3,-17.9),at(-9.0,-15.4),at(-11.3,-12.7),at(-9.1,-8.9),at(-8.7,-8.43),at(-4.63,-8.56),at(-3.95,-5.1)]),"ala oeste desde el acceso")
	await pair(PackedVector3Array([at(4.0,-20.2),at(4.0,-17.9),at(8.65,-15.3),at(10.6,-12.7),at(8.1,-9.0),at(8.0,-8.42),at(3.57,-8.58),at(3.3,-5.2)]),"ala este desde el acceso")
	wm.reload_asset_zones();await _load(FOCUS)
	_check(placed()==1,"F5 sin duplicados")
	await _load(Vector3(-1650,20,500));_check(not wm._loaded_chunks.has(HOME),"descarga del chunk")
	await _load(FOCUS);_check(placed()==1,"recarga de la ubicación")
	print("UNEA_RESULT failures=",fails)
	quit(1 if fails else 0)

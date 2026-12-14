extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/CulturasSmokeTest.gd
const HOME := Vector2i(20,7)
const FOCUS := Vector3(-4580,15,1992)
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

const ASSET := "plaza_culturas"
func at(x:float,z:float,y:float=14.5)->Vector3:return Vector3(x,y,z)
func placed()->int:
	var n:=0
	for ch:WorldChunk in wm._loaded_chunks.values():n+=item_count(ch,ASSET)
	return n
func _run()->void:
	wm=WorldManager.new();root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=310;wm._mid_radius=420;wm._unload_radius=476
	await _load(FOCUS)
	_check(wm._loaded_chunks.has(HOME),"chunk del 1º de Mayo cargado")
	_check(placed()==1,"un recinto de parque y pista")
	for p in [at(-4582,1987),at(-4575,1988),at(-4581,1998),at(-4577,2002),at(-4585,1993)]:
		var h:=item_at(p+Vector3.UP*4,p-Vector3.UP*2,7)
		_check(site_id(h)==ASSET,"suelo del recinto "+str(p))
	for p in [at(-4590,1986),at(-4594,1994),at(-4584.8,1990),at(-4576,1982.3)]:
		var h:=item_at(p+Vector3.UP*4,p-Vector3.UP*3,7)
		_check(not h.is_empty() and site_id(h)!=ASSET,"acceso exterior original "+str(p))
	_check(site_id(item_at(at(-4586.4,1997.9,15.4),at(-4592,2002,15.4),4))==ASSET,"vallado de pista bloquea desde fuera")
	await pair(PackedVector3Array([at(-4594,1986),at(-4587,1987.9),at(-4582.8,1990.8),at(-4581.78,1989.50),at(-4581.0,1988.3)]),"calle, plaza y acceso al parque")
	await pair(PackedVector3Array([at(-4585.5,1989.1),at(-4582.2,1991.8),at(-4577.9,1994.65),at(-4578.64,1995.58),at(-4581.0,1999.1),at(-4578,2000.9)]),"plaza, portilla y centro de la pista")
	await pair(PackedVector3Array([at(-4581.4,1988.5),at(-4581.79,1989.49),at(-4582.64,1990.75),at(-4578.0,1994.57),at(-4579.57,1997.0)]),"del parque a la pista")
	wm.reload_asset_zones();await _load(FOCUS)
	_check(placed()==1,"F5 sin duplicados")
	await _load(Vector3(-1650,20,500));_check(not wm._loaded_chunks.has(HOME),"descarga del chunk")
	await _load(FOCUS);_check(placed()==1,"recarga de la ubicación")
	print("CULTURAS_RESULT failures=",fails)
	quit(1 if fails else 0)

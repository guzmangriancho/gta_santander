extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/GaleriaSmokeTest.gd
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

const ASSET := "edificio_galeria_culturas"
const ANCHOR := Vector2(-4594.797,1974.651)
const U := Vector2(.94566618,-.32513916)
const V := Vector2(.32513916,.94566618)
func xy(x:float,z:float,y:float=14.5)->Vector3:
	var p := ANCHOR+x*U+z*V
	return Vector3(p.x,y,p.y)
func placed()->int:
	var n:=0
	for ch:WorldChunk in wm._loaded_chunks.values():n+=item_count(ch,ASSET)
	return n
func _run()->void:
	wm=WorldManager.new();root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=310;wm._mid_radius=420;wm._unload_radius=476
	await _load(FOCUS)
	_check(wm._loaded_chunks.has(HOME),"chunk cargado")
	_check(placed()==1,"una sola envolvente")
	for v in [Vector2(3,2),Vector2(10,4.2),Vector2(12,7),Vector2(17,2),Vector2(18.5,3.5)]:
		var h:=item_at(xy(v.x,v.y,24),xy(v.x,v.y,13),4)
		_check(site_id(h)==ASSET and absf(h.position.y-(20.20-.28*absf(v.y-4.15)))<.09,"cubierta en ambas huellas y faldones "+str(v))
	for p in [Vector4(6.8,-1.7,6.8,1.2),Vector4(4,10.0,4,7),Vector4(-1.1,4,1.1,4)]:
		_check(site_id(item_at(xy(p.x,p.y,15.9),xy(p.z,p.w,15.9),4))==ASSET,"cierre solido "+str(p))
	var neighbor:=item_at(xy(23,8,33),xy(23,8,13),4)
	_check(not neighbor.is_empty() and site_id(neighbor)!=ASSET and absf(neighbor.position.y-25.574)<.04,"altura y colision del vecino nativo")
	await pair(PackedVector3Array([xy(-2.0,2.0),xy(-1.7,4.2),xy(-1.2,7.6),xy(.4,9.8),xy(3.0,10.22)]),"del hastial al parque y vuelta")
	await pair(PackedVector3Array([xy(3,10.25),xy(7,10.25),xy(9.6,10.25),xy(12.1,10.25)]),"entre el parque y el muro trasero")
	for x in [4.8,7.1,9.4,11.7]:
		var top := item_at(xy(x,9.13,17.2),xy(x,9.13,16.0),4)
		_check(site_id(top)==ASSET,"toldo sobre la mesa de la terraza "+str(x))
	await pair(PackedVector3Array([xy(.4,10.20),xy(2.35,10.20),xy(2.35,8.92)]),"del paso al umbral de la terraza")
	wm.reload_asset_zones();await _load(FOCUS)
	_check(placed()==1,"F5 sin duplicados")
	await _load(Vector3(-1650,20,500));_check(not wm._loaded_chunks.has(HOME),"descarga del chunk")
	await _load(FOCUS);_check(placed()==1,"recarga de la ubicación")
	print("GALERIA_RESULT failures=",fails)
	quit(1 if fails else 0)

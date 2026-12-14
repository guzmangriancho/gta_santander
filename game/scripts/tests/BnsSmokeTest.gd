extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/BnsSmokeTest.gd
const HOME := Vector2i(32,13)
const FOCUS := Vector3(1733,13,-1026)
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

const ASSET := "balneario_concha"
func at(t:float,y:float,n:float) -> Vector3:
	return Vector3(1704.049+t*.959-n*.284,y,-1029.534+t*.284+n*.959)
func ours(d:Dictionary)->bool:return site_id(d)==ASSET
func placed()->int:
	var count:=0
	for ch:WorldChunk in wm._loaded_chunks.values(): count+=item_count(ch,ASSET)
	return count
func _run() -> void:
	wm=WorldManager.new();root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=310;wm._mid_radius=420;wm._unload_radius=476
	await _load(FOCUS)
	_check(wm._loaded_chunks.has(HOME),"chunk de La Concha cargado")
	_check(placed()==1,"un solo Balneario")
	for t in [33.,38.,42.,46.,49.]:
		var d:=item_at(at(t,22,-4.8),at(t,5,-4.8),7)
		_check(ours(d) and absf(d.position.y-(11.91+.0165*t))<.05,"terraza libre del bloque genérico m="+str(t))
	_check(ours(item_at(at(31,13.07,-7.7),at(31,13.07,-10.),4)),"barandilla hacia el mar")
	_check(ours(item_at(at(51.8,14.05,-8.7),at(51.8,14.05,-5.),4)),"bar cerrado")
	var rd:=item_at(at(43,18,13),at(43,9,13),7)
	_check(not rd.is_empty() and str(rd.collider.name).begins_with("ColRoad"),"calzada original intacta")
	await pair(PackedVector3Array([at(42.7,13.1,2.8),at(42.7,12.87,1.25),at(42.7,12.62,-1.25),at(42.7,12.62,-4.85),at(48.55,12.72,-4.85),at(53.,12.78,-2.05)]),"acera, acceso y terraza este")
	await pair(PackedVector3Array([at(42.8,12.62,-4.85),at(38.,12.54,-4.88),at(33.5,12.46,-4.9),at(29.5,12.39,-2.45)]),"terraza hacia el pabellón")
	await pair(PackedVector3Array([at(33.,8.1,-10.1),at(39.,8.58,-10.1),at(48.,8.8,-10.1)]),"paseo inferior exterior")
	wm.reload_asset_zones();await _load(FOCUS)
	_check(placed()==1,"F5 sin duplicados")
	await _load(Vector3(-1650,20,500));_check(not wm._loaded_chunks.has(HOME),"descarga del chunk")
	await _load(FOCUS);_check(placed()==1,"recarga de la ubicación")
	print("BNS_RESULT failures=",fails)
	quit(1 if fails else 0)

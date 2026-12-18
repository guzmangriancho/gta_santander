extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/HotelParisSmokeTest.gd
const HOME := Vector2i(32,14)
const FOCUS := Vector3(1378.12,13,-1064.255)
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

const ASSET := "hotel_paris"
const PARCEL := "6737004VP3163F"
const NEIGHBOR := "6737003VP3163F"
func at(u:float,v:float,h:float=13.0)->Vector3:
	return Vector3(1378.12+.998190*u-.060135*v,h,-1064.255+.060135*u+.998190*v)
func placed()->int:
	var n:=0
	for ch:WorldChunk in wm._loaded_chunks.values():n+=item_count(ch,ASSET)
	return n
func _run()->void:
	var args:=OS.get_cmdline_user_args()
	var control:=args.has("control")
	wm=WorldManager.new();root.add_child(wm)
	var data_root:=WorldDataLoader.resolve_repo_path("data/processed/world")
	wm.initialize(data_root)
	wm._near_radius=310;wm._mid_radius=420;wm._unload_radius=476
	await _load(FOCUS)
	_check(wm._loaded_chunks.has(HOME),"chunk c_32_14")
	if not control:
		_check(placed()==1,"exactly one Hotel París")
		for p in [at(-15,-2,31),at(15,-2,31),at(0,6,31)]:
			_check(site_id(item_at(p+Vector3.UP*6,p-Vector3.UP*8,4))==ASSET,"F6-equivalent roof hit "+str(p))
		_check(site_id(item_at(at(-15,-12,17),at(-15,-9.9,17),4))==ASSET,"solid wing wall")
		_check(site_id(item_at(at(0,-2,15.0),at(0,.25,15.0),4))==ASSET,"closed central doors")
		_check(site_id(item_at(at(8,-17,12.9),at(8,-14.8,12.9),4))==ASSET,"iron boundary barring the strip")
		_check(site_id(item_at(at(0,-17,13.65),at(0,-10.7,13.65),4))!=ASSET,"open central gate")
		var b:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(data_root.path_join("chunks/c_32_14/buildings_and_pois.json")))
		var f:=FacadeBuilder.extract_chunk_facades(b,Vector2(1558,-1310),{},0.0,{PARCEL:true,NEIGHBOR:true})
		var faces:Array=f.get("faces_list",[])
		var hotel_faces:=0
		var neighbor_faces:=0
		for face:Dictionary in faces:
			var k:=str(face.get("building_key",""))
			if k==PARCEL:hotel_faces+=1
			if k==NEIGHBOR:neighbor_faces+=1
		_check(hotel_faces==0,"zero procedural faces on custom building")
		_check(neighbor_faces>0,"neighbor still has procedural faces "+str(neighbor_faces))
		_check(not wm.toggle_layer("buildings"),"F1 buildings off")
		await physics_frame
		var loaded:=wm._loaded_chunks[HOME] as WorldChunk
		_check(not loaded._zone_overlay._building_root.visible,"custom renders hidden with F1; physics unchanged by game toggle")
		_check(wm.toggle_layer("buildings"),"F1 buildings on")
		await physics_frame
		_check(loaded._zone_overlay._building_root.visible,"custom renders restored with F1")
	await pair(PackedVector3Array([at(-22,-15.90,13.7),at(-15,-16.30,13.4),at(-8,-16.95,13.0),at(0,-17.03,12.5),at(8,-18.05,12.2),at(15,-18.80,11.9),at(22,-19.35,11.4)]),"public sidewalk")
	await pair(PackedVector3Array([at(0,-17.0,12.6),at(0,-15.0,12.8),at(0,-10.0,12.8),at(0,-5.0,13.0),at(0,-1.0,13.2)]),"gate to closed entrance")
	if not control:
		wm.reload_asset_zones();await _load(FOCUS)
		_check(placed()==1,"F5 reload without duplicate")
		await _load(Vector3(-1650,20,500));_check(not wm._loaded_chunks.has(HOME),"unload home chunk")
		await _load(FOCUS);_check(placed()==1,"re-enter with exactly one asset")
	print("HOTEL_PARIS_RESULT failures=",fails)
	quit(1 if fails else 0)

extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/PlanetarioSmokeTest.gd
const HOME := Vector2i(31,12)
const FOCUS := Vector3(859,9,-96)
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

const ASSET := "nautica_planetario"
const ORIGIN := Vector3(817.56,0,-92)
const YAW := deg_to_rad(-9.8958769)
const PALACE := "palacio_festivales"

func at(x:float,y:float,z:float) -> Vector3:
	return ORIGIN+Vector3(x,y,z).rotated(Vector3.UP,YAW)

func surface(x:float,z:float,y:float,low:float,mask:int=7)->Dictionary:
	return item_at(at(x,y,z),at(x,low,z),mask)

func all_placed(prefix:String)->int:
	var count:=0
	for ch:WorldChunk in wm._loaded_chunks.values():
		count+=item_count(ch,prefix)
	return count

func fixture_checks() -> void:
	var ch:WorldChunk = wm._loaded_chunks[HOME]
	_check(all_placed(ASSET)==5, "una escuela y cuatro palmeras, sin vehículos")
	_check(item_count(ch,PALACE)==1, "Palacio de Festivales conservado")
	var top := surface(0.,0.,29.,21.,4)
	_check(site_id(top)==ASSET and absf(top.position.y-22.46)<.20,"cúpula curva, sin cilindro antiguo")
	for x in [49.,86.]:
		var h := surface(x,-16.,24.,8.,4)
		_check(site_id(h)==ASSET and absf(h.position.y-11.72)<.08,"patio bajo %s" % x)
	var roof:=surface(57.,-29.,24.,15.,4)
	_check(site_id(roof)==ASSET and absf(roof.position.y-18.05)<.08,"cubierta principal")
	var landing:=surface(34.,7.52,10.,7.5,4)
	_check(site_id(landing)==ASSET and absf(landing.position.y-8.25)<.06,"descansillo principal")
	var low:=surface(34.,12.79,8.,5.,3)
	_check(not low.is_empty() and low.position.y>6.,"plaza nativa al pie de la escalera")
	_check(site_id(item_at(at(35,9.2,6.02),at(35,9.2,4.88),4))==ASSET,"puertas exteriores cerradas")
	_check(site_id(item_at(at(25.9,7.9,9.35),at(28.0,7.9,9.35),4))==ASSET,"parapeto de la escalera")
	_check(site_id(item_at(at(-9.05,5.94,7.36),at(-6.45,5.94,7.36),4))==ASSET,"barandilla corta junto al Planetario")

func _run() -> void:
	wm=WorldManager.new(); root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=300; wm._mid_radius=400; wm._unload_radius=470; wm._auto_facade_radius=120
	await _load(FOCUS)
	fixture_checks()
	await pair(PackedVector3Array([at(34.1,5.6,18.5),at(34.1,6.05,14.1),at(34.1,6.95,10.9),at(34.1,8.25,7.52),at(34.1,8.25,5.70)]),"plaza de Gamazo–escalera–puerta")
	await pair(PackedVector3Array([at(19.0,6.0,14.5),at(26.1,6.1,14.3),at(33.4,6.08,14.2),at(45.1,5.92,14.05),at(57.2,5.9,14.05)]),"paseo sin barrera a través del jardín")
	wm.toggle_layer("buildings"); await physics_frame
	var ch:WorldChunk=wm._loaded_chunks[HOME]
	_check(not ch._buildings_mi.visible and site_id(surface(34.,7.52,10.,7.5,4))==ASSET,"F1 mantiene colisión del acceso")
	wm.toggle_layer("buildings"); wm.reload_asset_zones(); await _load(FOCUS)
	_check(all_placed(ASSET)==5 and item_count(wm._loaded_chunks[HOME],PALACE)==1,"F5 sin duplicados")
	await _load(Vector3(-1600,20,500));_check(not wm._loaded_chunks.has(HOME),"descarga del chunk")
	await _load(FOCUS);_check(all_placed(ASSET)==5,"recarga de la ubicación")
	print("PLANETARIO_RESULT failures=",fails)
	quit(1 if fails else 0)

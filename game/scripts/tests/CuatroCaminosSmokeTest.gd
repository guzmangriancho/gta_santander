extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/CuatroCaminosSmokeTest.gd
const HOME := Vector2i(25,11)
const FOCUS := Vector3(-2039.6,35.6,373.8)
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

func _jump(pressed: bool) -> void:
	var ev:=InputEventKey.new()
	ev.physical_keycode=KEY_SPACE
	ev.pressed=pressed
	Input.parse_input_event(ev)
	Input.flush_buffered_events()

func _route(points: PackedVector3Array, label: String, can_jump := false) -> Vector4:
	var player := PedestrianController.new()
	root.add_child(player)
	player.set_active(true)
	player._walk_toggled = true
	var first := points[0]
	var state := root.world_3d.direct_space_state
	var hit := state.intersect_ray(PhysicsRayQueryParameters3D.create(first + Vector3.UP*4,first - Vector3.UP*8,3))
	if hit.is_empty():
		player.queue_free()
		print("MISS starting native road: ", first)
		return Vector4.ZERO
	player.teleport_to(hit.position, 0)
	for k in range(10): await physics_frame
	var key := InputEventKey.new()
	key.physical_keycode = KEY_W
	key.pressed = true
	Input.parse_input_event(key)
	Input.flush_buffered_events()
	var reached := 0
	var jumps := 0
	var stalled := 0
	var last := player.position
	var frames := 0
	for i in range(1, points.size()):
		var dest := Vector2(points[i].x,points[i].z)
		var limit := ceili(Vector2(points[i-1].x,points[i-1].z).distance_to(dest)*160)+100
		for k in range(limit):
			var delta := dest-Vector2(player.position.x,player.position.z)
			if delta.length() < .26:
				reached = i
				break
			player._cam_yaw = atan2(-delta.x,-delta.y)
			frames += 1
			await physics_frame
			if player.position.distance_to(last) < .007 and player.is_on_floor():
				stalled += 1
			else:
				stalled = 0
			last = player.position
			if stalled == 24 and can_jump:
				_jump(true)
				jumps += 1
			elif stalled == 25:
				_jump(false)
		if reached != i:
			print("BLOCK ", label, " target ", i, " ", points[i], " actor ", player.position, " v ", player.velocity)
			for j in range(player.get_slide_collision_count()):
				var col := player.get_slide_collision(j)
				print("  obstacle ",col.get_collider(), " ",col.get_position(), " ",col.get_normal())
			break
	_jump(false)
	key = InputEventKey.new()
	key.physical_keycode = KEY_W
	Input.parse_input_event(key)
	Input.flush_buffered_events()
	for j in range(125): await physics_frame
	var on_floor := player.is_on_floor()
	print("ROUTE ",label, " ",reached,"/",points.size()-1," floor=",on_floor," frames=",frames," jumps=",jumps)
	player.queue_free()
	await physics_frame
	return Vector4(reached,1 if on_floor else 0,frames,jumps)

const RING := ["0059","0068","0060","0067","0074","0071","0072","0073","0066","0205"]
const TUNNELS := ["0008","0009"]
const CROSSINGS := [
	["oeste",Vector3(-2101.073,35.438,372.838),Vector2(.106,.994),6.0],
	["norte",Vector3(-2055.679,35.914,328.294),Vector2(-.926,.378),8.2],
	["Alta",Vector3(-2003.575,35.568,400.162),Vector2(-.266,.964),5.8],
	["sur",Vector3(-2047.095,34.657,415.166),Vector2(-.976,-.217),8.3],
	["Vargas",Vector3(-2001.030,34.341,381.783),Vector2(-.765,.645),4.45],
]

class TestCar extends CarController:
	var target := Vector3.ZERO
	var cruise := 4.65
	func _read_inputs() -> void:
		var dir:=target-global_position
		var f:=-global_basis.z
		var angle:=Vector2(f.x,f.z).angle_to(Vector2(dir.x,dir.z))
		_steer_in=clampf(-angle*2.35,-1.0,1.0)
		var speed:=linear_velocity.length()
		_throttle_in=clampf((cruise-speed)*.55,0.0,.76)
		_brake_in=clampf((speed-cruise)*.24,0.0,.7)

func _ray(p: Vector3, upper: float, lower: float, mask: int) -> Dictionary:
	var state:=root.world_3d.direct_space_state
	return state.intersect_ray(PhysicsRayQueryParameters3D.create(p+Vector3.UP*upper,p-Vector3.UP*lower,mask))

func _drive(path: PackedVector3Array, label: String, tunnel: bool) -> Vector4:
	var p:=path[0]
	var direction:=path[1]-p
	var hit:=_ray(p, .8 if tunnel else 2.5, 2.0, 1)
	if hit.is_empty():
		print("No start at ",p)
		return Vector4.ZERO
	var car:=TestCar.new()
	root.add_child(car)
	# Default teleport scans from eight metres above and would select the island over the tunnel.
	car.global_position=Vector3(p.x,hit.position.y+.51,p.z)
	car.rotation.y=atan2(-direction.x,-direction.z)
	car.target=path[1]
	var idx:=1
	var reached:=0
	var frames:=0
	var ymin:=1000.0
	var ymax:=-1000.0
	for step in range(8500):
		var here:=car.position
		var now:=Vector2(here.x,here.z)
		var ahead:=idx
		while ahead<path.size()-1 and now.distance_to(Vector2(path[ahead].x,path[ahead].z))<4.4:
			ahead+=1
		car.target=path[ahead]
		var d:=now.distance_to(Vector2(path[idx].x,path[idx].z))
		if d<1.65:
			reached=idx
			idx+=1
			if idx==path.size():break
		frames+=1
		ymin=minf(ymin,here.y)
		ymax=maxf(ymax,here.y)
		if here.y < 24.0 or (tunnel and here.y>34.3):break
		await physics_frame
	print("DRIVE ",label," ",reached,"/",path.size()-1," frames=",frames," y=",Vector2(ymin,ymax)," final=",car.position," target=",path[mini(idx,path.size()-1)])
	car.queue_free()
	await physics_frame
	return Vector4(reached,frames,ymin,ymax)

func _tracks(ch: WorldChunk) -> Array[PackedVector3Array]:
	var path:=WorldDataLoader.resolve_repo_path("data/processed/world/chunks/c_25_11/road_graph.json")
	var graph:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(path))
	var es:={}
	for edge:Dictionary in graph.edges:
		es[edge.id.right(4)]=edge
	var result:Array[PackedVector3Array]=[]
	var ring:=PackedVector3Array()
	for id:String in RING:
		var edge:Dictionary=es[id]
		_check(edge.structure=="ground" and edge.is_roundabout,"native surface ring "+id)
		var points:Array=edge.spline_points_local
		for i in range(points.size()-1):
			var q:Array=points[i]
			ring.append(Vector3(ch.center_xz.x+float(q[0]),float(q[1]),ch.center_xz.y+float(q[2])))
	ring.append(ring[0])
	result.append(ring)
	for id:String in TUNNELS:
		var edge:Dictionary=es[id]
		_check(edge.structure=="tunnel" and edge.oneway,"native directed tunnel "+id)
		var ps:=PackedVector3Array()
		for q:Array in edge.spline_points_local.slice(1,-1):
			ps.append(Vector3(ch.center_xz.x+float(q[0]),float(q[1]),ch.center_xz.y+float(q[2])))
		result.append(ps)
	return result

func _resample(path:PackedVector3Array, spacing:float) -> PackedVector3Array:
	var out:=PackedVector3Array([path[0]])
	var next:=spacing
	for k in range(1,path.size()):
		var start:=path[k-1]
		var length:=start.distance_to(path[k])
		while length+1e-6>next:
			out.append(start.lerp(path[k],next/length))
			next+=spacing
		next-=length
	if out[-1].distance_to(path[-1])>1.0:out.append(path[-1])
	return out

func _cross() -> Array[Vector4]:
	var results:Array[Vector4]=[]
	for spec:Array in CROSSINGS:
		var p:Vector3=spec[1]
		var a:Vector2=spec[2]
		var v:=Vector3(a.x,0,a.y)*float(spec[3])
		_check(not _ray(p, .22,.22,1).is_empty(),"native painted crossing sample "+str(spec[0]))
		var pts:=_resample(PackedVector3Array([p-v,p+v]),1.45)
		for reverse in [false,true]:
			var q:=pts.duplicate()
			if reverse:q.reverse()
			results.append(await _route(q,str(spec[0])+ (" vuelta" if reverse else " ida"),true))
	return results

func _ids(ch: WorldChunk) -> PackedStringArray:
	var ids:=PackedStringArray()
	for item:Dictionary in ch.get_placed_zone_items():
		if item.get("zone","")=="centro/cuatro_caminos":ids.append(item.id)
	ids.sort()
	return ids

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=520
	wm._mid_radius=520
	wm._unload_radius=630
	wm._auto_facade_radius=0
	await _load(FOCUS)
	var ch:WorldChunk=wm._loaded_chunks[HOME]
	var ov:ZoneOverlayRenderer=ch.get_node_or_null("ZoneOverlay")
	var baseline:=OS.get_cmdline_user_args().has("baseline")
	if baseline:_check(_ids(ch).is_empty(),"before: no landmark instances")
	else:
		var ids:=PackedStringArray(["cuatro_esfera","cuatro_jardin"])
		_check(_ids(ch)==ids,"two objects in intended chunk")
		_check(ov._surf_root.get_child_count()==0 and ov._manual_facade_root.get_child_count()==0,"no street or facade overlays")
		for h in [.66,1.35,3.65]:
			var s:=root.world_3d.direct_space_state
			var hit:=s.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(-2043,35.57+h,373.8),Vector3(-2039.6,35.57+h,373.8),4))
			_check(not hit.is_empty() and hit.collider.get_meta("placed_item",{}).get("id","")=="cuatro_esfera","sphere collider ID at y="+str(h))
		wm.toggle_layer("buildings")
		_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 hides buildings and landmark")
		wm.toggle_layer("buildings")
		_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restores buildings and landmark")
		wm.reload_asset_zones()
		await physics_frame
		_check(_ids(ch)==ids,"F5 restores without duplicates")
		await _load(Vector3(1800,10,1500))
		_check(not wm._loaded_chunks.has(HOME),"streaming unloads landmark chunk")
		await _load(FOCUS)
		ch=wm._loaded_chunks[HOME]
		_check(_ids(ch)==ids,"streaming restores without duplicates")
	var tracks:=_tracks(ch)
	# The archived raw OSM tunnel heights do not describe the authored cut.
	# Keep the untouched upper ring as track 0; use the authored path to probe
	# the exact new deck in both lanes. Baseline still uses the raw graph.
	var spec: Variant=WorldDataLoader.load_json(WorldDataLoader.resolve_repo_path("data/processed/world/tunnel_tests/cuatro_caminos.json"))
	if not baseline and spec is Dictionary:
		tracks.resize(1)
		for route: Dictionary in spec.routes:
			var a:=PackedVector3Array()
			for p: Array in route.points:a.append(Vector3(p[0],p[1],p[2]))
			tracks.append(a)
	for i in range(tracks.size()):
		var ps:=_resample(tracks[i],2.9)
		var ok:=0
		for p in ps:
			var hit:=_ray(p,.65 if i>0 else 1.2,1.4,1)
			if not hit.is_empty() and str(hit.collider.name).begins_with("ColRoads"):ok+=1
			else:print("ROAD MISS p=",p," hit=",hit)
		_check(ok==ps.size(),"road collision %d/%d track %d"%[ok,ps.size(),i])
		var result:=await _drive(ps,"track "+str(i),i>0)
		_check(int(result.x)==ps.size()-1,"drivable track "+str(i))
	var crosses:=await _cross()
	for i in range(crosses.size()):
		var steps:=_resample(PackedVector3Array([Vector3.ZERO,Vector3.RIGHT*float(CROSSINGS[i/2][3])*2]),1.45).size()-1
		_check(crosses[i].x==steps and crosses[i].y==1,"grounded crossing "+str(i))
	print("CUATRO_RESULT failures=",fails)
	quit(0 if fails==0 else 1)

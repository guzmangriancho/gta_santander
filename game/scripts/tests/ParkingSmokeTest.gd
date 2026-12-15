extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/ParkingSmokeTest.gd -- c_33_13 "0027,0028,0029;0031,0032,0033,0034"

class TestCar extends CarController:
	var target := Vector3.ZERO
	func _ready() -> void:
		super._ready()
		contact_monitor = true
		max_contacts_reported = 12
	func _read_inputs() -> void:
		var dir := target-global_position
		var f := -global_basis.z
		var angle := Vector2(f.x,f.z).angle_to(Vector2(dir.x,dir.z))
		_steer_in = clampf(-angle*2.35,-1.,1.)
		var speed := linear_velocity.length()
		_throttle_in = clampf((3.6-speed)*.55,0.,.78)
		_brake_in = clampf((speed-3.6)*.24,0.,.7)

var failures := 0
var wm: WorldManager

func check(ok: bool, text: String) -> void:
	if not ok: failures += 1
	print("PASS " if ok else "FAIL ",text)

func _initialize() -> void:
	call_deferred("_go")

func _go() -> void:
	var args := OS.get_cmdline_user_args()
	var wdir := WorldDataLoader.resolve_repo_path("data/processed/world")
	var graph: Dictionary = WorldDataLoader.load_json(wdir.path_join("chunks").path_join(args[0]).path_join("road_graph.json"))
	var center: Array = graph.chunk_center_world_xz
	var routes: Array = []
	for leg in args[1].split(";"):
		var pts := PackedVector3Array()
		for key in leg.split(","):
			for e: Dictionary in graph.edges:
				if String(e.id).ends_with("_"+key):
					for p: Array in e.spline_points_local:
						var v := Vector3(p[0]+center[0],p[1],p[2]+center[1])
						if pts.is_empty() or pts[-1].distance_to(v)>.05: pts.append(v)
		routes.append(pts)
	wm = WorldManager.new()
	root.add_child(wm)
	wm.initialize(wdir)
	wm.update_streaming(routes[0][0],true)
	for i in range(10): await physics_frame
	var state := root.world_3d.direct_space_state
	for ri in range(routes.size()):
		var raw: PackedVector3Array = routes[ri]
		var path := PackedVector3Array()
		for i in range(raw.size()-1):
			var a := raw[i]; var b := raw[i+1]
			var nseg: int = maxi(1,int(ceil(a.distance_to(b)/1.4)))
			for k in range(nseg): path.append(a.lerp(b,float(k)/nseg))
		path.append(raw[-1])
		var h := state.intersect_ray(PhysicsRayQueryParameters3D.create(path[0]+Vector3.UP,path[0]-Vector3.UP,1|2))
		check(not h.is_empty() and String(h.collider.name).begins_with("ColRoads"),"leg "+str(ri)+" starts on paved aisle")
		if h.is_empty(): continue
		var car := TestCar.new()
		root.add_child(car)
		car.global_position=Vector3(path[0].x,h.position.y+.51,path[0].z)
		var d0 := path[1]-path[0]
		car.rotation.y=atan2(-d0.x,-d0.z)
		var index := 1
		var lowest := 4
		var stalled := 0
		var last := car.position
		for frames in range(14000):
			var now := Vector2(car.position.x,car.position.z)
			if frames % 15 == 0: wm.update_streaming(car.position,false)
			var aim := index
			while aim < path.size()-1 and now.distance_to(Vector2(path[aim].x,path[aim].z))<2.4: aim+=1
			car.target=path[aim]
			if now.distance_to(Vector2(path[index].x,path[index].z))<1.1:
				index+=1
				if index==path.size(): break
			if frames>32: lowest=mini(lowest,car._wheel_grounded.count(true))
			if car.position.distance_to(last)<.005: stalled+=1
			else: stalled=0
			last=car.position
			if stalled>200:
				print("CONTACTS ",car.get_colliding_bodies()," y=",car.position.y)
				break
			await physics_frame
		print("DRIVE leg ",ri," ",index,"/",path.size()," min_wheels=",lowest," final=",car.position)
		check(index==path.size(),"leg "+str(ri)+" driven fully")
		check(lowest>=2,"leg "+str(ri)+" wheels supported")
		var on_deck := 0
		for i in range(4,path.size()-4,9):
			var p := path[i]
			var hit := state.intersect_ray(PhysicsRayQueryParameters3D.create(p+Vector3.UP*.4,p-Vector3.UP*.4,1|2))
			if not hit.is_empty() and String(hit.collider.name).begins_with("ColRoads"): on_deck+=1
		check(on_deck>0,"leg "+str(ri)+" deck confirmed by rays")
		car.queue_free()
		await physics_frame
	var turn_hits := 0
	for tp in [Vector3(1902.0,7.0,-1006.8),Vector3(1899.5,7.0,-1011.5),Vector3(1904.0,7.0,-1003.5)]:
		var hit := state.intersect_ray(PhysicsRayQueryParameters3D.create(tp+Vector3.UP*1.5,tp-Vector3.UP*1.5,1|2))
		if not hit.is_empty() and String(hit.collider.name).begins_with("ColRoads"): turn_hits+=1
	check(turn_hits==3,"hairpin turnaround paved")
	print("ParkingSmokeTest failures=",failures)
	quit(1 if failures else 0)

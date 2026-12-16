extends SceneTree
## /tmp/godot/godot --headless --path game --disable-render-loop --script /tmp/coast-audit/coast-drive.gd -- 0 25 label

class TestCar extends CarController:
	var target := Vector3.ZERO
	var terminal_mode := true
	var speed_integral := 0.0
	var hold_neutral := false
	var park_handbrake := false
	var hill_assist := false
	var stop_point := Vector3.ZERO
	func _ready() -> void:
		super._ready()
		contact_monitor = true
		max_contacts_reported = 12
	func _read_inputs() -> void:
		if hold_neutral:
			_handbrake_in = park_handbrake
			_throttle_in = 0.
			_brake_in = 0.
			_steer_in = 0.
			return
		var dir := target-global_position
		var f := -global_basis.z
		var angle := Vector2(f.x,f.z).angle_to(Vector2(dir.x,dir.z))
		_steer_in = clampf(-angle*2.35,-1.,1.)
		var speed := linear_velocity.length()
		if terminal_mode:
			var approach := flat_dist(global_position, stop_point)
			var target_speed := clampf((approach-.55)*1.0,0.,5.4)
			var speed_error := target_speed - speed
			if hill_assist and approach > .83:
				speed_integral = clampf(speed_integral + speed_error / 60.0, 0.0, .48)
			else:
				speed_integral = 0.0
			_throttle_in = clampf(speed_error*.50 + speed_integral*.65,0.,.62)
			_brake_in = clampf((speed-target_speed)*.75,0.,1.)
			if approach <= .83:
				if hill_assist: _throttle_in = 0.
				_brake_in = 1.
			return
		_throttle_in = clampf((11.-speed)*.55,0.,.78)
		_brake_in = clampf((speed-11.)*.24,0.,.7)
	func flat_dist(a: Vector3,b: Vector3) -> float:
		return Vector2(a.x-b.x,a.z-b.z).length()

var failures := 0
var wm: WorldManager

func _initialize() -> void:
	call_deferred("run")

func check(ok: bool, text: String) -> void:
	if not ok: failures += 1
	print("PASS " if ok else "FAIL ",text)

func vec(a: Array) -> Vector3:
	return Vector3(a[0],a[1],a[2])

func ray(p: Vector3, y_from: float, y_to: float) -> Dictionary:
	return root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(p.x,y_from,p.z),Vector3(p.x,y_to,p.z),1|2))

func drive(route: Dictionary) -> void:
	var path := PackedVector3Array()
	for a: Array in route.points: path.append(vec(a))
	var p := path[0]
	var direction := path[1]-p
	var h := ray(p,p.y+1.3,p.y-1.3)
	check(not h.is_empty() and String(h.collider.name).begins_with("ColRoads"),route.id+" starts on surface road")
	if h.is_empty(): return
	var endp := path[-1]
	wm.update_streaming(endp,true)
	for tick in range(3): await physics_frame
	var last := ray(endp,endp.y+1.3,endp.y-1.3)
	check(not last.is_empty() and String(last.collider.name).begins_with("ColRoads"),route.id+" ends on surface road")
	wm.update_streaming(p,true)
	for tick in range(3): await physics_frame
	var car := TestCar.new()
	root.add_child(car)
	car.hill_assist = route.get("hill_assist",false)
	car.park_handbrake = route.get("park_handbrake",false)
	car.stop_point=endp
	car.global_position=Vector3(p.x,h.position.y+.51,p.z)
	car.rotation.y=atan2(-direction.x,-direction.z)
	var index := 1
	var ymin := car.position.y
	var found_water := false
	var lowest_wheels := 4
	var stalled := 0
	var last_position := car.position
	for frames in range(4800):
		var here := car.position
		var now := Vector2(here.x,here.z)
		if frames % 15 == 0: wm.update_streaming(here,false)
		var aim := index
		while aim < path.size()-1 and now.distance_to(Vector2(path[aim].x,path[aim].z))<6.0:
			aim+=1
		car.target=path[aim]
		if now.distance_to(Vector2(path[index].x,path[index].z))<(.96 if index==path.size()-1 else 1.12):
			index+=1
			if index==path.size():break
		ymin=minf(ymin,here.y)
		found_water=found_water or car.is_in_water()
		if frames>32:lowest_wheels=mini(lowest_wheels,car._wheel_grounded.count(true))
		if frames>32 and car._wheel_grounded.count(true)<2 and frames%8==0: print("WHEELS ",route.id," ",here)
		if here.distance_to(last_position)<.005:stalled+=1
		else:stalled=0
		last_position=here
		if stalled>150 or here.y < -5.0:break
		await physics_frame
	if index<path.size():
		print("CONTACTS ",car.get_colliding_bodies()," rotation=",car.rotation," target=",car.target," steer=",car._steer_in," throttle=",car._throttle_in," grounded=",car._wheel_grounded)
	## The player releases reverse/brake once the uphill stop is reached.
	if car.hill_assist and index==path.size(): car.hold_neutral = true
	for step in range(90): await physics_frame
	check(Vector2(car.position.x-endp.x,car.position.z-endp.z).length()<1.35 and car.linear_velocity.length()<.22, route.id+" brakes before the end")
	print("DRIVE ",route.id," target ",index,"/",path.size()," minY=",ymin," final=",car.position," target=",path[mini(index,path.size()-1)]," min_wheels=",lowest_wheels)
	check(index==path.size(),route.id+" complete route without teleport")
	check(not found_water,route.id+" no water physics on dry track")
	check(lowest_wheels>=2,route.id+" wheel contact remains supported")
	car.queue_free()
	await physics_frame

func run() -> void:
	var routes: Array = JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("DRIVE_ROUTE")))
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(OS.get_environment("TEST_WORLD"))
	wm._near_radius=305.
	wm._mid_radius=380.
	wm._unload_radius=460.
	wm._auto_facade_radius=0.
	wm._occlusion_enabled=false
	for route: Dictionary in routes:
		var center := vec(route.points[0])
		wm.update_streaming(center,true)
		for tick in range(10): await physics_frame
		await drive(route)
	print("somo-terminal-drive failures=",failures)
	quit(1 if failures else 0)

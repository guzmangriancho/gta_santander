extends SceneTree
## Drives through actual lane connectors. End points are gates on retained roads.

class TestCar extends CarController:
	var target := Vector3.ZERO
	var terminal_mode := true
	var stop_point := Vector3.ZERO
	var route_speed := 4.0
	var remaining := 500.0
	func _ready() -> void:
		super._ready()
		contact_monitor = true
		max_contacts_reported = 12
	func _read_inputs() -> void:
		var dir := target-global_position
		var f := -global_basis.z
		var angle := Vector2(f.x,f.z).angle_to(Vector2(dir.x,dir.z))
		_steer_in = clampf(-angle*3.1,-1.,1.)
		var speed := linear_velocity.length()
		if terminal_mode:
			var approach := remaining
			var target_speed := clampf((approach-.55)*.58,0.,route_speed)
			_throttle_in = clampf((target_speed-speed)*.50,0.,.62)
			_brake_in = clampf((speed-target_speed)*.75,0.,1.)
			if approach <= .83: _brake_in = 1.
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
	car.stop_point=endp
	car.global_position=Vector3(p.x,h.position.y+.51,p.z)
	car.rotation.y=atan2(-direction.x,-direction.z)
	var index := 1
	var ymin := car.position.y
	var found_water := false
	var lowest_wheels := 4
	var stalled := 0
	var worst_offset := 0.0
	var last_position := car.position
	var prefix := PackedFloat32Array([0.0])
	for j in range(1,path.size()):
		prefix.append(prefix[j-1] + car.flat_dist(path[j-1],path[j]))
	for frames in range(11500):
		var here := car.position
		var now := Vector2(here.x,here.z)
		if frames % 15 == 0: wm.update_streaming(here,false)
		var closest_dist := INF
		var station := prefix[maxi(0,index-1)]
		var best := index
		for j in range(maxi(1,index-2),mini(index+6,path.size())):
			var a := Vector2(path[j-1].x,path[j-1].z)
			var b := Vector2(path[j].x,path[j].z)
			var f := clampf((now-a).dot(b-a)/maxf(.001,(b-a).length_squared()),0.,1.)
			var off := now.distance_to(a.lerp(b,f))
			if off < closest_dist:
				closest_dist=off
				best=j
				station=lerpf(prefix[j-1],prefix[j],f)
		index=maxi(best,index)
		worst_offset=maxf(worst_offset,closest_dist)
		var aim := index
		while aim<path.size()-1 and prefix[aim]<station+2.4:aim+=1
		var aim0 := path[index]-path[maxi(index-1,0)]
		var aim1 := path[mini(aim+2,path.size()-1)]-path[aim]
		var bend := absf(Vector2(aim0.x,aim0.z).angle_to(Vector2(aim1.x,aim1.z)))
		car.target=path[aim]
		car.route_speed=lerpf(4.0,1.25,minf(1.,bend*1.5))
		car.remaining=prefix[-1]-station
		if car.remaining<1.4 and car.flat_dist(here,endp)<1.4:
			index=path.size();car.remaining=0.;break
		ymin=minf(ymin,here.y)
		found_water=found_water or car.is_in_water()
		if frames>32:lowest_wheels=mini(lowest_wheels,car._wheel_grounded.count(true))
		if here.distance_to(last_position)<.005:stalled+=1
		else:stalled=0
		last_position=here
		if stalled>210 or here.y < -5.0 or worst_offset>3.1:break
		await physics_frame
	check(worst_offset<=2.45,route.id+" stays on approach; max center offset "+str(worst_offset))
	if index<path.size():
		print("CONTACTS ",car.get_colliding_bodies()," rotation=",car.rotation," target=",car.target," steer=",car._steer_in," throttle=",car._throttle_in," grounded=",car._wheel_grounded)
	# This is a through exit, not a terminal. The end point is a measurement
	# gate on the retained road, so no braking requirement at that gate.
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

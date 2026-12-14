extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 60 --script res://scripts/tests/TwinBoreSmokeTest.gd -- s20_albericia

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
		_throttle_in = clampf((7.-speed)*.55,0.,.78)
		_brake_in = clampf((speed-7.)*.24,0.,.7)

var failures := 0
var wm: WorldManager
var regions: Array[PackedVector2Array]
var deck_name := "ColRoadsMajor"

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
	var h := ray(p,p.y+1.0,p.y-1.0)
	check(not h.is_empty() and h.collider.name == deck_name,route.id+" starts on surface road")
	if h.is_empty(): return
	var endp := path[-1]
	wm.update_streaming(endp,true)
	for tick in range(3): await physics_frame
	var last := ray(endp,endp.y+1.0,endp.y-1.0)
	check(not last.is_empty() and last.collider.name == deck_name,route.id+" ends on surface road")
	wm.update_streaming(p,true)
	for tick in range(3): await physics_frame
	var car := TestCar.new()
	root.add_child(car)
	car.dry_tunnel_regions=regions
	car.global_position=Vector3(p.x,h.position.y+.51,p.z)
	car.rotation.y=atan2(-direction.x,-direction.z)
	var index := 1
	var ymin := car.position.y
	var found_water := false
	var lowest_wheels := 4
	var stalled := 0
	var last_position := car.position
	for frames in range(16000):
		var here := car.position
		var now := Vector2(here.x,here.z)
		if frames % 15 == 0: wm.update_streaming(here,false)
		var aim := index
		while aim < path.size()-1 and now.distance_to(Vector2(path[aim].x,path[aim].z))<6.0:
			aim+=1
		car.target=path[aim]
		if now.distance_to(Vector2(path[index].x,path[index].z))<2.1:
			index+=1
			if index==path.size():break
		ymin=minf(ymin,here.y)
		found_water=found_water or car.is_in_water()
		if frames>32:lowest_wheels=mini(lowest_wheels,car._wheel_grounded.count(true))
		if here.distance_to(last_position)<.005:stalled+=1
		else:stalled=0
		last_position=here
		if stalled>150 or here.y < -5.0:break
		await physics_frame
	if index<path.size():
		print("CONTACTS ",car.get_colliding_bodies()," rotation=",car.rotation," target=",car.target," steer=",car._steer_in," throttle=",car._throttle_in," grounded=",car._wheel_grounded)
		var forward := (path[index]-car.position); forward.y=0; forward=forward.normalized()
		for k: float in [-.72,0.,.72]:
			for y: float in [.13,.65,1.13]:
				var n := Vector3(forward.z,0.,-forward.x)
				var fr := car.position + n*k + Vector3.UP*y
				var hp := root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(fr,fr+forward*6.,1|2|4))
				if not hp.is_empty():print("FORWARD HIT ",hp.collider.name," at ",hp.position," normal ",hp.normal)
	var finish_y := car.position.y
	print("DRIVE ",route.id," target ",index,"/",path.size()," minY=",ymin," final=",car.position," target=",path[mini(index,path.size()-1)]," min_wheels=",lowest_wheels)
	check(index==path.size() and finish_y>float(route.min_exit_y) and ymin<float(route.min_traversal_y),route.id+" both ramp transitions and interior without teleport")
	check(not found_water,route.id+" no water physics on dry track")
	check(lowest_wheels>=2,route.id+" wheel contact remains supported")
	car.queue_free()
	await physics_frame

func run() -> void:
	var args := OS.get_cmdline_user_args()
	assert(args.size()==1,"pass the authored tunnel site slug")
	var wdir := WorldDataLoader.resolve_repo_path("data/processed/world")
	var spec: Variant = WorldDataLoader.load_json(wdir.path_join("tunnel_tests").path_join(args[0]+".json"))
	if not spec is Dictionary: quit(2); return
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(wdir)
	wm._near_radius=430.
	wm._mid_radius=550.
	wm._unload_radius=680.
	wm._auto_facade_radius=0.
	wm._occlusion_enabled=false
	regions=TunnelWater.load_regions(wdir)
	var center := vec(spec.routes[0].cover_point)
	wm.update_streaming(center,true)
	for tick in range(12):await physics_frame

	for route: Dictionary in spec.routes:
		var middle := vec(route.cover_point)
		wm.update_streaming(middle,true)
		for tick in range(3): await physics_frame
		var cover := ray(middle,route.ceiling+100.,route.ceiling-.20)
		var deck := ray(middle,route.ceiling-.25,route.floor-1.)
		check(not cover.is_empty() and cover.position.y > route.ceiling,route.id+" surface above retained")
		check(not deck.is_empty() and absf(deck.position.y-route.floor)<.04,route.id+" interior deck separate from surface")
		var roof := ray(middle,route.floor+1.,route.ceiling+0.30)
		check(not roof.is_empty() and absf(roof.position.y-route.ceiling)<.10,route.id+" collidable vault at estimated clearance")
		wm.update_streaming(vec(route.points[0]),true)
		for tick in range(3): await physics_frame
		await drive(route)
	print("TwinBoreSmokeTest failures=",failures)
	quit(1 if failures else 0)

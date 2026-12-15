extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 60 --script res://scripts/tests/InterchangeDriveTest.gd -- s20_alisal_corban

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
		if frames>32 and car._wheel_grounded.count(true)<2 and frames%8==0: print("WHEELS ",route.id," ",here)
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
	print("DRIVE ",route.id," target ",index,"/",path.size()," minY=",ymin," final=",car.position," target=",path[mini(index,path.size()-1)]," min_wheels=",lowest_wheels)
	check(index==path.size(),route.id+" complete route without teleport")
	check(not found_water,route.id+" no water physics on dry track")
	check(lowest_wheels>=2,route.id+" wheel contact remains supported")
	car.queue_free()
	await physics_frame

func run() -> void:
	var args := OS.get_cmdline_user_args()
	assert(args.size()==1,"pass the authored tunnel site slug")
	var wdir := WorldDataLoader.resolve_repo_path("data/processed/world")
	var spec: Variant = WorldDataLoader.load_json(wdir.path_join("interchange_tests").path_join(args[0]+".json"))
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
	var center := vec(spec.bridge_surface)
	wm.update_streaming(center,true)
	for tick in range(12):await physics_frame
	for a: Array in spec.clearance_points:
		var p := vec(a)
		var road := ray(p,p.y+1.,p.y-1.)
		var soffit := ray(p,p.y+1.3,p.y+9.)
		var gap: float = -1. if road.is_empty() or soffit.is_empty() else soffit.position.y - road.position.y
		check(gap > 4.2,"separate bridge soffit over the motorway, game clearance %.3f m" % gap)
	for station: Dictionary in spec.aux_probes:
		var p := vec(station.p)
		wm.update_streaming(p,true)
		for tick in range(3): await physics_frame
		var hit := ray(p,p.y+0.6,p.y-0.6)
		check(not hit.is_empty() and String(hit.collider.name).begins_with("ColRoads") and absf(hit.position.y-p.y)<.16,station.id+" parking surface has road collision: %s" % [hit.collider.name if not hit.is_empty() else "none"])
	for a: Array in spec.get("walk_probes", []):
		var p := vec(a)
		var hit := ray(p,p.y+0.35,p.y-0.35)
		check(not hit.is_empty() and hit.collider.name == "ColSidewalks","bridge footway has separate collision")
	for route: Dictionary in spec.routes:
		wm.update_streaming(vec(route.points[0]),true)
		for tick in range(3): await physics_frame
		await drive(route)
	print("InterchangeDriveTest failures=",failures)
	quit(1 if failures else 0)

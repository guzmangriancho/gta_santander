extends SceneTree
## --headless --fixed-fps 120 --script res://scripts/tests/FootBoreSmokeTest.gd
var w: WorldManager
var fails:=0
func _initialize() -> void: call_deferred("run")
func key(pressed: bool) -> void:
	var e:=InputEventKey.new(); e.physical_keycode=KEY_W; e.pressed=pressed
	Input.parse_input_event(e); Input.flush_buffered_events()
func gv(row: Array) -> Vector3: return Vector3(row[0],row[1],row[2])
func test(ok: bool, name: String) -> void:
	if not ok: fails+=1
	print("PASS " if ok else "FAIL ",name)
func ray(p: Vector3, up: float, down: float) -> Dictionary:
	return root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(p+Vector3.UP*up,p+Vector3.UP*down,3))
func walk(points: Array[Vector3], label: String) -> void:
	var st:=points[0]; var target:=points[1]; var v: Vector3=target-st
	w.update_streaming(st,true)
	for i in range(5):await physics_frame
	var h:=ray(st,1.,-1.); test(not h.is_empty(),label+" entrance")
	if h.is_empty():return
	var p:=PedestrianController.new();root.add_child(p);p.set_active(true);p._walk_toggled=true; p.teleport_to(h.position+Vector3.UP*.02,atan2(-v.x,-v.z))
	for i in range(14):await physics_frame
	var reached:=1; var max_off:=0.; var airborne:=0; var max_air:=0
	key(true)
	for i in range(39000):
		var del:=points[reached]-p.position; var dist:=Vector2(del.x,del.z).length()
		if dist<.62:
			reached+=1
			if reached>=points.size(): break
			del=points[reached]-p.position
		p._cam_yaw=atan2(-del.x,-del.z)
		if i%90==0: w.update_streaming(p.position,false)
		if p.is_on_floor(): airborne=0
		else: airborne+=1; max_air=maxi(max_air,airborne)
		max_off=maxf(max_off,maxf(0.,absf(p.position.y-points[reached].y)))
		if max_off>4.:break
		await physics_frame
	key(false)
	print("WALK ",label," ",reached,"/",points.size()," floor=",p.is_on_floor()," max_air=",max_air," max_delta_y=",max_off," last=",p.position," target=",points[mini(reached,points.size()-1)])
	test(reached==points.size() and p.is_on_floor() and max_air<13,label+" complete without teleport")
	p.queue_free();await physics_frame
func probe_stream(p: Vector3, asset_id: String, label: String) -> void:
	var local_world:=WorldManager.new();root.add_child(local_world)
	local_world.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	local_world._near_radius=230.;local_world._mid_radius=390.;local_world._occlusion_enabled=false;local_world._auto_facade_radius=0.
	local_world.update_streaming(p,true)
	var mounted:=false
	for chunk: WorldChunk in local_world._loaded_chunks.values():
		for item: Dictionary in chunk.get_placed_zone_items():
			if str(item.get("asset_id",""))==asset_id: mounted=true
	test(mounted,label+" streams its portal asset from the approach")
	local_world.queue_free()
	await process_frame
func side_hit(a: Vector3, b: Vector3) -> Dictionary:
	return root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(a,b,3))

func identity_checks() -> void:
	var target := Vector3(1139.800,31.994,-535.467)
	var side := Vector3(.198,0,.980)
	var h := side_hit(target-side*.50, target+side*.75)
	test(not h.is_empty() and h.position.distance_to(target) > .11 and h.position.distance_to(target) < .30, "apartadero has physical depth")
	var t := target+Vector3(.980,0,-.198)*.76
	var wh := side_hit(t-side*.50,t+side*.75)
	test(not wh.is_empty() and wh.position.distance_to(t)<.09,"solid wall beside refuge")
	var p := Vector3(1268.58,29.50,-590.90)
	test(not side_hit(p+Vector3.UP*1.6,p+Vector3.UP*4.).is_empty(), "retained gallery stays covered in the playable map")
	for sample: Array in [[Vector3(1264.667,42.501,-586.670),"ColRoadsMinor"], [Vector3(1266.333,42.422,-585.747),"ColRoadsMinor"], [Vector3(1264.568,42.436,-587.604),"@StaticBody3D"], [Vector3(1265.080,42.410,-591.233),"ColTerrain"]]:
		var hit := ray(sample[0],2.,-.5)
		test(not hit.is_empty() and str(hit.collider.name).begins_with(sample[1]) and absf(hit.position.y-sample[0].y)<.10,"upper surface matches baseline "+str(sample[0]))
	var over := Vector3(1210.981,30.387,-551.769)
	test(not side_hit(over+Vector3.UP*2.45,over+Vector3.UP*4.0).is_empty(), "vault kept at interior control")
	test(root.find_child("TetuanPeriodTrack",true,false)==null, "present-day world has no historical rail dressing")
	test(root.find_child("TetuanSardineroSet",true,false)==null,"present-day world has no separate shaft set")
	var stage:=Node3D.new(); root.add_child(stage)
	var track: Node3D=preload("res://scripts/filming/TetuanPeriodTrack.gd").mount(stage)
	test(track!=null and root.find_child("TetuanPeriodTrack",true,false)!=null, "historical rail dressing mounts only on explicit request")
	stage.queue_free(); await process_frame
	test(root.find_child("TetuanPeriodTrack",true,false)==null,"removing film stage removes the rails")
	test(not w.reload_asset_zones().is_empty(),"zone reload (F5 path)")
	await physics_frame
	h=side_hit(target-side*.50,target+side*.75)
	test(not h.is_empty() and h.position.distance_to(target) > .11,"refuge collision survives zone reload")

func run() -> void:
	var wd:=WorldDataLoader.resolve_repo_path("data/processed/world"); var spec: Dictionary=WorldDataLoader.load_json(wd.path_join("tunnel_tests/tetuan_pombo.json")); var points:Array[Vector3]=[]
	for row: Array in spec.points: points.append(gv(row))
	await probe_stream(Vector3(1000.,35.,-508.),"tetuan_pombo_c_31_12","Las Canteras")
	await probe_stream(Vector3(1304.,32.,-674.),"tetuan_pombo_c_32_13","Joaquín Costa")
	w=WorldManager.new();root.add_child(w);w.initialize(wd); w._near_radius=380.;w._mid_radius=420.;w._unload_radius=540.;w._occlusion_enabled=false;w._auto_facade_radius=0.
	w.update_streaming(points[100],true)
	for i in range(6):await physics_frame
	for j in [30,70,100,130,163,175]:
		var p:=points[j]; var ground:=ray(p,1.5,-1.); test(not ground.is_empty() and str(ground.collider.name).begins_with("ColPedestrian"),"walkable tunnel floor "+str(j))
	var p:=points[100]; var cover:=ray(p,60.,5.); test(not cover.is_empty() and cover.position.y>p.y+10.,"surface over the bore is intact")
	await identity_checks()
	await walk(points,"Tetuán a Joaquín Costa");points.reverse();await walk(points,"Joaquín Costa a Tetuán")
	print("FootBoreSmokeTest failures=",fails);quit(1 if fails else 0)
